import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError
from app.ml.section_parser import CORE_SECTIONS, ParsedResume, parse_resume_sections
from app.models.resume import Resume, ResumeAnalysis, ResumeSkill
from app.schemas.resume import (
    CriterionScoreOut,
    ExtractedSectionsMetadataOut,
    ResumeAIFeedbackOut,
    ResumeAnalysisListResponse,
    ResumeAnalysisSummaryOut,
    ResumeScoreResponse,
    ScoringSuggestionOut,
)

RUBRIC_VERSION = "rubric_v1"
DATA_SOURCE_RULE_BASED = "rule_based"

CriterionKey = Literal[
    "structure",
    "skills",
    "projects",
    "experience",
    "education",
    "certifications",
    "content_quality",
]

CRITERION_WEIGHTS: dict[str, float] = {
    "structure": 15.0,
    "skills": 25.0,
    "projects": 20.0,
    "experience": 15.0,
    "education": 10.0,
    "certifications": 5.0,
    "content_quality": 10.0,
}

CRITERION_LABELS: dict[str, str] = {
    "structure": "Structure and Contact Completeness",
    "skills": "Technical Skills Breadth and Stack Coverage",
    "projects": "Projects and Technical Implementation",
    "experience": "Work Experience and Internships",
    "education": "Education and Academic Details",
    "certifications": "Certifications and Achievements",
    "content_quality": "Content Quality and Quantified Impact",
}

CRITERION_ORDER: dict[str, int] = {
    key: idx for idx, key in enumerate(CRITERION_WEIGHTS.keys())
}

BASELINE_PLACEMENT_CATEGORIES: tuple[str, ...] = (
    "Programming Languages",
    "Databases",
    "Developer Tools",
    "Cloud and DevOps",
    "Core Computer Science",
)

APPLIED_STACK_CATEGORIES: frozenset[str] = frozenset(
    {
        "Backend",
        "Frontend",
        "Frameworks and Libraries",
        "Databases",
        "AI and Machine Learning",
        "Data Science",
        "Cloud and DevOps",
    }
)

SCORE_BAND_STRONG_MIN = 75.0
SCORE_BAND_DEVELOPING_MIN = 50.0

DISCLAIMER_TEXT = (
    "This score measures alignment with HireLens AI's deterministic placement-resume rubric. "
    "It is not a hiring probability, ATS acceptance guarantee, or measure of candidate potential."
)

COVERAGE_GAPS_NOTE = (
    "Heuristic placement-rubric coverage gaps indicate baseline taxonomy categories with no "
    "detected matches in the uploaded resume text. They reflect document coverage only and are "
    "not confirmed skill deficiencies."
)


@dataclass(frozen=True)
class DeterministicScoringOutput:
    overall_score: float
    score_band: Literal["strong", "developing", "needs_improvement"]
    persisted_skill_count: int
    criteria: list[CriterionScoreOut]
    extracted_sections: ExtractedSectionsMetadataOut
    strengths: list[str]
    weaknesses: list[str]
    missing_information: list[str]
    heuristic_coverage_gaps: list[str]
    suggestions: list[ScoringSuggestionOut]


def determine_score_band(
    overall_score: float,
) -> Literal["strong", "developing", "needs_improvement"]:
    """Map numeric overall rubric score [0, 100] to explicit score bands."""
    if overall_score >= SCORE_BAND_STRONG_MIN:
        return "strong"
    if overall_score >= SCORE_BAND_DEVELOPING_MIN:
        return "developing"
    return "needs_improvement"


def _criterion_status(
    score: float, max_score: float
) -> Literal["strong", "developing", "needs_improvement"]:
    if max_score <= 0:
        return "needs_improvement"
    ratio = score / max_score
    if ratio >= 0.70:
        return "strong"
    if ratio >= 0.40:
        return "developing"
    return "needs_improvement"


def _priority_for_gain(potential_gain: float) -> Literal["high", "medium", "low"]:
    if potential_gain >= 5.0:
        return "high"
    if potential_gain >= 2.0:
        return "medium"
    return "low"


def _make_suggestion(
    rule_id: str,
    criterion_key: CriterionKey,
    potential_gain: float,
    message: str,
) -> ScoringSuggestionOut:
    rounded_gain = round(max(0.0, potential_gain), 2)
    return ScoringSuggestionOut(
        rule_id=rule_id,
        criterion_key=criterion_key,
        priority=_priority_for_gain(rounded_gain),
        potential_gain=rounded_gain,
        message=message,
    )


def _build_criterion(
    *,
    key: CriterionKey,
    raw_score: float,
    matched_signals: list[str],
    missing_signals: list[str],
    explanation: str,
) -> CriterionScoreOut:
    max_score = CRITERION_WEIGHTS[key]
    bounded = round(min(max_score, max(0.0, raw_score)), 2)
    pct = round((bounded / max_score) * 100.0, 1) if max_score > 0 else 0.0
    return CriterionScoreOut(
        key=key,
        label=CRITERION_LABELS[key],
        score=bounded,
        max_score=max_score,
        percentage=pct,
        status=_criterion_status(bounded, max_score),
        matched_signals=matched_signals,
        missing_signals=missing_signals,
        explanation=explanation,
    )


