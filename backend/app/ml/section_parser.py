import re
from dataclasses import dataclass

SECTION_ALIASES: dict[str, tuple[str, ...]] = {
    "summary": (
        "summary",
        "professional summary",
        "career summary",
        "profile",
        "objective",
        "career objective",
        "about",
        "about me",
    ),
    "skills": (
        "skills",
        "technical skills",
        "core skills",
        "core competencies",
        "competencies",
        "technologies",
        "tech stack",
        "tools and technologies",
        "tools & technologies",
        "technical stack",
    ),
    "projects": (
        "projects",
        "academic projects",
        "personal projects",
        "key projects",
        "selected projects",
        "major projects",
        "technical projects",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "internship",
        "internships",
        "internship experience",
        "employment",
        "employment history",
        "industrial training",
    ),
    "education": (
        "education",
        "academic background",
        "academics",
        "academic details",
        "qualifications",
        "educational qualifications",
    ),
    "certifications": (
        "certifications",
        "certificates",
        "certifications and achievements",
        "certifications & achievements",
        "achievements",
        "awards",
        "awards and achievements",
        "awards & achievements",
        "honors",
        "honours",
        "publications",
        "licenses and certifications",
        "licenses & certifications",
    ),
    "other": (
        "activities",
        "extracurricular",
        "extracurricular activities",
        "co-curricular activities",
        "interests",
        "hobbies",
        "languages",
        "references",
        "declaration",
        "volunteer",
        "volunteering",
        "positions of responsibility",
    ),
}

CORE_SECTIONS: tuple[str, ...] = ("skills", "projects", "experience", "education")
ALL_TRACKED_SECTIONS: tuple[str, ...] = (
    "summary",
    "skills",
    "projects",
    "experience",
    "education",
    "certifications",
)

_HEADING_LOOKUP: dict[str, str] = {
    alias: canonical
    for canonical, aliases in SECTION_ALIASES.items()
    for alias in aliases
}

# Inline "Header: content" switches allowed even when inside projects/experience/education.
_STRICT_INLINE_HEADINGS: frozenset[str] = frozenset(
    {
        "technical skills",
        "core skills",
        "core competencies",
        "projects",
        "academic projects",
        "personal projects",
        "key projects",
        "selected projects",
        "major projects",
        "technical projects",
        "work experience",
        "professional experience",
        "internship experience",
        "employment history",
        "education",
        "academic background",
        "educational qualifications",
        "certifications",
        "certifications and achievements",
        "certifications & achievements",
        "licenses and certifications",
        "licenses & certifications",
    }
)
_GUARDED_SECTIONS: frozenset[str] = frozenset({"projects", "experience", "education"})

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_CANDIDATE_RE = re.compile(r"(?:\+?\d[\d\s().-]{7,18}\d)")
_YEAR_RANGE_RE = re.compile(r"^(?:19|20)\d{2}\s*[-\u2013\u2014]\s*(?:19|20)\d{2}$")

_TECH_LINK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "github",
        re.compile(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_.-]+", re.IGNORECASE),
    ),
    (
        "linkedin",
        re.compile(
            r"(?:https?://)?(?:www\.)?linkedin\.com/(?:in|pub)/[A-Za-z0-9_.-]+",
            re.IGNORECASE,
        ),
    ),
    (
        "gitlab",
        re.compile(r"(?:https?://)?(?:www\.)?gitlab\.com/[A-Za-z0-9_.-]+", re.IGNORECASE),
    ),
    (
        "leetcode",
        re.compile(
            r"(?:https?://)?(?:www\.)?leetcode\.com/(?:u/)?[A-Za-z0-9_.-]+",
            re.IGNORECASE,
        ),
    ),
    (
        "codeforces",
        re.compile(
            r"(?:https?://)?(?:www\.)?codeforces\.com/profile/[A-Za-z0-9_.-]+",
            re.IGNORECASE,
        ),
    ),
    (
        "kaggle",
        re.compile(r"(?:https?://)?(?:www\.)?kaggle\.com/[A-Za-z0-9_.-]+", re.IGNORECASE),
    ),
    (
        "hackerrank",
        re.compile(
            r"(?:https?://)?(?:www\.)?hackerrank\.com/[A-Za-z0-9_.-]+",
            re.IGNORECASE,
        ),
    ),
)
_GENERIC_URL_RE = re.compile(r"https?://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/[^\s]*)?", re.IGNORECASE)

