"""
demo.py — Run this to see the full AI Meeting Assistant pipeline in action.
No browser, no external API keys needed. Uses demo data.

Usage:
    python demo.py
"""

import sys
import os
import uuid
import json
from datetime import datetime, timezone

# Make sure we can import from app/
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.models.database import init_db, get_db
from app.services.transcription_service import get_demo_transcript
from app.services.ai_service import get_demo_outputs

DIVIDER = "─" * 65


def header(title):
    print(f"\n{'='*65}")
    print(f"  {title}")
    print(f"{'='*65}")


def section(title):
    print(f"\n{DIVIDER}")
    print(f"  📌 {title}")
    print(DIVIDER)


def run_demo():
    print("\n🤖  AI Meeting Assistant — Full Demo\n")
    print("This demo simulates the complete pipeline:")
    print("  1. Bot joins a Google Meet meeting")
    print("  2. Audio is captured and transcribed")
    print("  3. AI generates summary, decisions, action items & MOM")
    print("  4. All outputs retrieved via REST-equivalent calls\n")

    # ── Step 1: Initialize ──────────────────────────────────────────────────
    header("STEP 1 — Initialize Database")
    init_db()
    print("✅ SQLite database ready")

    # ── Step 2: Create Meeting ──────────────────────────────────────────────
    header("STEP 2 — Bot Joins Meeting")
    meeting_id = f"meet_{uuid.uuid4().hex[:8]}"
    meeting_title = "Q1 Product Planning Meeting"
    meeting_link = "https://meet.google.com/abc-defg-hij"
    platform = "google_meet"
    now = datetime.now(timezone.utc).isoformat()

    conn = get_db()
    conn.execute(
        "INSERT INTO meetings (id, meeting_link, meeting_title, platform, status, bot_joined_at, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
        (meeting_id, meeting_link, meeting_title, platform, "active", now, now, now)
    )
    conn.commit()
    print(f"✅ Bot joined meeting")
    print(f"   Meeting ID  : {meeting_id}")
    print(f"   Title       : {meeting_title}")
    print(f"   Platform    : {platform}")
    print(f"   Bot Name    : Meeting Assistant")
    print(f"   Mic/Camera  : Muted / Disabled")

    # ── Step 3: Transcription ───────────────────────────────────────────────
    header("STEP 3 — Audio Captured & Transcribed")
    transcript_data = get_demo_transcript()
    transcript_id = f"tr_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO transcripts (id, meeting_id, full_transcript, speaker_transcript, created_at) VALUES (?,?,?,?,?)",
        (transcript_id, meeting_id, transcript_data["full_transcript"], transcript_data["speaker_transcript"], now)
    )
    conn.commit()
    print(f"✅ Transcription complete")
    print(f"   Word count  : {transcript_data['word_count']}")
    print(f"   Duration    : {transcript_data['duration_ms']//1000} seconds")
    print(f"   Speakers    : Auto-identified (Speaker A, B, C)")
    print(f"   Chapters    : {len(transcript_data['chapters'])} topic segments\n")

    section("Speaker-Wise Transcript (excerpt)")
    lines = transcript_data["speaker_transcript"].split("\n")
    for line in lines[:8]:
        print(f"  {line}")
    print(f"  ... ({len(lines) - 8} more lines)")

    # ── Step 4: AI Outputs ──────────────────────────────────────────────────
    header("STEP 4 — AI Analysis Generated")
    ai = get_demo_outputs(meeting_title, datetime.now().strftime("%B %d, %Y"))
    summary_id = f"sum_{uuid.uuid4().hex[:8]}"
    conn.execute(
        "INSERT INTO summaries (id, meeting_id, executive_summary, decisions, action_items, topic_summary, mom_document, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (summary_id, meeting_id, ai["executive_summary"], ai["decisions"], ai["action_items"], ai["topic_summary"], ai["mom_document"], now)
    )
    conn.execute("UPDATE meetings SET status='completed', bot_left_at=? WHERE id=?", (now, meeting_id))
    conn.commit()

    section("Executive Summary")
    for para in ai["executive_summary"].split("\n\n"):
        print(f"\n  {para.strip()}")

    section("Decisions Made")
    for i, d in enumerate(json.loads(ai["decisions"]), 1):
        print(f"  {i}. {d['decision']}")
        print(f"     Context: {d['context']}")

    section("Action Items")
    actions = json.loads(ai["action_items"])
    print(f"  {'Task':<45} {'Owner':<15} {'Deadline'}")
    print(f"  {'-'*44} {'-'*14} {'-'*12}")
    for a in actions:
        print(f"  {a['task']:<45} {a.get('owner','TBD'):<15} {a.get('deadline','TBD')}")

    section("Topic-Wise Summary")
    for t in json.loads(ai["topic_summary"]):
        print(f"\n  🔹 {t['topic']} ({t['duration_estimate']})")
        print(f"     {t['summary']}")

    section("Minutes of Meeting (MOM) — Preview")
    mom_lines = ai["mom_document"].split("\n")
    for line in mom_lines[:30]:
        print(f"  {line}")
    print(f"  ... ({len(mom_lines) - 30} more lines)")

    # ── Step 5: API Response Simulation ────────────────────────────────────
    header("STEP 5 — API Endpoints Available")
    base = "http://localhost:8000/api/v1"
    print(f"  GET  {base}/meetings/{meeting_id}")
    print(f"  GET  {base}/bot/{meeting_id}/status")
    print(f"  GET  {base}/transcripts/{meeting_id}/transcript")
    print(f"  GET  {base}/transcripts/{meeting_id}/summary")
    print(f"  GET  {base}/transcripts/{meeting_id}/mom")
    print(f"  GET  {base}/transcripts/{meeting_id}/full-report")
    print(f"  DEL  {base}/meetings/{meeting_id}")

    conn.close()

    print(f"\n{'='*65}")
    print("  ✅  Demo Complete!")
    print(f"{'='*65}")
    print("\nTo run the live server:")
    print("  uvicorn app.main:app --reload")
    print("  Then visit: http://localhost:8000/docs\n")


if __name__ == "__main__":
    run_demo()
