import os
import json
import logging
from datetime import datetime
from typing import Optional
from openai import OpenAI

logger = logging.getLogger(__name__)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


def generate_ai_outputs(
    transcript: str,
    meeting_title: str = "Meeting",
    meeting_date: str = None,
    chapters: list = None
) -> dict:
    """Generate executive summary, decisions, action items, topic summary, and MOM."""

    if not OPENAI_API_KEY or not client:
        logger.warning("OpenAI API key not set. Using demo output.")
        return get_demo_outputs(meeting_title, meeting_date)

    if not meeting_date:
        meeting_date = datetime.now().strftime("%B %d, %Y")

    chapters_text = ""
    if chapters:
        chapters_text = "\n\nTopic Segments Detected:\n" + "\n".join(
            f"- [{ch['time_range']}] {ch['headline']}: {ch['summary']}"
            for ch in chapters
        )

    prompt = f"""You are an expert meeting analyst. Analyze the following meeting transcript and generate structured outputs.

Meeting Title: {meeting_title}
Date: {meeting_date}
{chapters_text}

TRANSCRIPT:
{transcript}

Please generate the following in valid JSON format with these exact keys:
{{
  "executive_summary": "2-3 paragraph summary of the entire meeting",
  "participants": ["list of identified speakers/names"],
  "decisions": [
    {{"decision": "description of decision", "context": "why/how decided"}}
  ],
  "action_items": [
    {{"task": "description", "owner": "person responsible (if known)", "deadline": "deadline if mentioned"}}
  ],
  "topic_summary": [
    {{"topic": "topic name", "summary": "brief summary of discussion", "duration_estimate": "rough time"}}
  ],
  "key_points": ["list of 5-8 most important points discussed"],
  "mom": {{
    "title": "{meeting_title}",
    "date": "{meeting_date}",
    "participants": ["list"],
    "agenda_items": ["list of main agenda items"],
    "discussion_points": [
      {{"topic": "name", "discussion": "what was discussed", "outcome": "result/conclusion"}}
    ],
    "decisions": ["formal list of decisions"],
    "action_items": [
      {{"action": "task description", "owner": "person", "due_date": "date or timeframe"}}
    ],
    "next_meeting": "next meeting info if mentioned",
    "notes": "any other important notes"
  }}
}}

Return ONLY the JSON object, no markdown, no explanation."""

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",  # Cost-effective, fast
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=3000
        )

        raw = response.choices[0].message.content.strip()

        # Strip markdown fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        result = json.loads(raw)

        # Format for storage
        return {
            "executive_summary": result.get("executive_summary", ""),
            "decisions": json.dumps(result.get("decisions", []), indent=2),
            "action_items": json.dumps(result.get("action_items", []), indent=2),
            "topic_summary": json.dumps(result.get("topic_summary", []), indent=2),
            "key_points": json.dumps(result.get("key_points", []), indent=2),
            "mom_document": format_mom_markdown(result.get("mom", {}), meeting_title, meeting_date),
            "mom_json": json.dumps(result.get("mom", {}), indent=2),
            "participants": json.dumps(result.get("participants", []), indent=2),
        }

    except Exception as e:
        logger.error(f"AI generation failed: {e}")
        return get_demo_outputs(meeting_title, meeting_date)


def format_mom_markdown(mom: dict, title: str, date: str) -> str:
    """Convert MOM dict into a clean Markdown document."""
    lines = []
    lines.append(f"# Minutes of Meeting")
    lines.append(f"")
    lines.append(f"**Meeting Title:** {mom.get('title', title)}")
    lines.append(f"**Date:** {mom.get('date', date)}")
    lines.append(f"")

    participants = mom.get("participants", [])
    if participants:
        lines.append(f"## Participants")
        for p in participants:
            lines.append(f"- {p}")
        lines.append("")

    agenda = mom.get("agenda_items", [])
    if agenda:
        lines.append("## Agenda")
        for i, item in enumerate(agenda, 1):
            lines.append(f"{i}. {item}")
        lines.append("")

    discussion = mom.get("discussion_points", [])
    if discussion:
        lines.append("## Discussion Points")
        for dp in discussion:
            lines.append(f"### {dp.get('topic', 'Topic')}")
            lines.append(f"**Discussion:** {dp.get('discussion', '')}")
            if dp.get('outcome'):
                lines.append(f"**Outcome:** {dp.get('outcome', '')}")
            lines.append("")

    decisions = mom.get("decisions", [])
    if decisions:
        lines.append("## Decisions Made")
        for d in decisions:
            lines.append(f"- {d}")
        lines.append("")

    actions = mom.get("action_items", [])
    if actions:
        lines.append("## Action Items")
        lines.append("| Action | Owner | Due Date |")
        lines.append("|--------|-------|----------|")
        for a in actions:
            action = a.get("action", "")
            owner = a.get("owner", "TBD")
            due = a.get("due_date", "TBD")
            lines.append(f"| {action} | {owner} | {due} |")
        lines.append("")

    if mom.get("next_meeting"):
        lines.append("## Next Meeting")
        lines.append(mom["next_meeting"])
        lines.append("")

    if mom.get("notes"):
        lines.append("## Additional Notes")
        lines.append(mom["notes"])
        lines.append("")

    lines.append("---")
    lines.append(f"*Generated by AI Meeting Assistant on {datetime.now().strftime('%Y-%m-%d %H:%M')}*")

    return "\n".join(lines)


# ─── DEMO OUTPUT ────────────────────────────────────────────────────────────

