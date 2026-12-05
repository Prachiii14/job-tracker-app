"""Rule-based checks for fake job emails. Pure logic: no network and no AI.

The result is a risk level with reasons, never a verdict. No tool can be sure an email is fake,
so the advice always tells the user to verify the company on its official site.
"""
import re
from email.utils import parseaddr

FREE_MAIL_DOMAINS = {
    "gmail.com", "googlemail.com", "yahoo.com", "yahoo.in", "yahoo.co.in", "ymail.com", "outlook.com",
    "hotmail.com", "live.com", "msn.com", "rediffmail.com", "aol.com", "icloud.com", "proton.me",
    "protonmail.com", "mail.com", "gmx.com",
}

# Real hiring and assessment platforms that send mail on behalf of companies.
KNOWN_PLATFORMS = {
    "greenhouse.io", "lever.co", "myworkday.com", "myworkdayjobs.com", "workday.com", "smartrecruiters.com",
    "icims.com", "hackerrank.com", "hackerearth.com", "codility.com", "mettl.com", "amcat.in", "naukri.com",
    "linkedin.com", "indeed.com", "unstop.com", "internshala.com", "wellfound.com", "ashbyhq.com",
    "jobvite.com", "taleo.net", "successfactors.com", "eightfold.ai", "hirevue.com", "testgorilla.com",
    "codesignal.com", "cocubes.com", "talview.com",
}

SHORTENERS = {
    "bit.ly", "tinyurl.com", "t.co", "goo.gl", "cutt.ly", "rb.gy", "is.gd", "shorturl.at", "ow.ly",
    "tiny.cc", "rebrand.ly", "bl.ink",
}

SUSPICIOUS_TLDS = {
    "xyz", "top", "click", "work", "icu", "buzz", "cfd", "sbs", "rest", "shop", "site", "online", "info",
    "fun", "vip", "link", "loan", "men", "gq", "tk", "ml", "ga", "cf",
}

_SECOND_LEVEL = {"co", "com", "org", "net", "gov", "ac", "edu", "nic", "res"}
_STOP_WORDS = {
    "pvt", "ltd", "limited", "private", "inc", "llp", "llc", "technologies", "technology", "solutions",
    "services", "india", "the", "and", "corp", "corporation", "group", "software", "systems",
    "consulting", "global", "company", "co",
}
_PAYMENT = [
    r"registration\s+fee", r"processing\s+fee", r"(security|refundable)\s+deposit",
    r"training\s+(fee|charges?|cost)",
    r"(kit|laptop|id\s*card|onboarding|joining|verification|documentation|interview)\s+(fee|charges?|deposit|cost)",
    r"pay\s+(rs\.?|inr|₹)\s*\d", r"send\s+money", r"transfer\s+(the\s+)?(amount|money|fee)",
    r"\bupi\b", r"\bpaytm\b", r"google\s*pay|\bgpay\b|phonepe",
]
_SENSITIVE_STRONG = [r"\botp\b", r"\bcvv\b", r"card\s+number", r"(atm|upi)\s+pin"]
_SENSITIVE_DOCS = [
    r"bank\s+(account|details|statement)", r"aadhaar|aadhar", r"\bpan\s+(card|number)",
    r"passport\s+(copy|number)", r"account\s+number",
]
_MESSAGING = [r"whatsapp", r"telegram", r"wa\.me", r"t\.me/"]
_UNREALISTIC = [
    r"no\s+interview", r"without\s+(any\s+)?interview", r"guaranteed\s+(job|income|salary|placement)",
    r"(earn|income)\s+(up\s*to\s+)?(rs\.?|inr|₹)?\s*[\d,]+\s*(per|/)\s*(day|week|hour)",
    r"direct\s+joining", r"selected\s+without", r"100%\s+(placement|job)",
]
_URGENCY = [
    r"within\s+(24|12|6)\s*hours", r"immediately", r"urgent(ly)?", r"last\s+chance", r"act\s+now",
    r"limited\s+(seats|slots|vacancies)", r"hurry",
]

ADVICE = {
    "looks_ok": "No strong warning signs, but still confirm the opening on the company's official careers page before you share personal details.",
    "suspicious": "Some warning signs. Do not pay anything or share personal documents. Check the opening on the company's official careers page first.",
    "likely_scam": "Several warning signs of a job scam. Do not pay anything, share documents or click links. Real employers never charge fees to hire you. Verify on the company's official website.",
}


def registrable_domain(domain: str) -> str:
    """'mail.deloitte.co.in' -> 'deloitte.co.in'. An approximation that handles common country endings."""
    labels = domain.lower().strip(".").split(".")
    if len(labels) <= 2:
        return ".".join(labels)
    if len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def parse_sender(raw: str | None) -> tuple[str, str] | None:
    """Return (display name, lower-case address) from 'Name <a@b.com>' or 'a@b.com', else None."""
    if not raw:
        return None
    name, address = parseaddr(raw.strip())
    address = address.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[a-z0-9.-]+\.[a-z]{2,}", address):
        return None
    return name, address


