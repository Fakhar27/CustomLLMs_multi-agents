# Cortex: Multi-Provider LLM Library - Comprehensive Documentation

## Overview
Cortex is a Python library that replicates OpenAI's Responses API but allows switching between ANY LLM provider (OpenAI, Google Gemini, Cohere) while maintaining conversation persistence and the same API interface.

## Key Features
- **Multi-Provider Support**: OpenAI, Google Gemini, Cohere with identical API
- **Database Persistence**: SQLite (local), PostgreSQL (production), Supabase (cloud)
- **Conversation Continuity**: Use `previous_response_id` to continue conversations
- **Serverless Compatible**: Works with pooled connections (Supabase, Neon, etc.)
- **Store Control**: `store=True/False` to control persistence

## Architecture

### Core Components

#### 1. Client (api.py)
```python
from cortex import Client

# Initialize with database
client = Client(db_url="postgresql://...")  # PostgreSQL/Supabase
client = Client()  # SQLite (local) or Memory (serverless)
```

#### 2. Response Creation (create.py)
```python
response = client.create(
    model="gpt-4o-mini",           # Any supported model
    input="User message",          # User's input
    instructions="System prompt",   # Optional system instructions
    previous_response_id=None,     # For continuing conversations
    temperature=0.7,               # LLM temperature
    store=True,                    # Whether to persist
    metadata={}                    # Custom metadata
)
```

#### 3. Persistence System (persistence.py)

**Smart Database Selection:**
```python
def get_checkpointer(db_url=None):
    if db_url:  # PostgreSQL/Supabase
        return PostgresCheckpointerWrapper(db_url)
    elif is_serverless_environment():
        return MemorySaver()  # No persistence in serverless
    else:
        return SmartCheckpointer()  # SQLite for local
```

**Database Structures:**
- **checkpoints**: LangGraph's conversation state storage
- **response_tracking**: Maps response_id → thread_id for conversation continuation

## Supported Providers

### Model Registry (models/registry.py)
```python
MODELS = {
    # OpenAI
    "gpt-4o": {"provider": "openai", "api_key_env": "OPENAI_API_KEY"},
    "gpt-4o-mini": {"provider": "openai", "api_key_env": "OPENAI_API_KEY"},
    "gpt-3.5-turbo": {"provider": "openai", "api_key_env": "OPENAI_API_KEY"},
    
    # Google Gemini
    "gemini-1.5-pro": {"provider": "google", "api_key_env": "GOOGLE_API_KEY"},
    "gemini-1.5-flash": {"provider": "google", "api_key_env": "GOOGLE_API_KEY"},
    "gemini-1.0-pro": {"provider": "google", "api_key_env": "GOOGLE_API_KEY"},
    
    # Cohere
    "command-r": {"provider": "cohere", "api_key_env": "CO_API_KEY"},
    "command-r-plus": {"provider": "cohere", "api_key_env": "CO_API_KEY"},
    "command": {"provider": "cohere", "api_key_env": "CO_API_KEY"}
}
```

### Environment Variables Required
```bash
# At least one provider required
OPENAI_API_KEY=sk-...
GOOGLE_API_KEY=AI...
CO_API_KEY=...

# Database (optional - defaults to SQLite)
DATABASE_URL=postgresql://user:pass@host:5432/db
```

## Persistence Deep Dive

### SQLite (Local Development)
```python
class SmartCheckpointer(SqliteSaver):
    """
    - Uses local SQLite file (conversations.db)
    - Separate tracking connection to avoid transaction conflicts
    - Perfect for development and testing
    """
    
    def __init__(self, conn):
        self.conn = conn  # Main connection
        self.tracking_conn = sqlite3.connect(db_path)  # Separate for response tracking
```

### PostgreSQL/Supabase (Production)
```python
class PostgresCheckpointerWrapper:
    """
    - Detects pooled connections (port 6543 or 'pooler' in hostname)
    - Disables prepared statements for pooler compatibility
    - Uses fresh connections for all operations (pooler-safe)
    """
    
    def __init__(self, connection_string):
        # Pooler detection
        parsed = urlparse(connection_string)
        self.is_pooled = (parsed.port == 6543 or 'pooler' in hostname)
        
        if self.is_pooled:
            # Critical fix: Disable prepared statements
            self.connect_kwargs = {'prepare_threshold': None}
```

### Key Methods
```python
def response_exists(self, response_id: str) -> bool:
    """Check if response was stored (store=True)"""

def get_thread_for_response(self, response_id: str) -> str:
    """Get thread_id for a response_id to continue conversation"""

def put(self, config, checkpoint, metadata, new_versions):
    """Save conversation state (respects store=True/False)"""
```