def _evaluate_structure(
    parsed: ParsedResume,
) -> tuple[CriterionScoreOut, list[ScoringSuggestionOut], list[str]]:
    score = 0.0
    matched: list[str] = []
    missing: list[str] = []
    missing_info: list[str] = []
    suggestions: list[ScoringSuggestionOut] = []

    if parsed.has_email:
        score += 3.0
        matched.append("Email address detected (+3.0)")
    else:
        missing.append("Email address not detected (0/3.0)")
        missing_info.append("Contact email address")
        suggestions.append(
            _make_suggestion(
                "structure_missing_email",
                "structure",
                3.0,
                "Include a clear contact email address in your resume header.",
            )
        )

    if parsed.has_phone:
        score += 2.0
        matched.append("Phone number detected (+2.0)")
    else:
        missing.append("Phone number not detected (0/2.0)")
        missing_info.append("Contact phone number")
        suggestions.append(
            _make_suggestion(
                "structure_missing_phone",
                "structure",
                2.0,
                "Add a reachable phone number in the contact header.",
            )
        )

    if parsed.has_technical_links:
        score += 2.0
        links_csv = ", ".join(parsed.technical_link_types)
        matched.append(f"Technical/profile link detected ({links_csv}) (+2.0)")
    else:
        missing.append("No GitHub, LinkedIn, or portfolio link detected (0/2.0)")
        missing_info.append("Technical profile or portfolio link (GitHub, LinkedIn, etc.)")
        suggestions.append(
            _make_suggestion(
                "structure_missing_technical_links",
                "structure",
                2.0,
                "Add links to your GitHub, LinkedIn, or project portfolio "
                "so reviewers can inspect your work.",
            )
        )

    present_core = [s for s in CORE_SECTIONS if s in parsed.detected_sections]
    absent_core = [s for s in CORE_SECTIONS if s not in parsed.detected_sections]
    section_pts = min(len(present_core), 4) * 1.5
    score += section_pts
    if present_core:
        present_csv = ", ".join(present_core)
        matched.append(
            f"{len(present_core)}/4 core section headings detected "
            f"({present_csv}) (+{section_pts:.1f})"
        )
    if absent_core:
        absent_csv = ", ".join(absent_core)
        missing.append(
            f"Missing core section heading(s): {absent_csv} ({section_pts:.1f}/6.0)"
        )
        core_gain = round(6.0 - section_pts, 2)
        suggestions.append(
            _make_suggestion(
                "structure_missing_core_sections",
                "structure",
                core_gain,
                f"Use clear standard headings for missing core section(s): {absent_csv}.",
            )
        )

    wc = parsed.word_count
    if 250 <= wc <= 900:
        score += 2.0
        matched.append(f"Word count within 250-900 target range ({wc} words) (+2.0)")
    elif (150 <= wc < 250) or (900 < wc <= 1200):
        score += 1.0
        matched.append(f"Word count near target range ({wc} words) (+1.0)")
        missing.append("Word count outside optimal 250-900 placement-resume window (1.0/2.0)")
        suggestions.append(
            _make_suggestion(
                "structure_word_count_window",
                "structure",
                1.0,
                "Aim for a concise 250-900 word layout so key engineering details "
                "fit comfortably on 1-2 pages.",
            )
        )
    else:
        missing.append(f"Word count ({wc} words) is far from 250-900 range (0/2.0)")
        msg = (
            "Expand concise project/skill descriptions toward 250-900 words."
            if wc < 150
            else "Trim verbose content toward 250-900 words for scannability."
        )
        suggestions.append(
            _make_suggestion("structure_word_count_bounds", "structure", 2.0, msg)
        )

    return (
        _build_criterion(
            key="structure",
            raw_score=score,
            matched_signals=matched,
            missing_signals=missing,
            explanation=f"Detected {len(present_core)} of 4 core sections and {wc} words.",
        ),
        suggestions,
        missing_info,
    )


