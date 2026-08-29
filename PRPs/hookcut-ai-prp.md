# PRP: HookCut AI

> Implementation blueprint for parallel agent execution

---

## METADATA

| Field | Value |
|-------|-------|
| **Product** | HookCut AI |
| **Type** | SaaS |
| **Version** | 1.0 |
| **Created** | 2026-08-29 |
| **Complexity** | High (background video pipeline + external AI/media services, beyond standard CRUD) |

---

## PRODUCT OVERVIEW

**Description:** HookCut AI turns long-form YouTube videos (1–2 hours) into 3–5 short, vertical, hook-worthy teaser clips automatically. A user pastes a YouTube URL they own or have permission to process; the app downloads it, transcribes it with timestamps, uses AI to find the best moments, and renders 9:16 Shorts (30–60s) with burned-in captions, a suggested title, and hook text — ready to preview and download.

**Value Proposition:** Creators, podcasters, educators, interview channels, and content agencies waste hours manually scrubbing long recordings for teaser-worthy moments and hand-editing vertical clips. HookCut AI collapses that into a paste-a-link workflow.

**MVP Scope:**
- [ ] User registration/login (JWT)
- [ ] YouTube URL submission with rights-confirmation checkbox
- [ ] Background pipeline: download → transcribe → AI moment selection → FFmpeg render
- [ ] 3–5 vertical (9:16) MP4 clips per project, 30–60s, with burned-in captions
- [ ] Suggested title + hook text per clip
- [ ] Processing status/progress + clear error messages
- [ ] Project/clip history dashboard with preview and download

---

## TECH STACK

| Layer | Technology | Skill Reference |
|-------|------------|-----------------|
| Backend | FastAPI + Python 3.11+ | skills/BACKEND.md |
| Frontend | React + TypeScript + Vite | skills/FRONTEND.md |
| Database | PostgreSQL + SQLAlchemy | skills/DATABASE.md |
| Auth | JWT + bcrypt (email/password only; Google OAuth deferred post-MVP) | skills/BACKEND.md |
| UI | Tailwind CSS | skills/FRONTEND.md |
| Job Queue | Celery + Redis (broker + result backend) | skills/DEPLOYMENT.md |
| Video Download | yt-dlp (invoked from Celery worker) | skills/BACKEND.md |
| Media Processing | FFmpeg (audio extraction, 9:16 crop, caption burn-in) | skills/BACKEND.md |
| Transcription | OpenAI Whisper API (segment timestamps) | skills/BACKEND.md |
| AI Clip Selection | OpenAI GPT-4o-mini over timestamped transcript | skills/BACKEND.md |
| File Storage | Local disk via Docker volume (`/data/projects/{id}/...`) | skills/DEPLOYMENT.md |
| Testing | pytest + RTL | skills/TESTING.md |
| Deployment | Docker Compose on Ubuntu Hostinger VPS | skills/DEPLOYMENT.md |
| Payments | None (out of scope for MVP) | — |

---

## DATABASE MODELS

### User Model
- id, email, hashed_password, full_name, is_active, is_verified, created_at

### RefreshToken Model
- id, user_id (FK), token, expires_at, created_at

### Project Model
- id, user_id (FK)
- youtube_url: str
- video_title: str (nullable)
- source_duration_seconds: int (nullable)
- status: enum [pending, downloading, transcribing, analyzing, cutting, completed, failed]
- progress_percent: int (0–100)
- error_message: str (nullable)
- rights_confirmed: bool
- created_at, updated_at

### Clip Model
- id, project_id (FK, cascade delete)
- file_path: str
- start_seconds: float
- end_seconds: float
- suggested_title: str
- hook_text: str
- order_index: int
- created_at

---

## MODULES

### Module 1: Authentication
**Agents:** DATABASE-AGENT + BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /auth/register | Create account |
| POST | /auth/login | Get tokens |
| POST | /auth/refresh | Refresh token |
| GET | /auth/me | Current user |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /login | LoginPage | LoginForm |
| /register | RegisterPage | RegisterForm |
| /profile | ProfilePage | ProfileForm |

---

