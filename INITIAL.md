# INITIAL.md - Define Your Product

> Fill this out, then run `/generate-prp INITIAL.md`

---

## PRODUCT

**Name:** HookCut AI

**Description:** HookCut AI turns long-form YouTube videos (1–2 hours) into 3–5 short, vertical, hook-worthy teaser clips automatically. A user pastes a YouTube URL they own or have permission to process; the app downloads it, transcribes it with timestamps, uses AI to find the best moments, and renders 9:16 Shorts (30–60s) with burned-in captions, a suggested title, and hook text — ready to preview and download. Built for YouTube creators, podcasters, educators, interview channels, and content agencies who don't have time to manually scrub hours of footage for teaser clips.

**Type:** SaaS

---

## TECH STACK

| Layer | Choice |
|-------|--------|
| Backend | FastAPI + Python 3.11+ |
| Frontend | React + TypeScript + Vite |
| Database | PostgreSQL |
| Auth | JWT (email + password). Google OAuth deferred post-MVP to keep signup simple |
| UI | Tailwind CSS |
| Job Queue | Celery + Redis (Redis doubles as broker + result backend) |
| Video Download | yt-dlp |
| Audio/Video Processing | FFmpeg |
| Transcription | OpenAI Whisper API (segment-level timestamps) — no GPU needed on a small VPS |
| AI Clip Selection | OpenAI GPT-4o-mini over the timestamped transcript |
| File Storage | Local disk via a Docker volume (`/data/projects/{id}/...`) — no S3/object storage in MVP |
| Payments | None (explicitly out of scope for MVP) |
| Deployment | Docker Compose on a single Ubuntu Hostinger VPS |

**Why these choices (simplest reliable option for this MVP):**
- JWT-only auth avoids Google OAuth app-verification overhead for a buildathon timeline; it's additive later, not a rewrite.
- Whisper API + GPT-4o-mini (cloud) instead of self-hosted models — a CPU-only VPS can't reasonably run local Whisper/LLM inference fast enough for a good UX.
- Celery + Redis is the standard, well-documented pairing with FastAPI for "this takes several minutes" jobs, and Redis is a single extra container.
- Local disk storage keeps infra to one VPS with no external accounts; acceptable for MVP volume, revisit if disk fills up or multi-server scaling is needed.

---

## MODULES

### Module 1: Authentication (Built-in)

**Models:** User, RefreshToken

**Endpoints:**
- POST /auth/register, /auth/login, /auth/refresh
- GET /auth/me

**Pages:** /login, /register, /profile

---

### Module 2: Projects & Clip Generation (Core Module)

**Description:** The main workflow — a user submits a YouTube URL, confirms content rights, and the app produces downloadable vertical clips. A "Project" is one submitted video; each Project produces multiple "Clips".

**Models:**
```
Project:
  - id, user_id (FK)
  - youtube_url: str
  - video_title: str (nullable, populated after metadata fetch)
  - source_duration_seconds: int (nullable)
  - status: enum [pending, downloading, transcribing, analyzing, cutting, completed, failed]
  - progress_percent: int (0-100, coarse progress for the UI)
  - error_message: str (nullable)
  - rights_confirmed: bool
  - created_at, updated_at

Clip:
  - id, project_id (FK)
  - file_path: str
  - start_seconds: float
  - end_seconds: float
  - suggested_title: str
  - hook_text: str
  - order_index: int
  - created_at
```

**Endpoints:**
```
POST   /api/projects              - Submit YouTube URL + rights_confirmed checkbox, enqueues processing job
GET    /api/projects              - List current user's projects (history), newest first
GET    /api/projects/{id}         - Get one project: status, progress, error_message
DELETE /api/projects/{id}         - Delete project + its files
GET    /api/projects/{id}/clips   - List clips generated for a project
GET    /api/clips/{id}/download   - Download a clip's MP4 file
```

**Pages:**
```
/dashboard             - Project history list with status badges
/projects/new          - YouTube URL form + rights-confirmation checkbox
/projects/{id}         - Processing status/progress view (polls for updates)
/projects/{id}/clips   - Clip previews (inline video player) + download buttons
```

---

### Module 3: Video Processing Pipeline (Background Worker, no UI)

**Description:** A Celery task chain, kicked off when a Project is created. Each step updates `Project.status`/`progress_percent`; any failure sets `status=failed` and a human-readable `error_message` so the user sees a clear reason, not a stack trace.

```
1. validate_url     - Confirm it's a well-formed, reachable YouTube URL; fetch metadata (title, duration) via yt-dlp
2. download_video   - yt-dlp downloads the source video to local storage (only after rights_confirmed=true)
3. extract_audio    - ffmpeg extracts the audio track
4. transcribe       - Whisper API transcribes audio with segment timestamps
5. select_moments   - GPT-4o-mini analyzes the timestamped transcript, returns 3-5 candidate segments
                       (start, end, suggested_title, hook_text), each 30-60s
6. render_clips     - For each segment: ffmpeg cuts it, crops/scales to 9:16 (center-crop for MVP),
                       burns in captions generated from the transcript slice, outputs an MP4
7. finalize         - Save Clip rows, set Project.status = completed
```

---

### Module 4: Dashboard (Optional)

**Pages:** /dashboard, /settings

---

## MVP SCOPE

Must Have:
- [x] User registration/login
- [x] Simple landing page
- [x] Dashboard (project history)
- [x] YouTube URL submission form
- [x] Content-rights confirmation checkbox (required before download starts)
- [x] Processing status and progress display
- [x] Transcript generation (timestamped)
- [x] AI clip selection (3-5 candidate moments)
- [x] FFmpeg video cutting
- [x] Vertical 9:16 output
- [x] Burned-in subtitles
- [x] Suggested title + hook text per clip
- [x] Reference/link back to the full video per clip
- [x] Preview and MP4 download
- [x] Previous projects/history
- [x] Clear, human-readable error messages on failure

Explicitly Out of Scope for MVP:
- [ ] Payments/billing (no Stripe/Dodo integration)
- [ ] Google OAuth login
- [ ] Automated YouTube channel-ownership verification (rights are self-attested via checkbox)
- [ ] Cloud/object storage (S3, etc.) — local disk only
- [ ] Multi-server/horizontal scaling

---

## ACCEPTANCE CRITERIA

- [ ] Users can register and login
- [ ] A logged-in user can submit a YouTube URL, must check the rights-confirmation box before submission is accepted
- [ ] The dashboard shows all of a user's past and in-progress projects with current status
- [ ] A project detail page shows live processing progress and, on failure, a clear plain-language error message (not a raw exception)
- [ ] A completed project produces 3-5 vertical (9:16) MP4 clips, each 30-60 seconds, with burned-in captions
- [ ] Each clip has a suggested title and hook text displayed alongside its preview
- [ ] Users can preview each clip in-browser and download it as an MP4
- [ ] Long-running processing (download/transcribe/analyze/render) happens on a background worker, not the request thread
- [ ] The full stack (backend, frontend, worker, Postgres, Redis) runs via `docker-compose up` and is deployable to an Ubuntu Hostinger VPS
- [ ] 80%+ test coverage on backend business logic (pipeline steps, endpoints)
- [ ] Docker builds successfully

---

## RUN

```bash
/generate-prp INITIAL.md
/execute-prp PRPs/hookcut-ai-prp.md
```
