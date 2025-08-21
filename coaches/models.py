from django.db import models
import uuid
from django.utils import timezone


class Coach(models.Model):
    """Coach model matching Supabase schema"""
    CATEGORY_CHOICES = [
        ('career', 'Career Coach'),
        ('executive', 'Executive Coach'),
        ('fitness', 'Fitness Coach'),
        ('dating', 'Dating Coach'),
        ('finance', 'Finance Coach'),
        ('life', 'Life Coach'),
        ('health', 'Health Coach'),
        ('business', 'Business Coach'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    instructions = models.TextField(help_text="System instructions for the AI coach")
    category = models.CharField(max_length=100, choices=CATEGORY_CHOICES)
    avatar_url = models.URLField(max_length=500, blank=True, null=True)
    description = models.TextField(blank=True, help_text="Brief description of the coach")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'coaches'
        ordering = ['category', 'name']
        verbose_name = 'Coach'
        verbose_name_plural = 'Coaches'
    
    def __str__(self):
        return f"{self.name} ({self.category})"


class Conversation(models.Model):
    """Track conversations for testing and analytics"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    coach = models.ForeignKey(Coach, on_delete=models.CASCADE, related_name='conversations')
    user_id = models.CharField(max_length=255, blank=True, null=True)
    thread_id = models.CharField(max_length=255, unique=True)
    response_ids = models.JSONField(default=list, help_text="List of response IDs in order")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'conversations'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Conversation with {self.coach.name} - {self.created_at}"


class TestResult(models.Model):
    """Store test results for E2E testing"""
    TEST_TYPE_CHOICES = [
        ('basic', 'Basic Completion'),
        ('conversation', 'Conversation Continuation'),
        ('provider_switch', 'Provider Switching'),
        ('persistence', 'Persistence Test'),
        ('store_control', 'Store Control Test'),
        ('concurrent', 'Concurrent Requests'),
        ('error_handling', 'Error Handling'),
    ]
    
    STATUS_CHOICES = [
        ('passed', 'Passed'),
        ('failed', 'Failed'),
        ('error', 'Error'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    test_type = models.CharField(max_length=50, choices=TEST_TYPE_CHOICES)
    provider = models.CharField(max_length=50)
    model = models.CharField(max_length=100)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    request_data = models.JSONField()
    response_data = models.JSONField()
    error_message = models.TextField(blank=True, null=True)
    execution_time = models.FloatField(help_text="Execution time in seconds")
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        db_table = 'test_results'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.test_type} - {self.provider} - {self.status}"
