import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, BackgroundTasks
from app.models.schemas import JoinMeetingRequest, MeetingResponse, ProcessAudioRequest
from app.models.database import get_db
from app.services.bot_service import MeetingBot, active_bots, get_platform
from app.services.transcription_service import transcribe_audio_file, get_demo_transcript
from app.services.ai_service import generate_ai_outputs
import logging
import os

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/join", response_model=MeetingResponse, summary="Start bot and join meeting")
async def join_meeting(request: JoinMeetingRequest, background_tasks: BackgroundTasks):
    """
    Instruct the bot to join a meeting via the provided meeting link.
    The bot joins as 'Meeting Assistant' with mic muted and camera off.
    """
    meeting_id = f"meet_{uuid.uuid4().hex[:8]}"
    platform = get_platform(request.meeting_link)
    now = datetime.now(timezone.utc).isoformat()

    # Save to DB
    conn = get_db()
    conn.execute("""
        INSERT INTO meetings (id, meeting_link, meeting_title, platform, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, 'joining', ?, ?)
    """, (meeting_id, request.meeting_link, request.meeting_title, platform, now, now))
    conn.commit()

    # Start bot in background
    background_tasks.add_task(
        _run_bot,
        meeting_id=meeting_id,
        meeting_link=request.meeting_link,
        bot_name=request.bot_name or "Meeting Assistant"
    )

    conn.execute("""
        UPDATE meetings SET status='active', bot_joined_at=?, updated_at=? WHERE id=?
    """, (now, now, meeting_id))
    conn.commit()

    row = conn.execute("SELECT * FROM meetings WHERE id=?", (meeting_id,)).fetchone()
    conn.close()

    return dict(row)


def _run_bot(meeting_id: str, meeting_link: str, bot_name: str):
    """Background task: join meeting, record, transcribe, summarize."""
    bot = MeetingBot(meeting_id, meeting_link, bot_name)
    active_bots[meeting_id] = bot

    result = bot.join()
    if result.get("success"):
        recording_path = bot.start_recording()
        conn = get_db()
        conn.execute("""
            UPDATE meetings SET recording_path=?, status='recording', updated_at=?
            WHERE id=?
        """, (recording_path, datetime.now(timezone.utc).isoformat(), meeting_id))
        conn.commit()
        conn.close()
        logger.info(f"[{meeting_id}] Bot active and recording.")
    else:
        conn = get_db()
        conn.execute("""
            UPDATE meetings SET status='error', updated_at=? WHERE id=?
        """, (datetime.now(timezone.utc).isoformat(), meeting_id))
        conn.commit()
        conn.close()
        logger.error(f"[{meeting_id}] Bot failed: {result.get('error')}")


@router.get("/", summary="List all meetings")
async def list_meetings():
    """Get all meetings."""
    conn = get_db()
    rows = conn.execute("SELECT * FROM meetings ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.get("/{meeting_id}", response_model=MeetingResponse, summary="Get meeting details")
async def get_meeting(meeting_id: str):
    """Get details of a specific meeting."""
    conn = get_db()
    row = conn.execute("SELECT * FROM meetings WHERE id=?", (meeting_id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return dict(row)


@router.post("/{meeting_id}/process", summary="Process audio and generate outputs")
async def process_meeting(meeting_id: str, background_tasks: BackgroundTasks, request: ProcessAudioRequest = None):
    """
    Trigger transcription and AI analysis for a meeting.
    Uses demo data if no API keys or audio file configured.
    """
    conn = get_db()
    row = conn.execute("SELECT * FROM meetings WHERE id=?", (meeting_id,)).fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Meeting not found")

    background_tasks.add_task(_process_audio, meeting_id, dict(row), request)

    return {
        "message": "Processing started",
        "meeting_id": meeting_id,
        "status": "processing"
    }


def _process_audio(meeting_id: str, meeting: dict, request=None):
    """Background: transcribe and generate AI outputs."""
    conn = get_db()
    conn.execute("UPDATE meetings SET status='processing', updated_at=? WHERE id=?",
                 (datetime.now(timezone.utc).isoformat(), meeting_id))
    conn.commit()

    try:
        # Step 1: Transcription
        audio_path = (request.audio_file_path if request else None) or meeting.get("recording_path")
        assemblyai_key = os.getenv("ASSEMBLYAI_API_KEY", "")

        if audio_path and os.path.exists(audio_path) and assemblyai_key:
            transcript_data = transcribe_audio_file(audio_path)
        else:
            logger.info(f"[{meeting_id}] Using demo transcript (no audio/API key)")
            transcript_data = get_demo_transcript()

        # Save transcript
        transcript_id = f"tr_{uuid.uuid4().hex[:8]}"
        conn.execute("""
            INSERT OR REPLACE INTO transcripts (id, meeting_id, full_transcript, speaker_transcript, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            transcript_id, meeting_id,
            transcript_data["full_transcript"],
            transcript_data["speaker_transcript"],
            datetime.now(timezone.utc).isoformat()
        ))
        conn.commit()

        # Step 2: AI Outputs
        ai_outputs = generate_ai_outputs(
            transcript=transcript_data["speaker_transcript"],
            meeting_title=meeting.get("meeting_title", "Meeting"),
            chapters=transcript_data.get("chapters", [])
        )

        summary_id = f"sum_{uuid.uuid4().hex[:8]}"
        conn.execute("""
            INSERT OR REPLACE INTO summaries
            (id, meeting_id, executive_summary, decisions, action_items, topic_summary, mom_document, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            summary_id, meeting_id,
            ai_outputs["executive_summary"],
            ai_outputs["decisions"],
            ai_outputs["action_items"],
            ai_outputs["topic_summary"],
            ai_outputs["mom_document"],
            datetime.now(timezone.utc).isoformat()
        ))
        conn.execute("UPDATE meetings SET status='completed', updated_at=? WHERE id=?",
                     (datetime.now(timezone.utc).isoformat(), meeting_id))
        conn.commit()
        logger.info(f"[{meeting_id}] Processing complete ✅")

    except Exception as e:
        conn.execute("UPDATE meetings SET status='error', updated_at=? WHERE id=?",
                     (datetime.now(timezone.utc).isoformat(), meeting_id))
        conn.commit()
        logger.error(f"[{meeting_id}] Processing error: {e}")
    finally:
        conn.close()


@router.delete("/{meeting_id}", summary="Delete meeting data")
async def delete_meeting(meeting_id: str):
    """Delete all data associated with a meeting."""
    conn = get_db()
    row = conn.execute("SELECT recording_path FROM meetings WHERE id=?", (meeting_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Meeting not found")

    # Delete recording file
    if row["recording_path"] and os.path.exists(row["recording_path"]):
        os.remove(row["recording_path"])

    conn.execute("DELETE FROM summaries WHERE meeting_id=?", (meeting_id,))
    conn.execute("DELETE FROM transcripts WHERE meeting_id=?", (meeting_id,))
    conn.execute("DELETE FROM meetings WHERE id=?", (meeting_id,))
    conn.commit()
    conn.close()

    return {"message": f"Meeting {meeting_id} and all associated data deleted"}
