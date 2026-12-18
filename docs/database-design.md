# HireLens AI — Database Design & ER Diagram

## 1. Overview

HireLens AI uses **PostgreSQL** with **19 core domain tables** (including `resume_skills` added in Phase 3 Milestone 3) plus `refresh_tokens` for secure JWT refresh-token rotation and logout revocation. All tables use explicit primary keys, foreign key constraints, unique constraints, and B-tree/JSONB indexes.

---

## 2. Complete Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ REFRESH_TOKENS : owns
    USERS ||--|| USER_PROFILES : has
    USERS ||--o{ RESUMES : uploads
    USERS ||--o{ USER_SKILLS : possesses
    USERS ||--o{ JOB_MATCHES : receives
    USERS ||--o{ INTERVIEWS : takes
    USERS ||--o{ LEARNING_ROADMAPS : follows
    USERS ||--o{ CODE_SUBMISSIONS : submits
    USERS ||--o{ USER_PROGRESS : tracks

    RESUMES ||--o{ RESUME_ANALYSES : produces
    RESUMES ||--o{ RESUME_SKILLS : extracts
    RESUMES ||--o{ JOB_MATCHES : evaluated_in
    RESUMES ||--o{ INTERVIEWS : context_for

    SKILLS ||--o{ RESUME_SKILLS : identified_in
    SKILLS ||--o{ USER_SKILLS : mapped_to
    SKILLS ||--o{ JOB_REQUIREMENTS : required_by
    SKILLS ||--o{ LEARNING_RESOURCES : teaches

    JOBS ||--o{ JOB_REQUIREMENTS : specifies
    JOBS ||--o{ JOB_MATCHES : matched_with
    JOBS ||--o{ INTERVIEWS : targets

    INTERVIEWS ||--o{ INTERVIEW_QUESTIONS : contains
    INTERVIEW_QUESTIONS ||--o| INTERVIEW_ANSWERS : answered_by
    INTERVIEW_ANSWERS ||--o| INTERVIEW_EVALUATIONS : scored_by

    LEARNING_ROADMAPS ||--o{ LEARNING_RESOURCES : recommends
    DSA_QUESTIONS ||--o{ CODE_SUBMISSIONS : receives

    USERS {
        uuid id PK
        varchar email UK
        varchar password_hash
        varchar role
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    REFRESH_TOKENS {
        uuid id PK
        uuid user_id FK
        varchar jti UK
        varchar token_hash
        timestamptz expires_at
        timestamptz revoked_at
        timestamptz created_at
    }
    USER_PROFILES {
        uuid id PK
        uuid user_id FK
        varchar full_name
        varchar university
        varchar degree
        int graduation_year
        varchar target_role
        varchar experience_level
        text bio
        timestamptz updated_at
    }
    RESUMES {
        uuid id PK
        uuid user_id FK
        varchar original_filename
        varchar storage_path
        varchar mime_type
        int file_size_bytes
        text extracted_text
        varchar content_hash
        timestamptz uploaded_at
    }
    RESUME_ANALYSES {
        uuid id PK
        uuid resume_id FK
        float overall_score
        jsonb score_breakdown
        jsonb extracted_sections
        jsonb missing_skills
        jsonb suggestions
        text generated_summary
        varchar predicted_role
        varchar data_source
        timestamptz created_at
    }
    RESUME_SKILLS {
        uuid id PK
        uuid resume_id FK
        int skill_id FK
        float confidence_score
        varchar match_method
        jsonb matched_terms
        varchar explanation
        timestamptz extracted_at
    }
    SKILLS {
        int id PK
        varchar name UK
        varchar normalized_name UK
        varchar category
    }
    USER_SKILLS {
        uuid id PK
        uuid user_id FK
        int skill_id FK
        varchar proficiency_level
        varchar source
        float confidence_score
        timestamptz updated_at
    }
    JOBS {
        uuid id PK
        varchar external_id
        varchar title
        varchar company
        varchar location
        text description
        varchar role_category
        varchar source_type
        varchar data_source
        timestamptz created_at
    }
    JOB_REQUIREMENTS {
        uuid id PK
        uuid job_id FK
        int skill_id FK
        varchar requirement_type
        float weight
    }
    JOB_MATCHES {
        uuid id PK
        uuid user_id FK
        uuid resume_id FK
        uuid job_id FK
        float semantic_similarity
        float skill_overlap_score
        float combined_match_score
        jsonb matched_skills
        jsonb missing_skills
        text explanation
        timestamptz created_at
    }
    INTERVIEWS {
        uuid id PK
        uuid user_id FK
        uuid resume_id FK
        uuid job_id FK
        varchar interview_type
        varchar status
        float overall_score
        timestamptz started_at
        timestamptz completed_at
    }
    INTERVIEW_QUESTIONS {
        uuid id PK
        uuid interview_id FK
        int question_order
        text question_text
        varchar topic_tag
        varchar difficulty
        jsonb rag_context_refs
    }
    INTERVIEW_ANSWERS {
        uuid id PK
        uuid question_id FK
        text answer_text
        int time_spent_seconds
        timestamptz submitted_at
    }
    INTERVIEW_EVALUATIONS {
        uuid id PK
        uuid answer_id FK
        float technical_score
        float clarity_score
        float depth_score
        text feedback
        jsonb improvement_points
        varchar data_source
        timestamptz created_at
    }
    LEARNING_ROADMAPS {
        uuid id PK
        uuid user_id FK
        varchar target_role
        float readiness_percentage
        jsonb gap_summary
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }
    LEARNING_RESOURCES {
        uuid id PK
        uuid roadmap_id FK
        int skill_id FK
        varchar title
        varchar resource_type
        varchar url
        int step_order
        boolean is_completed
        varchar data_source
    }
    DSA_QUESTIONS {
        uuid id PK
        varchar title
        varchar slug UK
        varchar topic
        varchar difficulty
        text problem_statement
        jsonb examples
        jsonb test_cases
    }
    CODE_SUBMISSIONS {
        uuid id PK
        uuid user_id FK
        uuid question_id FK
        varchar language
        text source_code
        varchar status
        int passed_cases
        int total_cases
        float runtime_ms
        varchar execution_provider
        varchar data_source
        timestamptz submitted_at
    }
    USER_PROGRESS {
        uuid id PK
        uuid user_id FK
        date activity_date
        float resume_score
        float interview_avg_score
        int dsa_solved_count
        int roadmap_topics_completed
        float readiness_index
    }
```

---

## 3. Key Constraints & Indexes

| Table | Key Constraints & Indexes |
| :--- | :--- |
| `users` | `UNIQUE(email)`, B-tree index on `email`, `role` check (`student`, `admin`). |
| `refresh_tokens` | `UNIQUE(jti)`, index on `(user_id, revoked_at)`, `FK user_id -> users.id ON DELETE CASCADE`. |
| `user_profiles` | `UNIQUE(user_id)` enforcing 1:1 with `users`. |
| `resumes` | Index on `(user_id, uploaded_at DESC)`, `file_size_bytes > 0`. |
| `resume_skills` | `UNIQUE(resume_id, skill_id)`, `0.0 <= confidence_score <= 1.0`, indexes on `resume_id` & `skill_id`. |
| `skills` | `UNIQUE(name)`, `UNIQUE(normalized_name)` for deduplicated skill taxonomy. |
| `user_skills` | `UNIQUE(user_id, skill_id)` preventing duplicate skill entries per user. |
| `job_requirements` | `UNIQUE(job_id, skill_id)` preventing duplicate skill requirements per job. |
| `job_matches` | Index on `(user_id, created_at DESC)`. |
| `interview_answers` | `UNIQUE(question_id)` enforcing 1:1 answer per question. |
| `interview_evaluations` | `UNIQUE(answer_id)` enforcing 1:1 evaluation per answer. |
| `user_progress` | `UNIQUE(user_id, activity_date)` for daily readiness snapshots. |
