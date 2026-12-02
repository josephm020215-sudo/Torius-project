# Torius Project

A mobile-friendly AI game-development command center for a Godot team.

## Current MVP

- Lead Agent coordinates specialist agents.
- Specialist roles are loaded from the existing `agents/*.md` files.
- Relevant specialists are selected for each task and run concurrently.
- Lead Agent combines their contributions into one answer.
- SQLite stores conversation history and shared project notes locally.
- No AI-generated shell commands or project file changes are executed automatically.

## Run in GitHub Codespaces

1. Open this repository in Codespaces.
2. In the terminal run:

   ```bash
   pip install -r requirements.txt
   cp .env.example .env
   ```

3. Open `.env` and add your API key to `OPENAI_API_KEY`. Keep this file private. It is ignored by Git.
4. Start the server:

   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

5. Open the forwarded port 8000 in the Ports tab.

## Configuration

- `OPENAI_API_KEY`: required. Use an API key from the provider's API platform. A ChatGPT subscription does not automatically include API credits.
- `OPENAI_MODEL`: optional; defaults to `gpt-4.1-mini`. Set this to a model available to your API account.

## Godot project workspace

Set `GODOT_PROJECT_PATH` in your private `.env` file to the absolute path of the Godot project folder. That folder must contain `project.godot`. Restart the server after changing it.

The dashboard now includes:
- Scan supported project text files.
- Inspect an individual GDScript, scene, resource, shader, or config file.
- Ask the Programmer Agent to draft up to 8 complete file replacements based on inspected files.
- Review the proposal and explicitly approve applying it.
- Existing files are backed up under `data/backups/<proposal-id>/`.

The workspace excludes `.git`, `.godot`, addons, imported assets, binary files, and files larger than 250 KB. Supported files are limited to common text project formats. Keep the project backed up or under Git version control before approving changes.

API endpoints:
- `GET /api/project/status`
- `GET /api/project/files`
- `POST /api/project/read` with `{"path":"scripts/player.gd"}`
- `POST /api/project/propose` with `{"task":"...","files":["scripts/player.gd"]}`
- `POST /api/project/proposals/<id>/apply` with `{"confirm":true}`

Code proposals are not executed or tested automatically. Review the complete content before applying, then run your project in Godot and check the Output panel.

## Notes

This is an early MVP. The agents are specialized model calls coordinated by one backend, not separate autonomous computers. The app currently provides advice and plans; it does not edit or run your Godot project. GitHub file operations, safe code proposals, task tracking, and automated test workflows are planned next.
