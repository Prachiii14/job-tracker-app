import json
from collections.abc import Callable
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..ai import GeminiTips, NotConfigured, TipsGenerator
from ..database import get_db
from ..deps import get_current_user
from ..domaincheck import DomainInfo, lookup_domain
from ..coverletter import CoverLetterWriter, GeminiCoverLetter, validate_letter
from ..emailai import EmailAnalyzer, GeminiEmailAnalyzer, parse_analysis
from ..events import record
from ..models import Application, TailoredResume, User, utcnow
from ..scam import assess, find_sender_in_text, parse_sender
from ..schemas import EmailIn, TailorIn, TipsIn, TipsOut
from ..tailor import GeminiTailor, ResumeTailor, validate_tailoring

router = APIRouter(prefix="/ai", tags=["ai"])

DomainChecker = Callable[[str], DomainInfo]


def get_tips_generator() -> TipsGenerator:
    return GeminiTips()


def get_email_analyzer() -> EmailAnalyzer:
    return GeminiEmailAnalyzer()


def get_tailor() -> ResumeTailor:
    return GeminiTailor()


def get_cover_letter_writer() -> CoverLetterWriter:
    return GeminiCoverLetter()


def get_domain_checker() -> DomainChecker:
    return lookup_domain if config.DOMAIN_LOOKUP else (lambda _domain: DomainInfo())


def _owned_application(db: Session, user: User, application_id: int) -> Application:
    app = db.scalar(select(Application).where(Application.id == application_id, Application.user_id == user.id))
    if app is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return app


def _ai_failure(exc: Exception) -> HTTPException:
    if isinstance(exc, NotConfigured):
        return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))
    return HTTPException(
        status.HTTP_502_BAD_GATEWAY,
        "The AI service failed. Check the server log and your API key and model name.",
    )


@router.post("/resume-tips", response_model=TipsOut)
def resume_tips(
    data: TipsIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    generator: TipsGenerator = Depends(get_tips_generator),
):
    app = _owned_application(db, user, data.application_id)
    if not (app.job_description or "").strip():
        raise HTTPException(422, "Add the job description to this application first")
    try:
        text = generator.tips(app.job_description, data.resume_text)
    except Exception as exc:
        raise _ai_failure(exc)
    record(db, user.id, "tips_used")
    db.commit()
    return TipsOut(tips=text)


@router.post("/analyze-email")
def analyze_email(
    data: EmailIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    analyzer: EmailAnalyzer = Depends(get_email_analyzer),
    check_domain: DomainChecker = Depends(get_domain_checker),
):
    """Find the type, company, role and deadline in a pasted email and score it for scam warning signs."""
    today = date.today()
    try:
        raw = analyzer.analyze(data.email_text, today)
    except Exception as exc:
        raise _ai_failure(exc)
    try:
        facts = parse_analysis(raw, today)
    except ValueError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not read the AI reply. Please try again.")

    sender = parse_sender(data.sender) or parse_sender(find_sender_in_text(data.email_text))
    domain = sender[1].split("@", 1)[1] if sender else None
    info = check_domain(domain) if domain else DomainInfo()
    scam = assess(sender, data.email_text, facts["company"], info.age_days, info.resolves)

    record(db, user.id, "email_analyzed")
    db.commit()
    return {
        **facts,
        "sender": sender[1] if sender else None,
        "sender_domain": domain,
        "domain_age_days": info.age_days,
        "scam": scam,
    }


@router.post("/tailor-resume")
def tailor_resume(
    data: TailorIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    tailor: ResumeTailor = Depends(get_tailor),
):
    """Suggest resume rewrites for one job. Anything not based on the resume is removed before it is returned."""
    app = _owned_application(db, user, data.application_id)
    if not (app.job_description or "").strip():
        raise HTTPException(422, "Add the job description to this application first")
    try:
        raw = tailor.tailor(app.job_description, data.resume_text)
    except Exception as exc:
        raise _ai_failure(exc)
    try:
        result = validate_tailoring(raw, data.resume_text)
    except ValueError:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not read the AI reply. Please try again.")

    content = json.dumps(result)
    if app.tailored is None:
        app.tailored = TailoredResume(content=content)
    else:
        app.tailored.content = content
        app.tailored.created_at = utcnow()
    record(db, user.id, "resume_tailored")
    db.commit()
    return result


@router.get("/tailored/{application_id}")
def get_tailored(application_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    app = _owned_application(db, user, application_id)
    if app.tailored is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No tailored resume saved yet")
    return json.loads(app.tailored.content)


@router.post("/cover-letter")
def cover_letter(
    data: TailorIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    writer: CoverLetterWriter = Depends(get_cover_letter_writer),
):
    """A cover letter from the saved job description and the resume. Sentences with invented numbers are removed."""
    app = _owned_application(db, user, data.application_id)
    if not (app.job_description or "").strip():
        raise HTTPException(422, "Add the job description to this application first")
    try:
        raw = writer.write(app.company, app.role, app.job_description, data.resume_text)
    except Exception as exc:
        raise _ai_failure(exc)
    try:
        result = validate_letter(raw, data.resume_text, app.job_description, app.company, app.role)
    except ValueError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"{exc} Please try again.")
    record(db, user.id, "cover_letter")
    db.commit()
    return result