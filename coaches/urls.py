from django.urls import path
from . import simple_views

app_name = 'coaches'

urlpatterns = [
    # Pages
    path('', simple_views.index, name='index'),
    path('dashboard/', simple_views.test_dashboard, name='dashboard'),
    
    # API endpoints (return JSON)
    path('chat/', simple_views.chat, name='chat'),
    path('clear-history/', simple_views.clear_history, name='clear_history'),
    
    # Test endpoints
    path('test/basic/', simple_views.test_basic, name='test_basic'),
    path('test/memory/', simple_views.test_memory, name='test_memory'),
    path('test/provider-switch/', simple_views.test_provider_switch, name='test_provider_switch'),
    path('test/all/', simple_views.test_all, name='test_all'),
]