def _evaluate_skills(
    persisted_skills: list[ResumeSkill],
) -> tuple[CriterionScoreOut, list[ScoringSuggestionOut], list[str], list[str]]:
    count = len(persisted_skills)
    categories = sorted({row.skill.category for row in persisted_skills})
    cat_set = set(categories)
    score = 0.0
    matched: list[str] = []
    missing: list[str] = []
    missing_info: list[str] = []
    suggestions: list[ScoringSuggestionOut] = []

    if count == 0:
        count_pts = 0.0
        missing.append("0 persisted taxonomy skills found (0/15.0)")
        missing_info.append(
            "Persisted technical skills (run NLP skill extraction or list skills explicitly)"
        )
        suggestions.append(
            _make_suggestion(
                "skills_no_persisted_matches",
                "skills",
                15.0,
                "No persisted canonical skills were found for this resume. Ensure standard "
                "skill names are clearly listed and run skill extraction before scoring.",
            )
        )
    elif count <= 3:
        count_pts = 4.0
        matched.append(f"{count} persisted canonical skill(s) matched (+4.0)")
        missing.append("Fewer than 13 detected canonical skills for maximum tier (4.0/15.0)")
        suggestions.append(
            _make_suggestion(
                "skills_count_expansion",
                "skills",
                11.0,
                "List concrete languages, frameworks, databases, and tools "
                "you have applied in projects.",
            )
        )
    elif count <= 7:
        count_pts = 8.0
        matched.append(f"{count} persisted canonical skills matched (+8.0)")
        missing.append("Fewer than 13 detected canonical skills for maximum tier (8.0/15.0)")
        suggestions.append(
            _make_suggestion(
                "skills_count_expansion",
                "skills",
                7.0,
                "Document additional relevant frameworks, databases, or developer tools "
                "used in your coursework or projects.",
            )
        )
    elif count <= 12:
        count_pts = 12.0
        matched.append(f"{count} persisted canonical skills matched (+12.0)")
        missing.append("8-12 skills matched; 13+ yields full breadth tier (12.0/15.0)")
        suggestions.append(
            _make_suggestion(
                "skills_count_expansion",
                "skills",
                3.0,
                "Include any supporting testing, database, or deployment tools "
                "you actively work with.",
            )
        )
    else:
        count_pts = 15.0
        matched.append(f"{count} persisted canonical skills matched (+15.0)")
    score += count_pts

    cat_count = len(cat_set)
    cat_pts = min(cat_count, 4) * 2.0
    score += cat_pts
    if cat_count > 0:
        cat_csv = ", ".join(categories)
        matched.append(
            f"{cat_count} skill category/categories covered: {cat_csv} (+{cat_pts:.1f})"
        )
    if cat_count < 4:
        cat_gain = round(8.0 - cat_pts, 2)
        missing.append(f"Only {cat_count}/4 distinct skill categories detected ({cat_pts:.1f}/8.0)")
        suggestions.append(
            _make_suggestion(
                "skills_category_breadth",
                "skills",
                cat_gain,
                "Highlight skills across multiple engineering layers "
                "(e.g., languages, frameworks, databases, developer tools).",
            )
        )

    has_lang = "Programming Languages" in cat_set
    has_applied = bool(cat_set & APPLIED_STACK_CATEGORIES)
    if has_lang and has_applied:
        score += 2.0
        matched.append("Includes Programming Languages and applied stack categories (+2.0)")
    else:
        missing.append(
            "Missing pairing of Programming Languages with an applied category (0/2.0)"
        )
        suggestions.append(
            _make_suggestion(
                "skills_stack_pairing",
                "skills",
                2.0,
                "Pair core programming languages with applied frameworks, databases, "
                "or cloud/ML technologies.",
            )
        )

    heuristic_coverage_gaps = [cat for cat in BASELINE_PLACEMENT_CATEGORIES if cat not in cat_set]
    explanation = (
        f"Evaluated {count} persisted canonical skill(s) across {cat_count} taxonomy "
        "category/categories (measures resume text coverage, not skill proficiency)."
    )
    return (
        _build_criterion(
            key="skills",
            raw_score=score,
            matched_signals=matched,
            missing_signals=missing,
            explanation=explanation,
        ),
        suggestions,
        missing_info,
        heuristic_coverage_gaps,
    )


def _skill_appears_in_text(row: ResumeSkill, text: str) -> bool:
    if not text:
        return False
    terms = list(dict.fromkeys([row.skill.name, *(row.matched_terms or [])]))
    for term in terms:
        cleaned = term.strip()
        if not cleaned:
            continue
        if len(cleaned) == 1:
            pattern = (
                rf"(?<![A-Za-z0-9_+#.\-])"
                rf"{re.escape(cleaned.upper())}"
                rf"(?![A-Za-z0-9_+#.\-])"
            )
            if re.search(pattern, text):
                return True
        else:
            pattern = rf"(?<![A-Za-z0-9_+#.]){re.escape(cleaned)}(?![A-Za-z0-9_+#])"
            if re.search(pattern, text, re.IGNORECASE):
                return True
    return False


