"""CSV export and import of applications. Pure logic, so it can be tested without a database."""
import csv
import io
import re
from datetime import date

COLUMNS = ["company", "role", "status", "location", "job_url", "salary", "applied_date", "reminder_date", "reminder_note", "notes"]
STATUSES = ("wishlist", "applied", "interview", "offer", "rejected")
MAX_ROWS = 500
MAX_CHARS = 1_000_000
LIMITS = {"company": 200, "role": 200, "location": 200, "job_url": 500, "salary": 100, "reminder_note": 300, "notes": 5000}
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _safe_cell(value) -> str:
    """Spreadsheet programs run cells that start with = + - @ as formulas, so those get a leading apostrophe."""
    text = "" if value is None else (value.isoformat() if isinstance(value, date) else str(value))
    return "'" + text if text.startswith(_FORMULA_START) else text


def _unsafe_cell(text: str) -> str:
    """Undo _safe_cell when a file we exported comes back in."""
    return text[1:] if len(text) > 1 and text[0] == "'" and text[1] in _FORMULA_START else text


def export_csv(rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n")
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow([_safe_cell(row.get(c)) for c in COLUMNS])
    return out.getvalue()


def _parse_date(text: str) -> date | None:
    text = text.strip()
    if not text:
        return None
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if m:
        y, mo, d = map(int, m.groups())
    else:
        m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", text)  # day first, as used in India
        if not m:
            raise ValueError(f"cannot read the date '{text}' (use YYYY-MM-DD or DD/MM/YYYY)")
        d, mo, y = map(int, m.groups())
    try:
        return date(y, mo, d)
    except ValueError:
        raise ValueError(f"'{text}' is not a real date")


def parse_import(text: str) -> tuple[list[dict], list[dict]]:
    """Return (good rows, errors). Raises ValueError when the file as a whole cannot be used."""
    if len(text) > MAX_CHARS:
        raise ValueError("The file is too large (limit about 1 MB).")
    text = text.lstrip("\ufeff")
    if not text.strip():
        raise ValueError("The file is empty.")
    try:
        sample = text[:2000]
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t") if sample.count("\n") else csv.excel
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    try:
        header = next(reader)
    except StopIteration:
        raise ValueError("The file is empty.")
    names = [re.sub(r"[\s-]+", "_", h.strip().lower()) for h in header]
    for needed in ("company", "role"):
        if needed not in names:
            raise ValueError(f"The first row must have a '{needed}' column. Found: {', '.join(h for h in header if h.strip()) or 'nothing'}.")

    good, errors = [], []
    for line, cells in enumerate(reader, start=2):
        if not any(c.strip() for c in cells):
            continue
        if len(good) + len(errors) >= MAX_ROWS:
            raise ValueError(f"Too many rows (limit {MAX_ROWS}). Split the file and import it in parts.")
        raw = {names[i]: _unsafe_cell(c.strip()) for i, c in enumerate(cells) if i < len(names) and names[i] in COLUMNS}
        try:
            row = _clean_row(raw)
        except ValueError as exc:
            errors.append({"line": line, "message": str(exc)})
            continue
        good.append(row)
    return good, errors


def _clean_row(raw: dict) -> dict:
    row: dict = {}
    for key in ("company", "role"):
        if not raw.get(key):
            raise ValueError(f"{key} is empty")
    status = (raw.get("status") or "wishlist").strip().lower()
    if status not in STATUSES:
        raise ValueError(f"status '{raw.get('status')}' must be one of: {', '.join(STATUSES)}")
    row["status"] = status
    for key, limit in LIMITS.items():
        value = raw.get(key) or None
        if value is not None and len(value) > limit:
            raise ValueError(f"{key} is longer than {limit} characters")
        row[key] = value
    if row["job_url"] and not re.match(r"^https?://", row["job_url"], re.IGNORECASE):
        raise ValueError("job_url must start with http:// or https://")
    for key in ("applied_date", "reminder_date"):
        row[key] = _parse_date(raw.get(key, ""))
    return row