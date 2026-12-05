"""Request and response shapes, with validation."""
import re
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .logic import STATUSES

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _check_status(value: str) -> str:
    if value not in STATUSES:
        raise ValueError(f"status must be one of: {', '.join(STATUSES)}")
    return value


def _check_url(value: str | None) -> str | None:
    """Only http(s) links are allowed, so a saved link can never be a javascript: URL."""
    if value is None or value == "":
        return None
    if not re.match(r"^https?://", value, re.IGNORECASE):
        raise ValueError("job_url must start with http:// or https://")
    return value


# ---------- auth ----------

class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=254)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not _EMAIL_RE.match(v):
            raise ValueError("enter a valid email address")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name must not be empty")
        return v


class LoginIn(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    is_admin: bool = False


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- applications ----------

class ApplicationBase(BaseModel):
    location: str | None = Field(default=None, max_length=200)
    job_url: str | None = Field(default=None, max_length=500)
    salary: str | None = Field(default=None, max_length=100)
    job_description: str | None = Field(default=None, max_length=20000)
    notes: str | None = Field(default=None, max_length=5000)
    applied_date: date | None = None
    reminder_date: date | None = None
    reminder_note: str | None = Field(default=None, max_length=300)

    @field_validator("job_url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return _check_url(v)


class ApplicationCreate(ApplicationBase):
    company: str = Field(min_length=1, max_length=200)
    role: str = Field(min_length=1, max_length=200)
    status: str = "wishlist"

    @field_validator("status")
    @classmethod
    def _status(cls, v: str) -> str:
        return _check_status(v)


class ApplicationUpdate(ApplicationBase):
    """Partial update. Status changes go through the /move endpoint instead."""

    company: str | None = Field(default=None, min_length=1, max_length=200)
    role: str | None = Field(default=None, min_length=1, max_length=200)


class MoveIn(BaseModel):
    status: str
    position: int = Field(ge=0, le=10000)

    @field_validator("status")
    @classmethod
    def _status(cls, v: str) -> str:
        return _check_status(v)


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    from_status: str | None
    to_status: str
    at: datetime


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company: str
    role: str
    status: str
    position: int
    location: str | None
    job_url: str | None
    salary: str | None
    job_description: str | None
    notes: str | None
    applied_date: date | None
    reminder_date: date | None
    reminder_note: str | None
    reminder_state: str | None = None
    created_at: datetime
    updated_at: datetime


class ApplicationDetail(ApplicationOut):
    events: list[EventOut] = []


# ---------- AI ----------

class TipsIn(BaseModel):
    application_id: int
    resume_text: str = Field(min_length=50, max_length=15000)


class TipsOut(BaseModel):
    tips: str


class EmailIn(BaseModel):
    email_text: str = Field(min_length=30, max_length=20000)
    sender: str | None = Field(default=None, max_length=320)


class TailorIn(BaseModel):
    application_id: int
    resume_text: str = Field(min_length=50, max_length=15000)


# ---------- interview rounds, contacts, resume versions ----------

ROUND_OUTCOMES = ("pending", "passed", "failed")


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class RoundBase(BaseModel):
    round_type: str = Field(min_length=1, max_length=60)
    scheduled_on: date | None = None
    outcome: str = "pending"
    questions: str | None = Field(default=None, max_length=5000)
    learnings: str | None = Field(default=None, max_length=5000)

    @field_validator("round_type")
    @classmethod
    def _type(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("round_type must not be empty")
        return v

    @field_validator("outcome")
    @classmethod
    def _outcome(cls, v: str) -> str:
        if v not in ROUND_OUTCOMES:
            raise ValueError(f"outcome must be one of: {', '.join(ROUND_OUTCOMES)}")
        return v

    @field_validator("questions", "learnings")
    @classmethod
    def _text(cls, v: str | None) -> str | None:
        return _clean(v)


class RoundCreate(RoundBase):
    pass


class RoundUpdate(BaseModel):
    round_type: str | None = Field(default=None, min_length=1, max_length=60)
    scheduled_on: date | None = None
    outcome: str | None = None
    questions: str | None = Field(default=None, max_length=5000)
    learnings: str | None = Field(default=None, max_length=5000)

    @field_validator("round_type")
    @classmethod
    def _type(cls, v: str | None) -> str | None:
        if v is not None and not v.strip():
            raise ValueError("round_type must not be empty")
        return v.strip() if v else v

    @field_validator("outcome")
    @classmethod
    def _outcome(cls, v: str | None) -> str | None:
        if v is not None and v not in ROUND_OUTCOMES:
            raise ValueError(f"outcome must be one of: {', '.join(ROUND_OUTCOMES)}")
        return v


class RoundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    application_id: int
    round_type: str
    scheduled_on: date | None
    outcome: str
    questions: str | None
    learnings: str | None


def _check_linkedin(value: str | None) -> str | None:
    value = _clean(value)
    if value is None:
        return None
    if not re.match(r"^https?://", value, re.IGNORECASE):
        raise ValueError("linkedin_url must start with http:// or https://")
    return value


def _check_contact_email(value: str | None) -> str | None:
    value = _clean(value)
    if value is None:
        return None
    if not _EMAIL_RE.match(value):
        raise ValueError("email is not valid")
    return value


class ContactBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    title: str | None = Field(default=None, max_length=120)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=40)
    linkedin_url: str | None = Field(default=None, max_length=300)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name must not be empty")
        return v

    @field_validator("title", "phone")
    @classmethod
    def _text(cls, v: str | None) -> str | None:
        return _clean(v)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str | None) -> str | None:
        return _check_contact_email(v)

    @field_validator("linkedin_url")
    @classmethod
    def _linkedin(cls, v: str | None) -> str | None:
        return _check_linkedin(v)


class ContactCreate(ContactBase):
    pass


class ContactUpdate(ContactBase):
    name: str | None = Field(default=None, min_length=1, max_length=120)  # type: ignore[assignment]

    @field_validator("name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:  # type: ignore[override]
        if v is not None and not v.strip():
            raise ValueError("name must not be empty")
        return v.strip() if v else v


class ContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    application_id: int
    name: str
    title: str | None
    email: str | None
    phone: str | None
    linkedin_url: str | None


class ResumeIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    content: str = Field(min_length=50, max_length=15000)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name must not be empty")
        return v


class ResumeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    content: str | None = Field(default=None, min_length=50, max_length=15000)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        if v is not None and not v.strip():
            raise ValueError("name must not be empty")
        return v.strip() if v else v


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    content: str
    updated_at: datetime


# ---------- password reset ----------

class ForgotIn(BaseModel):
    email: str = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()


class ResetIn(BaseModel):
    token: str = Field(min_length=8, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class ImportIn(BaseModel):
    csv_text: str = Field(min_length=1, max_length=1_000_000)


# ---------- feedback ----------

FEEDBACK_CATEGORIES = ("idea", "bug", "praise", "other")


class FeedbackIn(BaseModel):
    category: str = "idea"
    rating: int | None = Field(default=None, ge=1, le=5)
    message: str = Field(min_length=5, max_length=2000)

    @field_validator("category")
    @classmethod
    def _category(cls, v: str) -> str:
        if v not in FEEDBACK_CATEGORIES:
            raise ValueError(f"category must be one of: {', '.join(FEEDBACK_CATEGORIES)}")
        return v

    @field_validator("message")
    @classmethod
    def _message(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 5:
            raise ValueError("message is too short")
        return v


class FeedbackHandled(BaseModel):
    handled: bool