def _evaluate_projects(
    parsed: ParsedResume,
    persisted_skills: list[ResumeSkill],
) -> tuple[CriterionScoreOut, list[ScoringSuggestionOut], list[str]]:
    if "projects" not in parsed.detected_sections:
        suggestion = _make_suggestion(
            "projects_missing_section",
            "projects",
            20.0,
            "Add a dedicated Projects section detailing 2-3 engineering projects, "
            "the technologies used, and measurable outcomes or technical capabilities.",
        )
        return (
            _build_criterion(
                key="projects",
                raw_score=0.0,
                matched_signals=[],
                missing_signals=["Projects section heading not detected (0/20.0)"],
                explanation="No Projects section heading was detected in the extracted text.",
            ),
            [suggestion],
            ["Projects section"],
        )

    score = 4.0
    matched: list[str] = ["Projects section detected (+4.0)"]
    missing: list[str] = []
    suggestions: list[ScoringSuggestionOut] = []

    entries = parsed.project_entry_count
    if entries >= 3:
        entry_pts = 8.0
        matched.append(f"{entries} project entries detected (+8.0)")
    elif entries == 2:
        entry_pts = 6.0
        matched.append("2 project entries detected (+6.0)")
        missing.append("2 project entries detected; 3+ earns full project-count credit (6.0/8.0)")
        suggestions.append(
            _make_suggestion(
                "projects_entry_count",
                "projects",
                2.0,
                "Consider adding a third well-documented project with clear title and bullets.",
            )
        )
    elif entries == 1:
        entry_pts = 3.0
        matched.append("1 project entry detected (+3.0)")
        missing.append("Only 1 project entry detected; 3+ earns full credit (3.0/8.0)")
        suggestions.append(
            _make_suggestion(
                "projects_entry_count",
                "projects",
                5.0,
                "Add 1-2 more technical projects showing end-to-end architecture "
                "or problem solving.",
            )
        )
    else:
        entry_pts = 0.0
        missing.append("No distinct project entries identified inside Projects section (0/8.0)")
        suggestions.append(
            _make_suggestion(
                "projects_entry_count",
                "projects",
                8.0,
                "Format each project with a clear title line and descriptive bullet points.",
            )
        )
    score += entry_pts

    proj_text = "\n".join(parsed.sections["projects"])
    proj_skill_hits = [
        row.skill.name for row in persisted_skills if _skill_appears_in_text(row, proj_text)
    ]
    if len(proj_skill_hits) >= 3:
        tech_pts = 4.0
        hits_preview = ", ".join(proj_skill_hits[:5])
        matched.append(
            f"{len(proj_skill_hits)} persisted skills referenced in Projects "
            f"({hits_preview}) (+4.0)"
        )
    elif len(proj_skill_hits) >= 1:
        tech_pts = 2.0
        hits_preview = ", ".join(proj_skill_hits)
        matched.append(
            f"{len(proj_skill_hits)} persisted skill(s) referenced in Projects "
            f"({hits_preview}) (+2.0)"
        )
        missing.append(
            "Fewer than 3 detected technologies named inside project descriptions (2.0/4.0)"
        )
        suggestions.append(
            _make_suggestion(
                "projects_tech_specificity",
                "projects",
                2.0,
                "Explicitly name the frameworks, databases, and tools inside "
                "each project's bullet points.",
            )
        )
    else:
        tech_pts = 0.0
        missing.append(
            "No persisted taxonomy technologies referenced inside Projects section (0/4.0)"
        )
        suggestions.append(
            _make_suggestion(
                "projects_tech_specificity",
                "projects",
                4.0,
                "State the exact stack (languages, frameworks, databases) used "
                "within your project descriptions.",
            )
        )
    score += tech_pts

    cues = list(parsed.project_depth_cues)
    if len(cues) >= 2:
        cue_pts = 4.0
        cues_preview = ", ".join(cues[:4])
        matched.append(f"Project depth/outcome cues detected ({cues_preview}) (+4.0)")
    elif len(cues) == 1:
        cue_pts = 2.0
        matched.append(f"1 project depth/outcome cue detected ({cues[0]}) (+2.0)")
        missing.append("Only 1 project engineering depth or metric cue detected (2.0/4.0)")
        suggestions.append(
            _make_suggestion(
                "projects_depth_outcomes",
                "projects",
                2.0,
                "Highlight measurable project results (latency, accuracy, tests, "
                "deployment, or user scale).",
            )
        )
    else:
        cue_pts = 0.0
        missing.append("No engineering depth markers or project metrics detected (0/4.0)")
        suggestions.append(
            _make_suggestion(
                "projects_depth_outcomes",
                "projects",
                4.0,
                "Add concrete implementation details such as API design, database schema, "
                "testing, deployment, or measured results.",
            )
        )
    score += cue_pts

    explanation = (
        f"Detected Projects section with {entries} entry/entries "
        f"and {len(proj_skill_hits)} referenced skill(s)."
    )
    return (
        _build_criterion(
            key="projects",
            raw_score=score,
            matched_signals=matched,
            missing_signals=missing,
            explanation=explanation,
        ),
        suggestions,
        [],
    )


def _evaluate_experience(
    parsed: ParsedResume,
) -> tuple[CriterionScoreOut, list[ScoringSuggestionOut], list[str]]:
    if "experience" not in parsed.detected_sections:
        suggestion = _make_suggestion(
            "experience_missing_section",
            "experience",
            15.0,
            "No work experience or internship section was detected in the resume. This does not "
            "indicate a lack of ability; students can strengthen readiness through relevant "
            "projects, internships, industrial training, or open-source contributions featuring "
            "practical implementation details and measurable outcomes.",
        )
        return (
            _build_criterion(
                key="experience",
                raw_score=0.0,
                matched_signals=[],
                missing_signals=["Work experience or internship section not detected (0/15.0)"],
                explanation=(
                    "No Work Experience or Internships section was detected; scored 0/15 "
                    "on this section without judging candidate potential."
                ),
            ),
            [suggestion],
            ["Work experience or internship section"],
        )

    score = 4.0
    matched: list[str] = ["Experience / Internship section detected (+4.0)"]
    missing: list[str] = []
    suggestions: list[ScoringSuggestionOut] = []

    entries = parsed.experience_entry_count
    if entries >= 2:
        entry_pts = 5.0
        matched.append(f"{entries} experience/internship role entries detected (+5.0)")
    elif entries == 1:
        entry_pts = 3.0
        matched.append("1 experience/internship role entry detected (+3.0)")
        missing.append("1 experience entry detected; 2+ earns full role-count credit (3.0/5.0)")
        suggestions.append(
            _make_suggestion(
                "experience_entry_count",
                "experience",
                2.0,
                "Include any additional internships, freelance engineering work, "
                "or assistant roles with dates.",
            )
        )
    else:
        entry_pts = 0.0
        missing.append(
            "No clear role title or date range detected inside Experience section (0/5.0)"
        )
        suggestions.append(
            _make_suggestion(
                "experience_entry_count",
                "experience",
                5.0,
                "List each role title, organization, and month/year dates clearly "
                "under Experience.",
            )
        )
    score += entry_pts

    exp_verbs = len(parsed.experience_action_verbs)
    if exp_verbs >= 2:
        verb_pts = 3.0
        matched.append(f"{exp_verbs} distinct action verbs detected in Experience (+3.0)")
    elif exp_verbs == 1:
        verb_pts = 1.5
        matched.append("1 action verb detected in Experience (+1.5)")
        missing.append("Fewer than 2 action-oriented deliverables in Experience (1.5/3.0)")
        suggestions.append(
            _make_suggestion(
                "experience_action_deliverables",
                "experience",
                1.5,
                "Start experience bullets with strong engineering action verbs "
                "describing what you built or improved.",
            )
        )
    else:
        verb_pts = 0.0
        missing.append("No engineering action verbs detected in Experience section (0/3.0)")
        suggestions.append(
            _make_suggestion(
                "experience_action_deliverables",
                "experience",
                3.0,
                "Describe your responsibilities using concrete action verbs "
                "(e.g., implemented, optimized, deployed).",
            )
        )
    score += verb_pts

    if parsed.experience_metric_count >= 1:
        metric_pts = 3.0
        matched.append(
            f"{parsed.experience_metric_count} quantified impact metric(s) "
            "detected in Experience (+3.0)"
        )
    else:
        metric_pts = 0.0
        missing.append(
            "No quantified impact metrics detected inside Experience section (0/3.0)"
        )
        suggestions.append(
            _make_suggestion(
                "experience_quantified_impact",
                "experience",
                3.0,
                "Quantify your internship or work impact using latency reductions, "
                "percentages, test coverage, or user scale.",
            )
        )
    score += metric_pts

    explanation = (
        f"Detected Experience section with {entries} entry/entries "
        f"and {exp_verbs} action verb(s)."
    )
    return (
        _build_criterion(
            key="experience",
            raw_score=score,
            matched_signals=matched,
            missing_signals=missing,
            explanation=explanation,
        ),
        suggestions,
        [],
    )


