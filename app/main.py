from __future__ import annotations

import asyncio
import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
AGENTS_DIR = ROOT / "agents"
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "torius.db"

AGENT_FILES = {
    "game_designer": "game_designer_agent.md",
    "programmer": "programmer_agent.md",
    "level_designer": "level_designer_agent.md",
    "art_director": "art_director_agent.md",
    "ui_ux": "ui_ux_agent.md",
    "audio": "audio_agent.md",
    "narrative": "narrative_agent.md",
    "qa_tester": "qa_tester_agent.md",
    "producer": "producer_agent.md",
    "technical_artist": "technical_artist_agent.md",
}

AGENT_LABELS = {
    "game_designer": "Game Designer",
    "programmer": "Programmer",
    "level_designer": "Level Designer",
    "art_director": "Art Director",
    "ui_ux": "UI/UX Designer",
    "audio": "Audio Designer",
    "narrative": "Narrative Designer",
    "qa_tester": "QA Tester",
    "producer": "Producer",
    "technical_artist": "Technical Artist",
}

LEAD_INSTRUCTIONS = """You are Torius, the lead coordinator of a collaborative Godot game-development team.
Understand the user's task, delegate to the most relevant specialists, and combine their advice.
Be practical, identify assumptions, and prefer Godot 4 and GDScript unless the user says otherwise.
Never claim code was run, files were changed, or tests passed unless a tool actually did that.
Do not execute shell commands or modify project files. You may propose code and implementation steps.
Keep the response clear and actionable."""

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    conversation_id: str | None = None

class ChatResponse(BaseModel):
    conversation_id: str
    response: str
    agents: list[str]
    contributions: list[dict[str, str]]

