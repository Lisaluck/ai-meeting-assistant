import os
import time
import requests
import json
import logging
from typing import Optional

logger = logging.getLogger(__name__)

ASSEMBLYAI_API_KEY = os.getenv("ASSEMBLYAI_API_KEY", "")
ASSEMBLYAI_BASE_URL = "https://api.assemblyai.com/v2"

HEADERS = {
    "authorization": ASSEMBLYAI_API_KEY,
    "content-type": "application/json"
}


def upload_audio(file_path: str) -> Optional[str]:
    """Upload audio file to AssemblyAI and return upload URL."""
    if not ASSEMBLYAI_API_KEY:
        raise ValueError("ASSEMBLYAI_API_KEY not set in environment variables")

    logger.info(f"Uploading audio file: {file_path}")

    with open(file_path, "rb") as f:
        response = requests.post(
            f"{ASSEMBLYAI_BASE_URL}/upload",
            headers={"authorization": ASSEMBLYAI_API_KEY},
            data=f
        )

    if response.status_code != 200:
        raise Exception(f"Upload failed: {response.text}")

    upload_url = response.json()["upload_url"]
    logger.info(f"Audio uploaded: {upload_url}")
    return upload_url


def request_transcription(audio_url: str) -> str:
    """Submit transcription request with speaker diarization."""
    payload = {
        "audio_url": audio_url,
        "speaker_labels": True,       # Speaker diarization
        "speakers_expected": 4,        # Estimate; AssemblyAI auto-detects
        "punctuate": True,
        "format_text": True,
        "auto_chapters": True,         # Topic-wise breakdown
        "entity_detection": True,      # Detect names, orgs, etc.
        "iab_categories": True,        # Topic categorization
    }

    response = requests.post(
        f"{ASSEMBLYAI_BASE_URL}/transcript",
        json=payload,
        headers=HEADERS
    )

    if response.status_code != 200:
        raise Exception(f"Transcription request failed: {response.text}")

    transcript_id = response.json()["id"]
    logger.info(f"Transcription requested. ID: {transcript_id}")
    return transcript_id


def poll_transcription(transcript_id: str, max_wait: int = 600) -> dict:
    """Poll until transcription is complete."""
    poll_url = f"{ASSEMBLYAI_BASE_URL}/transcript/{transcript_id}"
    start_time = time.time()

    while True:
        if time.time() - start_time > max_wait:
            raise TimeoutError("Transcription timed out after 10 minutes")

        response = requests.get(poll_url, headers=HEADERS)
        result = response.json()
        status = result.get("status")

        logger.info(f"Transcription status: {status}")

        if status == "completed":
            return result
        elif status == "error":
            raise Exception(f"Transcription error: {result.get('error')}")

        time.sleep(5)


def format_transcript(result: dict) -> dict:
    """Format AssemblyAI result into full and speaker-wise transcripts."""
    # Full transcript
    full_text = result.get("text", "")

    # Speaker-wise transcript
    utterances = result.get("utterances", [])
    speaker_lines = []

    for utt in utterances:
        speaker = utt.get("speaker", "Unknown")
        text = utt.get("text", "")
        start_ms = utt.get("start", 0)
        start_time = ms_to_timestamp(start_ms)
        speaker_lines.append(f"[{start_time}] Speaker {speaker}: {text}")

    speaker_transcript = "\n".join(speaker_lines) if speaker_lines else full_text

    # Chapters (topic-wise segments)
    chapters = result.get("chapters", [])
    chapters_formatted = []
    for ch in chapters:
        start = ms_to_timestamp(ch.get("start", 0))
        end = ms_to_timestamp(ch.get("end", 0))
        headline = ch.get("headline", "")
        summary = ch.get("summary", "")
        chapters_formatted.append({
            "time_range": f"{start} - {end}",
            "headline": headline,
            "summary": summary
        })

    return {
        "full_transcript": full_text,
        "speaker_transcript": speaker_transcript,
        "chapters": chapters_formatted,
        "duration_ms": result.get("audio_duration", 0),
        "word_count": len(full_text.split()) if full_text else 0
    }