def _evaluate_education(
    parsed: ParsedResume,
) -> tuple[CriterionScoreOut, list[ScoringSuggestionOut], list[str]]:
    if "education" not in parsed.detected_sections:
        suggestion = _make_suggestion(
            "education_missing_section",
            "education",
            10.0,
            "Add an Education section stating your degree, institution, "
            "graduation year, and CGPA/percentage.",
        )
        return (
            _build_criterion(
                key="education",
                raw_score=0.0,
                matched_signals=[],
                missing_signals=["Education section heading not detected (0/10.0)"],
                explanation="No Education section heading was detected in the extracted text.",
            ),
            [suggestion],
            ["Education section"],
        )

    score = 3.0
    matched: list[str] = ["Education section detected (+3.0)"]
    missing: list[str] = []
    missing_info: list[str] = []
    suggestions: list[ScoringSuggestionOut] = []

    if parsed.education_has_degree_or_institution:
        score += 3.0
        matched.append("Degree or academic institution detected (+3.0)")
    else:
        missing.append("Degree or institution name not detected in Education (0/3.0)")
        missing_info.append("Degree or university name in Education")
        suggestions.append(
            _make_suggestion(
                "education_missing_degree",
                "education",
                3.0,
                "Specify your full degree program and university/institute name under Education.",
            )
        )

    if parsed.education_has_dates:
        score += 2.0
        matched.append("Graduation or study year detected (+2.0)")
    else:
        missing.append("Study or graduation dates not detected in Education (0/2.0)")
        missing_info.append("Graduation year or study dates")
        suggestions.append(
            _make_suggestion(
                "education_missing_dates",
                "education",
                2.0,
                "Include your study period or expected graduation year under Education.",
            )
        )

    if parsed.education_has_academic_score:
        score += 2.0
        matched.append("Academic performance indicator (CGPA/GPA/%) detected (+2.0)")
    else:
        missing.append("CGPA, GPA, or percentage not detected in Education (0/2.0)")
        missing_info.append("Academic score (CGPA/GPA/percentage)")
        suggestions.append(
            _make_suggestion(
                "education_missing_gpa",
                "education",
                2.0,
                "Add your current CGPA/GPA or percentage in Education "
                "for placement screening clarity.",
            )
        )

    return (
        _build_criterion(
            key="education",
            raw_score=score,
            matched_signals=matched,
            missing_signals=missing,
            explanation=(
                "Evaluated Education section presence, degree/institution, "
                "dates, and academic score."
            ),
        ),
        suggestions,
        missing_info,
    )


def _evaluate_certifications(
    parsed: ParsedResume,
) -> tuple[CriterionScoreOut, list[ScoringSuggestionOut], list[str]]:
    if "certifications" not in parsed.detected_sections:
        suggestion = _make_suggestion(
            "certifications_missing_section",
            "certifications",
            5.0,
            "Add a Certifications & Achievements section highlighting relevant "
            "technical certifications, hackathons, coding contest ranks, or publications.",
        )
        return (
            _build_criterion(
                key="certifications",
                raw_score=0.0,
                matched_signals=[],
                missing_signals=["Certifications or Achievements section not detected (0/5.0)"],
                explanation="No Certifications or Achievements section was detected.",
            ),
            [suggestion],
            ["Certifications or Achievements section"],
        )

    score = 2.0
    matched: list[str] = ["Certifications / Achievements section detected (+2.0)"]
    missing: list[str] = []
    suggestions: list[ScoringSuggestionOut] = []

    entries = parsed.certification_entry_count
    if entries >= 2:
        score += 3.0
        matched.append(f"{entries} certification/achievement entries detected (+3.0)")
    elif entries == 1:
        score += 1.5
        matched.append("1 certification/achievement entry detected (+1.5)")
        missing.append("1 entry detected; 2+ earns full credit (1.5/3.0)")
        suggestions.append(
            _make_suggestion(
                "certifications_entry_count",
                "certifications",
                1.5,
                "Include any additional documented course certifications, "
                "hackathon placements, or competitive coding achievements.",
            )
        )
    else:
        missing.append("No structured items found inside Certifications section (0/3.0)")
        suggestions.append(
            _make_suggestion(
                "certifications_entry_count",
                "certifications",
                3.0,
                "List concrete certificate names or achievement items "
                "under Certifications & Achievements.",
            )
        )

    return (
        _build_criterion(
            key="certifications",
            raw_score=score,
            matched_signals=matched,
            missing_signals=missing,
            explanation=(
                f"Detected Certifications/Achievements section with {entries} entry/entries."
            ),
        ),
        suggestions,
        [],
    )


