
import re
import json

from decimal import Decimal
from datetime import date, datetime

from django.core.cache import cache
from django.contrib.auth import get_user_model
from django.conf import settings
from ..models import AnalysisSession
  # ✅ Updated model
from openai import OpenAI
# from geo_app.rag.base_router import BaseAnalysisProcessor
User = get_user_model()
SESSION_TIMEOUT = None
client = OpenAI(api_key=settings.OPENAI_API_KEY)


class EnvSocialAnalysisProcessor():
    _chat_histories = {}
    _vector_stores = {}

    # -----------------------------
    # CHAT HISTORY
    # -----------------------------
    def get_chat_history(self, session_id):
        return self._chat_histories.get(session_id, [])

    def add_to_chat_history(self, session_id, role, message):
        if session_id not in self._chat_histories:
            self._chat_histories[session_id] = []
        self._chat_histories[session_id].append({"role": role, "message": message})

    def get_or_build_vector_store(self, session_id, chunks):
        if session_id not in self._vector_stores:
            self._vector_stores[session_id] = chunks
        return self._vector_stores[session_id]

    # -----------------------------
    # SESSION
    # -----------------------------
    # def get_or_create_session(self, user_uuid):
    #     key = f"envsocial_session_{user_uuid}"
    #     session_id = cache.get(key)
    #     if not session_id:
    #         session_id = str(uuid.uuid4())
    #         cache.set(key, session_id, timeout=SESSION_TIMEOUT)
    #     return session_id

    # def get_or_create_session_id(user_id):
    #     cache_key = f"analysis_session_{user_id}"
    #     session_id = cache.get(cache_key)

    #     if not session_id:
    #        session_id = str(uuid.uuid4())
    #        cache.set(cache_key, session_id, timeout=60*60)  # 1 hour

    #     return session_id

    # -----------------------------
    # HELPERS
    # -----------------------------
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
            out = {}
            for k, v in data.items():
                key = k.lower()
                if key in ["geom", "geometry", "shape", "coordinates"]:
                    continue
                if key == "dates_list" and isinstance(v, list):
                    out["available_dates_count"] = len(v)
                    continue
                out[k] = self.remove_geometry(v)
            return out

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

    def build_clean_text(self, cleaned_data, error=None):
        if isinstance(cleaned_data, list) and cleaned_data:
            texts = []
            for item in cleaned_data[:5]:
                if isinstance(item, dict):
                    for k, v in item.items():
                        texts.append(f"{k}: {v}")
            return " ; ".join(texts)

        if isinstance(cleaned_data, dict) and cleaned_data:
            return " ; ".join([f"{k}: {v}" for k, v in cleaned_data.items()])

        if error:
            return str(error)

        return "No meaningful data available."

    def generate_human_readable_llm(self, category, cleaned_data):
        if not cleaned_data:
            return "No meaningful data available."

        prompt = f"""
You are an Environmental and Social impact analyst.

Convert the following environmental/social data into simple, clear, human-readable English.

Rules:
- Do NOT show JSON, lists, brackets, or key-value format
- Write full sentences
- Mention dates, years, values with units if present
- If data is missing, say clearly that data is not available
- Output should be suitable to store in a database

CATEGORY:
{category}

DATA:
{json.dumps(cleaned_data, indent=2)}
"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
               {"role": "system", "content": "You convert environmental/social data into human readable text."},
               {"role": "user", "content": prompt}
            ],
            temperature=0.2
        )

        text = response.choices[0].message.content.strip()
        text = re.sub(r"\s+", " ", text)
        return text

 

    # def process_multi_heading_txt(self, session_id, user_id, txt_path, agent_type):
    #     """
    #     agent_type: 'water', 'biodiversity', 'climate', 'esa'
    #     """
    #     # session_id = self.get_or_create_session(user_uuid)
        
    #     user = User.objects.get(pk=user_id) 

    #     with open(txt_path, "r", encoding="utf-8") as f:
    #         content = f.read()

    #     pattern = re.compile(
    #         r"^\s*(fetch_[a-z0-9_]+)\s*:?\s*$",
    #         flags=re.I | re.MULTILINE
    #     )

    #     matches = list(pattern.finditer(content))

    #     for i, match in enumerate(matches):
    #         category = match.group(1).strip()
    #         start = match.end()
    #         end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
    #         raw_text = content[start:end].strip()

    #         category_key = category.lower().replace("fetch_", "")[:100]

    #         # -------- JSON PARSE
    #         try:
    #             parsed = self.extract_first_json(raw_text)
    #         except Exception as e:
    #             parsed = {"raw": {"status": "fail", "error": str(e), "data": None}}

    #         raw = parsed.get("raw", parsed)
    #         raw_data = raw.get("data")
    #         raw_status = str(raw.get("status", "fail")).lower()
    #         raw_error = raw.get("error", "")

    #         # -------- CLEAN
    #         cleaned = self.remove_geometry(raw_data)
    #         toon_cleaned = self.convert_to_toon(cleaned)
    #         clean_status = "success" if cleaned not in [None, "", {}, []] else "fail"

    #         # -------- LLM TEXT
    #         human_text = self.generate_human_readable_llm(category, cleaned)

    #         # -------- LOCATION
            
    #         clean_text = human_text
            
    #         final_data = {
    #             "raw": {
    #                 "status": raw_status,
    #                 "error": raw_error,
    #                 "data": toon_cleaned if clean_status == "success" else ""
    #             },
    #             "cleaned": {
    #                 "status": clean_status,
    #                 "data": toon_cleaned if clean_status == "success" else "",
    #                 "error": raw_error if clean_status == "fail" else ""
    #             },
    #             "clean_text": clean_text,
    #             "summary": human_text[:250],
                
    #         }

    #         AnalysisSession.objects.update_or_create(
    #             session_id=session_id,
    #             agent_type=agent_type,
    #             category_key=category.lower(),
                
               
    #             defaults={
    #                  "user": user,
    #                  "category": category,
    #                  "data": final_data
    #     }
    # )
    #     return session_id


    def process_multi_heading_txt(self, session_id, user_id, txt_path, agent_type):
        """
        agent_type: 'water', 'biodiversity', 'climate', 'esa'
        """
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

     