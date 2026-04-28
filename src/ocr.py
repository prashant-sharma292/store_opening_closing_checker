import re

_TIMESTAMP_RE = re.compile(
    r"(?P<mm>\d{2})-(?P<dd>\d{2})-(?P<yyyy>\d{4})"
    r".*?"
    r"(?P<time>\d{2}:\d{2}:\d{2})",
    re.DOTALL,
)


def parse_timestamp_string(raw: str) -> str | None:
    """Parse OCR'd timestamp text into 'YYYY-MM-DD HH:MM:SS', or None if no match."""
    if not raw:
        return None
    m = _TIMESTAMP_RE.search(raw)
    if not m:
        return None
    return f"{m['yyyy']}-{m['mm']}-{m['dd']} {m['time']}"