def get_demo_outputs(meeting_title: str = "Q1 Planning Meeting", meeting_date: str = None) -> dict:
    if not meeting_date:
        meeting_date = datetime.now().strftime("%B %d, %Y")

    executive_summary = """The Q1 Planning Meeting covered three main areas: product roadmap, budget allocation, and team hiring.

The team agreed to prioritize the dashboard redesign as the primary Q1 deliverable, targeting end-of-February launch. Raj will own this workstream and set up a tracking document by the next day. API v2 and onboarding improvements were also confirmed as key priorities.

Budget review revealed Q4 spending came in 12% under plan. The surplus was approved for reinvestment into Q1 AI integration efforts. Priya was assigned to provide a detailed breakdown to the Finance team by Friday noon. Additionally, two backend engineering positions were approved, with interviews already scheduled for the following week."""

    decisions = json.dumps([
        {"decision": "Dashboard redesign is top Q1 priority with end-of-February target", "context": "Agreed by team after reviewing Q4 backlog"},
        {"decision": "Q4 budget surplus approved for Q1 AI integrations", "context": "12% underspend in Q4 rolled forward"},
        {"decision": "Two backend engineer hires approved", "context": "Headcount approved to support API v2 development"}
    ], indent=2)

    action_items = json.dumps([
        {"task": "Set up dashboard redesign tracking document", "owner": "Raj", "deadline": "Tomorrow"},
        {"task": "Provide Q4 budget breakdown to Finance team", "owner": "Priya", "deadline": "Friday noon"},
        {"task": "Create contingency plan for payment API maintenance window", "owner": "Raj + DevOps", "deadline": "End of day"},
        {"task": "Complete backend engineer interviews", "owner": "Priya / HR", "deadline": "Next week"}
    ], indent=2)

    topic_summary = json.dumps([
        {"topic": "Product Roadmap Q1", "summary": "Dashboard redesign, API v2, and onboarding improvements prioritized. Dashboard is top focus with 3-week engineering estimate.", "duration_estimate": "~2 min"},
        {"topic": "Budget Review", "summary": "Q4 was 12% under budget. Surplus approved for AI integrations. Finance breakdown due Friday.", "duration_estimate": "~1 min"},
        {"topic": "Risks & Blockers", "summary": "Third-party payment API maintenance window in mid-January is a risk for API v2. Contingency plan to be created.", "duration_estimate": "~1 min"},
        {"topic": "Team Hiring", "summary": "2 backend engineer roles approved. Interviews scheduled for next week.", "duration_estimate": "~30 sec"}
    ], indent=2)

    mom_md = f"""# Minutes of Meeting

**Meeting Title:** {meeting_title}
**Date:** {meeting_date}
**Time:** 10:00 AM - 10:15 AM
**Platform:** Google Meet

## Participants
- Speaker A (Meeting Chair)
- Speaker B (Raj - Engineering Lead)
- Speaker C (Priya - Product/Finance)

## Agenda
1. Product Roadmap for Q1
2. Budget Review
3. Risks and Blockers
4. Team Hiring Update

## Discussion Points

### Product Roadmap
**Discussion:** Team reviewed Q1 backlog. Top priorities identified as dashboard redesign, API v2, and onboarding flow improvements. Design is 80% complete; engineering estimates 3 weeks.
**Outcome:** Dashboard redesign set as primary priority with end-of-February release target. Raj to own workstream.

### Budget Review
**Discussion:** Q4 spending came in 12% under budget. Team proposed rolling surplus into Q1 AI integration initiatives.
**Outcome:** Surplus reallocation approved. Priya to provide detailed breakdown to Finance team by Friday noon.

### Risks and Blockers
**Discussion:** Third-party payment API has a scheduled maintenance window in mid-January, potentially impacting API v2 timeline.
**Outcome:** Raj to create contingency plan with DevOps team by end of day.

### Team Hiring
**Discussion:** Two backend engineer positions have been approved. Interviews already scheduled.
**Outcome:** Interviews to proceed next week as planned.

## Decisions Made
- Dashboard redesign is the top Q1 priority with a target release by end of February
- Q4 budget surplus approved for Q1 AI integration efforts
- Two backend engineering hires approved

## Action Items
| Action | Owner | Due Date |
|--------|-------|----------|
| Set up dashboard redesign tracking document | Raj | Tomorrow |
| Provide Q4 budget breakdown to Finance | Priya | Friday noon |
| Contingency plan for payment API downtime | Raj + DevOps | End of day |
| Complete backend engineer interviews | HR / Priya | Next week |

## Next Meeting
January 21st (same time slot)

## Additional Notes
Sarah was unable to attend this session.

---
*Generated by AI Meeting Assistant on {datetime.now().strftime('%Y-%m-%d %H:%M')}*"""

    return {
        "executive_summary": executive_summary,
        "decisions": decisions,
        "action_items": action_items,
        "topic_summary": topic_summary,
        "key_points": json.dumps([
            "Dashboard redesign is Q1 top priority — target end of February",
            "Q4 was 12% under budget; surplus approved for AI integrations",
            "Raj owns dashboard workstream and will create tracking doc tomorrow",
            "Priya to send Finance breakdown by Friday noon",
            "Payment API maintenance window in January is a key risk",
            "Raj and DevOps to build contingency plan today",
            "2 backend engineer positions approved; interviews next week"
        ], indent=2),
        "mom_document": mom_md,
        "mom_json": json.dumps({"title": meeting_title, "date": meeting_date}, indent=2),
        "participants": json.dumps(["Speaker A (Chair)", "Raj (Engineering Lead)", "Priya (Product/Finance)"], indent=2),
    }
