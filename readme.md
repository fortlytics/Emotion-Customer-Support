# Emotion-Aware Customer Support Agent (Groq Edition)

An AI-powered customer support system that transcribes voice messages, detects customer emotions using Groq's LLM, and generates empathetic, context-aware responses.

## Features

- **Voice Recording** — Record directly from browser microphone
- **Audio Upload** — Drag & drop or browse audio files (WAV, MP3, M4A, WebM, OGG)
- **Deepgram Transcription** — High-accuracy speech-to-text with Nova-2 model
- **Groq LLM Emotion Detection** — Nuanced emotion analysis (Angry, Frustrated, Urgent, Sad, Happy, Neutral) with confidence scores, urgency levels, and recommended response tones
- **Groq LLM Response Generation** — Context-aware, emotionally intelligent responses tailored to the customer's state
- **Ongoing Voice Conversations** — Every recording or upload gets its own reply, and the agent uses recent turns from the same browser session to continue the conversation
- **Conversation History** — Session-isolated history showing each customer message and agent reply
- **Beautiful Dark UI** — Modern glassmorphism design with animated backgrounds

## Architecture

```
Browser Mic/Upload → Flask → Deepgram (STT) → Groq LLM (Emotion + Response) → JSON → Frontend
```

Each completed recording or uploaded audio file is treated as a new customer turn. The agent replies to every turn and uses up to the ten most recent exchanges from that browser session for context.

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment variables

Create a `.env` file in the project root:

```env
DEEPGRAM_API_KEY=your_deepgram_api_key
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
SECRET_KEY=your-secret-key-here
```

**Get your keys:**
- Deepgram: https://console.deepgram.com
- Groq: https://console.groq.com

### 3. Project structure

```
project/
├── app.py
├── config.py
├── .env
├── requirements.txt
├── templates/
│   └── index.html          ← Put the new index.html here
└── static/
    ├── css/
    └── js/
        └── recorder.js     ← Put the new recorder.js here
```

### 4. Run the app

```bash
python app.py
```

Visit http://localhost:5000

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Main UI |
| `/api/upload` | POST | Upload audio file |
| `/api/process-recording` | POST | Process browser recording |
| `/api/history` | GET | Get conversation history |
| `/api/clear-history` | POST | Clear all history |
| `/api/emotion-info` | GET | Emotion type definitions |

## Emotion Detection

The Groq LLM analyzes transcripts and returns structured JSON:

```json
{
    "emotion": "Frustrated",
    "confidence": 0.92,
    "reasoning": "Customer mentions 'not working' and 'stuck'",
    "keywords": ["not working", "stuck"],
    "urgency_level": 4,
    "recommended_tone": "empathetic"
}
```

## Groq Models

Recommended models (update `GROQ_MODEL` in `.env`):
- `llama-3.3-70b-versatile` — Best quality, good speed
- `llama-3.1-8b-instant` — Fastest, lower cost
- `mixtral-8x7b-32768` — Good balance

## License

MIT
