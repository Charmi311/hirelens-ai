import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from app.ml.registry import model_registry

TAXONOMY_PATH = Path(__file__).resolve().parent / "data" / "skill_taxonomy.json"
REGISTRY_KEY = "skill_extractor_v1"

ALLOWED_CATEGORIES = {
    "Programming Languages",
    "Frontend",
    "Backend",
    "Frameworks and Libraries",
    "Databases",
    "AI and Machine Learning",
    "Data Science",
    "Cloud and DevOps",
    "Developer Tools",
    "Core Computer Science",
}

_SECTION_SKILLS_RE = re.compile(
    r"^\s*(?:technical\s+skills?|core\s+skills?|skills?|technologies|"
    r"tech\s+stack|tools\s*(?:&|and)\s*technologies|competencies)\s*[:\-]?\s*$",
    re.IGNORECASE,
)
_SECTION_OTHER_RE = re.compile(
    r"^\s*(?:education|experience|work\s+experience|internships?|projects?|"
    r"certifications?|achievements?|awards?|publications?|summary|profile|"
    r"objective|languages|activities|references)\s*[:\-]?\s*$",
    re.IGNORECASE,
)
_INLINE_SKILL_HEADER_RE = re.compile(
    r"^\s*(?:technical\s+skills?|skills?|tech\s+stack|technologies)\s*[:\-]",
    re.IGNORECASE,
)

_LEFT_BOUNDARY = r"(?<![A-Za-z0-9_+#.])"
_RIGHT_BOUNDARY = r"(?![A-Za-z0-9_+#]|\.[A-Za-z0-9_])"

# Conservative guards for short/ambiguous tokens ("Go", "C", "R").
_GO_PROSE_AFTER_RE = (
    r"(?!\s+(?:to|through|into|for|with|on|back|forward|ahead|around|"
    r"about|over|under|by|out|up|down|from|at|live)\b)"
)
_SINGLE_CHAR_AFTER_RE = r"(?![.&-])"
_SINGLE_CHAR_BEFORE_RE = r"(?<!-)"


@dataclass(frozen=True)
class TaxonomyEntry:
    name: str
    normalized_name: str
    category: str
    aliases: tuple[str, ...]
    strict_terms: tuple[str, ...]


@dataclass(frozen=True)
class CompiledPatternRule:
    entry: TaxonomyEntry
    term_length: int
    is_strict: bool
    pattern: re.Pattern[str]


@dataclass(frozen=True)
class ExtractedSkillResult:
    name: str
    normalized_name: str
    category: str
    confidence_score: float
    match_method: str
    matched_terms: tuple[str, ...]
    explanation: str


def _compile_term_pattern(term: str, strict: bool) -> re.Pattern[str]:
    escaped = re.escape(term)
    prefix_guard = _SINGLE_CHAR_BEFORE_RE if (strict and len(term) == 1) else ""
    suffix_guard = ""
    if strict and len(term) == 1:
        suffix_guard = _SINGLE_CHAR_AFTER_RE
    elif strict and term == "Go":
        suffix_guard = _GO_PROSE_AFTER_RE
    pattern_str = f"{_LEFT_BOUNDARY}{prefix_guard}{escaped}{suffix_guard}{_RIGHT_BOUNDARY}"
    flags = 0 if strict else re.IGNORECASE
    return re.compile(pattern_str, flags)


def load_and_validate_taxonomy(path: Path = TAXONOMY_PATH) -> list[TaxonomyEntry]:
    """Load canonical skill taxonomy JSON and fail fast on duplicate or colliding definitions."""
    raw_items = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("Skill taxonomy must be a non-empty JSON list.")

    seen_names: set[str] = set()
    seen_normalized: set[str] = set()
    seen_surface_terms: dict[str, str] = {}
    entries: list[TaxonomyEntry] = []

    for item in raw_items:
        name = str(item["name"]).strip()
        normalized_name = str(item["normalized_name"]).strip().lower()
        category = str(item["category"]).strip()
        aliases = tuple(str(a).strip() for a in item.get("aliases", []) if str(a).strip())
        strict_terms = tuple(
            str(s).strip() for s in item.get("strict_terms", []) if str(s).strip()
        )

        if not name or not normalized_name:
            raise ValueError(f"Taxonomy entry missing name or normalized_name: {item}")
        if category not in ALLOWED_CATEGORIES:
            raise ValueError(f"Unsupported category '{category}' for skill '{name}'.")

        name_key = name.casefold()
        if name_key in seen_names:
            raise ValueError(f"Duplicate canonical skill name detected: '{name}'.")
        seen_names.add(name_key)

        if normalized_name in seen_normalized:
            raise ValueError(f"Duplicate normalized_name detected: '{normalized_name}'.")
        seen_normalized.add(normalized_name)

        all_terms: list[tuple[str, bool]] = []
        strict_folded = {s.casefold() for s in strict_terms}
        if name.casefold() not in strict_folded:
            all_terms.append((name, False))
        for alias in aliases:
            all_terms.append((alias, False))
        for strict_term in strict_terms:
            all_terms.append((strict_term, True))

        for term, is_strict in all_terms:
            term_key = term.casefold()
            owner = seen_surface_terms.get(term_key)
            if owner is not None and owner != normalized_name:
                raise ValueError(
                    f"Alias collision on '{term}' between '{owner}' and '{normalized_name}'."
                )
            if len(term) <= 1 and not is_strict:
                raise ValueError(
                    f"Single-character term '{term}' for '{name}' must use strict_terms."
                )
            seen_surface_terms[term_key] = normalized_name

        entries.append(
            TaxonomyEntry(
                name=name,
                normalized_name=normalized_name,
                category=category,
                aliases=aliases,
                strict_terms=strict_terms,
            )
        )

    return entries


