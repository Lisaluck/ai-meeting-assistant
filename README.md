# 🤖 AI Meeting Assistant

An intelligent bot that joins virtual meetings, records audio, transcribes conversations, and generates structured summaries and Minutes of Meeting (MOM) using AI.

---

## 📐 Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                    CLIENT / CALLER                       │
│              (Postman / Frontend / cURL)                 │
└──────────────────────┬──────────────────────────────────┘
                       │ REST API
┌──────────────────────▼──────────────────────────────────┐
│                   FastAPI Backend                        │
│  ┌─────────────┐  ┌────────────────┐  ┌──────────────┐  │
│  │  /meetings  │  │  /bot          │  │  /transcripts│  │
│  │  Join/List  │  │  Status/Leave  │  │  Get outputs │  │
│  └──────┬──────┘  └────────────────┘  └──────────────┘  │
│         │                                               │
│  ┌──────▼─────────────────────────────────────────────┐ │
│  │              Service Layer                          │ │
│  │  BotService  │  TranscriptionService  │  AIService  │ │
│  └──────┬───────────────────┬────────────────┬────────┘ │
└─────────│───────────────────│────────────────│──────────┘
          │                   │                │
   ┌──────▼──────┐   ┌────────▼────────┐  ┌───▼────────┐
   │  Selenium   │   │   AssemblyAI    │  │  OpenAI    │
   │  Chrome Bot │   │  Transcription  │  │  GPT-4o    │
   │  + ffmpeg   │   │  + Diarization  │  │  Summary   │
   └─────────────┘   └─────────────────┘  └────────────┘
                              │
                     ┌────────▼────────┐
                     │   SQLite DB     │
                     │  (local file)   │
                     └─────────────────┘
```

**Flow:**
1. User calls `POST /api/v1/meetings/join` with a meeting link
2. Bot (Selenium + Chrome) opens the meeting link, sets name to "Meeting Assistant", mutes mic, disables camera
3. ffmpeg records system audio in the background
4. On `POST /meetings/{id}/process` → audio is sent to AssemblyAI for transcription (with speaker labels)
5. Transcript is passed to OpenAI GPT → generates summary, decisions, action items, MOM
6. All outputs stored in SQLite; retrievable via REST APIs

---

## 🚀 Quick Start (Local)

### Prerequisites
- Python 3.11+
- Google Chrome installed
- ffmpeg installed (`sudo apt install ffmpeg` / `brew install ffmpeg`)

### 1. Clone and install

```bash
git clone https://github.com/YOUR_USERNAME/ai-meeting-assistant
cd ai-meeting-assistant

python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your API keys
```

Required API keys:
- **AssemblyAI** (free): https://www.assemblyai.com/ → Free tier gives 100 hours/month
- **OpenAI**: https://platform.openai.com/api-keys → Uses gpt-4o-mini (~$0.001/meeting)

### 3. Run the server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Server runs at: http://localhost:8000  
API docs: http://localhost:8000/docs  

---

## 🌐 Deploy to Railway (Free)

### Step 1: Push to GitHub

```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/YOUR_USERNAME/ai-meeting-assistant.git
git push -u origin main
```

### Step 2: Deploy on Railway

1. Go to https://railway.app → **New Project** → **Deploy from GitHub**
2. Select your repository
3. In **Variables**, add:
   ```
   ASSEMBLYAI_API_KEY = your_key_here
   OPENAI_API_KEY    = your_key_here
   PORT              = 8000
   ```
4. Railway auto-detects `railway.toml` and deploys

✅ Live URL will be: `https://your-app.up.railway.app`

### Alternative: Deploy with Docker

```bash
docker build -t meeting-assistant .
docker run -p 8000:8000 \
  -e ASSEMBLYAI_API_KEY=your_key \
  -e OPENAI_API_KEY=your_key \
  meeting-assistant
```

---

## 📖 API Documentation

Base URL: `http://localhost:8000/api/v1`  
Interactive Docs: `http://localhost:8000/docs`

---

### 🟢 Bot Control

#### `POST /meetings/join`
Start the bot and join a meeting.

**Request:**
```json
{
  "meeting_link": "https://meet.google.com/abc-defg-hij",
  "meeting_title": "Q1 Planning Meeting",
  "bot_name": "Meeting Assistant"
}
```

**Response:**
```json
{
  "id": "meet_a1b2c3d4",
  "meeting_link": "https://meet.google.com/abc-defg-hij",
  "meeting_title": "Q1 Planning Meeting",
  "platform": "google_meet",
  "status": "active",
  "bot_joined_at": "2025-01-15T10:00:00",
  "created_at": "2025-01-15T09:59:55"
}
```

---

#### `GET /bot/{meeting_id}/status`
Check if the bot is active.

```json
{
  "meeting_id": "meet_a1b2c3d4",
  "db_status": "recording",
  "bot_active": true,
  "is_recording": true
}
```

---

#### `POST /bot/{meeting_id}/leave`
Force the bot to leave.

```json
{
  "meeting_id": "meet_a1b2c3d4",
  "status": "bot_removed",
  "message": "Bot has left the meeting"
}
```

---

### 🎤 Transcription & AI Outputs

#### `POST /meetings/{meeting_id}/process`
Trigger transcription and AI summary generation (async, ~1-2 min).

```json
{
  "message": "Processing started",
  "meeting_id": "meet_a1b2c3d4",
  "status": "processing"
}
```

---

