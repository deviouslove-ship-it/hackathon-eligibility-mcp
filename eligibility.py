"""Core eligibility-checking logic for the Hackathon Eligibility MCP server.

Design principle: never guess. Every verdict is backed by quoted evidence
from the rules text the caller supplied. When the rules do not say enough,
the verdict is "unverified" and the missing pieces are listed explicitly.
Pure standard library, deterministic, no network calls in this module.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

VN_TZ = timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")

# Canonical country name -> aliases found in real rules pages.
COUNTRY_ALIASES = {
    "Vietnam": ["vietnam", "viet nam", "việt nam", "viet-nam"],
    "United States": ["united states", "usa", "u.s.a.", "u.s.", "united states of america"],
    "Canada": ["canada"],
    "United Kingdom": ["united kingdom", "uk", "u.k.", "great britain"],
    "Germany": ["germany"],
    "France": ["france"],
    "India": ["india"],
    "China": ["china"],
    "Russia": ["russia", "russian federation"],
    "Iran": ["iran"],
    "North Korea": ["north korea"],
    "Cuba": ["cuba"],
    "Syria": ["syria"],
    "Belarus": ["belarus"],
    "Myanmar": ["myanmar", "burma"],
    "Japan": ["japan"],
    "South Korea": ["south korea", "korea"],
    "Australia": ["australia"],
    "Brazil": ["brazil"],
    "Indonesia": ["indonesia"],
    "Philippines": ["philippines"],
    "Thailand": ["thailand"],
    "Singapore": ["singapore"],
    "Malaysia": ["malaysia"],
    "Spain": ["spain"],
    "Italy": ["italy"],
    "Netherlands": ["netherlands"],
    "Poland": ["poland"],
    "Ukraine": ["ukraine"],
    "Turkey": ["turkey", "türkiye"],
    "Mexico": ["mexico"],
    "Argentina": ["argentina"],
    "Nigeria": ["nigeria"],
    "Pakistan": ["pakistan"],
    "Bangladesh": ["bangladesh"],
    "Egypt": ["egypt"],
    "South Africa": ["south africa"],
    "Kenya": ["kenya"],
    "Israel": ["israel"],
    "United Arab Emirates": ["united arab emirates", "uae"],
    "Saudi Arabia": ["saudi arabia"],
    "New Zealand": ["new zealand"],
    "Ireland": ["ireland"],
    "Sweden": ["sweden"],
    "Norway": ["norway"],
    "Denmark": ["denmark"],
    "Finland": ["finland"],
    "Switzerland": ["switzerland"],
    "Austria": ["austria"],
    "Belgium": ["belgium"],
    "Portugal": ["portugal"],
    "Greece": ["greece"],
    "Czech Republic": ["czech republic", "czechia"],
    "Romania": ["romania"],
    "Hungary": ["hungary"],
    "Chile": ["chile"],
    "Colombia": ["colombia"],
    "Peru": ["peru"],
    "Venezuela": ["venezuela"],
    "Iraq": ["iraq"],
    "Afghanistan": ["afghanistan"],
    "Sudan": ["sudan"],
    "Somalia": ["somalia"],
    "Yemen": ["yemen"],
    "Libya": ["libya"],
    "Zimbabwe": ["zimbabwe"],
    "Cambodia": ["cambodia"],
    "Laos": ["laos"],
    "Nepal": ["nepal"],
    "Sri Lanka": ["sri lanka"],
    "Taiwan": ["taiwan"],
    "Hong Kong": ["hong kong"],
}

_ALIAS_TO_CANONICAL = {}
for _canon, _aliases in COUNTRY_ALIASES.items():
    _ALIAS_TO_CANONICAL[_canon.lower()] = _canon
    for _a in _aliases:
        _ALIAS_TO_CANONICAL[_a] = _canon


def canonical_country(name: str) -> str | None:
    return _ALIAS_TO_CANONICAL.get(name.strip().lower())


def _sentences(text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])", flat)
    return [p.strip() for p in parts if p.strip()]


def _countries_in(fragment: str) -> list[str]:
    low = " " + fragment.lower() + " "
    found = []
    for alias, canon in sorted(_ALIAS_TO_CANONICAL.items(), key=lambda kv: -len(kv[0])):
        pattern = r"(?<![a-z])" + re.escape(alias) + r"(?![a-z])"
        if re.search(pattern, low) and canon not in found:
            found.append(canon)
    return found


EXCLUSION_CUES = [
    r"not (?:open|available|eligible) (?:to|for)",
    r"excluded countr",
    r"ineligible countr",
    r"residents? of (?:the following|these) (?:countries|territories) (?:are|is) not",
    r"citizens? (?:or|and) residents? of .{0,80} (?:are|is) not eligible",
    r"void in",
    r"not eligible to (?:enter|participate)",
    r"excluded from (?:participation|entry|the (?:contest|hackathon|competition))",
    r"may not (?:enter|participate)",
    r"prohibited (?:in|for residents)",
]

ONLY_CUES = [
    r"open only to",
    r"only open to",
    r"eligible (?:countries|territories)(?: are| include|:)",
    r"residents? of (?:the following|these) (?:countries|territories) (?:are|is) eligible",
    r"limited to (?:legal )?residents? of",
    r"must be (?:a )?(?:legal )?residents? of",
    r"open to (?:legal )?residents? of",
]

GLOBAL_CUES = [
    r"open (?:to (?:participants|anyone|individuals) )?(?:worldwide|globally|internationally)",
    r"participants? from (?:all|any) countr",
    r"anywhere in the world",
    r"global (?:hackathon|competition|contest)",
    r"open to (?:anyone|all)(?:,| )",
    r"worldwide",
]


def _match_cues(sentence: str, cues: list[str]) -> bool:
    low = sentence.lower()
    return any(re.search(cue, low) for cue in cues)


def analyze_country_rules(text: str) -> dict:
    """Extract excluded / allowed-only / global signals with evidence quotes."""
    excluded: list[str] = []
    allowed_only: list[str] = []
    evidence: list[dict] = []
    is_global = False

    for sentence in _sentences(text):
        countries = _countries_in(sentence)
        if countries and _match_cues(sentence, EXCLUSION_CUES):
            for c in countries:
                if c not in excluded:
                    excluded.append(c)
            evidence.append({"kind": "excluded_countries", "quote": sentence})
        elif countries and _match_cues(sentence, ONLY_CUES):
            for c in countries:
                if c not in allowed_only:
                    allowed_only.append(c)
            evidence.append({"kind": "allowed_countries_only", "quote": sentence})
        elif _match_cues(sentence, GLOBAL_CUES) and not _match_cues(sentence, EXCLUSION_CUES):
            is_global = True
            evidence.append({"kind": "global", "quote": sentence})

    return {
        "excluded_countries": excluded,
        "allowed_countries_only": allowed_only,
        "is_global": is_global,
        "evidence": evidence,
    }


def list_excluded_countries(text: str) -> dict:
    analysis = analyze_country_rules(text)
    return {
        "excluded_countries": analysis["excluded_countries"],
        "allowed_countries_only": analysis["allowed_countries_only"],
        "is_global": analysis["is_global"],
        "evidence": analysis["evidence"],
        "note": (
            "Empty lists mean the supplied rules text does not name excluded "
            "or allowed-only countries; that is unverified, not proof of eligibility."
        ),
    }


STUDENT_CUES = [
    r"students? only",
    r"must be (?:a |an )?(?:currently )?enrolled student",
    r"must be (?:a )?student",
    r"open (?:only )?to students",
    r"student status (?:is )?required",
    r"enrolled (?:in|at) (?:a |an )?(?:university|college|school|accredited)",
    r"verify (?:your )?student",
]

AGE_RE = re.compile(
    r"(?:at least|minimum(?: age)?(?: of)?|aged?|must be|over|older than)\s+(\d{1,2})\s*(?:years?\s*(?:old|of age)|\+)?"
    r"|(\d{1,2})\s*(?:years?\s*(?:old|of age)\s*(?:or older|or above|\+)|\+)"
    r"|age of majority",
    re.IGNORECASE,
)


def extract_deadlines(text: str) -> dict:
    """Find deadline-like datetimes and convert them to Asia/Ho_Chi_Minh."""
    tz_offsets = {
        "UTC": 0, "GMT": 0, "Z": 0,
        "EST": -5, "EDT": -4, "ET": -5,
        "CST": -6, "CDT": -5, "CT": -6,
        "MST": -7, "MDT": -6, "MT": -7,
        "PST": -8, "PDT": -7, "PT": -8,
        "CET": 1, "CEST": 2, "BST": 1,
        "IST": 5.5, "SGT": 8, "JST": 9, "KST": 9,
        "ICT": 7, "VN": 7, "VNT": 7,
    }
    months = {m: i + 1 for i, m in enumerate(
        ["january", "february", "march", "april", "may", "june", "july",
         "august", "september", "october", "november", "december"])}
    months.update({m[:3]: i for m, i in list(months.items())})

    results = []
    seen = set()

    # ISO-like: 2026-12-13T15:00:00Z / 2026-12-13 15:00 UTC / 2026-12-13
    iso_re = re.compile(
        r"(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{1,2}):(\d{2})(?::(\d{2}))?\s*"
        r"(Z|[+-]\d{2}:?\d{2}|UTC|GMT|EST|EDT|ET|CST|CDT|CT|MST|MDT|MT|PST|PDT|PT|CET|CEST|BST|IST|SGT|JST|KST|ICT)?)?",
        re.IGNORECASE,
    )
    # Long form: December 13, 2026 at 3:00 PM UTC / 13 December 2026, 15:00 UTC
    long_re = re.compile(
        r"(?:(january|february|march|april|may|june|july|august|september|october|november|december|"
        r"jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})"
        r"|(\d{1,2})(?:st|nd|rd|th)?\s+(january|february|march|april|may|june|july|august|september|"
        r"october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|oct|nov|dec)\s+(\d{4}))"
        r"(?:\s*(?:at|,)?\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*"
        r"(UTC|GMT|EST|EDT|ET|CST|CDT|CT|MST|MDT|MT|PST|PDT|PT|CET|CEST|BST|IST|SGT|JST|KST|ICT)?)?",
        re.IGNORECASE,
    )

    def add(year, month, day, hour, minute, tz_name, quote):
        tz_assumed = tz_name is None
        if tz_name and re.fullmatch(r"[+-]\d{2}:?\d{2}", tz_name):
            sign = 1 if tz_name[0] == "+" else -1
            digits = tz_name[1:].replace(":", "")
            offset = sign * (int(digits[:2]) + int(digits[2:]) / 60)
        else:
            offset = tz_offsets.get((tz_name or "UTC").upper(), 0)
        try:
            dt = datetime(year, month, day, hour or 0, minute or 0,
                          tzinfo=timezone(timedelta(hours=offset)))
        except ValueError:
            return
        key = dt.isoformat()
        if key in seen:
            return
        seen.add(key)
        results.append({
            "deadline_original": dt.isoformat(),
            "deadline_vn": dt.astimezone(VN_TZ).isoformat(),
            "timezone_assumed_utc": tz_assumed,
            "quote": quote.strip(),
        })

    for sentence in _sentences(text):
        low = sentence.lower()
        is_deadline_ctx = any(k in low for k in
                              ("deadline", "submit", "submission", "closes", "ends",
                               "due", "by ", "before", "until"))
        for m in iso_re.finditer(sentence):
            if not is_deadline_ctx and m.group(4) is None:
                continue
            add(int(m.group(1)), int(m.group(2)), int(m.group(3)),
                int(m.group(4)) if m.group(4) else None,
                int(m.group(5)) if m.group(5) else None,
                m.group(7), sentence)
        for m in long_re.finditer(sentence):
            if not is_deadline_ctx:
                continue
            if m.group(1):
                month, day, year = months[m.group(1).lower()], int(m.group(2)), int(m.group(3))
            else:
                day, month, year = int(m.group(4)), months[m.group(5).lower()], int(m.group(6))
            hour = int(m.group(7)) if m.group(7) else None
            if hour is not None and m.group(9):
                if m.group(9).lower() == "pm" and hour < 12:
                    hour += 12
                if m.group(9).lower() == "am" and hour == 12:
                    hour = 0
            add(year, month, day, hour,
                int(m.group(8)) if m.group(8) else None, m.group(10), sentence)

    results.sort(key=lambda r: r["deadline_vn"])
    return {
        "deadlines": results,
        "note": ("Times converted to Asia/Ho_Chi_Minh (UTC+7). "
                 "timezone_assumed_utc=true means the rules text named no timezone; "
                 "verify against the official page before relying on it."),
    }


def check_eligibility(rules_text: str, profile: dict, source_url: str | None = None) -> dict:
    """profile: {country_of_residence, age (optional), is_student (bool)}."""
    reasons: list[str] = []
    evidence: list[dict] = []
    missing: list[str] = []
    hard_fail = False

    country_raw = (profile or {}).get("country_of_residence", "")
    country = canonical_country(country_raw) if country_raw else None
    if not country_raw:
        missing.append("profile.country_of_residence")
    elif country is None:
        missing.append(f"unrecognized country name: {country_raw!r}")

    analysis = analyze_country_rules(rules_text)
    evidence.extend(analysis["evidence"])

    if country:
        if country in analysis["excluded_countries"]:
            hard_fail = True
            reasons.append(f"{country} is named in the rules' excluded-country list.")
        elif analysis["allowed_countries_only"]:
            if country in analysis["allowed_countries_only"]:
                reasons.append(f"{country} is in the rules' allowed-country list.")
            else:
                hard_fail = True
                reasons.append(
                    f"Rules limit entry to {', '.join(analysis['allowed_countries_only'])}; "
                    f"{country} is not listed.")
        elif analysis["is_global"]:
            reasons.append("Rules describe the event as open worldwide/globally and do not "
                           f"name {country} as excluded.")
        else:
            missing.append("country eligibility (rules text names neither excluded nor "
                           "allowed countries, nor worldwide entry)")

    is_student = (profile or {}).get("is_student")
    for sentence in _sentences(rules_text):
        if _match_cues(sentence, STUDENT_CUES):
            evidence.append({"kind": "student_requirement", "quote": sentence})
            if is_student is False:
                hard_fail = True
                reasons.append("Rules require student status; profile is not a student.")
            elif is_student is True:
                reasons.append("Rules require student status; profile is a student.")
            else:
                missing.append("profile.is_student (rules require student status)")
            break

    age = (profile or {}).get("age")
    for sentence in _sentences(rules_text):
        m = AGE_RE.search(sentence)
        if m:
            min_age = next((int(g) for g in m.groups() if g), 18)
            evidence.append({"kind": "age_requirement", "quote": sentence})
            if age is None:
                missing.append(f"profile.age (rules require age >= {min_age})")
            elif age < min_age:
                hard_fail = True
                reasons.append(f"Rules require age >= {min_age}; profile age is {age}.")
            else:
                reasons.append(f"Age requirement (>= {min_age}) is met.")
            break

    deadlines = extract_deadlines(rules_text)["deadlines"]
    deadline_vn = deadlines[0]["deadline_vn"] if deadlines else None
    if not deadlines:
        missing.append("submission deadline (not found in supplied rules text)")

    if hard_fail:
        verdict = "ineligible"
    elif missing:
        verdict = "unverified"
    else:
        verdict = "eligible"

    for item in evidence:
        if source_url:
            item["source_url"] = source_url

    return {
        "verdict": verdict,
        "reasons": reasons,
        "evidence": evidence,
        "deadline_vn": deadline_vn,
        "missing_info": missing,
        "disclaimer": ("Verdict is based only on the rules text supplied to this tool. "
                       "Always confirm on the official rules page before investing build time."),
    }
