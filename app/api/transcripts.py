from fastapi import APIRouter, HTTPException
from app.models.database import get_db
import json

router = APIRouter()


@router.get("/{meeting_id}/transcript", summary="Get full transcript")
async def get_transcript(meeting_id: str):
    """Retrieve the full and speaker-wise transcript for a meeting."""
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM transcripts WHERE meeting_id=?", (meeting_id,)
    ).fetchone()
    conn.close()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Transcript not found. Make sure the meeting has been processed."
        )

    return {
        "meeting_id": meeting_id,
        "transcript_id": row["id"],
        "full_transcript": row["full_transcript"],
        "speaker_transcript": row["speaker_transcript"],
        "created_at": row["created_at"]
    }


@router.get("/{meeting_id}/summary", summary="Get AI-generated summary")
async def get_summary(meeting_id: str):
    """Retrieve executive summary, decisions, and action items."""
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM summaries WHERE meeting_id=?", (meeting_id,)
    ).fetchone()
    conn.close()

    if not row:
        raise HTTPException(
            status_code=404,
            detail="Summary not found. Make sure the meeting has been processed."
        )

    def safe_json(val):
        try:
            return json.loads(val) if val else []
        except Exception:
            return val

    return {
        "meeting_id": meeting_id,
        "executive_summary": row["executive_summary"],
        "decisions": safe_json(row["decisions"]),
        "action_items": safe_json(row["action_items"]),
        "topic_summary": safe_json(row["topic_summary"]),
        "created_at": row["created_at"]
    }


@router.get("/{meeting_id}/mom", summary="Get Minutes of Meeting (MOM)")
async def get_mom(meeting_id: str, format: str = "markdown"):
    """
    Retrieve the structured Minutes of Meeting.
    - format=markdown (default): returns formatted Markdown text
    - format=json: returns JSON structure
    """
    conn = get_db()
    row = conn.execute(
        "SELECT mom_document FROM summaries WHERE meeting_id=?", (meeting_id,)
    ).fetchone()
    conn.close()

    if not row or not row["mom_document"]:
        raise HTTPException(
            status_code=404,
            detail="MOM not found. Make sure the meeting has been processed."
        )

    return {
        "meeting_id": meeting_id,
        "format": format,
        "mom": row["mom_document"]
    }


@router.get("/{meeting_id}/full-report", summary="Get complete meeting report")
async def get_full_report(meeting_id: str):
    """Get everything: transcript + summary + MOM in one response."""
    conn = get_db()

    meeting = conn.execute("SELECT * FROM meetings WHERE id=?", (meeting_id,)).fetchone()
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")

    transcript = conn.execute(
        "SELECT * FROM transcripts WHERE meeting_id=?", (meeting_id,)
    ).fetchone()

    summary = conn.execute(
        "SELECT * FROM summaries WHERE meeting_id=?", (meeting_id,)
    ).fetchone()
    conn.close()

    def safe_json(val):
        try:
            return json.loads(val) if val else []
        except Exception:
            return val

    return {
        "meeting": {
            "id": meeting["id"],
            "title": meeting["meeting_title"],
            "platform": meeting["platform"],
            "status": meeting["status"],
            "joined_at": meeting["bot_joined_at"],
            "left_at": meeting["bot_left_at"],
        },
        "transcript": {
            "full": transcript["full_transcript"] if transcript else None,
            "speaker_wise": transcript["speaker_transcript"] if transcript else None,
        } if transcript else None,
        "summary": {
            "executive_summary": summary["executive_summary"] if summary else None,
            "decisions": safe_json(summary["decisions"]) if summary else [],
            "action_items": safe_json(summary["action_items"]) if summary else [],
            "topic_summary": safe_json(summary["topic_summary"]) if summary else [],
        } if summary else None,
        "mom": summary["mom_document"] if summary else None,
    }
