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

## Notes

This is an early MVP. The agents are specialized model calls coordinated by one backend, not separate autonomous computers. The app currently provides advice and plans; it does not edit or run your Godot project. GitHub file operations, safe code proposals, task tracking, and automated test workflows are planned next.
