# from django.urls import path
# from .views import (
#     analyze_view,
#     login_view,
#     analyze_view,
#     router_chat
# )

# urlpatterns = [
    
#     path("", analyze_view, name="home"),                 # GET /
#     path("api/login_geo/", login_view, name="login"),         # POST
#     path("api/analyze_geo/", analyze_view, name="analyze"),   # POST
#     path("api/chat_geo/", router_chat, name="router_chat"),   # POST
# ]
# urls.py
from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('analyze_geo/', views.analyze_view, name='analyze_geo'),
    path('chat_geo/', views.router_chat, name='chat_geo'),  # <-- add this
]
