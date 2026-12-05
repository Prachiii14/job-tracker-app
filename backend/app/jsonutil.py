"""Read the JSON object out of an AI reply, even if it is wrapped in a code fence or extra text."""
import json


def extract_json(raw: str) -> dict:
    """Return the first {...} object in `raw`. Raises ValueError if there is none or it is not valid JSON."""
    if not isinstance(raw, str):
        raise ValueError("The AI reply was empty")
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("The AI reply did not contain JSON")
    try:
        data = json.loads(raw[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError("The AI reply was not valid JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("The AI reply was not a JSON object")
    return data
