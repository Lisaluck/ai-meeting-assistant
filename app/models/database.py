import sqlite3
import os
from datetime import datetime

DB_PATH = os.getenv("DB_PATH", "meeting_assistant.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS meetings (
            id TEXT PRIMARY KEY,
            meeting_link TEXT NOT NULL,
            meeting_title TEXT,
            platform TEXT,
            status TEXT DEFAULT 'pending',
            bot_joined_at TEXT,
            bot_left_at TEXT,
            recording_path TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transcripts (
            id TEXT PRIMARY KEY,
            meeting_id TEXT NOT NULL,
            full_transcript TEXT,
            speaker_transcript TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (meeting_id) REFERENCES meetings(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS summaries (
            id TEXT PRIMARY KEY,
            meeting_id TEXT NOT NULL,
            executive_summary TEXT,
            decisions TEXT,
            action_items TEXT,
            topic_summary TEXT,
            mom_document TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (meeting_id) REFERENCES meetings(id)
        )
    """)

    conn.commit()
    conn.close()
    print("✅ Database initialized")
