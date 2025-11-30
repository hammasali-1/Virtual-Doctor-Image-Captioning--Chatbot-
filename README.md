# Aidme — Virtual Doctor

A FastAPI application that provides a virtual medical consultation experience with chat sessions, image analysis, and an admin panel. The UI supports light/dark themes with per-user persistence and responsive design.

## Overview
- Chat with structured medical guidance powered by Groq models.
- Upload images for analysis within a consultation.
- Manage sessions and message history with credits per user.
- Admin panel for user management and app settings.
- Theme toggle with consistent light/dark styling across all pages.

## Tech Stack
- FastAPI, Starlette, Jinja2 templates
- SQLAlchemy ORM + SQLite (`aidme.db`)
- JWT auth (`pyjwt`), password hashing (`passlib[bcrypt]`)
- Groq SDK for text and image reasoning
- Static assets served from `static/` and uploads from `uploads/`

## Prerequisites
- Python 3.11+ recommended
- pip

## Setup
- Create and activate a virtual environment
  - Windows:
    ```bash
    python -m venv .venv
    .venv\Scripts\activate
    ```
  - macOS/Linux:
    ```bash
    python3 -m venv .venv
    source .venv/bin/activate
    ```
- Install dependencies
  ```bash
  pip install fastapi uvicorn sqlalchemy jinja2 python-multipart passlib[bcrypt] pyjwt groq
  ```

## Configuration
- Environment variables
  - `AIDME_SECRET`: Secret key for sessions and JWT (required in production)
  - `GROQ_API_KEY`: Your Groq API key
- Important files
  - Database URL: `app/db.py:4` uses `sqlite:///aidme.db`
  - Admin seeding: `app/main.py:93` seeds default admin on startup
  - Groq client: `app/groq_client.py:1` loads the SDK; update the API key usage to read from `GROQ_API_KEY`
- Recommended change
  - Replace the hardcoded key in `app/groq_client.py` with:
    ```python
    import os
    from groq import Groq
    def get_client():
        return Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
    ```

## Running
- Start the server from the project root
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
  ```
- Open `http://localhost:8000/login`

## Default Admin
- Email: `admin132@gmail.com`
- Password: `Admin132@#$`
- The admin and default settings are created at startup (`app/main.py:93`).

## Usage
- Login or sign up, then go to `/chat` to start a consultation.
- Use the theme toggle in the top bar; on small screens the toggle appears in the menu.
- Admin pages: `/admin`, `/admin/users`, `/admin/settings`.

## Project Structure
- `app/` — FastAPI app (routes, models, auth, Groq client)
- `templates/` — Jinja2 HTML templates
- `static/` — CSS and JS (theme variables, UI logic)
- `uploads/` — User-uploaded images
- `aidme.db` — SQLite database file

## Notes
- Always set `AIDME_SECRET` and `GROQ_API_KEY` via environment variables; do not commit secrets.
- Run the app from the repository root so static and uploads mount correctly.
- To reset the database, stop the app and delete `aidme.db`.

## Troubleshooting
- Static styles not applying: clear browser cache and ensure you’re at project root.
- "Credit limit reached": admin can update user credits in `/admin/users`.
- Database locked: close other processes accessing `aidme.db` and retry.