_BULLET_LINE_RE = re.compile(r"^\s*(?:[•●◦▪]|[-*]\s+\S|\d+[.)]\s+[A-Za-z])")
_PROJECT_NUMBERED_RE = re.compile(r"^\s*(?:\d+[.)]|project\s*\d*\s*[:\-])\s+\S", re.IGNORECASE)

ACTION_VERBS: tuple[str, ...] = (
    "architected",
    "automated",
    "built",
    "collaborated",
    "configured",
    "containerized",
    "created",
    "debugged",
    "delivered",
    "deployed",
    "designed",
    "developed",
    "documented",
    "engineered",
    "enhanced",
    "evaluated",
    "executed",
    "implemented",
    "improved",
    "integrated",
    "launched",
    "led",
    "maintained",
    "migrated",
    "modeled",
    "monitored",
    "optimized",
    "orchestrated",
    "parsed",
    "refactored",
    "reduced",
    "resolved",
    "scaled",
    "secured",
    "streamlined",
    "tested",
    "trained",
    "validated",
)
_ACTION_VERB_RE = re.compile(r"\b(" + "|".join(ACTION_VERBS) + r")\b", re.IGNORECASE)

_ENGINEERING_DEPTH_TERMS: tuple[str, ...] = (
    "api",
    "rest",
    "fastapi",
    "graphql",
    "database",
    "postgresql",
    "mysql",
    "mongodb",
    "redis",
    "docker",
    "kubernetes",
    "ci/cd",
    "pytest",
    "unit test",
    "integration test",
    "authentication",
    "jwt",
    "oauth",
    "deploy",
    "deployed",
    "pipeline",
    "accuracy",
    "latency",
    "throughput",
    "github.com",
)
_PROJECT_DEPTH_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(t) for t in _ENGINEERING_DEPTH_TERMS) + r")\b",
    re.IGNORECASE,
)

_EXPERIENCE_ROLE_RE = re.compile(
    r"\b(?:intern|internship|engineer|developer|analyst|scientist|associate|"
    r"trainee|consultant|fellow|researcher|architect|lead|programmer)\b",
    re.IGNORECASE,
)
_EXPERIENCE_PROSE_STARTER_RE = re.compile(
    r"^(?:i|we|my|our|worked|working|collaborated|assisted|helped|contributed|"
    r"participated|handled|managed|coordinated|supported|responsible|using|"
    r"built|developed|implemented|designed|engineered|architected|optimized|"
    r"deployed|tested|created|automated|reduced|improved|integrated)\b",
    re.IGNORECASE,
)
_DATE_RANGE_OR_MONTH_RE = re.compile(
    r"(?:\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+(?:19|20)\d{2}\b|"
    r"\b(?:19|20)\d{2}\s*[-\u2013\u2014to]+\s*(?:(?:19|20)\d{2}|present|current|ongoing)\b|"
    r"\b\d{2}/(?:19|20)\d{2}\b)",
    re.IGNORECASE,
)

_EDU_DEGREE_RE = re.compile(
    r"\b(?:b\.?\s*tech|b\.?\s*e|m\.?\s*tech|mscit|m\.?\s*sc|b\.?\s*sc|mca|bca|"
    r"bachelor|master|diploma|ph\.?\s*d|university|institute|college)\b",
    re.IGNORECASE,
)
_EDU_DATE_RE = re.compile(r"\b(?:19|20)\d{2}\b|\b(?:present|expected|pursuing)\b", re.IGNORECASE)
_EDU_SCORE_RE = re.compile(
    r"(?:\b(?:cgpa|sgpa|gpa)\s*[:\-]?\s*\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?|"
    r"\b\d{2}(?:\.\d+)?\s*%)",
    re.IGNORECASE,
)