### Module 2: Projects & Clip Generation (Core Module)
**Agents:** DATABASE-AGENT + BACKEND-AGENT + FRONTEND-AGENT + DEVOPS-AGENT (worker infra)

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/projects | Submit YouTube URL + rights_confirmed, enqueue Celery job |
| GET | /api/projects | List current user's projects, newest first |
| GET | /api/projects/{id} | Get project status/progress/error_message |
| DELETE | /api/projects/{id} | Delete project + its files |
| GET | /api/projects/{id}/clips | List clips for a project |
| GET | /api/clips/{id}/download | Download a clip's MP4 |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /projects/new | NewProjectPage | UrlSubmitForm, RightsCheckbox |
| /projects/{id} | ProjectStatusPage | ProgressBar, StatusBadge, ErrorBanner (polls GET /api/projects/{id}) |
| /projects/{id}/clips | ClipResultsPage | ClipCard (video preview), DownloadButton |

---

### Module 3: Video Processing Pipeline (Background Worker)
**Agents:** BACKEND-AGENT (task logic) + DEVOPS-AGENT (Celery/Redis wiring)

**No HTTP endpoints or pages** — this is a Celery task chain triggered when Module 2's `POST /api/projects` enqueues a job. Each step updates `Project.status` / `progress_percent`; any failure sets `status=failed` with a human-readable `error_message`.

| Step | Task | Description |
|------|------|-------------|
| 1 | `validate_url` | Confirm well-formed/reachable YouTube URL; fetch metadata (title, duration) via yt-dlp |
| 2 | `download_video` | yt-dlp downloads source video to local storage (only if `rights_confirmed=true`) |
| 3 | `extract_audio` | ffmpeg extracts audio track |
| 4 | `transcribe` | Whisper API transcribes audio with segment timestamps |
| 5 | `select_moments` | GPT-4o-mini analyzes transcript, returns 3–5 segments (start, end, suggested_title, hook_text), 30–60s each |
| 6 | `render_clips` | ffmpeg cuts each segment, center-crops/scales to 9:16, burns in captions from the transcript slice, outputs MP4 |
| 7 | `finalize` | Persist Clip rows, set `Project.status = completed` |

---

### Module 4: Dashboard
**Agents:** FRONTEND-AGENT

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /dashboard | DashboardPage | ProjectHistoryList, StatusBadge |
| /settings | SettingsPage | AccountSettingsForm |

---

## PHASE EXECUTION PLAN

**Phase 1: Foundation (4 agents in parallel)**
- DATABASE-AGENT: User, RefreshToken, Project, Clip models + Alembic migrations, database.py
- BACKEND-AGENT: main.py, config.py, project structure, Celery app config
- FRONTEND-AGENT: Vite setup, folder structure, Tailwind config, base components
- DEVOPS-AGENT: Docker Compose (backend, frontend, postgres, redis, celery-worker), env files

**Validation Gate 1:** `alembic upgrade head`, `npm install`, `docker-compose config`

**Phase 2: Modules (backend + frontend parallel per module)**
- Auth Module: JWT endpoints + Login/Register/Profile pages
- Projects Module: CRUD endpoints + submission/status/clip-preview pages
- Video Processing Pipeline: Celery tasks (yt-dlp, ffmpeg, Whisper API, GPT-4o-mini) wired to Project status
- Dashboard Module: history list + settings page

**Validation Gate 2:** `ruff check backend/`, `mypy`, `npm run lint`, `npm run type-check`, verify `ffmpeg` and `yt-dlp` binaries are present in the worker image

**Phase 3: Quality (3 agents in parallel)**
- TEST-AGENT: pytest (incl. mocked pipeline steps) + RTL tests, 80%+ coverage
- REVIEW-AGENT: Security audit (secrets handling, file path traversal on clip downloads, rights-confirmation enforcement), performance review
- RESEARCH-AGENT: Validate yt-dlp/FFmpeg/Whisper/GPT-4o-mini integration best practices

**Final Validation:** Full test suite, `docker-compose up -d`, health checks on API and worker

---

## VALIDATION GATES

| Gate | Commands |
|------|----------|
| 1 | `alembic upgrade head`, `npm install`, `docker-compose config` |
| 2 | `ruff check backend/`, `npm run type-check`, `ffmpeg -version`, `yt-dlp --version` (inside worker container) |
| 3 | `pytest --cov --cov-fail-under=80`, `npm test` |
| Final | `docker-compose up -d`, `curl localhost:8000/health`, confirm `celery-worker` container is running |

---

## ENVIRONMENT VARIABLES

```env
DATABASE_URL=postgresql://user:password@localhost:5432/hookcut
SECRET_KEY=your-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REDIS_URL=redis://redis:6379/0
CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/1
OPENAI_API_KEY=your-openai-key
STORAGE_PATH=/data/projects
VITE_API_URL=http://localhost:8000
```

---

## NEXT STEP

Execute with parallel agents:
`/execute-prp PRPs/hookcut-ai-prp.md`
