from fastapi import APIRouter, HTTPException
from app.services.bot_service import active_bots
from app.models.database import get_db
from datetime import datetime, timezone

router = APIRouter()


@router.get("/{meeting_id}/status", summary="Get bot status for a meeting")
async def get_bot_status(meeting_id: str):
    """Check whether the bot is active in a given meeting."""
    bot = active_bots.get(meeting_id)

    conn = get_db()
    row = conn.execute("SELECT status FROM meetings WHERE id=?", (meeting_id,)).fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Meeting not found")

    return {
        "meeting_id": meeting_id,
        "db_status": row["status"],
        "bot_active": bot.is_active if bot else False,
        "is_recording": bot.recording_process is not None if bot else False,
    }


@router.post("/{meeting_id}/leave", summary="Force bot to leave meeting")
async def leave_meeting(meeting_id: str):
    """Manually remove the bot from a meeting."""
    bot = active_bots.get(meeting_id)

    if bot:
        bot.leave()
        del active_bots[meeting_id]

    conn = get_db()
    now = datetime.now(timezone.utc).isoformat()
    conn.execute("""
        UPDATE meetings SET status='ended', bot_left_at=?, updated_at=? WHERE id=?
    """, (now, now, meeting_id))
    conn.commit()
    conn.close()

    return {
        "meeting_id": meeting_id,
        "status": "bot_removed",
        "message": "Bot has left the meeting"
    }


@router.post("/{meeting_id}/stop-recording", summary="Stop recording without leaving")
async def stop_recording(meeting_id: str):
    """Stop audio recording for the meeting."""
    bot = active_bots.get(meeting_id)
    if not bot:
        raise HTTPException(status_code=404, detail="No active bot for this meeting")

    bot.stop_recording()

    conn = get_db()
    conn.execute("UPDATE meetings SET status='recording_stopped', updated_at=? WHERE id=?",
                 (datetime.now(timezone.utc).isoformat(), meeting_id))
    conn.commit()
    conn.close()

    return {
        "meeting_id": meeting_id,
        "message": "Recording stopped",
        "recording_path": bot.recording_path
    }