## Usage Examples

### Basic Usage
```python
from cortex import Client

client = Client()

# First message
response1 = client.create(
    model="gpt-4o-mini",
    input="What is machine learning?",
    instructions="You are a helpful AI assistant"
)

# Continue conversation
response2 = client.create(
    model="gpt-4o-mini", 
    input="Can you give me an example?",
    previous_response_id=response1["id"]
)
```

### Provider Switching
```python
# Start with OpenAI
r1 = client.create(
    model="gpt-4o-mini",
    input="Explain quantum computing"
)

# Continue with Gemini (same conversation!)
r2 = client.create(
    model="gemini-1.5-flash",
    input="Give me a practical example",
    previous_response_id=r1["id"]
)

# Finish with Cohere
r3 = client.create(
    model="command-r",
    input="Summarize our discussion",
    previous_response_id=r2["id"]
)
```

### Supabase Integration
```python
SUPABASE_URL = "postgresql://postgres.project:password@aws-0-region.pooler.supabase.com:6543/postgres"

client = Client(db_url=SUPABASE_URL)

response = client.create(
    model="gpt-4o-mini",
    input="Hello world",
    store=True  # Persists to Supabase
)
```

### Store Control
```python
# Persist conversation
response1 = client.create(
    model="gpt-4o-mini",
    input="Remember this: my favorite color is blue",
    store=True
)

# Don't persist (temporary response)
response2 = client.create(
    model="gpt-4o-mini", 
    input="This is temporary",
    store=False
)

# Continue from stored response only
response3 = client.create(
    model="gpt-4o-mini",
    input="What's my favorite color?",
    previous_response_id=response1["id"]  # This works
    # previous_response_id=response2["id"]  # This would fail
)
```

## Test Coverage

### Test Files Created
1. **test_sqlite_local.py** - SQLite persistence without DATABASE_URL
2. **test_postgres_docker.py** - Local PostgreSQL from docker-compose
3. **test_supabase_direct.py** - Supabase pooler connection
4. **test_serverless_scenarios.py** - Serverless environment simulation
5. **test_provider_sqlite.py** - Each provider with SQLite
6. **test_provider_postgres.py** - Each provider with PostgreSQL  
7. **test_provider_supabase.py** - Each provider with Supabase

### Key Test Scenarios
```python
def test_basic_completion():
    """Test single LLM response"""

def test_conversation_continuation():
    """Test using previous_response_id"""

def test_provider_switching():
    """Test switching LLMs mid-conversation"""

def test_persistence():
    """Test database persistence across client instances"""

def test_store_false():
    """Test store=False behavior"""

def test_concurrent_requests():
    """Test multiple users simultaneously"""

def test_pooler_compatibility():
    """Test Supabase pooled connections"""

def test_error_handling():
    """Test API key errors, invalid models, etc."""
```

## Response Format
```python
{
    "id": "resp_abc123",
    "status": "completed",  # or "failed" 
    "model": "gpt-4o-mini",
    "output": [
        {
            "content": [
                {
                    "type": "text",
                    "text": "The LLM response content"
                }
            ]
        }
    ],
    "usage": {
        "total_tokens": 150,
        "input_tokens": 20,
        "output_tokens": 130
    },
    "previous_response_id": "resp_def456",  # If continuing conversation
    "store": True,
    "temperature": 0.7,
    "metadata": {},
    "created_at": "2024-01-20T10:30:00Z"
}
```

## Error Handling

### Common Error Types
```python
# API Key Missing
{
    "status": "failed",
    "error": {
        "type": "authentication_error", 
        "message": "OpenAI API key not found"
    }
}

# Invalid Model
{
    "status": "failed",
    "error": {
        "type": "invalid_model_error",
        "message": "Model 'gpt-5' not found"
    }
}

# Rate Limiting
{
    "status": "failed", 
    "error": {
        "type": "rate_limit_error",
        "message": "Rate limit exceeded for OpenAI"
    }
}
```

## Django Integration Example

### models.py
```python
from django.db import models

class Coach(models.Model):
    name = models.CharField(max_length=255)
    instructions = models.TextField()
    category = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'coaches'  # Use same table as Supabase
```

### views.py
```python
from django.http import JsonResponse
from cortex import Client
import json

def chat_api(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        
        # Get coach instructions
        coach = Coach.objects.get(id=data['coach_id'])
        
        # Use Cortex
        client = Client(db_url=settings.SUPABASE_URL)
        response = client.create(
            model=data.get('model', 'gpt-4o-mini'),
            input=data['message'],
            instructions=coach.instructions if not data.get('previous_response_id') else None,
            previous_response_id=data.get('previous_response_id'),
            temperature=data.get('temperature', 0.7),
            metadata={
                'user_id': data.get('user_id'),
                'coach_id': coach.id,
                'coach_name': coach.name
            }
        )
        
        return JsonResponse(response)
```

