from django.shortcuts import render
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from django.conf import settings
from cortex import Client
import json
import time
from .models import Coach, Conversation, TestResult
from .serializers import CoachSerializer, ConversationSerializer, TestResultSerializer


class CoachListView(generics.ListCreateAPIView):
    """List all coaches or create a new coach"""
    queryset = Coach.objects.filter(is_active=True)
    serializer_class = CoachSerializer


class CoachDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update or delete a coach"""
    queryset = Coach.objects.all()
    serializer_class = CoachSerializer


class ChatView(APIView):
    """Main chat endpoint for conversations with coaches"""
    
    def post(self, request):
        start_time = time.time()
        
        try:
            # Extract request data
            coach_id = request.data.get('coach_id')
            message = request.data.get('message')
            previous_response_id = request.data.get('previous_response_id')
            model = request.data.get('model', 'gpt-4o-mini')
            temperature = request.data.get('temperature', 0.7)
            user_id = request.data.get('user_id', 'anonymous')
            store = request.data.get('store', True)
            
            # Validate required fields
            if not message:
                return Response(
                    {'error': 'Message is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Get coach if specified
            instructions = None
            coach = None
            if coach_id and not previous_response_id:
                try:
                    coach = Coach.objects.get(id=coach_id)
                    instructions = coach.instructions
                except Coach.DoesNotExist:
                    return Response(
                        {'error': 'Coach not found'},
                        status=status.HTTP_404_NOT_FOUND
                    )
            
            # Initialize Cortex client with Supabase
            client = Client(db_url=settings.CORTEX_CONFIG['DATABASE_URL'])
            
            # Create metadata
            metadata = {
                'user_id': user_id,
                'source': 'django_api',
            }
            if coach:
                metadata['coach_id'] = str(coach.id)
                metadata['coach_name'] = coach.name
                metadata['coach_category'] = coach.category
            
            # Make the Cortex call
            response = client.create(
                model=model,
                input=message,
                instructions=instructions,
                previous_response_id=previous_response_id,
                temperature=temperature,
                store=store,
                metadata=metadata
            )
            
            # Track conversation if successful and stored
            if response.get('status') == 'completed' and store and coach:
                # Check if conversation exists
                thread_id = response.get('thread_id', '')
                if thread_id:
                    conversation, created = Conversation.objects.get_or_create(
                        thread_id=thread_id,
                        defaults={
                            'coach': coach,
                            'user_id': user_id,
                            'response_ids': [],
                            'metadata': metadata
                        }
                    )
                    # Add response_id to conversation
                    if response.get('id'):
                        conversation.response_ids.append(response['id'])
                        conversation.save()
            
            # Calculate execution time
            execution_time = time.time() - start_time
            response['execution_time'] = execution_time
            
            return Response(response, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response(
                {
                    'status': 'failed',
                    'error': {
                        'type': 'server_error',
                        'message': str(e)
                    }
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ChatHistoryView(APIView):
    """Get conversation history"""
    
    def get(self, request):
        user_id = request.query_params.get('user_id', 'anonymous')
        coach_id = request.query_params.get('coach_id')
        
        conversations = Conversation.objects.filter(user_id=user_id)
        if coach_id:
            conversations = conversations.filter(coach_id=coach_id)
        
        serializer = ConversationSerializer(conversations, many=True)
        return Response(serializer.data)


class TestBasicCompletionView(APIView):
    """Test basic completion with each provider"""
    
    def post(self, request):
        results = []
        models_to_test = request.data.get('models', [
            'gpt-4o-mini',
            'gemini-1.5-flash', 
            'command-r'
        ])
        
        test_message = request.data.get('message', 'What is 2+2? Answer with just the number.')
        
        for model in models_to_test:
            start_time = time.time()
            
            try:
                client = Client(db_url=settings.CORTEX_CONFIG['DATABASE_URL'])
                
                response = client.create(
                    model=model,
                    input=test_message,
                    temperature=0,
                    store=False
                )
                
                execution_time = time.time() - start_time
                
                # Store test result
                test_result = TestResult.objects.create(
                    test_type='basic',
                    provider=model.split('-')[0],
                    model=model,
                    status='passed' if response.get('status') == 'completed' else 'failed',
                    request_data={'model': model, 'message': test_message},
                    response_data=response,
                    execution_time=execution_time
                )
                
                results.append({
                    'model': model,
                    'status': test_result.status,
                    'response': response.get('output', [{}])[0].get('content', [{}])[0].get('text', ''),
                    'execution_time': execution_time
                })
                
            except Exception as e:
                results.append({
                    'model': model,
                    'status': 'error',
                    'error': str(e),
                    'execution_time': time.time() - start_time
                })
        
        return Response({
            'test_type': 'basic_completion',
            'results': results
        })


class TestConversationView(APIView):
    """Test conversation continuation"""
    
    def post(self, request):
        model = request.data.get('model', 'gpt-4o-mini')
        
        try:
            client = Client(db_url=settings.CORTEX_CONFIG['DATABASE_URL'])
            
            # First message
            response1 = client.create(
                model=model,
                input="My favorite color is blue. Remember this.",
                instructions="You are a helpful assistant with perfect memory.",
                temperature=0,
                store=True
            )
            
            if response1.get('status') != 'completed':
                return Response({
                    'test_type': 'conversation',
                    'status': 'failed',
                    'error': 'First message failed'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            # Continue conversation
            response2 = client.create(
                model=model,
                input="What's my favorite color?",
                previous_response_id=response1['id'],
                temperature=0,
                store=True
            )
            
            # Check if the assistant remembered
            response_text = response2.get('output', [{}])[0].get('content', [{}])[0].get('text', '').lower()
            remembered = 'blue' in response_text
            
            # Store test result
            TestResult.objects.create(
                test_type='conversation',
                provider=model.split('-')[0],
                model=model,
                status='passed' if remembered else 'failed',
                request_data={
                    'message1': "My favorite color is blue",
                    'message2': "What's my favorite color?"
                },
                response_data={
                    'response1_id': response1['id'],
                    'response2': response2,
                    'remembered': remembered
                },
                execution_time=0
            )
            
            return Response({
                'test_type': 'conversation_continuation',
                'status': 'passed' if remembered else 'failed',
                'response1_id': response1['id'],
                'response2_id': response2['id'],
                'remembered': remembered,
                'response_text': response_text
            })
            
        except Exception as e:
            return Response({
                'test_type': 'conversation',
                'status': 'error',
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class TestProviderSwitchView(APIView):
    """Test switching providers mid-conversation"""
    
    def post(self, request):
        try:
            client = Client(db_url=settings.CORTEX_CONFIG['DATABASE_URL'])
            
            # Start with OpenAI
            response1 = client.create(
                model="gpt-4o-mini",
                input="Let's count to 3. Say '1'",
                instructions="You are helping count to 3. Always continue the sequence.",
                temperature=0,
                store=True
            )
            
            # Continue with Gemini
            response2 = client.create(
                model="gemini-1.5-flash",
                input="Continue counting",
                previous_response_id=response1['id'],
                temperature=0,
                store=True
            )
            
            # Finish with Cohere
            response3 = client.create(
                model="command-r",
                input="What's the next number?",
                previous_response_id=response2['id'],
                temperature=0,
                store=True
            )
            
            # Extract responses
            text1 = response1.get('output', [{}])[0].get('content', [{}])[0].get('text', '')
            text2 = response2.get('output', [{}])[0].get('content', [{}])[0].get('text', '')
            text3 = response3.get('output', [{}])[0].get('content', [{}])[0].get('text', '')
            
            # Check if sequence was maintained
            success = '1' in text1 and '2' in text2 and '3' in text3
            
            # Store test result
            TestResult.objects.create(
                test_type='provider_switch',
                provider='multi',
                model='gpt-4o-mini,gemini-1.5-flash,command-r',
                status='passed' if success else 'failed',
                request_data={'test': 'provider_switching'},
                response_data={
                    'openai_response': text1,
                    'gemini_response': text2,
                    'cohere_response': text3
                },
                execution_time=0
            )
            
            return Response({
                'test_type': 'provider_switching',
                'status': 'passed' if success else 'failed',
                'responses': {
                    'openai': text1,
                    'gemini': text2,
                    'cohere': text3
                },
                'sequence_maintained': success
            })
            
        except Exception as e:
            return Response({
                'test_type': 'provider_switching',
                'status': 'error',
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class TestPersistenceView(APIView):
    """Test persistence across client instances"""
    
    def post(self, request):
        model = request.data.get('model', 'gpt-4o-mini')
        
        try:
            # First client instance
            client1 = Client(db_url=settings.CORTEX_CONFIG['DATABASE_URL'])
            
            response1 = client1.create(
                model=model,
                input="Remember this number: 42",
                instructions="You have perfect memory",
                temperature=0,
                store=True
            )
            
            response_id = response1['id']
            
            # Simulate new client instance (e.g., new request)
            client2 = Client(db_url=settings.CORTEX_CONFIG['DATABASE_URL'])
            
            # Continue with new client
            response2 = client2.create(
                model=model,
                input="What number did I ask you to remember?",
                previous_response_id=response_id,
                temperature=0,
                store=True
            )
            
            # Check if number was remembered
            response_text = response2.get('output', [{}])[0].get('content', [{}])[0].get('text', '')
            remembered = '42' in response_text
            
            # Test store=False
            response3 = client2.create(
                model=model,
                input="This shouldn't be stored",
                store=False
            )
            
            # Try to continue from non-stored response (should fail)
            can_continue_from_non_stored = True
            try:
                response4 = client2.create(
                    model=model,
                    input="Continue from non-stored",
                    previous_response_id=response3['id'],
                    store=False
                )
            except:
                can_continue_from_non_stored = False
            
            # Store test result
            TestResult.objects.create(
                test_type='persistence',
                provider=model.split('-')[0],
                model=model,
                status='passed' if remembered and not can_continue_from_non_stored else 'failed',
                request_data={'test': 'persistence_and_store_control'},
                response_data={
                    'remembered_42': remembered,
                    'store_false_worked': not can_continue_from_non_stored
                },
                execution_time=0
            )
            
            return Response({
                'test_type': 'persistence',
                'status': 'passed' if remembered and not can_continue_from_non_stored else 'failed',
                'cross_instance_memory': remembered,
                'store_control_working': not can_continue_from_non_stored,
                'response_text': response_text
            })
            
        except Exception as e:
            return Response({
                'test_type': 'persistence',
                'status': 'error',
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)