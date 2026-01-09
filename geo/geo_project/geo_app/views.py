# from django.shortcuts import render
# from django.contrib.auth import get_user_model

# import json
# from django.http import JsonResponse
# from django.views.decorators.csrf import csrf_exempt
# from rest_framework.decorators import api_view
# from rest_framework.response import Response
# from django.views.decorators.csrf import ensure_csrf_cookie
# from .rag.rag_engine import SmartChatbotEngine
# import jwt
# from django.conf import settings

# from django.contrib.auth import authenticate
# from .rag.base_router import RouterAgent
# from django.utils import timezone

# from django.conf import settings
# from datetime import datetime, timedelta
# User = get_user_model()
# route=RouterAgent()
# def TokenValidation(request):
#     token = request.headers.get("Authorization")
#     if not token or not token.startswith("Bearer "):
#         return {"status": "failure", "data": "No token provided"}

#     token = token.split(" ")[1]  # remove "Bearer "
    
#     try:
#         payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
#         user_id = payload.get("user_id")
#         if not user_id:
#             return {"status": "failure", "data": "Invalid token payload"}

#         # Optional: verify user exists
#         if not User.objects.filter(id=user_id).exists():
#             return {"status": "failure", "data": "User not found"}

#         return {"status": "success", "data": user_id}

#     except jwt.ExpiredSignatureError:
#         return {"status": "failure", "data": "Token expired"}
#     except jwt.InvalidTokenError:
#         return {"status": "failure", "data": "Invalid token"}


# router = SmartChatbotEngine()
# @ensure_csrf_cookie
# def analysis_view(request):
#     return render(request, "index.html")




# @csrf_exempt
# def login_view(request):
#     if request.method != "POST":
#         return JsonResponse({"error": "POST only"}, status=405)

#     try:
#         data = json.loads(request.body)
#     except Exception:
#         return JsonResponse({"error": "Invalid JSON"}, status=400)

#     username = data.get("username")
#     password = data.get("password")
#     print("RAW BODY:", request.body)
#     print("PARSED DATA:", data)

#     if not username or not password:
#         return JsonResponse(
#             {"error": "Username and password required"},
#             status=400
#         )

#     user = authenticate(username=username, password=password)
#     if not user:
#         return JsonResponse(
#             {"error": "Invalid credentials"},
#             status=401
#         )

#     payload = {
#         "user_id": user.id,
#         "iat": timezone.now(),
#         "exp": timezone.now() + timedelta(hours=1)
# }


#     token = jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")

#     return JsonResponse({
#         "message": "Login success",
#         "token": token
#     })


# @api_view(["POST"])
# def analyze_view(request):
#     user_id_res = TokenValidation(request)
#     print("AUTH HEADER:", request.META.get("HTTP_AUTHORIZATION"))

#     if user_id_res["status"] != "success":
#         return Response({"error": "Invalid token"}, status=401)

#     agent_type = request.data.get("agent_type")
#     if not agent_type:
#         return Response({"error": "agent_type required"}, status=400)

#     router = RouterAgent()
#     session_id = router.process_agent_txt(
#         user_id=user_id_res["data"],
#         agent_type=agent_type
#     )

#     return Response({
#         "status": "success",
#         "agent": agent_type,
#         "session_id": session_id
#     })
# @csrf_exempt
# def router_chat(request):
#     if request.method != "POST":
#         return JsonResponse({"error": "POST only"}, status=405)

#     # 🔐 Token validation
#     user_id_res = TokenValidation(request)
#     if user_id_res["status"] != "success":
#         return JsonResponse({"error": "Invalid token"}, status=401)

#     user_id = user_id_res["data"]

#     # 📦 Payload handling
#     if request.content_type in ["multipart/form-data", "application/x-www-form-urlencoded"]:
#         payload = request.POST.get("data")
#         if not payload:
#             return JsonResponse({"error": "No data found"}, status=400)
#         payload = json.loads(payload)

#     elif request.content_type == "application/json":
#         payload = json.loads(request.body).get("data")
#         if not payload:
#             return JsonResponse({"error": "No data found"}, status=400)
#     else:
#         return JsonResponse({"error": "Unsupported content type"}, status=415)

#     session_id = payload.get("session_id")
#     question = payload.get("question")

#     if not all([session_id, question]):
#         return JsonResponse({"error": "Missing fields"}, status=400)

#     # 🤖 Ask chatbot
#     answer = router.ask(user_id=user_id, session_id=session_id, question=question)

#     # ✅ Safe access with .get() to avoid KeyError
#     return JsonResponse({
#         "status": "success",
#         "session_id": session_id,
#         "question": question,
#         "answer": answer.get("answer"),
#         "detected_domains": answer.get("detected_domains", []),
#         "analysis_missing": answer.get("analysis_missing", []),
#         "response_time_sec": answer.get("response_time_sec"),
#         "token_usage": answer.get("token_usage", {})
#     })