#### `GET /transcripts/{meeting_id}/transcript`
Get the full meeting transcript.

```json
{
  "meeting_id": "meet_a1b2c3d4",
  "full_transcript": "Good morning everyone...",
  "speaker_transcript": "[00:00:05] Speaker A: Good morning...\n[00:00:12] Speaker B: ...",
  "created_at": "2025-01-15T10:20:00"
}
```

---

#### `GET /transcripts/{meeting_id}/summary`
Get AI-generated summary.

```json
{
  "executive_summary": "The Q1 Planning Meeting covered...",
  "decisions": [
    {"decision": "Dashboard redesign is top Q1 priority", "context": "..."}
  ],
  "action_items": [
    {"task": "Set up tracking doc", "owner": "Raj", "deadline": "Tomorrow"}
  ],
  "topic_summary": [
    {"topic": "Product Roadmap", "summary": "...", "duration_estimate": "~2 min"}
  ]
}
```

---

#### `GET /transcripts/{meeting_id}/mom`
Get the structured Minutes of Meeting (Markdown format).

```json
{
  "meeting_id": "meet_a1b2c3d4",
  "format": "markdown",
  "mom": "# Minutes of Meeting\n\n**Meeting Title:** Q1 Planning..."
}
```

---

#### `GET /transcripts/{meeting_id}/full-report`
Get everything in one call (meeting + transcript + summary + MOM).

---

#### `DELETE /meetings/{meeting_id}`
Delete all meeting data including recording file.

---

### 📋 Full Workflow Example

```bash
# 1. Join a meeting
curl -X POST http://localhost:8000/api/v1/meetings/join \
  -H "Content-Type: application/json" \
  -d '{"meeting_link": "https://meet.google.com/abc-xyz", "meeting_title": "Demo Meeting"}'
# → Returns meeting_id: "meet_a1b2c3d4"

# 2. Check bot status
curl http://localhost:8000/api/v1/bot/meet_a1b2c3d4/status

# 3. After meeting ends, stop recording
curl -X POST http://localhost:8000/api/v1/bot/meet_a1b2c3d4/stop-recording

# 4. Process the audio (transcribe + generate AI outputs)
curl -X POST http://localhost:8000/api/v1/meetings/meet_a1b2c3d4/process

# 5. Get transcript (wait ~60-90 sec for processing)
curl http://localhost:8000/api/v1/transcripts/meet_a1b2c3d4/transcript

# 6. Get AI summary
curl http://localhost:8000/api/v1/transcripts/meet_a1b2c3d4/summary

# 7. Get MOM
curl http://localhost:8000/api/v1/transcripts/meet_a1b2c3d4/mom

# 8. Or get everything at once
curl http://localhost:8000/api/v1/transcripts/meet_a1b2c3d4/full-report

# 9. Delete data when done
curl -X DELETE http://localhost:8000/api/v1/meetings/meet_a1b2c3d4
```

---

## 🎯 Demo Mode (No API Keys Required)

If you don't have API keys, the system automatically uses **built-in demo data**:
- Sample transcript from a realistic Q1 Planning Meeting
- Pre-generated executive summary, decisions, action items, and MOM

This lets you explore all API endpoints and outputs without any external service setup.

Just run the server and call `POST /meetings/{id}/process` — it will use demo data automatically.

---

## 📁 Project Structure

```
ai-meeting-assistant/
├── app/
│   ├── main.py                  # FastAPI app entry point
│   ├── api/
│   │   ├── meetings.py          # Meeting join/list/delete APIs
│   │   ├── bot.py               # Bot status/leave APIs
│   │   └── transcripts.py       # Transcript/summary/MOM APIs
│   ├── services/
│   │   ├── bot_service.py       # Selenium bot + ffmpeg recording
│   │   ├── transcription_service.py  # AssemblyAI integration
│   │   └── ai_service.py        # OpenAI GPT summary generation
│   └── models/
│       ├── database.py          # SQLite setup
│       └── schemas.py           # Pydantic request/response models
├── sample_outputs/
│   ├── sample_transcript.txt    # Example transcript output
│   └── sample_mom.md            # Example MOM document
├── requirements.txt
├── Dockerfile
├── railway.toml                 # Railway deployment config
├── .env.example
└── README.md
```

---

## 🔧 Supported Platforms

| Platform | Status | Notes |
|----------|--------|-------|
| Google Meet | ✅ Full support | Auto-joins, mutes mic/cam |
| Zoom | ✅ Web client | Uses zoom.us/wc/join/ |
| MS Teams | 🟡 Link-open | Opens browser, manual join |
| Any URL | 🟡 Basic | Opens the link in browser |

---

## ⚙️ Technologies Used

| Component | Technology |
|-----------|-----------|
| Backend Framework | FastAPI (Python) |
| Bot Automation | Selenium + Chrome |
| Audio Recording | ffmpeg |
| Transcription | AssemblyAI (speaker diarization) |
| AI Summaries | OpenAI GPT-4o-mini |
| Database | SQLite |
| Deployment | Railway / Docker |

---

## 📝 Notes

- **Audio recording** requires `ffmpeg` and a virtual audio sink (PulseAudio on Linux) to capture system audio from the browser
- On cloud servers, use `Xvfb` (virtual display) for headless Chrome operation
- For production, replace SQLite with PostgreSQL and use S3 for audio storage
- AssemblyAI free tier: 100 hours/month of transcription
- OpenAI GPT-4o-mini: ~$0.001 per typical meeting summary