### Frontend Integration
```javascript
// Chat functionality
async function sendMessage(coachId, message, previousResponseId = null) {
    const response = await fetch('/api/chat/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            coach_id: coachId,
            message: message,
            previous_response_id: previousResponseId,
            model: document.getElementById('model-select').value
        })
    });
    
    const data = await response.json();
    
    if (data.status === 'completed') {
        displayMessage(data.output[0].content[0].text);
        return data.id;  // For next message
    } else {
        displayError(data.error.message);
    }
}

// Model switching
function switchModel(newModel) {
    document.getElementById('model-select').value = newModel;
    displaySystemMessage(`Switched to ${newModel}`);
}
```

## ChampionMind Use Case

### Real Coaches Data Structure
```sql
-- Supabase coaches table
CREATE TABLE coaches (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    instructions TEXT NOT NULL,
    category VARCHAR(100),
    avatar_url VARCHAR(500),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Sample data
INSERT INTO coaches (name, instructions, category) VALUES
('Coach de Carrera', 'Eres un coach de carrera profesional con 15 años de experiencia...', 'career'),
('Coach Ejecutivo', 'Eres un coach ejecutivo especializado en liderazgo...', 'executive'),
('Coach de Fitness', 'Eres un entrenador personal certificado...', 'fitness'),
('Coach de Citas', 'Eres un experto en relaciones y citas...', 'dating'),
('Coach Financiero', 'Eres un asesor financiero personal...', 'finance');
```

### Typical User Flow
1. User visits ChampionMind app
2. Selects a coach from list (loaded from Supabase)
3. Starts conversation with first message + coach instructions
4. Continues conversation using previous_response_id
5. Can switch coaches (new conversation) or LLM providers (same conversation)
6. All conversations persist in Supabase for history

### Multi-Provider Benefits for ChampionMind
- **Cost Optimization**: Use cheaper models (Gemini) for simple queries
- **Specialization**: Use GPT-4 for complex analysis, Cohere for concise advice
- **Fallback**: If one provider is down, switch to another
- **A/B Testing**: Compare provider responses for same coaching scenario

## Technical Considerations

### Pooler Compatibility (Critical for Supabase)
- Supabase uses PgBouncer connection pooling
- Traditional PostgreSQL code fails with "prepared statement already exists" 
- Cortex automatically detects poolers and disables prepared statements
- Uses fresh connections for each operation (no persistent connections)

### Serverless Environment Detection
```python
def is_serverless_environment():
    indicators = [
        "VERCEL", "AWS_LAMBDA_FUNCTION_NAME", 
        "FUNCTIONS_WORKER_RUNTIME", "AZURE_FUNCTIONS_ENVIRONMENT",
        "NETLIFY", "RENDER"
    ]
    return any(os.getenv(indicator) for indicator in indicators)
```

### Error Recovery and Retry Logic
- API key validation before LLM calls
- Automatic provider-specific error mapping
- Graceful degradation (memory storage if DB fails)
- Connection retry for transient database errors

## Installation and Setup

### Requirements
```txt
# Core dependencies
langgraph-checkpoint-postgres>=1.0.0
langgraph-checkpoint-sqlite>=1.0.0  
psycopg[binary]>=3.1.0
openai>=1.0.0
google-generativeai>=0.3.0
cohere>=4.0.0
python-dotenv>=1.0.0
```

### Environment Setup
```bash
# Install Cortex
pip install git+https://github.com/Fakhar27/CortexAI

# Set environment variables
export OPENAI_API_KEY="sk-..."
export GOOGLE_API_KEY="AI..."
export CO_API_KEY="..."
export DATABASE_URL="postgresql://..."  # Optional
```

## Future Enhancements

### Planned Features
- **Streaming responses** for real-time chat
- **Function calling** support across providers
- **Token usage analytics** and cost tracking
- **Custom model fine-tuning** integration
- **Conversation export/import** functionality
- **Multi-modal support** (images, audio)

### TypeScript Port Consideration
- LangGraph has TypeScript version available
- Could enable native NextJS/Vercel deployment
- Would require 1-2 weeks for full port
- Current recommendation: Use Python with HTTP API wrapper

This documentation provides comprehensive context for building a Django E2E test application that thoroughly validates Cortex functionality with real Supabase database, multiple coaches, conversation persistence, and multi-provider LLM switching.