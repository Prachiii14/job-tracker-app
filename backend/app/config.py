"""Settings, read from environment variables (and a local .env file if python-dotenv is installed)."""
import os
import secrets

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./jobtracker.db")
# Hosts like Render give "postgres://" or "postgresql://"; SQLAlchemy needs the psycopg 3 driver name.
for _prefix in ("postgres://", "postgresql://"):
    if DATABASE_URL.startswith(_prefix):
        DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len(_prefix):]
        break

# In production set SECRET_KEY. Without it a random key is used, which means
# every user is logged out whenever the server restarts.
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "1440"))

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

# Accounts with these emails (comma separated) can open the admin usage panel.
ADMIN_EMAILS = {e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()}

# Looks up the sender's domain (age, exists) for the scam check. Set DOMAIN_LOOKUP=0 to turn it off.
DOMAIN_LOOKUP = os.getenv("DOMAIN_LOOKUP", "1") != "0"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# Model names get retired over time; override this in .env if Google says it is gone.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

# Optional: email reminders (python -m app.send_reminders). Leave SMTP_HOST empty to only print them.
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "") or SMTP_USER

# Where the frontend runs. Password-reset emails link to it.
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
RESET_MINUTES = int(os.getenv("RESET_MINUTES", "30"))