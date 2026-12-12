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

## Phase 2 — Foundation (Current Phase)
- [x] Initialize local Git repository (`main` branch) and repository directory structure
- [x] Configure `.gitignore`, `.env.example`, `LICENSE`, `README.md`, `PROJECT_PROGRESS.md`
- [x] Configure `docker-compose.yml`, backend/frontend `Dockerfile`s, and `docker/nginx.conf`
- [ ] Set up FastAPI modular skeleton (`core`, `db`, `models`, `schemas`, `services`, `api/v1`)
- [ ] Implement PostgreSQL schema + Alembic initial migration
- [ ] Implement Argon2 password hashing, JWT access + refresh rotation, and logout revocation
- [ ] Set up Angular minimal workspace (design tokens, sidebar shell, auth pages, dashboard shell)
- [ ] Run backend & integration tests and verify end-to-end auth + DB connectivity

## Phase 3 — AI Resume Analyzer
- [ ] PDF/DOCX upload validation and text extraction (`PyMuPDF`, `python-docx`)
- [ ] Canonical skill taxonomy + NLP skill extraction
- [ ] Explainable resume scoring rubric
- [ ] Centralized Gemini integration (`Live Mode` / `Demo Mode`) + resume history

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
