import re
import json
from decimal import Decimal
from datetime import date, datetime
from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.conf import settings

from openai import OpenAI
from ..models import AnalysisSession


User = get_user_model()

SESSION_TIMEOUT = None  # infinite session
client = OpenAI(api_key=settings.OPENAI_API_KEY)


class WaterAnalysisProcessor():
    """
    Water = water & Social Analysis Processor
    """

    _chat_histories = {}
    _vector_stores = {}

    # ------------------------------------------------
    # CHAT MEMORY
    # ------------------------------------------------
    def get_chat_history(self, session_id):
        return self._chat_histories.get(session_id, [])

    def add_to_chat_history(self, session_id, role, message):
        self._chat_histories.setdefault(session_id, [])
        self._chat_histories[session_id].append({
            "role": role,
            "message": message
        })

    def get_or_build_vector_store(self, session_id, chunks):
        if session_id not in self._vector_stores:
            self._vector_stores[session_id] = chunks
        return self._vector_stores[session_id]


    @staticmethod
    def is_url(value):
        return isinstance(value, str) and bool(
            re.search(r"http|googleapis|earthengine", value, re.I)
        )

    def extract_first_json(self, text):
        decoder = json.JSONDecoder()
        text = text.strip()

        for i, ch in enumerate(text):
            if ch == "{":
                try:
                    obj, _ = decoder.raw_decode(text[i:])
                    return obj
                except Exception:
                    continue
        raise ValueError("No valid JSON found")

    def remove_geometry(self, data):
        if isinstance(data, dict):
            clean = {}
            for k, v in data.items():
                key = k.lower()
                if key in ["geom", "geometry", "shape", "coordinates"]:
                    continue
                if key == "dates_list" and isinstance(v, list):
                    clean["available_dates_count"] = len(v)
                    continue
                clean[k] = self.remove_geometry(v)
            return clean

        if isinstance(data, list):
            return [self.remove_geometry(i) for i in data]

        if isinstance(data, Decimal):
            return float(data)

        if self.is_url(data):
            return ""

        return data

    def convert_to_toon(self, cleaned_data):
        def safe(v):
            if isinstance(v, (date, datetime)):
                return v.isoformat()
            if isinstance(v, Decimal):
                return float(v)
            if v is None:
                return ""
            return v

        if isinstance(cleaned_data, dict):
            return {k: safe(v) for k, v in cleaned_data.items()}
        if isinstance(cleaned_data, list):
            return [safe(i) for i in cleaned_data]

        return safe(cleaned_data)

    # ------------------------------------------------
    # LLM – HUMAN READABLE ESA TEXT
    # ------------------------------------------------
    def generate_human_readable_llm(self, category, cleaned_data):
        if not cleaned_data:
            return "No meaningful water data available."

        prompt = f"""
You are an water Impact Analyst.

Convert the following data into clear, simple, human-readable English.

Rules:
- No JSON or key-value formatting
- Write full sentences
- Mention units, dates, years if available
- If something is missing, clearly say it is not available
- Output must be suitable for database storage

CATEGORY:
{category}

DATA:
{json.dumps(cleaned_data, indent=2)}
"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            temperature=0.2,
            messages=[
                {"role": "system", "content": "You convert water data into human readable text."},
                {"role": "user", "content": prompt}
            ]
        )

        text = response.choices[0].message.content.strip()
        return re.sub(r"\s+", " ", text)

    # ------------------------------------------------
    # LOCATION
    # ------------------------------------------------
    def normalize_category_key(self, heading):
        heading = heading.lower()
        heading = re.sub(r"[^a-z0-9 ]", " ", heading)  # remove symbols
        heading = re.sub(r"\s+", "_", heading).strip("_")

    # ensure fetch exists
        if not heading.startswith("fetch"):
            heading = "fetch_" + heading

        return heading[:100]




    def process_multi_heading_txt(self, session_id, user_id, txt_path, agent_type):

        user = User.objects.get(pk=user_id)

        with open(txt_path, "r", encoding="utf-8") as f:
            content = f.read()

        heading_pattern = re.compile(
            r"^\s*([A-Za-z0-9_]+(?:\s*[A-Za-z0-9_]+)*)\s*/?\s*$",
            flags=re.MULTILINE
    )

        matches = list(heading_pattern.finditer(content))

        for i, match in enumerate(matches):
            raw_heading = match.group(1).strip()

            start = match.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
            raw_text = content[start:end].strip()

        # ---- CATEGORY KEY
            category_key = raw_heading.lower().replace(" ", "_")[:100]
            category = raw_heading

        # ---- JSON PARSE
            try:
                parsed = self.extract_first_json(raw_text)
            except Exception as e:
                parsed = {
                   "raw": {
                       "status": "fail",
                       "error": str(e),
                       "data": None
                }
            }

            raw = parsed.get("raw", parsed)
            raw_data = raw.get("data")
            raw_status = str(raw.get("status", "fail")).lower()
            raw_error = raw.get("error", "")

        # ---- CLEAN
            cleaned = self.remove_geometry(raw_data)
            toon_cleaned = self.convert_to_toon(cleaned)
            clean_status = "success" if cleaned not in [None, "", {}, []] else "fail"

        # ---- LLM TEXT
            human_text = self.generate_human_readable_llm(category, cleaned)

            final_data = {
               "raw": {
                   "status": raw_status,
                   "error": raw_error,
                   "data": toon_cleaned if clean_status == "success" else ""
            },
                "cleaned": {
                   "status": clean_status,
                   "data": toon_cleaned if clean_status == "success" else "",
                   "error": raw_error if clean_status == "fail" else ""
            },
                "clean_text": human_text,
                "summary": human_text[:250]
        }

            AnalysisSession.objects.update_or_create(
               session_id=session_id,
               agent_type=agent_type,
               category_key=category_key,
               defaults={
                   "user": user,
                   "category": category,
                   "data": final_data
            }
        )

        return session_id

     