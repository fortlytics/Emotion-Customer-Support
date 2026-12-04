from flask import Flask, render_template, request, jsonify, session
from werkzeug.utils import secure_filename
from deepgram import DeepgramClient
from groq import Groq
import os
import uuid
import json
from datetime import datetime
from config import Config

app = Flask(__name__)
app.config.from_object(Config)

# Initialize clients
dg_client = DeepgramClient(api_key=app.config['DEEPGRAM_API_KEY'])
groq_client = Groq(api_key=app.config['GROQ_API_KEY'])

# Keep conversations isolated between browser sessions.
conversation_histories = {}

def get_conversation_history():
    conversation_id = session.setdefault('conversation_id', str(uuid.uuid4()))
    return conversation_histories.setdefault(conversation_id, [])

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

def detect_emotion_llm(transcript: str, sentiment_score: float = None) -> dict:
    """Detect emotion using Groq LLM for nuanced analysis"""

    sentiment_context = f"\nThe audio sentiment analysis score is: {sentiment_score:.2f} (range: -1 to +1)" if sentiment_score is not None else ""

    prompt = f"""Analyze the following customer support message and determine the customer's emotional state.

Customer Message: "{transcript}"{sentiment_context}

You must respond with ONLY a JSON object in this exact format:
{{
    "emotion": "<one of: Angry, Frustrated, Urgent, Sad, Happy, Neutral>",
    "confidence": <float 0.0-1.0>,
    "reasoning": "<brief explanation of why this emotion was detected>",
    "keywords": ["<keyword1>", "<keyword2>"],
    "urgency_level": <integer 1-5>,
    "recommended_tone": "<calm|empathetic|enthusiastic|professional|apologetic|urgent>"
}}

Rules:
- "Angry": Customer is furious, using strong negative language, shouting implied
- "Frustrated": Customer is struggling, confused, things aren't working
- "Urgent": Customer needs immediate help, mentions time pressure
- "Sad": Customer is disappointed, hurt, expressing sadness
- "Happy": Customer is satisfied, praising, using positive language
- "Neutral": Standard inquiry without strong emotion

Respond ONLY with the JSON object."""

    try:
        response = groq_client.chat.completions.create(
            model=app.config['GROQ_MODEL'],
            messages=[
                {"role": "system", "content": "You are an expert emotion detection AI for customer support. You analyze text and respond only with valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_completion_tokens=1024,
            response_format={"type": "json_object"}
        )

        result = json.loads(response.choices[0].message.content)
        return result

    except Exception as e:
        app.logger.error(f"Groq emotion detection error: {e}")
        # Fallback to keyword detection
        return fallback_emotion_detection(transcript)

def fallback_emotion_detection(transcript: str) -> dict:
    """Fallback keyword-based emotion detection"""
    transcript_lower = transcript.lower()

    emotions = {
        'Angry': ['angry', 'furious', 'terrible', 'worst', 'hate', 'unacceptable', 'ridiculous', 'outrageous', 'disgusting', 'appalling'],
        'Happy': ['happy', 'great', 'excellent', 'love', 'amazing', 'wonderful', 'fantastic', 'awesome', 'pleased', 'satisfied', 'thank you'],
        'Frustrated': ['frustrated', 'confused', "don't understand", 'not working', "doesn't work", 'stuck', 'difficult', 'complicated', 'annoying'],
        'Sad': ['sad', 'upset', 'unhappy', 'depressed', 'disappointed', 'hurt', 'lonely', 'sorry to hear'],
        'Urgent': ['urgent', 'asap', 'immediately', 'emergency', 'right now', 'quickly', 'hurry', 'critical', 'deadline']
    }

    for emotion, keywords in emotions.items():
        if any(keyword in transcript_lower for keyword in keywords):
            return {
                "emotion": emotion,
                "confidence": 0.7,
                "reasoning": f"Detected keywords associated with {emotion.lower()} state.",
                "keywords": [k for k in keywords if k in transcript_lower][:3],
                "urgency_level": 5 if emotion == 'Urgent' else (4 if emotion == 'Angry' else 3),
                "recommended_tone": "apologetic" if emotion == 'Angry' else ("urgent" if emotion == 'Urgent' else "empathetic")
            }

    return {
        "emotion": "Neutral",
        "confidence": 0.8,
        "reasoning": "No strong emotional indicators detected in the message.",
        "keywords": [],
        "urgency_level": 2,
        "recommended_tone": "professional"
    }

def generate_response_groq(transcript: str, emotion_data: dict, conversation_context=None) -> str:
    """Generate empathetic response using Groq"""

    emotion = emotion_data.get('emotion', 'Neutral')
    urgency = emotion_data.get('urgency_level', 2)
    tone = emotion_data.get('recommended_tone', 'professional')
    reasoning = emotion_data.get('reasoning', '')

    system_prompt = f"""You are an elite customer support agent. Your responses must be:
- Emotionally intelligent and context-aware
- Concise (2-4 sentences max)
- Action-oriented with clear next steps
- Genuinely empathetic, not robotic

CURRENT CUSTOMER STATE:
- Detected Emotion: {emotion}
- Urgency Level: {urgency}/5
- Recommended Tone: {tone}
- Analysis: {reasoning}

TONE GUIDELINES:
- Angry: Start with sincere apology, acknowledge frustration, offer concrete solution
- Frustrated: Be patient, break down solution into simple steps, reassure
- Urgent: Prioritize speed, get to the point immediately, offer escalation
- Sad: Show genuine empathy, validate feelings, offer warm support
- Happy: Match their energy, reinforce positive experience, invite feedback
- Neutral: Professional, helpful, clear and concise

Never use generic "I'm sorry to hear that" for angry customers. Be specific about what you're fixing."""

    user_prompt = f"""Customer's latest voice note transcript: "{transcript}"

Reply to this latest message as the next turn in the conversation. Do not repeat an earlier response.
Respond as a customer support agent who understands this customer's emotional state ({emotion}) and urgency ({urgency}/5)."""

    messages = [{"role": "system", "content": system_prompt}]
    for turn in (conversation_context or [])[-10:]:
        messages.extend([
            {"role": "user", "content": turn["transcript"]},
            {"role": "assistant", "content": turn["response"]}
        ])
    messages.append({"role": "user", "content": user_prompt})

    try:
        response = groq_client.chat.completions.create(
            model=app.config['GROQ_MODEL'],
            messages=messages,
            temperature=0.7,
            max_completion_tokens=200
        )

        return response.choices[0].message.content.strip()

    except Exception as e:
        app.logger.error(f"Groq response generation error: {e}")
        return "I apologize for the inconvenience. Let me help you with that right away. Could you share a few more details so I can assist you better?"

def process_audio_with_deepgram(audio_path: str, conversation_context=None) -> dict:
    """Process audio file with Deepgram - enhanced with sentiment"""
    try:
        with open(audio_path, "rb") as audio:
            buffer_data = audio.read()

        response = dg_client.listen.v1.media.transcribe_file(
            request=buffer_data,
            model="nova-2",
            smart_format=True,
            detect_language=True,
            punctuate=True,
            paragraphs=True,
            sentiment=True,
        )

        transcript = response.results.channels[0].alternatives[0].transcript
        confidence = response.results.channels[0].alternatives[0].confidence

        # Try to get sentiment score from Deepgram
        sentiment_score = None
        try:
            sentiment = response.results.channels[0].alternatives[0].sentiment
            if sentiment:
                sentiment_score = sentiment.score
        except:
            pass

        # Use Groq for emotion detection
        emotion_data = detect_emotion_llm(transcript, sentiment_score)

        # Generate response with Groq
        response_text = generate_response_groq(transcript, emotion_data, conversation_context)

        return {
            "success": True,
            "transcript": transcript,
            "emotion": emotion_data['emotion'],
            "emotion_data": emotion_data,
            "confidence": confidence,
            "language": response.results.channels[0].detected_language,
            "response": response_text
        }

    except Exception as e:
        app.logger.error(f"Deepgram error: {e}")
        return {"success": False, "error": str(e)}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/upload', methods=['POST'])
def upload_file():
    """Handle file upload and processing"""
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400

    file = request.files['file']

    if file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        unique_filename = f"{uuid.uuid4()}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(filepath)

        history = get_conversation_history()
        result = process_audio_with_deepgram(filepath, history)

        if result['success']:
            conversation_entry = {
                "id": str(uuid.uuid4()),
                "timestamp": datetime.now().isoformat(),
                "transcript": result['transcript'],
                "emotion": result['emotion'],
                "emotion_data": result['emotion_data'],
                "response": result['response'],
                "confidence": result['confidence'],
                "language": result.get('language', 'unknown')
            }
            history.append(conversation_entry)

            os.remove(filepath)

            return jsonify({
                "success": True,
                "data": conversation_entry
            })
        else:
            os.remove(filepath)
            return jsonify({"error": result['error']}), 500
    else:
        return jsonify({"error": "File type not allowed"}), 400

@app.route('/api/process-recording', methods=['POST'])
def process_recording():
    """Handle recorded audio from browser"""
    if 'audio' not in request.files:
        return jsonify({"error": "No audio data"}), 400

    audio_file = request.files['audio']
    filename = f"{uuid.uuid4()}_recording.webm"
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    audio_file.save(filepath)

    history = get_conversation_history()
    result = process_audio_with_deepgram(filepath, history)

    if result['success']:
        conversation_entry = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().isoformat(),
            "transcript": result['transcript'],
            "emotion": result['emotion'],
            "emotion_data": result['emotion_data'],
            "response": result['response'],
            "confidence": result['confidence'],
            "language": result.get('language', 'unknown')
        }
        history.append(conversation_entry)

        os.remove(filepath)

        return jsonify({
            "success": True,
            "data": conversation_entry
        })
    else:
        os.remove(filepath)
        return jsonify({"error": result['error']}), 500

@app.route('/api/history', methods=['GET'])
def get_history():
    """Get conversation history"""
    return jsonify({
        "success": True,
        "data": get_conversation_history()
    })

@app.route('/api/clear-history', methods=['POST'])
def clear_history():
    """Clear conversation history"""
    get_conversation_history().clear()
    return jsonify({"success": True, "message": "History cleared"})

@app.route('/api/emotion-info', methods=['GET'])
def emotion_info():
    """Get information about emotion detection"""
    return jsonify({
        "emotions": {
            "Angry": {"description": "Customer is upset or frustrated - respond with apology and calm tone", "color": "#ef4444", "icon": "fa-angry"},
            "Happy": {"description": "Customer is satisfied - respond with enthusiasm", "color": "#22c55e", "icon": "fa-smile"},
            "Frustrated": {"description": "Customer is having difficulties - be patient and solution-focused", "color": "#f97316", "icon": "fa-exclamation-circle"},
            "Sad": {"description": "Customer is disappointed - be empathetic and supportive", "color": "#6366f1", "icon": "fa-sad-tear"},
            "Urgent": {"description": "Customer needs immediate help - prioritize and act quickly", "color": "#eab308", "icon": "fa-bolt"},
            "Neutral": {"description": "Standard professional response", "color": "#6b7280", "icon": "fa-meh"}
        }
    })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)