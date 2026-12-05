# Job Application Tracker

A full-stack app to track job applications on a drag-and-drop kanban board, with follow-up reminders, a stats dashboard and AI resume tips.

## Features

- **Kanban board** with Wishlist, Applied, Interview, Offer and Rejected columns. Drag cards between and within columns (mouse, touch or keyboard). The order is saved on the server.
- **Reminders:** set a follow-up date per application. Overdue, due-today and upcoming reminders show at the top of the board.
- **Dashboard:** total and active applications, interview and offer rates, a funnel, a status breakdown and applications per week for the last 8 weeks.
- **Resume tips:** paste your resume and Gemini compares it with the saved job description.
- **Email analyzer:** paste a job email (no inbox access). Gemini finds the type (application received, assessment, interview, offer, rejection), company, role and deadline. You review the fields, then add a card or update the existing one, with a reminder on the deadline.
- **Scam risk box:** each analyzed email gets a risk level (looks OK / suspicious / likely scam) with the reasons: free-mail sender, fee or OTP requests, WhatsApp/Telegram contact, look-alike or very new domain (RDAP lookup), and more. It is a risk estimate, not proof. Cards from likely-scam emails need an "I have checked" confirmation.
- **Resume tailoring:** for an application with a job description, Gemini suggests rewordings of lines that are already in your resume, plus keywords from the job post you are missing. Every suggestion is checked on the server: the original line must exist in your resume and no new numbers are allowed, otherwise it is removed.
- **Interview rounds:** per application, add rounds (online test, HR, technical...) with a date, result, the questions asked and what you learned.
- **Contacts:** save recruiters per application (name, title, email, phone, LinkedIn).
- **Resume versions:** save up to 10 named resumes (for example Analyst, Developer) and pick one from a dropdown for tips and tailoring.
- **Email reminders:** a small script mails each user what is due today or tomorrow (reminders and pending interview rounds). See below.
- **Search and filter:** search company, role, location or notes and filter by column. Dragging is switched off while a filter is active so positions stay correct.
- **Calendar:** month view of reminders and interview rounds, plus a `.ics` download you can import into Google Calendar (a copy of the dates, not a live link).
- **Cover letter:** Gemini writes a draft from the saved job description and your resume text. Sentences with numbers that are not in your resume are removed.
- **CSV import/export:** download all applications, or import a CSV (company and role are required; rows that already exist are skipped; bad rows are listed with their line number). Exported cells that start with `=`, `+`, `-` or `@` get a leading apostrophe so Excel cannot run them as formulas.
- **Dark mode toggle:** system, light or dark, remembered in the browser.
- **Password reset:** "Forgot password?" sends a one-time link that works for 30 minutes. Without SMTP settings the link is printed in the backend terminal instead, which is enough for local testing.
- **Accounts:** sign up and log in. Every user only sees their own data.
- **Admin usage panel:** the owner sees total users, new signups, daily/weekly/monthly active users, feature usage and a user list. It never shows anyone's notes, job descriptions or resume.

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | React 19, TypeScript, Vite, dnd-kit |
| Backend | Python, FastAPI, SQLAlchemy 2, Pydantic |
| Database | SQLite by default, PostgreSQL supported |
| Auth | JWT access tokens (PyJWT), scrypt password hashing |
| AI | Google Gemini API |
| Tests | pytest |

## Run it locally

You need Python 3.10+ and Node.js 20+ (LTS).

### 1. Backend

```
cd backend
python -m venv venv
venv\Scripts\activate            # Windows (Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # then edit .env (see below)
uvicorn app.main:app --reload
```

The API runs at http://127.0.0.1:8000 and interactive docs are at http://127.0.0.1:8000/docs.

