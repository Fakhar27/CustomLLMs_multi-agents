from django.urls import path
from . import views

app_name = 'coaches'

urlpatterns = [
    # Coach management endpoints
    path('', views.CoachListView.as_view(), name='coach-list'),
    path('<uuid:pk>/', views.CoachDetailView.as_view(), name='coach-detail'),
    
    # Chat endpoints
    path('chat/', views.ChatView.as_view(), name='chat'),
    path('chat/history/', views.ChatHistoryView.as_view(), name='chat-history'),
    
    # Test endpoints for Cortex functionality
    path('test/basic/', views.TestBasicCompletionView.as_view(), name='test-basic'),
    path('test/conversation/', views.TestConversationView.as_view(), name='test-conversation'),
    path('test/provider-switch/', views.TestProviderSwitchView.as_view(), name='test-provider-switch'),
    path('test/persistence/', views.TestPersistenceView.as_view(), name='test-persistence'),
]