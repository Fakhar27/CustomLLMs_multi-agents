from django.contrib import admin
from .models import Coach, Conversation, TestResult


@admin.register(Coach)
class CoachAdmin(admin.ModelAdmin):
    list_display = ['name', 'category', 'is_active', 'created_at']
    list_filter = ['category', 'is_active', 'created_at']
    search_fields = ['name', 'instructions', 'description']
    ordering = ['category', 'name']
    readonly_fields = ['id', 'created_at', 'updated_at']
    
    fieldsets = (
        (None, {
            'fields': ('id', 'name', 'category', 'is_active')
        }),
        ('Details', {
            'fields': ('instructions', 'description', 'avatar_url')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ['coach', 'user_id', 'thread_id', 'created_at']
    list_filter = ['coach__category', 'created_at']
    search_fields = ['thread_id', 'user_id', 'coach__name']
    readonly_fields = ['id', 'created_at', 'updated_at']
    raw_id_fields = ['coach']
    
    fieldsets = (
        (None, {
            'fields': ('id', 'coach', 'user_id', 'thread_id')
        }),
        ('Data', {
            'fields': ('response_ids', 'metadata')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )


@admin.register(TestResult)
class TestResultAdmin(admin.ModelAdmin):
    list_display = ['test_type', 'provider', 'model', 'status', 'execution_time', 'created_at']
    list_filter = ['test_type', 'status', 'provider', 'created_at']
    search_fields = ['model', 'error_message']
    readonly_fields = ['id', 'created_at']
    
    fieldsets = (
        (None, {
            'fields': ('id', 'test_type', 'provider', 'model', 'status')
        }),
        ('Test Data', {
            'fields': ('request_data', 'response_data', 'error_message')
        }),
        ('Performance', {
            'fields': ('execution_time', 'created_at')
        })
    )