def find_sender_in_text(text: str) -> str | None:
    """Find a 'From: ...' line in a pasted email."""
    match = re.search(r"(?im)^\s*from:\s*(.+)$", text)
    return match.group(1).strip() if match else None


def _company_forms(company: str) -> tuple[list[str], str, str]:
    words = re.findall(r"[a-z0-9]+", company.lower())
    acronym = "".join(w[0] for w in words) if len(words) >= 2 else ""
    tokens = [w for w in words if w not in _STOP_WORDS and len(w) >= 3]
    return tokens, "".join(tokens), acronym


def _domain_relation(domain: str, company: str) -> str | None:
    """'match', 'lookalike' or 'mismatch' between a sender domain and a company name."""
    label = registrable_domain(domain).split(".")[0]
    plain = label.replace("-", "")
    tokens, joined, acronym = _company_forms(company)
    if not tokens and not acronym:
        return None
    if plain == joined or plain in tokens or (acronym and plain == acronym):
        return "match"
    if any(t in plain for t in tokens):  # contains the company name but is not exactly it, e.g. 'deloitte-careers'
        return "lookalike"
    return "mismatch"


def _first(patterns: list[str], text: str) -> str | None:
    for pattern in patterns:
        found = re.search(pattern, text, re.IGNORECASE)
        if found:
            return found.group(0).strip()
    return None


def assess(
    sender: tuple[str, str] | None,
    text: str,
    company: str | None = None,
    domain_age_days: int | None = None,
    domain_resolves: bool | None = None,
) -> dict:
    """Score an email for scam warning signs.

    `domain_age_days` and `domain_resolves` come from a network lookup done elsewhere
    (None means unknown, so that check is skipped).
    """
    reasons: list[dict] = []
    positives: list[str] = []
    notes: list[str] = []

    def add(code: str, message: str, weight: int) -> None:
        reasons.append({"code": code, "text": message, "weight": weight})

    domain = sender[1].split("@", 1)[1] if sender else None
    if domain:
        reg = registrable_domain(domain)
        if reg in FREE_MAIL_DOMAINS:
            add("free_mail", f"Sent from a free email address ({reg}), not a company domain.", 2)
        elif reg in KNOWN_PLATFORMS:
            positives.append(f"Sent through a known hiring platform ({reg}). Still check that links go to that site.")
        elif company:
            relation = _domain_relation(domain, company)
            if relation == "match":
                positives.append(f"The sender's domain ({reg}) matches the company name.")
            elif relation == "lookalike":
                add("lookalike", f"The sender's domain ({reg}) looks like a copy of the company name but is not obviously the real one.", 2)
            elif relation == "mismatch":
                add("domain_mismatch", f"The sender's domain ({reg}) does not obviously match the company '{company}'.", 2)

        tld = reg.rsplit(".", 1)[-1]
        if tld in SUSPICIOUS_TLDS:
            add("odd_tld", f"The sender's domain ends in .{tld}, which is common in scam emails.", 1)
        if domain_age_days is not None:
            if domain_age_days < 30:
                add("new_domain", f"The sender's domain was registered only {domain_age_days} days ago.", 4)
            elif domain_age_days < 180:
                add("young_domain", f"The sender's domain is only {domain_age_days} days old.", 2)
            elif domain_age_days >= 730:
                positives.append(f"The sender's domain is about {domain_age_days // 365} years old.")
        if domain_resolves is False:
            add("no_website", "No website address was found for the sender's domain.", 2)
    else:
        notes.append("The sender address was not found, so the sender checks were skipped. Paste the 'From:' line for a better check.")

    if hit := _first(_PAYMENT, text):
        add("payment", f"Asks for money or payment details (\"{hit}\"). Real employers do not charge fees to hire you.", 5)
    if hit := _first(_SENSITIVE_STRONG, text):
        add("sensitive_strong", f"Asks for OTP, card or PIN details (\"{hit}\"). Never share these.", 4)
    if hit := _first(_SENSITIVE_DOCS, text):
        add("sensitive_docs", f"Mentions ID or bank details (\"{hit}\"). Real employers ask for these only after a signed offer, on an official portal.", 2)
    if hit := _first(_MESSAGING, text):
        add("messaging", f"Asks you to continue on a messaging app (\"{hit}\").", 2)
    if hit := _first(_UNREALISTIC, text):
        add("unrealistic", f"Makes unrealistic promises (\"{hit}\").", 3)
    if hit := _first(_URGENCY, text):
        add("urgency", f"Pushes you to act fast (\"{hit}\").", 1)

    hosts = re.findall(r"https?://([^/\s<>\"')]+)", text, re.IGNORECASE)
    for host in hosts:
        host = host.split(":")[0].lower()
        if registrable_domain(host) in SHORTENERS:
            add("short_link", f"Contains a shortened link ({host}) that hides where it goes.", 2)
            break

    score = sum(r["weight"] for r in reasons)
    level = "likely_scam" if score >= 5 else "suspicious" if score >= 3 else "looks_ok"
    return {
        "level": level,
        "score": score,
        "reasons": reasons,
        "positives": positives,
        "notes": notes,
        "advice": ADVICE[level],
    }
