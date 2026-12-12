# HireLens AI — System Architecture

## 1. Architectural Overview

HireLens AI uses a **layered modular monolith** for the backend paired with an **Angular SPA** frontend, an **in-process ML/RAG inference engine** with lazy loading, and a **centralized external integration layer** supporting explicit **Live Mode** and **Demo Mode**.

```mermaid
flowchart LR
    subgraph Client["Frontend (Angular + Tailwind CSS + Chart.js)"]
        UI["Minimal SaaS Workspace (Linear/Notion Style)"]
        AuthInt["JWT Auth & Refresh Interceptor"]
    end

    subgraph Backend["FastAPI Modular Backend (/api/v1)"]
        Security["Security Layer (CORS, Rate Limiter, Argon2, JWT Verification)"]
        Routers["Domain Routers (Auth, Resume, Jobs, Interview, Roadmap, DSA, Dashboard)"]
        Services["Business Services"]
        MLCache["Lazy-Loaded ML Registry (SentenceTransformers, Sklearn, FAISS)"]
        ExtLayer["Centralized External Integrations (Live Mode / Demo Mode)"]
    end

    subgraph Storage["Persistence Layer"]
        PG[("PostgreSQL (18 Core Tables + RefreshTokens)")]
        Vec[("FAISS Vector Store")]
        Uploads[("Local Resume Storage")]
    end

    subgraph External["External APIs (Env-Configured)"]
        Gemini["Google Gemini API"]
        Adzuna["Adzuna Jobs API"]
        Judge0["Judge0 Sandbox API"]
        YouTube["YouTube Data API v3"]
        HF["Hugging Face Hub"]
    end

    UI --> AuthInt --> Security --> Routers --> Services
    Services --> MLCache
    Services --> ExtLayer
    Services --> PG
    Services --> Uploads
    MLCache --> Vec
    MLCache --> HF
    ExtLayer --> Gemini
    ExtLayer --> Adzuna
    ExtLayer --> Judge0
    ExtLayer --> YouTube
```

---

## 2. Key Architectural Decisions

### A. Argon2 + JWT Access/Refresh Rotation & Revocation
- Passwords are hashed using **Argon2id**.
- Login issues a short-lived **access JWT** (`30 min`) and a longer-lived **refresh token** (`7 days`) carrying a unique `jti`.
- Refresh tokens (hashed) are stored in PostgreSQL (`refresh_tokens`). On `/auth/refresh`, the old refresh token is revoked and a new pair is issued (rotation). On `/auth/logout`, the active refresh token(s) are marked `revoked_at` so they cannot be reused.

### B. Lazy-Loaded & Cached ML Models
- Embedding (`sentence-transformers/all-MiniLM-L6-v2`) and Scikit-learn classification models are **not** imported at module load time if `ML_LAZY_LOAD=true`.
- Instead, a thread-safe singleton registry loads each model on first request (or optional background warmup), caches the instance in memory, and keeps FastAPI boot time fast and predictable.

### C. Explicit Live Mode vs. Demo Mode
- Every external client (`GeminiClient`, `AdzunaClient`, `Judge0Client`, `YouTubeClient`) checks `EXTERNAL_MODE` (`auto` | `live` | `demo`) and credential availability.
- API responses and persisted records tag `data_source` (`"live"` or `"demo"`).
- Untrusted user code in the DSA module is **never** executed via `exec()` or `subprocess` on the backend; it uses Judge0 in Live Mode and deterministic test/preview feedback in Demo Mode.

### D. Phased ML/DL Delivery
1. **First ML Deliverables (Phase 4)**: NLP skill extraction, Sentence Transformer semantic similarity matching, and Scikit-learn job-role baseline classifier.
2. **Post-Core DL Deliverable**: Fine-tuned PyTorch / Hugging Face transformer experiment comparing accuracy, macro-F1, latency, and memory against the Scikit-learn baseline.
