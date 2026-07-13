"""
Scrapes PSTQ (Programme de sélection des travailleurs qualifiés) draw results
from the Quebec immigration website.
"""
import re
import requests
from bs4 import BeautifulSoup
from datetime import datetime

BASE_URL = "https://www.quebec.ca/en/immigration/permanent/skilled-workers/skilled-worker-selection-program/invitation"

STREAM_KEYWORDS = {
    1: ["highly qualified", "stream 1"],
    2: ["intermediate and manual", "stream 2"],
    3: ["regulated profession", "stream 3"],
    4: ["exceptional talent", "stream 4"],
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}


def fetch_html(year: int) -> str:
    url = f"{BASE_URL}/{year}"
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    return resp.text


def _normalize(text: str) -> str:
    """Remove noise (PDF links, non-breaking spaces) and collapse whitespace."""
    text = re.sub(r"\(PDF[^)]*\)", "", text)
    text = text.replace("\xa0", " ").replace(" ", " ")
    return " ".join(text.split())


def _detect_stream(text: str) -> tuple[int | None, str | None]:
    lower = text.lower()
    for sid, keywords in STREAM_KEYWORDS.items():
        if any(kw in lower for kw in keywords):
            return sid, text.strip()
    return None, None


def _parse_date(text: str) -> str | None:
    m = re.search(
        r"(January|February|March|April|May|June|July|August|"
        r"September|October|November|December)\s+\d{1,2},?\s+\d{4}",
        text,
    )
    if m:
        raw = m.group(0).replace(",", "")
        try:
            return datetime.strptime(raw, "%B %d %Y").date().isoformat()
        except ValueError:
            pass
    return None


def _parse_invitations(text: str) -> int | None:
    text = _normalize(text)
    for pattern in [
        r"invited\s+([\d ]+)\s+people",
        r"invited\s+([\d ]+)\s+person",
        r"invited\s+([\d ]+)\s+candidates?",
    ]:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return int(m.group(1).replace(" ", ""))
    return None


def _parse_score(text: str) -> int | None:
    text = _normalize(text)
    for pattern in [
        r"score[^.]*?of\s+([\d ]+)\s+points",         # "score of 782 points"
        r"of\s+at\s+least\s+([\d ]+)\s+points",        # "of at least 741 points"
        r"than\s+([\d ]+)\s+points",                    # "greater than 800 points"
        r"of\s+([\d ]+)\s+points\s+or\s+higher",       # "of 562 points or higher"
    ]:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            val = int(m.group(1).replace(" ", ""))
            if 100 < val < 2000:  # sanity check: PSTQ scores are ~300-1000
                return val
    return None


def _parse_draws_from_soup(soup: BeautifulSoup) -> list[dict]:
    draws: list[dict] = []
    current_stream_id: int | None = None
    current_stream_name: str | None = None
    current_date: str | None = None
    exercise_num = 0

    for tag in soup.find_all(["h1", "h2", "h3", "h4", "p", "li"]):
        text = tag.get_text(separator=" ", strip=True)

        # ── Headings set context ───────────────────────────────────────────
        if tag.name in ("h1", "h2", "h3", "h4"):
            sid, sname = _detect_stream(text)
            if sid:
                current_stream_id = sid
                current_stream_name = sname
                exercise_num = 0
                continue

            date = _parse_date(text)
            if date:
                current_date = date
                exercise_num = 0
                continue

        # ── Paragraphs and list items carry draw data ──────────────────────
        elif tag.name in ("p", "li") and current_date:
            invitations = _parse_invitations(text)
            score = _parse_score(text)

            # NOC code lines look like "72310 Carpenters"
            noc_match = re.match(r"^(\d{4,5})\s+(.+)$", _normalize(text).strip())

            if invitations is not None or score is not None:
                # Fill an incomplete entry only for the specific missing field —
                # don't overwrite an existing value (each score tier is its own exercise).
                last = next(
                    (d for d in reversed(draws)
                     if d["draw_date"] == current_date
                     and d["stream_id"] == current_stream_id),
                    None,
                )
                can_merge = last is not None and (
                    (invitations is not None and last["num_invitations"] is None)
                    or (score is not None and last["min_score"] is None)
                )
                if can_merge:
                    if invitations is not None and last["num_invitations"] is None:
                        last["num_invitations"] = invitations
                    if score is not None and last["min_score"] is None:
                        last["min_score"] = score
                else:
                    exercise_num += 1
                    draws.append({
                        "draw_date": current_date,
                        "stream_id": current_stream_id,
                        "stream_name": current_stream_name,
                        "exercise_num": exercise_num,
                        "num_invitations": invitations,
                        "min_score": score,
                        "noc_codes": [],
                    })

            elif noc_match and draws:
                target = next(
                    (d for d in reversed(draws) if d["draw_date"] == current_date),
                    None,
                )
                if target:
                    existing = {c["code"] for c in target["noc_codes"]}
                    code = noc_match.group(1)
                    if code not in existing:
                        target["noc_codes"].append({
                            "code": code,
                            "title": noc_match.group(2),
                        })

    return draws


def scrape(year: int = 2026) -> list[dict]:
    """Fetch and parse all draw results for a given year."""
    html = fetch_html(year)
    soup = BeautifulSoup(html, "lxml")
    return _parse_draws_from_soup(soup)


if __name__ == "__main__":
    import json
    results = scrape(2026)
    print(f"Found {len(results)} draw records\n")
    for d in results:
        noc_codes = [c["code"] for c in d["noc_codes"]]
        print(
            f"{d['draw_date']}  stream={d['stream_id']}  ex={d['exercise_num']}"
            f"  invitations={d['num_invitations']}  score={d['min_score']}"
            f"  nocs={len(d['noc_codes'])}"
        )
        if "72310" in noc_codes or "7271" in noc_codes:
            print("  ** CARPENTER DRAW **")