def _evaluate_content_quality(
    parsed: ParsedResume,
) -> tuple[CriterionScoreOut, list[ScoringSuggestionOut], list[str]]:
    score = 0.0
    matched: list[str] = []
    missing: list[str] = []
    suggestions: list[ScoringSuggestionOut] = []

    bullets = parsed.bullet_count
    if bullets >= 4:
        score += 2.0
        matched.append(f"{bullets} structured bullet lines detected (+2.0)")
    elif bullets >= 1:
        score += 1.0
        matched.append(f"{bullets} bullet line(s) detected (+1.0)")
        missing.append("Fewer than 4 bullet points across resume (1.0/2.0)")
        suggestions.append(
            _make_suggestion(
                "content_bullet_formatting",
                "content_quality",
                1.0,
                "Use concise bullet points across projects and experience to aid scannability.",
            )
        )
    else:
        missing.append("No bullet points detected (0/2.0)")
        suggestions.append(
            _make_suggestion(
                "content_bullet_formatting",
                "content_quality",
                2.0,
                "Replace long prose paragraphs with structured bullet points "
                "under Projects and Experience.",
            )
        )

    verb_count = parsed.action_verb_count
    if verb_count >= 6:
        verb_pts = 4.0
        verbs_csv = ", ".join(parsed.action_verbs[:6])
        matched.append(
            f"{verb_count} distinct engineering action verbs used ({verbs_csv}) (+4.0)"
        )
    elif verb_count >= 3:
        verb_pts = 2.0
        verbs_csv = ", ".join(parsed.action_verbs)
        matched.append(
            f"{verb_count} distinct engineering action verbs used ({verbs_csv}) (+2.0)"
        )
        missing.append("3-5 distinct action verbs used; 6+ earns full credit (2.0/4.0)")
        suggestions.append(
            _make_suggestion(
                "content_action_verbs",
                "content_quality",
                2.0,
                "Vary bullet openings with strong technical action verbs "
                "(designed, architected, optimized, tested, deployed).",
            )
        )
    elif verb_count >= 1:
        verb_pts = 1.0
        verbs_csv = ", ".join(parsed.action_verbs)
        matched.append(f"{verb_count} engineering action verb(s) used ({verbs_csv}) (+1.0)")
        missing.append("Only 1-2 action verbs detected; 6+ earns full credit (1.0/4.0)")
        suggestions.append(
            _make_suggestion(
                "content_action_verbs",
                "content_quality",
                3.0,
                "Rewrite passive statements using specific technical action verbs "
                "such as built, implemented, or automated.",
            )
        )
    else:
        verb_pts = 0.0
        missing.append("No curated engineering action verbs detected (0/4.0)")
        suggestions.append(
            _make_suggestion(
                "content_action_verbs",
                "content_quality",
                4.0,
                "Begin project and experience bullets with clear technical action verbs "
                "showing your direct contribution.",
            )
        )
    score += verb_pts

    metric_count = parsed.quantified_metric_count
    if metric_count >= 3:
        metric_pts = 4.0
        metrics_csv = ", ".join(parsed.quantified_metrics[:4])
        matched.append(
            f"{metric_count} quantified engineering metrics detected ({metrics_csv}) (+4.0)"
        )
    elif metric_count >= 1:
        metric_pts = 2.0
        metrics_csv = ", ".join(parsed.quantified_metrics)
        matched.append(
            f"{metric_count} quantified engineering metric(s) detected ({metrics_csv}) (+2.0)"
        )
        missing.append("1-2 quantified metrics detected; 3+ earns full impact credit (2.0/4.0)")
        suggestions.append(
            _make_suggestion(
                "content_quantified_metrics",
                "content_quality",
                2.0,
                "Add more measurable outcomes (response time in ms, "
                "percentage speedups, accuracy, or user counts).",
            )
        )
    else:
        metric_pts = 0.0
        missing.append("No quantified engineering impact metrics detected (0/4.0)")
        suggestions.append(
            _make_suggestion(
                "content_quantified_metrics",
                "content_quality",
                4.0,
                "Include measurable outcomes in your bullets (e.g., "
                "'reduced query time by 35%' or 'handled 500+ test requests').",
            )
        )
    score += metric_pts

    explanation = (
        f"Detected {bullets} bullet(s), {verb_count} distinct action verb(s), "
        f"and {metric_count} quantified impact metric(s)."
    )
    return (
        _build_criterion(
            key="content_quality",
            raw_score=score,
            matched_signals=matched,
            missing_signals=missing,
            explanation=explanation,
        ),
        suggestions,
        [],
    )


