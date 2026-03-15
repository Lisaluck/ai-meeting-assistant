from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
from app.api import meetings, bot, transcripts
from app.models.database import init_db

app = FastAPI(
    title="AI Meeting Assistant API",
    description="Intelligent meeting bot that joins, records, transcribes and summarizes meetings.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(meetings.router, prefix="/api/v1/meetings", tags=["Meetings"])
app.include_router(bot.router, prefix="/api/v1/bot", tags=["Bot Control"])
app.include_router(transcripts.router, prefix="/api/v1/transcripts", tags=["Transcripts"])

@app.on_event("startup")
async def startup_event():
    init_db()
    print("✅ Meeting Assistant API started successfully!")

@app.get("/", tags=["Health"])
async def root():
    return {
        "message": "AI Meeting Assistant API is running 🚀",
        "docs": "/docs",
        "version": "1.0.0"
    }

@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy", "service": "meeting-assistant"}

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
