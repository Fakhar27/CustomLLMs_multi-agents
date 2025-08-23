from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from cortex import Client
import json
import time
from .models import Coach, Conversation, TestResult


def index(request):
    """Main chat interface page"""
    coaches = Coach.objects.filter(is_active=True).order_by('category', 'name')
    return render(request, 'coaches/index.html', {
        'coaches': coaches,
        'models': [
            {'id': 'gpt-4o-mini', 'name': 'OpenAI GPT-4 Mini', 'provider': 'openai'},
            {'id': 'gemini-1.5-flash', 'name': 'Google Gemini 1.5', 'provider': 'google'},
            {'id': 'command-r', 'name': 'Cohere Command R', 'provider': 'cohere'},
        ]
    })


@csrf_exempt
def chat(request):
    """Simple chat endpoint - just like your image generation endpoint"""
    if request.method == 'POST':
        try:
            # Parse request data
            if request.content_type == 'application/json':
                data = json.loads(request.body)
            else:
                data = request.POST.dict()
            
            message = data.get('message', '')
            coach_id = data.get('coach_id')
            model = data.get('model', 'gpt-4o-mini')
            previous_response_id = data.get('previous_response_id')
            session_id = request.session.session_key or request.session.create()
            
            if not message:
                return JsonResponse({'success': False, 'error': 'Message is required'})
            
            # Get coach instructions if coach selected
            instructions = None
            coach_name = None
            if coach_id and coach_id != 'none':
                try:
                    coach = Coach.objects.get(id=coach_id)
                    instructions = coach.instructions
                    coach_name = coach.name
                except Coach.DoesNotExist:
                    pass
            
            # Initialize Cortex with Supabase
            client = Client(db_url=settings.CORTEX_CONFIG['DATABASE_URL'])
            
            # Create metadata
            metadata = {
                'session_id': session_id,
                'source': 'django_simple_view',
            }
            if coach_id:
                metadata['coach_id'] = str(coach_id)
            
            # Make the API call to Cortex
            start_time = time.time()
            response = client.create(
                model=model,
                input=message,
                instructions=instructions,
                previous_response_id=previous_response_id,
                temperature=0.7,
                store=True,  # Always store for conversation continuity
                metadata=metadata
            )
            execution_time = time.time() - start_time
            
            # Extract the text from response
            text = ''
            if response.get('output'):
                output = response['output'][0]
                if output.get('content'):
                    content = output['content'][0]
                    text = content.get('text', '')
            
            # Save to session for conversation tracking
            if 'conversation_history' not in request.session:
                request.session['conversation_history'] = []
            
            request.session['conversation_history'].append({
                'message': message,
                'response': text,
                'model': model,
                'coach': coach_name,
                'response_id': response.get('id'),
                'timestamp': time.time()
            })
            request.session.save()
            
            return JsonResponse({
                'success': True,
                'text': text,
                'response_id': response.get('id'),
                'model': model,
                'coach': coach_name,
                'execution_time': execution_time
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


def test_dashboard(request):
    """Test dashboard page"""
    test_results = TestResult.objects.all().order_by('-created_at')[:20]
    return render(request, 'coaches/test_dashboard.html', {
        'recent_results': test_results
    })


@csrf_exempt
def test_basic(request):
    """Test basic completion with all providers"""
    if request.method == 'POST':
        results = []
        test_message = "What is 2+2? Answer with just the number."
        
        models = ['gpt-4o-mini', 'gemini-1.5-flash', 'command-r']
        
        for model in models:
            start_time = time.time()
            try:
                client = Client(db_url=settings.CORTEX_CONFIG['DATABASE_URL'])
                
                response = client.create(
                    model=model,
                    input=test_message,
                    temperature=0,
                    store=False  # Don't store test messages
                )
                
                execution_time = time.time() - start_time
                
                # Extract text
                text = ''
                if response.get('output'):
                    output = response['output'][0]
                    if output.get('content'):
                        content = output['content'][0]
                        text = content.get('text', '')
                
                # Save test result
                TestResult.objects.create(
                    test_type='basic',
                    provider=model.split('-')[0],
                    model=model,
                    status='passed' if '4' in text else 'failed',
                    request_data={'message': test_message},
                    response_data={'text': text},
                    execution_time=execution_time
                )
                
                results.append({
                    'model': model,
                    'response': text,
                    'success': True,
                    'passed': '4' in text,
                    'execution_time': round(execution_time, 2)
                })
                
            except Exception as e:
                results.append({
                    'model': model,
                    'error': str(e),
                    'success': False,
                    'passed': False
                })
        
        return JsonResponse({
            'test_type': 'basic_completion',
            'results': results
        })
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt  
def test_memory(request):
    """Test conversation memory"""
    if request.method == 'POST':
        try:
            model = request.POST.get('model', 'gpt-4o-mini')
            client = Client(db_url=settings.CORTEX_CONFIG['DATABASE_URL'])
            
            # First message
            response1 = client.create(
                model=model,
                input="My favorite color is blue and my favorite number is 42. Remember these.",
                instructions="You are a helpful assistant with perfect memory.",
                temperature=0,
                store=True
            )
            
            # Second message continuing conversation
            response2 = client.create(
                model=model,
                input="What are my favorite color and number?",
                previous_response_id=response1['id'],
                temperature=0,
                store=True
            )
            
            # Extract text
            text = ''
            if response2.get('output'):
                output = response2['output'][0]
                if output.get('content'):
                    content = output['content'][0]
                    text = content.get('text', '')
            
            # Check if both were remembered
            remembered_color = 'blue' in text.lower()
            remembered_number = '42' in text
            both_remembered = remembered_color and remembered_number
            
            # Save test result
            TestResult.objects.create(
                test_type='conversation',
                provider=model.split('-')[0],
                model=model,
                status='passed' if both_remembered else 'failed',
                request_data={'test': 'memory'},
                response_data={
                    'response': text,
                    'remembered_color': remembered_color,
                    'remembered_number': remembered_number
                },
                execution_time=0
            )
            
            return JsonResponse({
                'success': True,
                'test_type': 'memory',
                'model': model,
                'remembered_color': remembered_color,
                'remembered_number': remembered_number,
                'both_remembered': both_remembered,
                'response': text
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def test_provider_switch(request):
    """Test switching providers mid-conversation"""
    if request.method == 'POST':
        try:
            client = Client(db_url=settings.CORTEX_CONFIG['DATABASE_URL'])
            
            # Start with OpenAI
            response1 = client.create(
                model="gpt-4o-mini",
                input="I'm going to tell you a secret word: BANANA. Remember it.",
                instructions="You must remember everything the user tells you.",
                temperature=0,
                store=True
            )
            
            # Continue with Gemini
            response2 = client.create(
                model="gemini-1.5-flash",
                input="What was the secret word I told you?",
                previous_response_id=response1['id'],
                temperature=0,
                store=True
            )
            
            # Extract Gemini's response
            text_gemini = ''
            if response2.get('output'):
                output = response2['output'][0]
                if output.get('content'):
                    content = output['content'][0]
                    text_gemini = content.get('text', '')
            
            # Finally with Cohere
            response3 = client.create(
                model="command-r",
                input="Can you repeat the secret word one more time?",
                previous_response_id=response2['id'],
                temperature=0,
                store=True
            )
            
            # Extract Cohere's response
            text_cohere = ''
            if response3.get('output'):
                output = response3['output'][0]
                if output.get('content'):
                    content = output['content'][0]
                    text_cohere = content.get('text', '')
            
            # Check if secret word was maintained
            gemini_remembered = 'banana' in text_gemini.lower()
            cohere_remembered = 'banana' in text_cohere.lower()
            success = gemini_remembered and cohere_remembered
            
            # Save test result
            TestResult.objects.create(
                test_type='provider_switch',
                provider='multi',
                model='openai->gemini->cohere',
                status='passed' if success else 'failed',
                request_data={'secret_word': 'BANANA'},
                response_data={
                    'gemini_response': text_gemini,
                    'cohere_response': text_cohere,
                    'gemini_remembered': gemini_remembered,
                    'cohere_remembered': cohere_remembered
                },
                execution_time=0
            )
            
            return JsonResponse({
                'success': True,
                'test_type': 'provider_switching',
                'passed': success,
                'responses': {
                    'gemini': text_gemini,
                    'cohere': text_cohere
                },
                'gemini_remembered': gemini_remembered,
                'cohere_remembered': cohere_remembered
            })
            
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            })
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def test_all(request):
    """Run all tests at once"""
    if request.method == 'POST':
        all_results = {
            'timestamp': time.time(),
            'tests': []
        }
        
        # Test 1: Basic completion
        basic_result = test_basic(request)
        all_results['tests'].append(json.loads(basic_result.content))
        
        # Test 2: Memory
        request._body = json.dumps({'model': 'gpt-4o-mini'}).encode()
        memory_result = test_memory(request)
        all_results['tests'].append(json.loads(memory_result.content))
        
        # Test 3: Provider switching
        switch_result = test_provider_switch(request)
        all_results['tests'].append(json.loads(switch_result.content))
        
        # Calculate overall success
        total_tests = len(all_results['tests'])
        passed_tests = sum(1 for test in all_results['tests'] if test.get('success') or test.get('results'))
        
        all_results['summary'] = {
            'total_tests': total_tests,
            'passed': passed_tests,
            'failed': total_tests - passed_tests,
            'success_rate': round((passed_tests / total_tests) * 100, 2) if total_tests > 0 else 0
        }
        
        return JsonResponse(all_results)
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)


def clear_history(request):
    """Clear conversation history from session"""
    request.session['conversation_history'] = []
    request.session.save()
    return redirect('coaches:index')