def compute_deterministic_resume_score(
    extracted_text: str,
    persisted_skills: list[ResumeSkill],
) -> DeterministicScoringOutput:
    """Compute a deterministic, reproducible 0-100 rubric score with full explainability."""
    parsed = parse_resume_sections(extracted_text)

    c_structure, s_structure, m_structure = _evaluate_structure(parsed)
    c_skills, s_skills, m_skills, heuristic_gaps = _evaluate_skills(persisted_skills)
    c_projects, s_projects, m_projects = _evaluate_projects(parsed, persisted_skills)
    c_experience, s_experience, m_experience = _evaluate_experience(parsed)
    c_education, s_education, m_education = _evaluate_education(parsed)
    c_certs, s_certs, m_certs = _evaluate_certifications(parsed)
    c_quality, s_quality, m_quality = _evaluate_content_quality(parsed)

    criteria = [
        c_structure,
        c_skills,
        c_projects,
        c_experience,
        c_education,
        c_certs,
        c_quality,
    ]
    overall_score = round(min(100.0, max(0.0, sum(c.score for c in criteria))), 2)
    score_band = determine_score_band(overall_score)

    strengths = [
        f"{c.label}: {c.score:.1f}/{c.max_score:.1f} ({c.explanation})"
        for c in criteria
        if c.status == "strong"
    ]
    weaknesses = [
        f"{c.label}: {c.score:.1f}/{c.max_score:.1f} ({c.explanation})"
        for c in criteria
        if c.status == "needs_improvement"
    ]

    missing_information = list(
        dict.fromkeys(
            m_structure
            + m_skills
            + m_projects
            + m_experience
            + m_education
            + m_certs
            + m_quality
        )
    )
    all_suggestions = (
        s_structure
        + s_skills
        + s_projects
        + s_experience
        + s_education
        + s_certs
        + s_quality
    )
    all_suggestions.sort(
        key=lambda item: (-item.potential_gain, CRITERION_ORDER[item.criterion_key], item.rule_id)
    )

    sections_metadata = ExtractedSectionsMetadataOut(
        detected_sections=list(parsed.detected_sections),
        missing_sections=list(parsed.missing_sections),
        word_count=parsed.word_count,
        bullet_count=parsed.bullet_count,
        action_verb_count=parsed.action_verb_count,
        quantified_metric_count=parsed.quantified_metric_count,
        has_email=parsed.has_email,
        has_phone=parsed.has_phone,
        has_technical_links=parsed.has_technical_links,
        technical_link_types=list(parsed.technical_link_types),
    )

    return DeterministicScoringOutput(
        overall_score=overall_score,
        score_band=score_band,
        persisted_skill_count=len(persisted_skills),
        criteria=criteria,
        extracted_sections=sections_metadata,
        strengths=strengths,
        weaknesses=weaknesses,
        missing_information=missing_information,
        heuristic_coverage_gaps=heuristic_gaps,
        suggestions=all_suggestions,
    )


