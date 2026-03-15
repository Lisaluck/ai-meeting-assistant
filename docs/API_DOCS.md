# API Documentation — AI Meeting Assistant

**Base URL:** `http://localhost:8000/api/v1`  
**Interactive Docs (Swagger):** `http://localhost:8000/docs`  
**ReDoc:** `http://localhost:8000/redoc`

---

## Endpoints Summary

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/meetings/join` | Join a meeting with the bot |
| GET | `/meetings/` | List all meetings |
| GET | `/meetings/{id}` | Get meeting details |
| POST | `/meetings/{id}/process` | Trigger transcription + AI analysis |
| DELETE | `/meetings/{id}` | Delete meeting and all data |
| GET | `/bot/{id}/status` | Get bot live status |
| POST | `/bot/{id}/leave` | Force bot to leave |
| POST | `/bot/{id}/stop-recording` | Stop recording only |
| GET | `/transcripts/{id}/transcript` | Get transcript |
| GET | `/transcripts/{id}/summary` | Get AI summary |
| GET | `/transcripts/{id}/mom` | Get MOM document |
| GET | `/transcripts/{id}/full-report` | Get everything |

---

## 1. `POST /meetings/join`

Instructs the bot to join a virtual meeting.

**Request Body:**
```json
{
  "meeting_link": "https://meet.google.com/abc-defg-hij",
  "meeting_title": "Q1 Planning Meeting",
  "bot_name": "Meeting Assistant"
}
```

| Field | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| `meeting_link` | string | ✅ | — | Full meeting URL |
| `meeting_title` | string | ❌ | "Untitled Meeting" | Label for the meeting |
| `bot_name` | string | ❌ | "Meeting Assistant" | Name shown in meeting |

**Response `200`:**
```json
{
  "id": "meet_a1b2c3d4",
  "meeting_link": "https://meet.google.com/abc-defg-hij",
  "meeting_title": "Q1 Planning Meeting",
  "platform": "google_meet",
  "status": "active",
  "bot_joined_at": "2025-01-15T10:00:00+00:00",
  "bot_left_at": null,
  "created_at": "2025-01-15T09:59:55+00:00"
}
```

**Supported platforms** (auto-detected from URL):
- `google_meet` — meet.google.com
- `zoom` — zoom.us
- `teams` — teams.microsoft.com
- `unknown` — any other URL

---

## 2. `GET /meetings/`

Returns all meetings sorted by creation date (newest first).

**Response `200`:**
```json
[
  {
    "id": "meet_a1b2c3d4",
    "meeting_title": "Q1 Planning",
    "platform": "google_meet",
    "status": "completed",
    ...
  }
]
```

---

## 3. `POST /meetings/{meeting_id}/process`

Triggers background processing: transcription + AI outputs.  
Processing takes approximately 60–120 seconds.

**Path param:** `meeting_id` — from join response  
**Optional body:**
```json
{
  "meeting_id": "meet_a1b2c3d4",
  "audio_file_path": "/recordings/meet_a1b2c3d4.wav"
}
```

**Response `200`:**
```json
{
  "message": "Processing started",
  "meeting_id": "meet_a1b2c3d4",
  "status": "processing"
}
```

> If no API keys or audio file is present, **demo data is used automatically**.

---

## 4. `GET /bot/{meeting_id}/status`

**Response `200`:**
```json
{
  "meeting_id": "meet_a1b2c3d4",
  "db_status": "recording",
  "bot_active": true,
  "is_recording": true
}
```

**Status values:** `pending` → `joining` → `active` → `recording` → `processing` → `completed` | `error` | `ended`

---

## 5. `POST /bot/{meeting_id}/leave`

Force the bot to leave the meeting.

**Response `200`:**
```json
{
  "meeting_id": "meet_a1b2c3d4",
  "status": "bot_removed",
  "message": "Bot has left the meeting"
}
```

---

## 6. `GET /transcripts/{meeting_id}/transcript`

**Response `200`:**
```json
{
  "meeting_id": "meet_a1b2c3d4",
  "transcript_id": "tr_x1y2z3w4",
  "full_transcript": "Good morning everyone, let's get started...",
  "speaker_transcript": "[00:00:05] Speaker A: Good morning everyone...\n[00:00:12] Speaker B: Ready to go...",
  "created_at": "2025-01-15T10:20:00+00:00"
}
```

---

## 7. `GET /transcripts/{meeting_id}/summary`

**Response `200`:**
```json
{
  "executive_summary": "The Q1 Planning Meeting covered three areas...",
  "decisions": [
    {"decision": "Dashboard redesign is Q1 top priority", "context": "..."}
  ],
  "action_items": [
    {"task": "Set up tracking document", "owner": "Raj", "deadline": "Tomorrow"}
  ],
  "topic_summary": [
    {"topic": "Product Roadmap", "summary": "...", "duration_estimate": "~2 min"}
  ]
}
```

---

## 8. `GET /transcripts/{meeting_id}/mom`

**Query params:** `?format=markdown` (default) or `?format=json`

**Response `200`:**
```json
{
  "meeting_id": "meet_a1b2c3d4",
  "format": "markdown",
  "mom": "# Minutes of Meeting\n\n**Meeting Title:** Q1 Planning Meeting\n..."
}
```

---

## 9. `GET /transcripts/{meeting_id}/full-report`

Single endpoint returning everything.

**Response `200`:**
```json
{
  "meeting": {
    "id": "meet_a1b2c3d4",
    "title": "Q1 Planning Meeting",
    "platform": "google_meet",
    "status": "completed"
  },
  "transcript": {
    "full": "Good morning everyone...",
    "speaker_wise": "[00:00:05] Speaker A: ..."
  },
  "summary": {
    "executive_summary": "...",
    "decisions": [...],
    "action_items": [...],
    "topic_summary": [...]
  },
  "mom": "# Minutes of Meeting\n..."
}
```

---

## 10. `DELETE /meetings/{meeting_id}`

Deletes meeting record, transcript, summary, and audio recording file.

**Response `200`:**
```json
{
  "message": "Meeting meet_a1b2c3d4 and all associated data deleted"
}
```

---

## Error Responses

| Code | Meaning |
|------|---------|
| 404 | Meeting/transcript not found |
| 422 | Validation error (bad request body) |
| 500 | Internal server error |

**Example `404`:**
```json
{
  "detail": "Meeting not found"
}
```

---

## Complete cURL Workflow

```bash
BASE=http://localhost:8000/api/v1

# Step 1: Join meeting
MEETING=$(curl -s -X POST $BASE/meetings/join \
  -H "Content-Type: application/json" \
  -d '{"meeting_link":"https://meet.google.com/abc-xyz","meeting_title":"Demo"}')
ID=$(echo $MEETING | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")
echo "Meeting ID: $ID"

# Step 2: Check status
curl -s $BASE/bot/$ID/status | python3 -m json.tool

# Step 3: Process meeting
curl -s -X POST $BASE/meetings/$ID/process | python3 -m json.tool

# Step 4: Wait ~90 seconds, then get results
sleep 90
curl -s $BASE/transcripts/$ID/transcript | python3 -m json.tool
curl -s $BASE/transcripts/$ID/summary | python3 -m json.tool
curl -s $BASE/transcripts/$ID/mom | python3 -m json.tool

# Step 5: Get everything at once
curl -s $BASE/transcripts/$ID/full-report | python3 -m json.tool

# Step 6: Cleanup
curl -s -X DELETE $BASE/meetings/$ID
```
