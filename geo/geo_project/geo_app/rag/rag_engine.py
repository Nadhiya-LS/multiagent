# import numpy as np
# import time
# from django.conf import settings
# from django.core.cache import cache
# from openai import OpenAI
# from geo_app.models import AnalysisSession
# import re
# # =========================
# # CONFIG
# # =========================
# CHAT_MODEL = "gpt-4o-mini"
# EMBED_MODEL = "text-embedding-3-small"

# MAX_CHARS = 600
# TOP_K = 2
# MAX_HISTORY = 3
# MAX_QUERIES = 10

# client = OpenAI(api_key=settings.OPENAI_API_KEY)

# # =========================
# # ESG DOMAINS
# # =========================
# ESG_DOMAINS = ["climate", "water", "biodiversity", "esa"]


# class SmartChatbotEngine:

#     def __init__(self):
#         self.client = client

#     # ---------------- UTILS ----------------
#     def trim(self, text):
#         return text[:MAX_CHARS] if text else ""

#     def embed(self, text):
#         return self.client.embeddings.create(
#             model=EMBED_MODEL,
#             input=self.trim(text)
#         ).data[0].embedding

#     def cosine(self, v1, v2):
#         v1, v2 = np.array(v1), np.array(v2)
#         return np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))

#     # ---------------- MULTI DOMAIN DETECTION ----------------
#     def detect_agents_llm(self, question):
#         prompt = f"""
# Classify the question into ALL relevant ESG domains.

# Domains:
# - climate
# - water
# - biodiversity
# - esa

# Rules:
# - Return comma-separated domain names
# - If unsure, return all domains
# - No explanation

# QUESTION:
# {question}
# """
#         res = self.client.chat.completions.create(
#             model=CHAT_MODEL,
#             temperature=0,
#             messages=[{"role": "user", "content": prompt}]
#         )

#         raw = res.choices[0].message.content.lower()
#         agents = [a.strip() for a in raw.split(",") if a.strip() in ESG_DOMAINS]

#         return agents if agents else ESG_DOMAINS

#     # ---------------- ASK ----------------
#     def ask(self, user_id, session_id, question):
#         start_time = time.time()
#         token_usage_log = {}  # <-- store usage per domain

#         # ---------- 1️⃣ Query limit ----------
#         q_key = f"qcount:{user_id}:{session_id}"
#         if cache.get(q_key, 0) >= MAX_QUERIES:
#             return {"answer": "⚠️ Query limit reached for this session."}
#         cache.set(q_key, cache.get(q_key, 0) + 1, None)

#         # ---------- 2️⃣ History ----------
#         h_key = f"history:{user_id}:{session_id}"
#         history = cache.get(h_key, [])
        
#         history.append(question)
#         cache.set(h_key, history[-MAX_HISTORY:], None)
#         chat_history_txt = "\n".join([f"User: {q}" for q in history[:-1]])
#         chat_history_txt = "\n".join(
#     [f"User: {h['user']}\nGPT: {h['gpt']}" for h in history[:-1]]

# )


#         # ---------- 3️⃣ Detect domains ----------
#         detected_agents = self.detect_agents_llm(question)
#         print("🔍 Detected domains:", detected_agents)

#         qs = AnalysisSession.objects.filter(session_id=session_id, user_id=user_id)

#         q_emb = self.embed(question)
#         answers = {}
#         analysis_missing = []

#         # ---------- 4️⃣ Per-domain processing ----------
#         for agent in detected_agents:
#             qs_agent = qs.filter(agent_type=agent)

#             if not qs_agent.exists():
#                 analysis_missing.append(agent)
#                 answers[agent] = f"Please run the {agent.upper()} analysis to get insights."
#                 token_usage_log[agent] = {"prompt": 0, "completion": 0, "total": 0}
#                 continue

#             scored = []
#             for r in qs_agent:
#                 text = r.data.get("clean_text") or r.data.get("summary")
#                 if text:
#                     score = self.cosine(q_emb, self.embed(text))
#                     scored.append({"text": text, "score": score})

#             if not scored:
#                 answers[agent] = f"No usable data found for {agent.upper()}."
#                 token_usage_log[agent] = {"prompt": 0, "completion": 0, "total": 0}
#                 continue

#             top_chunks = sorted(scored, key=lambda x: x["score"], reverse=True)[:TOP_K]
#             context = " ".join(self.trim(c["text"]) for c in top_chunks)

#             prompt = f"""
# You are an ESG analyst.
# Answer ONLY using the data below.

# Rules:
# - Facts only
# - No assumptions
# - Concise
# CHAT HISTORY:
# {chat_history_txt}
# DATA:
# {context}

# QUESTION:
# {question}
# """
#             res = self.client.chat.completions.create(
#                 model=CHAT_MODEL,
#                 temperature=0,
#                 messages=[{"role": "user", "content": prompt}]
#             )

#             ans = res.choices[0].message.content.strip()
            
#             answers[agent] = ans

#             # Save token usage
#             if res.usage:
#                 token_usage_log[agent] = {
#                     "prompt": res.usage.prompt_tokens,
#                     "completion": res.usage.completion_tokens,
#                     "total": res.usage.total_tokens
#                 }
#                 print(f"🧮 TOKENS ({agent}): {token_usage_log[agent]}")

#         # ---------- 5️⃣ Merge answers ----------
#         combined = " ".join(f"{agent.upper()}: {ans}" for agent, ans in answers.items())

#         merge_prompt = f"""




# Merge the following into ONE clean, readable paragraph.
# No repetition.

# INPUT:
# {combined}
# CHAT HISTORY:
# {chat_history_txt}
# QUESTION:
# {question}
# """
#         merge_res = self.client.chat.completions.create(
#             model=CHAT_MODEL,
#             temperature=0,
#             messages=[{"role": "user", "content": merge_prompt}]
#         )

#         final_answer = merge_res.choices[0].message.content.strip()
        
#         if merge_res.usage:
#             token_usage_log["merge"] = {
#                 "prompt": merge_res.usage.prompt_tokens,
#                 "completion": merge_res.usage.completion_tokens,
#                 "total": merge_res.usage.total_tokens
#             }
#             print(f"🧮 TOKENS (MERGE): {token_usage_log['merge']}")

#         elapsed = round(time.time() - start_time, 2)

#         return {
#             "answer": final_answer,
#             "detected_domains": detected_agents,
#             "analysis_missing": analysis_missing,
#             "response_time_sec": elapsed,
#             "token_usage": token_usage_log
#         }



 