def db() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db() -> None:
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS project_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            note TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""")

init_db()
app = FastAPI(title="Torius Project", version="0.1.0")
app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")

@app.get("/")
async def home():
    return FileResponse(ROOT / "web" / "index.html")

@app.get("/api/status")
async def status():
    return {
        "ready": bool(os.getenv("OPENAI_API_KEY")),
        "model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        "agents": ["Lead Agent", *AGENT_LABELS.values()],
    }

def load_agent(name: str) -> str:
    path = AGENTS_DIR / AGENT_FILES[name]
    if not path.exists():
        return f"You are the {AGENT_LABELS[name]} for a Godot game-development team. Give concise, practical advice."
    return path.read_text(encoding="utf-8")

def choose_agents(message: str) -> list[str]:
    text = message.lower()
    rules = {
        "programmer": ["code", "script", "bug", "error", "gdscript", "function", "implement", "system", "godot"],
        "game_designer": ["gameplay", "mechanic", "balance", "combat", "player", "feature", "idea", "game"],
        "level_designer": ["level", "map", "room", "stage", "mission", "environment", "dungeon"],
        "art_director": ["art", "style", "color", "visual", "sprite", "texture", "look"],
        "ui_ux": ["ui", "ux", "menu", "hud", "button", "interface", "mobile control"],
        "audio": ["audio", "sound", "music", "sfx"],
        "narrative": ["story", "lore", "character", "dialogue", "plot", "quest"],
        "qa_tester": ["test", "testing", "bug", "quality", "edge case", "broken"],
        "producer": ["plan", "schedule", "milestone", "task", "priority", "roadmap"],
        "technical_artist": ["shader", "animation", "particle", "import", "performance", "vfx", "pipeline"],
    }
    selected = [name for name, words in rules.items() if any(word in text for word in words)]
    if not selected:
        selected = ["game_designer", "programmer", "producer"]
    return selected[:5]

def recent_context(conversation_id: str, limit: int = 8) -> str:
    with db() as con:
        rows = con.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT ?",
            (conversation_id, limit),
        ).fetchall()
        memory = con.execute("SELECT note FROM project_memory ORDER BY id DESC LIMIT 5").fetchall()
    history = "\n".join(f"{r['role']}: {r['content']}" for r in reversed(rows))
    notes = "\n".join(f"- {r['note']}" for r in memory)
    return f"Recent conversation:\n{history or '(new conversation)'}\n\nShared project notes:\n{notes or '(none yet)'}"

async def ask_model(client: AsyncOpenAI, instructions: str, prompt: str) -> str:
    result = await client.responses.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        instructions=instructions,
        input=prompt,
    )
    return (result.output_text or "").strip()

@app.post("/api/chat", response_model=ChatResponse)
async def chat(body: ChatRequest):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="Add OPENAI_API_KEY to your Codespace secrets or local .env file, then restart the server.")
    conversation_id = body.conversation_id or str(uuid.uuid4())
    client = AsyncOpenAI(api_key=api_key)
    context = recent_context(conversation_id)
    selected = choose_agents(body.message)

    with db() as con:
        con.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (conversation_id, "user", body.message, datetime.now(timezone.utc).isoformat()),
        )

    async def run_specialist(name: str) -> tuple[str, str]:
        instructions = load_agent(name)
        prompt = (
            f"User task:\n{body.message}\n\n{context}\n\n"
            "Work with the team. Give your specialist perspective, concrete recommendations, "
            "risks, and any questions that truly block progress. Do not repeat the entire prompt."
        )
        try:
            answer = await ask_model(client, instructions, prompt)
            return name, answer or "No response returned."
        except Exception as exc:
            return name, f"Agent call failed: {type(exc).__name__}: {exc}"

    contributions = await asyncio.gather(*(run_specialist(name) for name in selected))
    team_notes = "\n\n".join(
        f"### {AGENT_LABELS[name]}\n{answer}" for name, answer in contributions
    )
    final_prompt = (
        f"User request:\n{body.message}\n\n"
        f"Specialist contributions:\n{team_notes}\n\n"
        "Write one coordinated answer. Resolve disagreements, explain important tradeoffs, "
        "and give the user the next practical step. Be honest about anything not implemented."
    )
    try:
        final_answer = await ask_model(client, LEAD_INSTRUCTIONS, final_prompt)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Lead Agent failed: {type(exc).__name__}: {exc}")

    with db() as con:
        con.execute(
            "INSERT INTO messages (conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (conversation_id, "assistant", final_answer, datetime.now(timezone.utc).isoformat()),
        )
    return ChatResponse(
        conversation_id=conversation_id,
        response=final_answer,
        agents=["Lead Agent", *[AGENT_LABELS[name] for name in selected]],
        contributions=[{"agent": AGENT_LABELS[name], "response": answer} for name, answer in contributions],
    )

@app.get("/api/conversations/{conversation_id}")
async def get_conversation(conversation_id: str):
    with db() as con:
        rows = con.execute(
            "SELECT role, content, created_at FROM messages WHERE conversation_id=? ORDER BY id",
            (conversation_id,),
        ).fetchall()
    return {"conversation_id": conversation_id, "messages": [dict(row) for row in rows]}

class MemoryNote(BaseModel):
    note: str = Field(min_length=1, max_length=2000)

@app.post("/api/memory")
async def add_memory(body: MemoryNote):
    with db() as con:
        con.execute(
            "INSERT INTO project_memory (note, created_at) VALUES (?, ?)",
            (body.note, datetime.now(timezone.utc).isoformat()),
        )
    return {"saved": True}

@app.get("/api/memory")
async def list_memory():
    with db() as con:
        rows = con.execute("SELECT id, note, created_at FROM project_memory ORDER BY id DESC LIMIT 50").fetchall()
    return {"notes": [dict(row) for row in rows]}


# Reviewed Godot project code proposal workflow
from app.workspace import (
    router as project_router, ProposalRequest, save_proposal, project_root,
    safe_project_file, MAX_FILE_BYTES, project_files, load_proposal,
)
app.include_router(project_router)

@app.post("/api/project/propose")
async def propose_project_changes(body: ProposalRequest):
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(status_code=503, detail="Configure OPENAI_API_KEY before requesting code proposals.")
    root = project_root()
    requested = body.files or [
        str(p.relative_to(root)) for p in project_files()
        if p.suffix.lower() in {".gd", ".tscn", ".tres", ".gdshader"}
    ][:8]
    snapshots = []
    for relative in requested[:12]:
        path = safe_project_file(relative)
        if path.is_file() and path.stat().st_size <= MAX_FILE_BYTES:
            try:
                snapshots.append({"path": relative, "content": path.read_text(encoding="utf-8")})
            except UnicodeDecodeError:
                continue
    if not snapshots:
        raise HTTPException(status_code=400, detail="No readable supported project files found.")
    client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    instructions = """You are a Godot 4 programmer. Return ONLY valid JSON:
{"summary":"...","changes":[{"path":"relative/file.gd","content":"complete replacement file content","reason":"..."}]}
Make minimal changes only. Do not modify project.godot, addons, imported assets, binary files, .godot or .git. Never add secrets, network calls, destructive behavior, shell commands, or paths outside the project. If unable to do this safely, return an empty changes array."""
    prompt = "Task:\n" + body.task + "\n\nFiles:\n" + json.dumps(snapshots, ensure_ascii=False)
    try:
        result = await client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            instructions=instructions,
            input=prompt,
        )
        raw = result.output_text.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        data = json.loads(raw)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Proposal generation failed: {type(exc).__name__}: {exc}")
    changes = data.get("changes", [])
    if not isinstance(changes, list) or len(changes) > 8:
        raise HTTPException(status_code=502, detail="Agent returned an invalid or oversized proposal.")
    clean = []
    for change in changes:
        relative = change.get("path", "")
        target = safe_project_file(relative)
        content = change.get("content")
        if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_FILE_BYTES:
            raise HTTPException(status_code=400, detail="Invalid or oversized proposed file.")
        clean.append({"path": relative, "content": content, "reason": str(change.get("reason", ""))[:1000]})
    proposal = {
        "id": str(uuid.uuid4()), "task": body.task,
        "summary": str(data.get("summary", "")), "changes": clean,
        "status": "pending", "created_at": datetime.now(timezone.utc).isoformat(),
    }
    save_proposal(proposal)
    return {"id": proposal["id"], "summary": proposal["summary"], "status": "pending", "changes": clean}

@app.get("/api/project/proposals/{proposal_id}")
async def get_project_proposal(proposal_id: str):
    proposal = load_proposal(proposal_id)
    return {k: v for k, v in proposal.items() if k != "backup_location"}