async def _get_owned_resume_with_skills(
    db: AsyncSession, user_id: uuid.UUID, resume_id: uuid.UUID
) -> Resume:
    stmt = (
        select(Resume)
        .options(selectinload(Resume.skills).selectinload(ResumeSkill.skill))
        .where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    resume = await db.scalar(stmt)
    if not resume:
        raise AppError(
            message="Resume not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="resume_not_found",
        )
    return resume


def _extract_ai_feedback(breakdown: dict) -> ResumeAIFeedbackOut | None:
    raw_ai = breakdown.get("ai_feedback")
    if not isinstance(raw_ai, dict):
        return None
    try:
        return ResumeAIFeedbackOut.model_validate(raw_ai)
    except Exception:
        return None


def _analysis_to_score_response(analysis: ResumeAnalysis) -> ResumeScoreResponse:
    breakdown = analysis.score_breakdown or {}
    criteria = [CriterionScoreOut.model_validate(item) for item in breakdown.get("criteria", [])]
    sections_meta = ExtractedSectionsMetadataOut.model_validate(analysis.extracted_sections or {})
    suggestions = [
        ScoringSuggestionOut.model_validate(item) for item in (analysis.suggestions or [])
    ]
    overall = round(min(100.0, max(0.0, float(analysis.overall_score))), 2)
    band = breakdown.get("score_band") or determine_score_band(overall)

    return ResumeScoreResponse(
        analysis_id=analysis.id,
        resume_id=analysis.resume_id,
        overall_score=overall,
        max_score=float(breakdown.get("max_score", 100.0)),
        score_band=band,
        data_source=analysis.data_source,
        rubric_version=str(breakdown.get("rubric_version", RUBRIC_VERSION)),
        disclaimer=str(breakdown.get("disclaimer", DISCLAIMER_TEXT)),
        coverage_gaps_note=str(breakdown.get("coverage_gaps_note", COVERAGE_GAPS_NOTE)),
        persisted_skill_count=int(breakdown.get("persisted_skill_count", 0)),
        criteria=criteria,
        extracted_sections=sections_meta,
        strengths=list(breakdown.get("strengths", [])),
        weaknesses=list(breakdown.get("weaknesses", [])),
        missing_information=list(breakdown.get("missing_information", [])),
        heuristic_coverage_gaps=list(analysis.missing_skills or []),
        suggestions=suggestions,
        ai_feedback=_extract_ai_feedback(breakdown),
        created_at=analysis.created_at,
    )


def _analysis_to_summary(analysis: ResumeAnalysis) -> ResumeAnalysisSummaryOut:
    breakdown = analysis.score_breakdown or {}
    overall = round(min(100.0, max(0.0, float(analysis.overall_score))), 2)
    raw_ai = breakdown.get("ai_feedback")
    ai_mode = raw_ai.get("mode") if isinstance(raw_ai, dict) else None
    valid_ai_mode = ai_mode if ai_mode in ("live", "demo") else None
    return ResumeAnalysisSummaryOut(
        analysis_id=analysis.id,
        resume_id=analysis.resume_id,
        overall_score=overall,
        max_score=float(breakdown.get("max_score", 100.0)),
        score_band=breakdown.get("score_band") or determine_score_band(overall),
        data_source=analysis.data_source,
        rubric_version=str(breakdown.get("rubric_version", RUBRIC_VERSION)),
        persisted_skill_count=int(breakdown.get("persisted_skill_count", 0)),
        ai_feedback_mode=valid_ai_mode,
        created_at=analysis.created_at,
    )


async def score_and_persist_resume(
    db: AsyncSession,
    user_id: uuid.UUID,
    resume_id: uuid.UUID,
) -> ResumeScoreResponse:
    """Compute a deterministic rubric score from extracted text + persisted skills and save."""
    # Acquire parent Resume row lock first in consistent parent -> child order so concurrent
    # scoring and AI-feedback persistence serialize cleanly on the same Resume row.
    locked_resume_id = await db.scalar(
        select(Resume.id)
        .where(Resume.id == resume_id, Resume.user_id == user_id)
        .with_for_update()
    )
    if locked_resume_id is None:
        raise AppError(
            message="Resume not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="resume_not_found",
        )

    resume = await _get_owned_resume_with_skills(db, user_id, resume_id)
    if not resume.extracted_text or not resume.extracted_text.strip():
        raise AppError(
            message="Resume text has not been extracted yet. Run text extraction first.",
            status_code=status.HTTP_400_BAD_REQUEST,
            code="resume_text_not_extracted",
        )

    persisted_skills = sorted(
        list(resume.skills),
        key=lambda row: (row.skill.category, row.skill.normalized_name),
    )
    output = compute_deterministic_resume_score(resume.extracted_text, persisted_skills)

    now = datetime.now(UTC)
    prev_created_at = await db.scalar(
        select(func.max(ResumeAnalysis.created_at)).where(ResumeAnalysis.resume_id == resume.id)
    )
    if prev_created_at is not None:
        if prev_created_at.tzinfo is None:
            prev_created_at = prev_created_at.replace(tzinfo=UTC)
        if now <= prev_created_at:
            now = prev_created_at + timedelta(milliseconds=1)

    analysis = ResumeAnalysis(
        resume_id=resume.id,
        overall_score=output.overall_score,
        score_breakdown={
            "rubric_version": RUBRIC_VERSION,
            "max_score": 100.0,
            "score_band": output.score_band,
            "disclaimer": DISCLAIMER_TEXT,
            "coverage_gaps_note": COVERAGE_GAPS_NOTE,
            "persisted_skill_count": output.persisted_skill_count,
            "criteria": [c.model_dump() for c in output.criteria],
            "strengths": output.strengths,
            "weaknesses": output.weaknesses,
            "missing_information": output.missing_information,
        },
        extracted_sections=output.extracted_sections.model_dump(),
        # Stored in missing_skills column for compatibility; represents heuristic coverage gaps.
        missing_skills=output.heuristic_coverage_gaps,
        suggestions=[s.model_dump() for s in output.suggestions],
        generated_summary=None,
        predicted_role=None,
        data_source=DATA_SOURCE_RULE_BASED,
        created_at=now,
    )

    try:
        db.add(analysis)
        await db.commit()
        await db.refresh(analysis)
    except Exception:
        await db.rollback()
        raise

    return _analysis_to_score_response(analysis)


async def list_resume_analyses(
    db: AsyncSession,
    user_id: uuid.UUID,
    resume_id: uuid.UUID,
) -> ResumeAnalysisListResponse:
    """List saved scoring analyses for an owner-scoped resume ordered newest first."""
    owned = await db.scalar(
        select(Resume.id).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    if not owned:
        raise AppError(
            message="Resume not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="resume_not_found",
        )

    stmt = (
        select(ResumeAnalysis)
        .where(ResumeAnalysis.resume_id == resume_id)
        .order_by(ResumeAnalysis.created_at.desc(), ResumeAnalysis.id.desc())
    )
    rows = list((await db.scalars(stmt)).all())
    return ResumeAnalysisListResponse(
        resume_id=resume_id,
        items=[_analysis_to_summary(row) for row in rows],
        total=len(rows),
    )


async def get_latest_resume_analysis(
    db: AsyncSession,
    user_id: uuid.UUID,
    resume_id: uuid.UUID,
) -> ResumeScoreResponse:
    """Retrieve the latest saved scoring analysis for an owner-scoped resume."""
    owned = await db.scalar(
        select(Resume.id).where(Resume.id == resume_id, Resume.user_id == user_id)
    )
    if not owned:
        raise AppError(
            message="Resume not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="resume_not_found",
        )

    stmt = (
        select(ResumeAnalysis)
        .where(ResumeAnalysis.resume_id == resume_id)
        .order_by(ResumeAnalysis.created_at.desc(), ResumeAnalysis.id.desc())
        .limit(1)
    )
    analysis = await db.scalar(stmt)
    if not analysis:
        raise AppError(
            message="No scoring analysis found for this resume.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="analysis_not_found",
        )

    return _analysis_to_score_response(analysis)
