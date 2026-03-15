from pydantic import BaseModel, HttpUrl
from typing import Optional, List
from datetime import datetime

class JoinMeetingRequest(BaseModel):
    meeting_link: str
    meeting_title: Optional[str] = "Untitled Meeting"
    bot_name: Optional[str] = "Meeting Assistant"

    class Config:
        json_schema_extra = {
            "example": {
                "meeting_link": "https://meet.google.com/abc-defg-hij",
                "meeting_title": "Q1 Planning Meeting",
                "bot_name": "Meeting Assistant"
            }
        }

class MeetingResponse(BaseModel):
    id: str
    meeting_link: str
    meeting_title: Optional[str]
    platform: Optional[str]
    status: str
    bot_joined_at: Optional[str]
    bot_left_at: Optional[str]
    created_at: str

class TranscriptResponse(BaseModel):
    id: str
    meeting_id: str
    full_transcript: Optional[str]
    speaker_transcript: Optional[str]
    created_at: str

class SummaryResponse(BaseModel):
    id: str
    meeting_id: str
    executive_summary: Optional[str]
    decisions: Optional[str]
    action_items: Optional[str]
    topic_summary: Optional[str]
    mom_document: Optional[str]
    created_at: str

class BotStatusResponse(BaseModel):
    meeting_id: str
    status: str
    message: str

class ProcessAudioRequest(BaseModel):
    meeting_id: str
    audio_file_path: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "meeting_id": "meet_abc123",
                "audio_file_path": "/recordings/meeting_abc123.wav"
            }
        }
