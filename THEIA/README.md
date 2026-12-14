# THEIA — study platform starter

A responsive FastAPI + vanilla JavaScript starter for a GCSE / IGCSE / A-level study platform. It includes a landing/login screen, dashboard with tutor entry point, subject-specific exam-board settings, AI tutor chat, flashcard and quiz generation, document text extraction, notes generation, focus timer, resource links and a local orca energy feature.

## Run on your Mac

1. Install Python 3.10 or newer.
2. Open Terminal and move into this folder: `cd path/to/THEIA`
3. Create a virtual environment: `python3 -m venv .venv`
4. Activate it: `source .venv/bin/activate`
5. Install dependencies: `pip install -r requirements.txt`
6. Copy `.env.example` to `.env` and add an AI API key from a provider you are authorised to use. Keep this key private. Never put it in `static/app.js` or commit `.env` to GitHub.
7. Load environment variables and start the app:
   `set -a; source .env; set +a; uvicorn app:app --reload`
8. Open `http://127.0.0.1:8000`.

Alternatively, on macOS run `./start_mac.command` after making it executable with `chmod +x start_mac.command`.

## What is implemented

- Account registration and login with salted scrypt password hashes and bearer sessions.
- Dashboard with an AI tutor prompt box.
- AI tutor chat stored in a local SQLite database.
- Separate qualification and exam-board selection for every subject.
- Flashcard endpoint requests 50 cards; quiz endpoint requests 60 MCQs. The app reports how many valid items the model actually returned.
- PDF, DOCX, PPTX and TXT selectable-text extraction (12 MB upload limit).
- AI notes generation based on extracted/pasted text, with an approximately 4,000-word target only where source material supports it.
- Pomodoro-style focus timer.
- Orca energy changes on quiz answers; at zero energy a three-consecutive-correct revival challenge begins. The mascot is an emoji placeholder, not the exact supplied orca artwork.
- Resource links to official exam-board sites and Physics & Maths Tutor.

## Prototype limitations (important)

- This is a starter prototype, not a finished or production-ready service. Only local syntax and route checks should be considered verified until you test it with your own provider key and browser.
- AI is not free or unlimited. A provider API key and usage budget/limits are separate from hosting. Large flashcard/quiz generations can use substantial tokens and may be truncated by the model or provider.
- The app uses local SQLite and local browser storage. It is suitable for local development only. Do not use this database setup for a public multi-student launch.
- School selection is stored locally on the device. No student directory, public posts, messaging, school groups or leaderboards are enabled.
- The exact orca art, uploaded reference assets and screen-recording layout have not been integrated in this rebuild. Replace the emoji with artwork you own or have permission to use.
- Document extraction reads selectable text only. It may miss diagrams, equations embedded as images, handwriting, scanned pages, tables or speaker notes. OCR is not included.
- AI output needs review. It may make mistakes or produce fewer than the requested number of cards/questions. Always compare revision materials with the current official specification.
- No email verification, password reset, rate limiting, abuse monitoring, admin moderation, audit logs, managed backups or formal privacy/terms pages are included.
- The AI endpoint is OpenAI-compatible. Other providers may require a different request format. Keep API keys on the server.
- The frontend currently uses localStorage for the session token and preferences. This is a prototype choice, not the strongest production security design.

## Before any public launch

A parent/guardian and qualified developer should help review provider and hosting accounts, payment exposure, data protection obligations in Nepal and any countries where students are based, age-appropriate privacy notices, security, backups, database access rules, email verification, password reset, rate limiting, moderation/reporting and incident response. Do not invite real students or collect school/student information until those safeguards are implemented and tested. Do not upload sensitive personal data.

## Hosting

You can deploy the FastAPI app to a Python host, but free tiers can sleep, impose compute/bandwidth limits or change. Use a managed PostgreSQL database and private object storage for a real multi-user service. AI provider usage is billed or capped separately. Never expose the provider key in frontend code.