class SkillExtractor:
    """Deterministic hybrid NLP skill extractor using longest-first span masking.

    Confidence scores are heuristic indicators in [0.0, 1.0] derived from resume section
    placement and mention counts, not calibrated statistical probabilities.
    """

    def __init__(self, entries: list[TaxonomyEntry]) -> None:
        self.entries = tuple(entries)
        self._entry_by_norm = {entry.normalized_name: entry for entry in entries}
        compiled: list[CompiledPatternRule] = []
        for entry in entries:
            strict_folded = {s.casefold() for s in entry.strict_terms}
            if entry.name.casefold() not in strict_folded:
                compiled.append(
                    CompiledPatternRule(
                        entry=entry,
                        term_length=len(entry.name),
                        is_strict=False,
                        pattern=_compile_term_pattern(entry.name, strict=False),
                    )
                )
            for alias in set(entry.aliases):
                compiled.append(
                    CompiledPatternRule(
                        entry=entry,
                        term_length=len(alias),
                        is_strict=False,
                        pattern=_compile_term_pattern(alias, strict=False),
                    )
                )
            for strict_term in set(entry.strict_terms):
                compiled.append(
                    CompiledPatternRule(
                        entry=entry,
                        term_length=len(strict_term),
                        is_strict=True,
                        pattern=_compile_term_pattern(strict_term, strict=True),
                    )
                )
        # Longest patterns match first so nested sub-tokens (e.g., CSS inside Tailwind CSS)
        # do not trigger false matches on the same span.
        compiled.sort(key=lambda r: (-r.term_length, not r.is_strict, r.entry.name))
        self._global_rules: tuple[CompiledPatternRule, ...] = tuple(compiled)

    @staticmethod
    def _split_sections(text: str) -> tuple[str, str]:
        """Partition extracted resume text into (skills_section_text, body_text)."""
        skills_lines: list[str] = []
        body_lines: list[str] = []
        in_skills_section = False

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if _SECTION_SKILLS_RE.match(line):
                in_skills_section = True
                continue
            if _SECTION_OTHER_RE.match(line):
                in_skills_section = False
                body_lines.append(line)
                continue
            if _INLINE_SKILL_HEADER_RE.match(line):
                skills_lines.append(line)
                in_skills_section = True
                continue

            if in_skills_section:
                skills_lines.append(line)
            else:
                body_lines.append(line)

        return "\n".join(skills_lines), "\n".join(body_lines)

    def _match_with_span_masking(self, text_chunk: str) -> dict[str, list[str]]:
        """Match skills longest-first while masking occupied character intervals."""
        hits_by_norm: dict[str, list[str]] = defaultdict(list)
        if not text_chunk:
            return hits_by_norm

        occupied: list[tuple[int, int]] = []
        for rule in self._global_rules:
            for m in rule.pattern.finditer(text_chunk):
                start, end = m.span()
                if any(start < o_end and end > o_start for o_start, o_end in occupied):
                    continue
                occupied.append((start, end))
                hits_by_norm[rule.entry.normalized_name].append(m.group(0))
        return hits_by_norm

    def extract(self, extracted_text: str) -> list[ExtractedSkillResult]:
        """Extract normalized, deduplicated skills with section-aware heuristic confidence."""
        if not extracted_text or not extracted_text.strip():
            return []

        skills_text, body_text = self._split_sections(extracted_text)
        skills_hits_map = self._match_with_span_masking(skills_text)
        body_hits_map = self._match_with_span_masking(body_text)

        matched_norms = set(skills_hits_map.keys()) | set(body_hits_map.keys())
        results: list[ExtractedSkillResult] = []

        for norm in matched_norms:
            entry = self._entry_by_norm[norm]
            skills_hits = skills_hits_map.get(norm, [])
            body_hits = body_hits_map.get(norm, [])
            all_hits = skills_hits + body_hits

            unique_terms: list[str] = []
            seen_terms: set[str] = set()
            for term in all_hits:
                key = term.casefold()
                if key not in seen_terms:
                    seen_terms.add(key)
                    unique_terms.append(term)

            if skills_hits:
                confidence = 0.95
                match_method = "taxonomy_section"
                location_desc = "Skills section"
            elif len(body_hits) >= 2:
                confidence = 0.90
                match_method = "taxonomy_body"
                location_desc = f"resume body ({len(body_hits)} mentions)"
            else:
                confidence = 0.85
                match_method = "taxonomy_body"
                location_desc = "resume body"

            confidence = min(1.0, max(0.0, confidence))
            preview_terms = ", ".join(f"'{t}'" for t in unique_terms[:3])
            explanation = f"Matched {preview_terms} in {location_desc}."
            results.append(
                ExtractedSkillResult(
                    name=entry.name,
                    normalized_name=entry.normalized_name,
                    category=entry.category,
                    confidence_score=confidence,
                    match_method=match_method,
                    matched_terms=tuple(unique_terms),
                    explanation=explanation[:255],
                )
            )

        results.sort(key=lambda item: (-item.confidence_score, item.category, item.name))
        return results


def get_skill_extractor() -> SkillExtractor:
    """Return cached SkillExtractor instance via LazyModelRegistry."""
    return model_registry.get_or_load(
        REGISTRY_KEY,
        lambda: SkillExtractor(load_and_validate_taxonomy()),
    )