def transcribe_audio_file(file_path: str) -> dict:
    """Full pipeline: upload → transcribe → format."""
    upload_url = upload_audio(file_path)
    transcript_id = request_transcription(upload_url)
    result = poll_transcription(transcript_id)
    formatted = format_transcript(result)
    return formatted


def ms_to_timestamp(ms: int) -> str:
    """Convert milliseconds to HH:MM:SS format."""
    seconds = ms // 1000
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


# ─── DEMO MODE (when no API key) ────────────────────────────────────────────

DEMO_TRANSCRIPT = """[00:00:05] Speaker A: Good morning everyone, let's get started with the Q1 planning meeting.
[00:00:12] Speaker B: Good morning! Ready to go.
[00:00:15] Speaker C: Morning all. Quick note — Sarah won't be joining today.
[00:00:22] Speaker A: Understood. Let's proceed. First agenda item is the product roadmap for Q1.
[00:00:35] Speaker B: We've reviewed the backlog. Top priorities are the dashboard redesign, API v2, and the onboarding flow improvements.
[00:01:02] Speaker A: Agreed. The dashboard redesign should be our primary focus. What's the current timeline estimate?
[00:01:15] Speaker C: Design is 80% done. Engineering estimates 3 weeks for implementation.
[00:01:28] Speaker A: Good. Let's target a release by end of February. Raj, can you own that?
[00:01:38] Speaker B: Yes, I'll take ownership of the dashboard. I'll set up a tracking doc by tomorrow.
[00:01:50] Speaker A: Perfect. Next is budget review. Our Q4 spend was 12% under budget.
[00:02:05] Speaker C: That's great news. We're proposing to roll that over into Q1 for the new AI integrations.
[00:02:18] Speaker A: Approved. Finance team will need the detailed breakdown by Friday. Priya, please handle that.
[00:02:30] Speaker C: Will do — I'll send it before Friday noon.
[00:02:40] Speaker A: Any blockers or risks to flag?
[00:02:48] Speaker B: One risk — the third-party API we depend on for payments has a scheduled maintenance window in mid-January. Could affect the API v2 timeline.
[00:03:02] Speaker A: Let's have a contingency plan. Raj, work with the DevOps team on that.
[00:03:12] Speaker B: Understood, I'll loop in DevOps by end of day.
[00:03:20] Speaker A: Great. Last item — team hiring. We're approved for 2 new backend engineers.
[00:03:35] Speaker C: Interviews are already scheduled for next week.
[00:03:42] Speaker A: Excellent. Any final questions?
[00:03:50] Speaker B: All clear from my side.
[00:03:55] Speaker A: Perfect. Thanks everyone. Next meeting is scheduled for January 21st. Have a great week!"""


def get_demo_transcript() -> dict:
    """Return demo transcript for testing without API key."""
    return {
        "full_transcript": "\n".join(
            line.split("] ", 1)[-1] if "] " in line else line
            for line in DEMO_TRANSCRIPT.strip().split("\n")
        ),
        "speaker_transcript": DEMO_TRANSCRIPT.strip(),
        "chapters": [
            {"time_range": "00:00:00 - 00:01:50", "headline": "Product Roadmap Discussion",
             "summary": "Team reviewed Q1 priorities including dashboard redesign, API v2, and onboarding improvements."},
            {"time_range": "00:01:50 - 00:02:40", "headline": "Budget Review",
             "summary": "Q4 spending was 12% under budget; surplus approved for Q1 AI integrations."},
            {"time_range": "00:02:40 - 00:03:20", "headline": "Risks and Blockers",
             "summary": "Third-party payment API maintenance window flagged as a risk for API v2 timeline."},
            {"time_range": "00:03:20 - 00:04:00", "headline": "Hiring Update",
             "summary": "2 backend engineer positions approved; interviews scheduled for next week."}
        ],
        "duration_ms": 240000,
        "word_count": 280
    }
