# HireLens AI — Project Progress Tracker

**Repository:** `https://github.com/Charmi311/hirelens-ai`  
**Branch:** `main`  
**Academic Project:** MScIT Major Project — Dhirubhai Ambani University (DAU), India  

---

## Status Legend
- `[x]` Completed & Verified
- `[~]` In Progress
- `[ ]` Pending

---

## Phase 1 — Planning & Architecture
- [x] System architecture specification (`docs/architecture.md`)
- [x] Technology stack selection & justification
- [x] Complete Mermaid architecture diagram
- [x] Normalized PostgreSQL ER diagram with all 18 core tables + `refresh_tokens` (`docs/database-design.md`)
- [x] REST API endpoint design (`/api/v1/...`)
- [x] Minimal Linear/Notion/Stripe-inspired UI design system & wireframes
- [x] 12-week development roadmap & risk register

## Phase 2 — Foundation (Completed & Verified)
- [x] Initialize local Git repository (`main` branch) and repository directory structure
- [x] Configure `.gitignore`, `.env.example`, `LICENSE`, `README.md`, `PROJECT_PROGRESS.md`
- [x] Configure `docker-compose.yml`, backend/frontend `Dockerfile`s, and `docker/nginx.conf`
- [x] Set up FastAPI modular skeleton (`core`, `db`, `models`, `schemas`, `services`, `api/v1`)
- [x] Implement SQLAlchemy schema (19 tables) + initial Alembic migration (`9f721e50d4e3_initial_schema.py`)
- [x] Apply Alembic `upgrade head` against live PostgreSQL 18 (`hirelensdb`) and verify all 19 application tables + `alembic_version`
- [x] Implement Argon2 password hashing, JWT access + refresh rotation, reuse detection, and logout revocation
- [x] Verify end-to-end `/health`, `/register`, `/login`, `/me`, `/profile`, `/refresh`, and `/logout` directly against live PostgreSQL 18 (`hirelensdb`)
- [x] Run backend Ruff checks and Pytest suite (11/11 tests passing)
- [x] Set up Angular minimal workspace (`frontend/`, Tailwind CSS v4, `@lucide/angular`, JWT auth interceptor, login/register, dashboard, profile)
- [x] Run Angular Vitest unit tests (5/5 passing), production build (`ng build --configuration=production`), and `npm audit --omit=dev` (0 vulnerabilities)
- [x] Push verified foundation commits to GitHub remote (`https://github.com/Charmi311/hirelens-ai`)

## Phase 3 — AI Resume Analyzer
- [x] Milestone 1: Secure PDF/DOCX resume upload, hardened ZIP/XML/signature validation, isolated UUID storage, ownership checks, and rollback/cleanup (`feature/resume-upload-backend`, merged into `feature/ai-resume-analyzer`)
- [x] Milestone 2: PDF/DOCX text extraction (`PyMuPDF` 1.28.2, `python-docx` 1.2.0) on `feature/resume-text-extraction` — verified with Ruff, Pytest (`24/24`), and live PostgreSQL 18 (`hirelensdb`)
- [x] Milestone 3: Canonical skill taxonomy + NLP skill extraction (`feature/resume-skill-extraction`, merged into `feature/ai-resume-analyzer` at `f786632`) — verified with Alembic (`daa81ee8a1ab`), Ruff, Pytest (`29/29`), and live PostgreSQL 18
- [~] Milestone 4: Explainable resume scoring rubric — backend implemented & verified on `feature/resume-scoring-backend` (`POST /score`, `GET /analyses`, `GET /analyses/latest`, Ruff clean, Pytest `43/43`, live PostgreSQL 18 verified); Angular scoring dashboard pending on `feature/resume-analyzer-frontend`
- [ ] Milestone 5: Centralized Gemini integration (`Live Mode` / `Demo Mode`) + analysis history
- [ ] Milestone 6: Angular resume upload, analysis dashboard & history UI (`feature/resume-upload-frontend`)
- [ ] Milestone 7: End-to-end testing, security review & documentation

## Phase 4 — ML Job Matching & Classification
- [ ] Sentence Transformer (`all-MiniLM-L6-v2`) lazy-loaded cached embedding service
- [ ] Scikit-learn job-role classifier baseline + documented evaluation (`docs/ml-methodology.md`)
- [ ] Adzuna job listing integration (`Live Mode` / `Demo Mode`) & semantic match UI
- [ ] PyTorch / Hugging Face transformer experiment (scheduled after core app is functional)