_CERT_KEYWORD_RE = re.compile(
    r"\b(?:certified|certification|certificate|aws|google|microsoft|azure|coursera|"
    r"nptel|oracle|udemy|edx|hackathon|icpc|leetcode|codeforces|codechef|kaggle|"
    r"ieee|springer|published|winner|finalist|rank|scholarship)\b",
    re.IGNORECASE,
)

# Conservative scrubbing patterns so URLs, dates, phones, versions, and exam grades
# are never treated as impact metrics.
_SCRUB_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_SCRUB_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SCRUB_DATE_RE = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-](?:19|20)?\d{2}|(?:19|20)\d{2}[/-]\d{1,2}(?:[/-]\d{1,2})?|"
    r"(?:19|20)\d{2}\s*[-\u2013\u2014]\s*(?:(?:19|20)\d{2}|present|current))\b",
    re.IGNORECASE,
)
_SCRUB_VERSION_RE = re.compile(
    r"\bv\d+(?:\.\d+)+|\b(?:python|node|angular|react|django|"
    r"fastapi|postgresql|java|docker)\s+\d+(?:\.\d+)*\b",
    re.IGNORECASE,
)
_SCRUB_EXAM_PERCENT_RE = re.compile(
    r"\b(?:10th|12th|ssc|hsc|class\s*(?:x|xii|10|12)|board|cgpa|gpa|sgpa)\b"
    r"[^;\n]{0,25}\b\d{1,3}(?:\.\d+)?\s*%",
    re.IGNORECASE,
)

