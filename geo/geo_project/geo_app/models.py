from django.db import models

# Create your models here.
# analysis_app/models.py

from django.contrib.auth import get_user_model
import uuid

User = get_user_model()

class AnalysisSession(models.Model):
    session_id = models.UUIDField(default=uuid.uuid4)
    agent_type = models.CharField(max_length=50)
    category_key = models.CharField(max_length=255)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    category = models.CharField(max_length=255)
    data = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    embedding = models.JSONField(null=True, blank=True)
    def __str__(self):
        return f"{self.agent_type} - {self.category}"
