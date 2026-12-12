# HireLens AI

**Intelligent Career Intelligence & Placement Preparation Platform**

An AI-powered career intelligence platform featuring resume analysis, semantic job matching, intelligent mock interviews, personalized skill recommendations, DSA practice, and placement readiness analytics.

---

## 1. Project Objectives

HireLens AI helps university students prepare systematically for software engineering (SDE) and AI/ML placements by combining:
- **Explainable AI Resume Analysis** (PDF/DOCX parsing, NLP skill extraction, structured Gemini critique).
- **Semantic Job Matching** (Sentence Transformers + Scikit-learn role classification + Adzuna listings).
- **RAG-Powered Mock Interviews** (FAISS retrieval + structured Gemini answer evaluation).
- **Skill-Gap & Learning Roadmaps** (non-LLM weighted recommendation algorithm + YouTube Data API).
- **DSA Practice** (problem bank + isolated Judge0 sandbox execution).
- **Placement Readiness Analytics** (persisted progress tracking in PostgreSQL).

---

## 2. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | Angular, TypeScript, Tailwind CSS, Lucide Icons, Chart.js |
| **Backend** | Python, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic |
| **Database** | PostgreSQL |
| **AI / LLM / RAG** | Google Gemini API, LangChain, FAISS |
| **ML / Deep Learning** | Scikit-learn, Sentence Transformers, PyTorch, Hugging Face Transformers |
| **Document Parsing** | PyMuPDF, `python-docx` |
| **Testing & DevOps** | Pytest, Ruff, Docker, Docker Compose, GitHub Actions |

---

## 3. System Architecture & Database Design

Detailed diagrams and schemas are maintained in:
- [System Architecture](docs/architecture.md) — Layered architecture, lazy-loaded ML caching, Live/Demo external API mode, and Mermaid flowchart.
- [Database Design](docs/database-design.md) — Complete Mermaid ER diagram covering all 18 core domain tables plus `refresh_tokens` for JWT rotation/revocation.

---

## 4. Repository Structure

```text
hirelens-ai/
├── .github/workflows/      # CI pipelines
├── backend/                # FastAPI application, SQLAlchemy models, Alembic, tests
├── frontend/               # Angular minimal SaaS frontend
├── ml/                     # Datasets, preprocessing, training, evaluation, notebooks
├── docs/                   # Architecture, ER diagrams, API & ML methodology docs
├── docker/                 # Nginx & container configs
├── docker-compose.yml
├── .env.example
├── PROJECT_PROGRESS.md
└── README.md
```

---

## 5. Setup Instructions

### Prerequisites
- Python 3.11+
- PostgreSQL 16+ (or Docker Desktop)
- Node.js 20 LTS & Angular CLI (for frontend development)

### Environment Configuration
1. Copy the template environment file:
   ```bash
   cp .env.example .env
   ```
2. Update `POSTGRES_*`, `DATABASE_URL`, `SYNC_DATABASE_URL`, and `JWT_SECRET_KEY` in `.env`.
3. External API keys (`GEMINI_API_KEY`, `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `JUDGE0_API_KEY`, `YOUTUBE_API_KEY`) are optional during local setup: when omitted, HireLens AI runs external features in clearly labeled **Demo Mode**.

### Docker Setup (Full Stack)
```bash
docker compose up --build
```

---

## 6. External API Modes (Live vs. Demo)

HireLens AI routes all third-party integrations through a centralized backend service layer (`backend/app/integrations/`):
- **Live Mode**: Activated when valid API credentials are configured in `.env`.
- **Demo Mode**: Activated automatically when credentials are missing or `EXTERNAL_MODE=demo`. Responses explicitly set `data_source: "demo"` and display a **Demo Mode** badge in the UI so demonstration data is never confused with live external API results.

---

## 7. Security Practices

- **Argon2** password hashing (`argon2-cffi` / `pwdlib`).
- **JWT access + refresh tokens** with database-backed token revocation on refresh rotation and logout.
- Strict CORS allowlist, file upload MIME/size validation, rate limiting, and isolated Judge0 execution (no untrusted code execution on the backend).
- Secrets are stored exclusively in `.env` (never committed to Git).

---

## 8. Author & Academic Information

- **Author:** Charmi (`https://github.com/Charmi311/hirelens-ai`)
- **Program:** MScIT Major Academic Project
- **Institution:** Dhirubhai Ambani University (DAU), India
