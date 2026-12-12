"""Read a consistent snapshot of the research CSV without modifying it."""
import csv
import hashlib
import io
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = ROOT / ".instagraph"


METRICS = ("Likes", "Comments", "Reposts", "Shares", "Saves")
HUMAN = "Human summary"
AI = "Meta AI summary (About this reel)"


def human_labels(summary):
    """Keep distinct comma-separated labels in the researcher's order."""
    terms = (" ".join(part.casefold().split()) for part in summary.split(","))
    return tuple(dict.fromkeys(term for term in terms if term))


def offensive_labels():
    """Read the editable checklist on each dataset load."""
    lines = (ROOT / "labels.md").read_text(encoding="utf-8-sig").splitlines()
    checked = set()
    for line in lines:
        match = re.fullmatch(r"\s*[-*]\s+\[[xX]\]\s+(.+)", line)
        if match:
            checked.update(human_labels(match[1]))
    return checked


COUNT = re.compile(r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\d+,\d{1,2})\s*([km]?)", re.I)


def parse_count(value):
    """Return missing for blanks and ambiguous counts, preserving observed zeroes."""
    match = COUNT.fullmatch((value or "").strip())
    if not match:
        return None
    number, suffix = match.groups()
    if re.fullmatch(r"\d+,\d{1,2}", number):
        if not suffix:
            return None
        number = number.replace(",", ".")
    count = float(number.replace(",", "")) * {"": 1, "k": 1000, "m": 1000000}[suffix.lower()]
    return count if math.isfinite(count) else None


def datasets(extra=None):
    paths = {p.resolve() for p in (ROOT / "data").rglob("*") if p.is_file() and p.suffix.lower() == ".csv"}
    if extra is not None and extra.is_file():
        paths.add(extra.resolve())
    return sorted(paths, key=lambda p: (p.name.casefold(), str(p)))


def dataset_label(path):
    folder = (ROOT / "data").resolve()
    return str(path.relative_to(folder)) if path.is_relative_to(folder) else str(path)


def default_csv():
    paths = datasets()
    if not paths:
        raise ValueError("Add a CSV to data/ or select a file with --csv PATH.")
    return paths[0]


def load_reels(path):
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if "Reel #" not in (reader.fieldnames or []):
        raise ValueError("CSV header is missing Reel #.")
    if len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("CSV header has duplicate column names.")
    reels = {}
    for row in reader:
        if None in row:
            raise ValueError(f"Extra CSV fields near line {reader.line_num}.")
        if not any((v or "").strip() for k, v in row.items() if k != "Reel #"):
            continue
        rid = (row["Reel #"] or "").strip()
        if not rid.isascii() or not rid.isdecimal():
            raise ValueError(f"Missing or invalid Reel # near line {reader.line_num}.")
        rid = str(int(rid))
        if rid in reels:
            raise ValueError(f"Duplicate Reel # {rid} near line {reader.line_num}.")
        reels[rid] = {key: value or "" for key, value in row.items()}
    return reels, hashlib.sha256(raw).hexdigest()