_METRIC_PERCENT_RE = re.compile(r"(?<![.\d])\b(?:[1-9]\d{0,2}(?:\.\d+)?)\s*%")
_METRIC_MULTIPLIER_RE = re.compile(r"(?<![A-Za-z0-9.])\b(?:[1-9]\d*(?:\.\d+)?)\s*x\b")
_METRIC_LATENCY_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:ms|msec|seconds?|secs?|minutes?|mins?|rps|qps|tps|fps|"
    r"requests?/s(?:ec)?)\b",
    re.IGNORECASE,
)
_METRIC_SCALE_RE = re.compile(
    r"\b\d+(?:,\d{3})*(?:\.\d+)?\s*(?:k|m)?\+?\s+"
    r"(?:users?|students?|customers?|clients?|requests?|queries?|records?|rows?|"
    r"transactions?|endpoints?|apis?|tests?|test\s+cases?|participants?|teams?|"
    r"downloads?|stars?|bugs?|issues?|repos?|repositories?|models?|pages?)\b",
    re.IGNORECASE,
)
_METRIC_CURRENCY_RE = re.compile(
    r"(?:USD|\$|INR|Rs\.?)\s*\d+(?:,\d{3})*(?:\.\d+)?\s*(?:k|m|l|cr)?\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedResume:
    """Deterministic structural and signal analysis extracted from plain resume text."""

    sections: dict[str, list[str]]
    detected_sections: tuple[str, ...]
    missing_sections: tuple[str, ...]
    word_count: int
    bullet_count: int
    has_email: bool
    has_phone: bool
    technical_link_types: tuple[str, ...]
    has_technical_links: bool
    action_verbs: tuple[str, ...]
    action_verb_count: int
    quantified_metrics: tuple[str, ...]
    quantified_metric_count: int
    project_entry_count: int
    project_depth_cues: tuple[str, ...]
    experience_entry_count: int
    experience_action_verbs: tuple[str, ...]
    experience_metric_count: int
    education_has_degree_or_institution: bool
    education_has_dates: bool
    education_has_academic_score: bool
    certification_entry_count: int


def _normalize_heading_label(raw: str) -> str:
    cleaned = raw.strip(" \t:-=*•●◦▪|_~")
    return re.sub(r"\s+", " ", cleaned).lower()


def _detect_heading(line: str, current_section: str = "header") -> tuple[str | None, str | None]:
    """Return `(canonical_section, remainder_text)` if `line` opens a known section."""
    stripped = line.strip()
    if not stripped or len(stripped) > 80:
        return None, None

    # Standalone section header (reject terminal period prose sentences).
    if not stripped.endswith("."):
        normalized = _normalize_heading_label(stripped)
        if normalized in _HEADING_LOOKUP:
            return _HEADING_LOOKUP[normalized], None

    # Inline section header such as "Technical Skills: Python, FastAPI".
    if ":" in stripped:
        prefix, remainder = stripped.split(":", 1)
        normalized_prefix = _normalize_heading_label(prefix)
        if normalized_prefix in _HEADING_LOOKUP and remainder.strip():
            if (
                current_section in _GUARDED_SECTIONS
                and normalized_prefix not in _STRICT_INLINE_HEADINGS
            ):
                return None, None
            return _HEADING_LOOKUP[normalized_prefix], remainder.strip()

    return None, None


def _detect_phone(text: str) -> bool:
    for match in _PHONE_CANDIDATE_RE.finditer(text):
        candidate = match.group(0).strip()
        if _YEAR_RANGE_RE.match(candidate):
            continue
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 15:
            return True
    return False


def _detect_technical_links(text: str) -> tuple[str, ...]:
    found: list[str] = []
    matched_spans: list[tuple[int, int]] = []
    for label, pattern in _TECH_LINK_PATTERNS:
        m = pattern.search(text)
        if m:
            found.append(label)
            matched_spans.append(m.span())

    for m in _GENERIC_URL_RE.finditer(text):
        start, end = m.span()
        overlaps = any(not (end <= s or start >= e) for s, e in matched_spans)
        if not overlaps and "portfolio" not in found:
            found.append("portfolio")

    return tuple(found)


def _extract_quantified_metrics(lines: list[str]) -> list[str]:
    metrics: list[str] = []
    for line in lines:
        scrubbed = _SCRUB_URL_RE.sub(" ", line)
        scrubbed = _SCRUB_EMAIL_RE.sub(" ", scrubbed)
        scrubbed = _SCRUB_DATE_RE.sub(" ", scrubbed)
        scrubbed = _SCRUB_VERSION_RE.sub(" ", scrubbed)
        scrubbed = _SCRUB_EXAM_PERCENT_RE.sub(" ", scrubbed)

        for pattern in (
            _METRIC_PERCENT_RE,
            _METRIC_MULTIPLIER_RE,
            _METRIC_LATENCY_RE,
            _METRIC_SCALE_RE,
            _METRIC_CURRENCY_RE,
        ):
            for m in pattern.finditer(scrubbed):
                value = re.sub(r"\s+", " ", m.group(0).strip())
                if value and value not in metrics:
                    metrics.append(value)
    return metrics


def _count_project_entries(project_lines: list[str]) -> int:
    """Conservatively count distinct projects inside the Projects section."""
    non_empty = [line.strip() for line in project_lines if line.strip()]
    if not non_empty:
        return 0

    numbered = sum(1 for line in non_empty if _PROJECT_NUMBERED_RE.match(line))
    if numbered >= 1:
        return numbered

    title_lines = 0
    for idx, line in enumerate(non_empty):
        is_bullet = bool(_BULLET_LINE_RE.match(line))
        if is_bullet:
            continue
        has_separator = any(sep in line for sep in ("|", "\u2014", " - ", "github.com", "http"))
        followed_by_bullet = idx + 1 < len(non_empty) and bool(
            _BULLET_LINE_RE.match(non_empty[idx + 1])
        )
        short_header_like = 3 <= len(line) <= 110 and not line.endswith(",") and line[0].isupper()
        if (has_separator or followed_by_bullet) and short_header_like:
            title_lines += 1

    if title_lines >= 1:
        return title_lines

    # Fallback: count blank-line separated blocks or substantive top-level bullets.
    blocks = 0
    in_block = False
    for line in project_lines:
        if line.strip():
            if not in_block:
                blocks += 1
                in_block = True
        else:
            in_block = False
    if blocks >= 2:
        return blocks

    substantive_bullets = sum(
        1 for line in non_empty if _BULLET_LINE_RE.match(line) and len(line) >= 35
    )
    if substantive_bullets >= 1:
        return min(substantive_bullets, 3) if blocks == 1 and substantive_bullets <= 3 else 1

    return 1 if len(" ".join(non_empty).split()) >= 12 else 0


def _is_likely_role_header(line: str) -> bool:
    """Distinguish concise role/title headers from descriptive experience prose."""
    if _BULLET_LINE_RE.match(line):
        return False
    if not _EXPERIENCE_ROLE_RE.search(line):
        return False
    if not (3 <= len(line) <= 90) or len(line.split()) > 10:
        return False
    if line.endswith((".", ";", "!", ",")):
        return False
    if not line[0].isupper():
        return False
    if _EXPERIENCE_PROSE_STARTER_RE.match(line):
        return False
    return True


def _count_experience_entries(exp_lines: list[str]) -> int:
    """Conservatively estimate distinct work/internship role entries."""
    non_empty = [line.strip() for line in exp_lines if line.strip()]
    if not non_empty:
        return 0

    date_hits = 0
    role_headers = 0
    for line in non_empty:
        has_date = bool(_DATE_RANGE_OR_MONTH_RE.search(line))
        is_bullet = bool(_BULLET_LINE_RE.match(line))
        if has_date and not is_bullet:
            date_hits += 1
        elif _is_likely_role_header(line):
            role_headers += 1

    # Prefer reliable date-based entries when present so prose cannot inflate counts.
    if date_hits >= 1:
        return date_hits
    if role_headers >= 1:
        return role_headers

    return 1 if len(" ".join(non_empty).split()) >= 15 else 0


def _count_certification_entries(cert_lines: list[str]) -> int:
    non_empty = [line.strip() for line in cert_lines if line.strip()]
    if not non_empty:
        return 0

    bullet_entries = [line for line in non_empty if _BULLET_LINE_RE.match(line) and len(line) >= 8]
    if bullet_entries:
        return len(bullet_entries)

    line_entries = [
        line
        for line in non_empty
        if len(line) >= 8 and (_CERT_KEYWORD_RE.search(line) or len(line.split()) >= 3)
    ]
    return len(line_entries)


def parse_resume_sections(text: str) -> ParsedResume:
    """Deterministically segment extracted resume text and collect structural signals."""
    sections: dict[str, list[str]] = {
        "header": [],
        "summary": [],
        "skills": [],
        "projects": [],
        "experience": [],
        "education": [],
        "certifications": [],
        "other": [],
    }
    detected_sections_set: set[str] = set()
    current_section = "header"

    for raw_line in text.splitlines():
        heading, remainder = _detect_heading(raw_line, current_section)
        if heading is not None:
            current_section = heading
            if heading in ALL_TRACKED_SECTIONS:
                detected_sections_set.add(heading)
            if remainder:
                sections[current_section].append(remainder)
            continue
        sections[current_section].append(raw_line)

    detected_sections = tuple(s for s in ALL_TRACKED_SECTIONS if s in detected_sections_set)
    missing_sections = tuple(
        s for s in ("skills", "projects", "experience", "education", "certifications")
        if s not in detected_sections_set
    )

    words = text.split()
    word_count = len(words)
    all_lines = text.splitlines()
    bullet_count = sum(1 for line in all_lines if _BULLET_LINE_RE.match(line))

    has_email = bool(_EMAIL_RE.search(text))
    has_phone = _detect_phone(text)
    technical_link_types = _detect_technical_links(text)
    has_technical_links = len(technical_link_types) > 0

    # Collect action verbs across content lines (excluding header/education/skills metadata).
    # Only fall back to raw full text if the resume has no detected section headings at all.
    verb_scan_lines = (
        sections["summary"]
        + sections["projects"]
        + sections["experience"]
        + sections["certifications"]
        + sections["other"]
        + [line for line in sections["header"] if _BULLET_LINE_RE.match(line)]
    )
    verb_scan_text = "\n".join(verb_scan_lines) if detected_sections_set else text
    action_verbs_found = sorted(
        {m.group(1).lower() for m in _ACTION_VERB_RE.finditer(verb_scan_text)}
    )

    # Exclude education lines and non-bullet header lines so grades/phones/dates
    # do not count as impact metrics.
    metric_lines = (
        sections["projects"]
        + sections["experience"]
        + sections["summary"]
        + sections["certifications"]
        + sections["other"]
        + [line for line in sections["header"] if _BULLET_LINE_RE.match(line)]
    )
    quantified_metrics = tuple(_extract_quantified_metrics(metric_lines))

    # Projects signals
    proj_lines = sections["projects"]
    proj_text = "\n".join(proj_lines)
    has_proj = "projects" in detected_sections_set
    project_entry_count = _count_project_entries(proj_lines) if has_proj else 0
    project_metrics = _extract_quantified_metrics(proj_lines) if has_proj else []
    project_depth_terms = (
        sorted({m.group(0).lower() for m in _PROJECT_DEPTH_RE.finditer(proj_text)})
        if has_proj
        else []
    )
    project_depth_cues = tuple(
        project_metrics + [t for t in project_depth_terms if t not in project_metrics]
    )

    # Experience signals
    exp_lines = sections["experience"]
    exp_text = "\n".join(exp_lines)
    has_exp = "experience" in detected_sections_set
    experience_entry_count = _count_experience_entries(exp_lines) if has_exp else 0
    experience_action_verbs = (
        tuple(sorted({m.group(1).lower() for m in _ACTION_VERB_RE.finditer(exp_text)}))
        if has_exp
        else ()
    )
    experience_metric_count = (
        len(_extract_quantified_metrics(exp_lines))
        if "experience" in detected_sections_set
        else 0
    )

    # Education signals
    edu_text = "\n".join(sections["education"]) if "education" in detected_sections_set else ""
    education_has_degree_or_institution = bool(_EDU_DEGREE_RE.search(edu_text))
    education_has_dates = bool(_EDU_DATE_RE.search(edu_text))
    education_has_academic_score = bool(_EDU_SCORE_RE.search(edu_text))

    # Certification signals
    cert_entry_count = (
        _count_certification_entries(sections["certifications"])
        if "certifications" in detected_sections_set
        else 0
    )

    return ParsedResume(
        sections=sections,
        detected_sections=detected_sections,
        missing_sections=missing_sections,
        word_count=word_count,
        bullet_count=bullet_count,
        has_email=has_email,
        has_phone=has_phone,
        technical_link_types=technical_link_types,
        has_technical_links=has_technical_links,
        action_verbs=tuple(action_verbs_found),
        action_verb_count=len(action_verbs_found),
        quantified_metrics=quantified_metrics,
        quantified_metric_count=len(quantified_metrics),
        project_entry_count=project_entry_count,
        project_depth_cues=project_depth_cues,
        experience_entry_count=experience_entry_count,
        experience_action_verbs=experience_action_verbs,
        experience_metric_count=experience_metric_count,
        education_has_degree_or_institution=education_has_degree_or_institution,
        education_has_dates=education_has_dates,
        education_has_academic_score=education_has_academic_score,
        certification_entry_count=cert_entry_count,
    )