## Phase 5 — AI Mock Interview (RAG + Gemini)
- [ ] FAISS vector store & LangChain interview context retrieval
- [ ] Question generation (`HR`, `Technical`, `Behavioral`, `Project`)
- [ ] Structured Gemini answer evaluation + session history
- [ ] Optional browser voice support

## Phase 6 — Advanced Modules (Skill Gap, DSA, Dashboard)
- [ ] Weighted skill-gap recommendation algorithm + YouTube Data API resources
- [ ] DSA problem bank + Judge0 isolated execution adapter (`Live Mode` / `Demo Mode`)
- [ ] Placement readiness dashboard with real stored analytics (`Chart.js`)

## Phase 7 & 8 — Testing, CI/CD & Deployment
- [ ] Full backend `pytest` + frontend production build verification
- [ ] GitHub Actions CI workflow (`.github/workflows/ci.yml`)
- [ ] Production Docker & deployment verification

---

## Daily Log
- **2026-12-12**: Completed Phase 1 architecture approval; initialized Git repository, project structure, `.gitignore`, `.env.example`, `docs/architecture.md`, `docs/database-design.md`, `README.md`, and Docker configurations.
- **2026-12-12 (Backend & Frontend Foundation)**: Implemented FastAPI 19-table SQLAlchemy schema, initial Alembic migration, Argon2 + JWT refresh-rotation/revocation auth (`11/11` Pytest passing, Ruff clean). Installed Node.js LTS (`v26.15.0`) and built Angular minimal workspace with Tailwind CSS v4, Lucide icons, JWT refresh interceptor, login/register, dashboard, and profile (`5/5` Vitest unit tests passing, production build verified). Live PostgreSQL 18 migration awaits local `.env` / `postgres` credentials.
- **2026-12-13 (PostgreSQL 18 Verified)**: Configured local `.env` against PostgreSQL 18.4 (`hirelensdb`), executed `alembic upgrade head` (`9f721e50d4e3`), verified all 19 application tables + `alembic_version`, and passed end-to-end `/health`, `/register`, `/login`, `/me`, `/profile`, `/refresh` (rotation + reuse detection), and `/logout` (token revocation) directly against live PostgreSQL. Phase 2 Foundation is complete.
- **2026-12-13 (Phase 3 Milestone 1)**: Created `feature/ai-resume-analyzer`, `feature/resume-upload-backend`, and `feature/resume-upload-frontend`. Implemented secure PDF/DOCX upload, hardened ZIP/XML/encryption/zip-bomb validation, path containment, DB/FS compensation cleanup, and user-scoped `/api/v1/resumes` endpoints. Verified with Ruff (`All checks passed!`), Pytest (`19/19`), and live PostgreSQL 18 upload/list/get/delete tests.
- **2026-12-13 (Phase 3 Milestone 2)**: Implemented PDF (`PyMuPDF` 1.28.2) and DOCX (`python-docx` 1.2.0) text extraction on `feature/resume-text-extraction` (`POST /api/v1/resumes/{resume_id}/extract`), preserving paragraph/table order, deduplicating merged cells by `_tc` identity, detecting scanned PDFs (`ocr_required`) vs blank/vector PDFs (`empty`), and preserving existing valid `extracted_text`. Ruff passed, Pytest passed (`24/24`, 145 third-party deprecation warnings), and live PostgreSQL 18 (`hirelensdb`) verification passed.
- **2026-12-13 (Phase 3 Milestone 3)**: Implemented curated skill taxonomy (`skill_taxonomy.json` across 10 categories), longest-first span-masking NLP skill extractor, `resume_skills` table + Alembic migration (`daa81ee8a1ab`), `POST /api/v1/resumes/{resume_id}/extract-skills`, `GET /api/v1/resumes/{resume_id}/skills`, and safe transaction-bound `user_skills` reconciliation (preserving manual skills and cross-resume skills). Verified with Ruff (`All checks passed!`), Pytest (`29/29`), and live PostgreSQL 18 workflow.
- **2026-12-18 (Phase 3 Milestone 4 Backend)**: Implemented deterministic section parser (`app/ml/section_parser.py`) and 7-criterion explainable scoring engine (`app/services/scoring_service.py`, 100-point rubric reusing `Resume.extracted_text`, persisted `ResumeSkill` records, and existing `resume_analyses` PostgreSQL table with `data_source="rule_based"`, no migration needed). Added `POST /api/v1/resumes/{resume_id}/score`, `GET /api/v1/resumes/{resume_id}/analyses`, and `GET /api/v1/resumes/{resume_id}/analyses/latest` on `feature/resume-scoring-backend`. Verified with Ruff (`All checks passed!`), full Pytest suite (`43/43` passing), and live PostgreSQL 18 (`hirelensdb`).
