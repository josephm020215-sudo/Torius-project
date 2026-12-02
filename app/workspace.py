from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/project", tags=["Godot project"])
ALLOWED_SUFFIXES = {".gd", ".tscn", ".tres", ".gdshader", ".cfg", ".json", ".txt", ".md"}
MAX_FILE_BYTES = 250_000
MAX_PROJECT_FILES = 400
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PROPOSALS_DIR = DATA_DIR / "proposals"
BACKUPS_DIR = DATA_DIR / "backups"
PROPOSALS_DIR.mkdir(parents=True, exist_ok=True)
BACKUPS_DIR.mkdir(parents=True, exist_ok=True)


def project_root() -> Path:
    raw = os.getenv("GODOT_PROJECT_PATH", "").strip()
    if not raw:
        raise HTTPException(status_code=503, detail="Set GODOT_PROJECT_PATH to your Godot project folder in the Codespace environment, then restart Torius.")
    root = Path(raw).expanduser().resolve()
    if not root.is_dir() or not (root / "project.godot").is_file():
        raise HTTPException(status_code=400, detail="GODOT_PROJECT_PATH must point to a folder containing project.godot.")
    return root


def safe_project_file(relative_path: str) -> Path:
    root = project_root()
    candidate = (root / relative_path).resolve()
    if candidate != root and root not in candidate.parents:
        raise HTTPException(status_code=400, detail="Path is outside the Godot project.")
    if candidate.suffix.lower() not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=400, detail="This file type is not enabled for project inspection or editing.")
    if ".git" in candidate.parts or ".godot" in candidate.parts or "__pycache__" in candidate.parts:
        raise HTTPException(status_code=400, detail="Internal project folders are excluded.")
    return candidate


def project_files() -> list[Path]:
    root = project_root()
    found = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(root)
        if any(part in {".git", ".godot", "__pycache__"} for part in rel.parts):
            continue
        if path.suffix.lower() in ALLOWED_SUFFIXES:
            try:
                if path.stat().st_size <= MAX_FILE_BYTES:
                    found.append(path)
            except OSError:
                continue
        if len(found) >= MAX_PROJECT_FILES:
            break
    return found


class ReadFileRequest(BaseModel):
    path: str = Field(min_length=1, max_length=500)


class ProposedChange(BaseModel):
    path: str = Field(min_length=1, max_length=500)
    content: str = Field(max_length=250_000)
    reason: str = Field(default="", max_length=1000)


class ProposalRequest(BaseModel):
    task: str = Field(min_length=1, max_length=5000)
    files: list[str] = Field(default_factory=list, max_length=12)


class ApplyRequest(BaseModel):
    confirm: bool


def save_proposal(proposal: dict) -> None:
    (PROPOSALS_DIR / f"{proposal['id']}.json").write_text(
        json.dumps(proposal, indent=2), encoding="utf-8"
    )


def load_proposal(proposal_id: str) -> dict:
    if not proposal_id.isalnum() and "-" not in proposal_id:
        raise HTTPException(status_code=400, detail="Invalid proposal ID.")
    path = PROPOSALS_DIR / f"{proposal_id}.json"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Proposal not found.")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/status")
async def project_status():
    root = project_root()
    files = project_files()
    return {
        "connected": True,
        "project_name": root.name,
        "file_count": len(files),
        "files": [str(p.relative_to(root)) for p in files[:100]],
        "truncated": len(files) >= MAX_PROJECT_FILES,
    }


@router.get("/files")
async def list_project_files():
    root = project_root()
    return {"files": [str(p.relative_to(root)) for p in project_files()]}


@router.post("/read")
async def read_project_file(body: ReadFileRequest):
    path = safe_project_file(body.path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise HTTPException(status_code=413, detail="File is too large to inspect.")
    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=415, detail="File is not UTF-8 text.")
    return {"path": body.path, "content": content}


@router.post("/proposals/{proposal_id}/apply")
async def apply_proposal(proposal_id: str, body: ApplyRequest):
    if body.confirm is not True:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required.")
    proposal = load_proposal(proposal_id)
    if proposal.get("status") != "pending":
        raise HTTPException(status_code=409, detail="This proposal has already been processed.")
    root = project_root()
    backup_dir = BACKUPS_DIR / proposal_id
    backup_dir.mkdir(parents=True, exist_ok=True)
    applied = []
    for change in proposal["changes"]:
        target = safe_project_file(change["path"])
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            backup = backup_dir / change["path"]
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(target.read_bytes())
        target.write_text(change["content"], encoding="utf-8")
        applied.append(change["path"])
    proposal["status"] = "applied"
    proposal["applied_at"] = datetime.now(timezone.utc).isoformat()
    proposal["backup_location"] = str(backup_dir)
    save_proposal(proposal)
    return {"applied": applied, "backup_id": proposal_id}