In `.env` set `SECRET_KEY` to a long random string:
```
python -c "import secrets; print(secrets.token_hex(32))"
```
`GEMINI_API_KEY` is only needed for the resume-tips feature (get a key at https://aistudio.google.com/apikey).

To get the **Admin** tab, put your email in `backend/.env` as `ADMIN_EMAILS=you@example.com`, restart the backend and sign up (or log in) with that email. Several admins can be listed, separated by commas.

### 2. Frontend (a second terminal)

```
cd frontend
npm install
copy .env.example .env
npm run dev
```

Open http://localhost:5173, create an account and add your first application.

### Optional: PostgreSQL

```
docker compose up -d
pip install -r backend/requirements-postgres.txt
```
then set `DATABASE_URL=postgresql+psycopg://tracker:tracker@localhost:5432/tracker` in `backend/.env`.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/register`, `/auth/login` | Create account, log in (returns a token) |
| GET | `/auth/me` | Current user |
| GET, POST | `/applications` | List and create |
| GET, PATCH, DELETE | `/applications/{id}` | Read, edit, delete |
| POST | `/applications/{id}/move` | Drop a card at `{status, position}` |
| GET | `/reminders` | Overdue and upcoming reminders |
| GET | `/stats` | Dashboard numbers |
| POST | `/ai/resume-tips` | Resume tips for one application |
| POST | `/ai/analyze-email` | Type, company, role, deadline and scam risk for a pasted email |
| POST | `/ai/tailor-resume` | Tailoring suggestions for one application (saved) |
| GET | `/ai/tailored/{application_id}` | The last saved suggestions |
| GET, POST | `/applications/{id}/rounds` | List or add interview rounds |
| PATCH, DELETE | `/applications/{id}/rounds/{round_id}` | Edit or delete a round |
| GET, POST | `/applications/{id}/contacts` | List or add contacts |
| PATCH, DELETE | `/applications/{id}/contacts/{contact_id}` | Edit or delete a contact |
| GET, POST | `/resumes` | List or save resume versions |
| PATCH, DELETE | `/resumes/{id}` | Rename, update or delete a resume version |
| POST | `/ai/cover-letter` | Cover letter for one application |
| GET | `/calendar`, `/calendar.ics` | Reminders and rounds as JSON or an .ics file |
| GET | `/export/applications.csv` | Download all applications |
| POST | `/import/applications` | Import applications from CSV text |
| POST | `/auth/forgot-password`, `/auth/reset-password` | Request a reset link, set a new password |
| GET | `/admin/overview`, `/admin/users` | Usage numbers and user list (admins only, 403 for everyone else) |

## Email reminders

Add these to `backend/.env` (for Gmail use an App Password, not your normal password; it needs 2-Step Verification):

```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=you@gmail.com
SMTP_PASSWORD=your-app-password
```

Preview without sending, then send:

```
cd backend
python -m app.send_reminders --dry-run
python -m app.send_reminders
```

The script sends one email per user and only mentions reminders and pending interview rounds dated today or tomorrow, so nothing repeats every day. To run it daily, use Windows Task Scheduler (action: `.venv\Scripts\python.exe -m app.send_reminders`, start in the `backend` folder) or cron on Linux. The web app itself does not send mail.

## Password reset

The reset email uses the same `SMTP_*` settings as the reminders. Set `FRONTEND_URL` if the frontend is not at `http://localhost:5173`. The link holds a random token; only its hash is stored, it works once, and it expires after `RESET_MINUTES` (default 30). The reply is the same whether or not the email has an account. At most 5 links can be active per account.

Limitation: logging in uses stateless tokens, so a session that was already open stays valid until its token expires (24 hours) even after a reset.

## Tests

```
cd backend
pytest
```

The tests cover the ordering and statistics logic, password hashing and tokens, and the full API (auth, ownership checks, drag-and-drop moves, stats, reminders and the AI endpoint with a fake model, so no API key is needed).

## Design notes

- **Ownership checks:** every query is filtered by the logged-in user, and another user's item returns 404.
- **Stats use history:** each move is stored as an event, so an application that reached an interview and was later rejected still counts in the interview rate.
- **Ordering:** moving a card renumbers both the source and target columns, so positions never have gaps or duplicates.
- **Usage tracking is minimal and private:** a separate `usage_events` table stores only who did what kind of action and when (sign-up, login, application added or moved, AI tip). Admin access is checked on the server from `ADMIN_EMAILS`; hiding the tab in the frontend is only cosmetic. The sign-up page tells users that basic usage is recorded.
- **Privacy of emails:** pasted email text is sent to Gemini and is not stored. Only the card you choose to create is saved. The sender's domain name is looked up through rdap.org to find its age; set `DOMAIN_LOOKUP=0` to turn that off.
- **Why paste instead of Gmail login:** reading Gmail uses a restricted Google scope. Apps that store such data need Google verification and a yearly security assessment, so this project does not do it.
- **Validation:** job links must be http(s), so a saved link can never run script. Text lengths are capped.
- **Prompt safety:** the job description and resume are passed to the model as untrusted data.
- **Logins** take the same time for unknown emails and wrong passwords, and a corrupted stored hash is a failed login, not a crash.

## Limitations

- Database tables are created on startup. A production app would use Alembic migrations.
- No email verification or password reset.
- Reminders are shown in the app; they are not sent by email.