import json
import jwt
from datetime import timedelta
from django.shortcuts import render
from django.http import JsonResponse
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.utils import timezone
from django.core.cache import cache
from .rag.rag_engine import SmartChatbotEngine
from .rag.base_router import RouterAgent
from .models import AnalysisSession

User = get_user_model()
chatbot = SmartChatbotEngine()
router = RouterAgent()





def TokenValidation(request):
    token = request.headers.get("Authorization")
    if not token or not token.startswith("Bearer "):
        return {"status": "failure", "data": "No token provided"}
    try:
        token = token.split(" ")[1]
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        user_id = payload.get("user_id")
        if not user_id or not User.objects.filter(id=user_id).exists():
            return {"status": "failure", "data": "Invalid user"}
        return {"status": "success", "data": user_id}
    except jwt.ExpiredSignatureError:
        return {"status": "failure", "data": "Token expired"}
    except jwt.InvalidTokenError:
        return {"status": "failure", "data": "Invalid token"}


def login_view(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST only"}, status=405)
    data = json.loads(request.body)
    user = authenticate(username=data.get("username"), password=data.get("password"))
    if not user:
        return JsonResponse({"error": "Invalid credentials"}, status=401)
    payload = {
        "user_id": user.id,
        "iat": int(timezone.now().timestamp()),
        "exp": int((timezone.now() + timedelta(hours=1)).timestamp())
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")
    return JsonResponse({"status": "success", "token": token})


def logout_view(request):
    user_id_res = TokenValidation(request)
    if user_id_res["status"] != "success":
        return JsonResponse({"status": "ok"})
    user_id = user_id_res["data"]

    # Delete cache
    for key in list(cache._cache.keys()):
        if f":{user_id}:" in str(key):
            cache.delete(key)

    # Delete all AnalysisSession objects
    AnalysisSession.objects.filter(user_id=user_id).delete()

    return JsonResponse({"status": "success", "message": "Logged out and analysis data deleted"})






def analyze_view(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST only"}, status=405)

    # ---------- TOKEN ----------
    token_res = TokenValidation(request)
    if token_res["status"] != "success":
        return JsonResponse({"error": "Invalid token"}, status=401)

    user_id = token_res["data"]

    # ---------- BODY ----------
    try:
        body = json.loads(request.body)
    except Exception:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    agent_type = body.get("agent_type")
    if agent_type not in ["water", "climate", "biodiversity", "esa"]:
        return JsonResponse({"error": "Invalid agent_type"}, status=400)

    # ---------- PROCESS ----------
    try:
        router = RouterAgent()
        session_id = router.process_agent_txt(user_id, agent_type)
    except Exception as e:
        return JsonResponse({
            "status": "fail",
            "error": str(e)
        }, status=500)

    return JsonResponse({
        "status": "success",
        "agent_type": agent_type,
        "session_id": session_id,
        "message": f"{agent_type.upper()} analysis completed"
    })

# def analyze_view(request):
#     if request.method != "POST":
#         return JsonResponse({"error": "POST only"}, status=405)
#     user_id_res = TokenValidation(request)
#     if user_id_res["status"] != "success":
#         return JsonResponse({"error": "Invalid token"}, status=401)

#     data = json.loads(request.body)
#     agent_type = data.get("agent_type")
#     if not agent_type:
#         return JsonResponse({"error": "agent_type required"}, status=400)

#     # Create or retrieve session
#     session_id = router.process_agent_txt(user_id=user_id_res["data"], agent_type=agent_type)

#     return JsonResponse({"status": "success", "agent": agent_type, "session_id": session_id})


def router_chat(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST only"}, status=405)

    token_res = TokenValidation(request)
    if token_res["status"] != "success":
        return JsonResponse({"error": "Invalid token"}, status=401)
    user_id = token_res["data"]

    body = json.loads(request.body)
    payload = body.get("data")
    if not payload:
        return JsonResponse({"error": "No data found"}, status=400)

    session_id = payload.get("session_id")
    question = payload.get("question")
    if not session_id or not question:
        return JsonResponse({"error": "Missing fields"}, status=400)

    result = chatbot.ask(user_id=user_id, session_id=session_id, question=question)
    return JsonResponse({
        "status": "success",
        "session_id": session_id,
        "question": question,
        "answer": result.get("answer"),
        "detected_domains": result.get("detected_domains", []),
        "analysis_missing": result.get("analysis_missing", []),
        "response_time_sec": result.get("response_time_sec"),
        "token_usage": result.get("token_usage")
    })
def home_view(request):
    return render(request, "index.html")  