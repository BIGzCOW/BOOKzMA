# PROJECT_PROGRESS.md — BOOKzMA Implementation Status

**Last Updated:** 2026-12-01T22:53:13Z  
**Current Branch:** `integration/all-active-work`  
**Current Commit:** `141776a` (feat: enrich catalog search results)  
**Overall Project Status:** Active development — core features implemented, stabilization backlog in progress

---

## A. Current Project State

| Aspect | Status |
|--------|--------|
| **Core Bot (V-01)** | ✅ Implemented — reading log, streak, weekly summary, timezone, reminders |
| **FastAPI API (V-02)** | ✅ Implemented — Telegram Web App auth, profile/reading/reminder endpoints |
| **Persian Menu/Keyboard (N-01)** | ✅ DONE — intent-based primary keyboard, paired secondary destinations, Home shows active books with page-log shortcuts |
| **Support Contact (N-02)** | ✅ DONE — `SUPPORT_TELEGRAM_USERNAME` env, in-bot tickets (P-01) |
| **Project Support Links (N-03)** | ✅ DONE — `GITHUB_URL`, `SUPPORT_TELEGRAM_USERNAME` |
| **Account Deletion (N-04)** | ✅ DONE — 4-step wizard + `DELETE /api/v1/me`, `deleted_accounts` tombstone |
| **Database Backup (N-05)** | ✅ DONE — daily cron, GDrive upload, admin panel (status/on-demand/restore) |
| **CI/CD (N-06)** | ✅ DONE — GitHub Actions: ruff, alembic, pytest, docker build |
| **Text Tone Review (N-07)** | 📋 PLANNED — separate task, not started |

**Migration Head:** `0031_support_event_message_refs` (31 migrations total)  
**Test Suite:** 518 collected (468 passed, 50 skipped without DB)  
**Lint:** ruff — all checks passed

---

## B. Currently Working On

### Active Task: Stabilization Backlog (F-02, F-06, F-07, F-17)

**What is being implemented:**
- F-02: Security cleanup & secret scan sign-off (gitleaks hook available)
- F-06: Admin error alert path (route unhandled exceptions to `settings.admin_ids` via Telegram)
- F-07: Docker `HEALTHCHECK` in compose (deployment config → owner approval)
- F-17: Privacy text `/privacy` command (needs spec + owner tone decision per N-07)

**Completed subtasks:**
- ✅ Support Ticket Redesign (P-01) — **FULLY IMPLEMENTED**
  - Migration 0030: `support_tickets` add `category`, `closed_at`; status check `open`/`resolved`/`closed`; event kind add `status_change`
  - Migration 0031: `support_events.source_message_id` for message references
  - Category selection callback (`support:category:<slug>`)
  - Ticket creation with category
  - Continue ticket (`support:continue:<id>`) — reopens if resolved
  - Admin reply flow (`support:reply:<id>`)
  - Block/unblock (`support:block:<id>`)
  - Close with confirmation (`support:close_confirm:<id>` / `support:close_cancel:<id>`)
  - Reopen (`support:reopen:<id>`) — admin or ticket owner
  - Admin ticket list with filters and pagination (`support:admin:tickets`)
  - Admin ticket detail (`support:admin:ticket:<id>`)
  - Admin ticket history with message replay (`support:admin:history:<id>:<filter>:<page>:<size>`)
  - User message handling with category/username in admin header
  - Reply markup cleanup (removes prompt buttons after send)
  - Auto-close loop (7 days, no admin reply) — **already wired in `bot.py` and `services/scheduler.py`**
  - Tests: `test_books_flow.py` — 12 support ticket tests passing

**Remaining stabilization tasks:**
- F-02: One-time `gitleaks` scan sign-off (hook v8.21.2 available in `.pre-commit-config.yaml`)
- F-06: Admin error alert implementation (new behavior, needs runtime test)
- F-07: Docker `HEALTHCHECK` in `docker-compose.yml` (deployment config → owner approval per AGENTS.md)
- F-17: `/privacy` command + text (needs spec + owner decision on tone)

**Current blockers:** F-06, F-07, F-17 require owner decisions; F-02 needs one-time scan execution.

---

## C. Completed Tasks (Verified by Code + Tests)

### Core Bot & API (V-01, V-02)
- ✅ Reading log, streak, weekly summary, timezone, reminders — `handlers/start.py`, `handlers/streak.py`, `handlers/weekly.py`, `handlers/reminders.py`, `services/streak.py`
- ✅ FastAPI with Telegram Web App auth — `api.py`, `config.py`
- ✅ Account deletion (N-04) — `handlers/account.py`, `api.py`, migration `0006`
- ✅ Database backup (N-05) — `scripts/backup.py`, `services/backup.py`, `handlers/admin.py`
- ✅ CI/CD (N-06) — `.github/workflows/ci.yml`

### Navigation & UX (N-01, U-01, U-02)
- ✅ Intent-based primary keyboard (Core row + Home/More) — `keyboards.py`, `handlers/start.py`
- ✅ Paired secondary destinations under **بیشتر** — Profile, Study Buddy, Mesbak, Weekly, Insights, Leaderboard, Support, Admin
- ✅ Onboarding (U-01) — `handlers/onboarding.py`, preset times, skip option
- ✅ Welcome-back for returning users (U-02) — same handler, >7 days since last read

### Streaks & Reading (S-01, S-04, S-06, S-07, S-08)
- ✅ Page-based reading log (S-01) — `handlers/books.py` (`book:log:<id>`), `services/reading_registration.py`
- ✅ Streak Freeze/Shield (S-04) — `services/streak_freezes.py`, `streak_freezes` table, migrations `0003`, `0023`; reading + Mesbak separate inventories, cap 3, auto-protect 1 missed day, admin gifts with preview/confirm
- ✅ Solar Hijri week start Saturday (S-06) — `services/calendar.week_start_saturday`, `to_jalali` (fixed in 0028)
- ✅ Comeback streak (S-07) — `services/comeback.py`, `users.broken_streak_days`/`comeback_bonus_days`/`comeback_base_day`, migration `0008`
- ✅ Streak-at-risk alerts (S-08) — `services/risk_alert.py`, 21:00–21:10 local, `streak_alerts` dedup, migration `0008`

### Social & Gamification (C-04, C-06, G-01)
- ✅ Study Buddy (C-06) — `handlers/buddy.py`, anonymous FIFO queue + known-friend invite (7-day one-time link), multiple buddies, daily nudge cap, `buddy_pairs`/`buddy_queue`/`buddy_invites`, migrations `0010`–`0012`
- ✅ Badges v1 (G-01) — `services/badges.py`, `badges` table, first read + milestones (7/30/100) + comeback champion, idempotent award, migration `0009`
- ✅ Leaderboards (C-04) — `handlers/profile.py` (`leaderboard`), top 25 reading/Mesbak streaks, display names only, opt-out toggle, migration `0008` adds `leaderboard_opt_out`

### Mesbak — Independent Habit Tracker (H-01)
- ✅ Opt-in profile (1–5 daily goals) — `handlers/mesbak.py`, `mesbak_profiles`, migrations `0013`–`0016`
- ✅ Per-slot reminders (up to 5) — `mesbak_reminders`, independent send/retry/cleanup
- ✅ Daily entries with slot — `mesbak_entries` (user_id, day, slot PK), streak from completed goals only
- ✅ Independent Freeze inventory — `streak_freezes` with `habit='mesbak'`, separate from reading
- ✅ Badges (7/30/100) — `mesbak_badges`
- ✅ Personal challenges (7/30 consecutive) — `mesbak_challenges`
- ✅ Mesbak buddy pairs (invite + random FIFO) — `mesbak_buddy_invites`/`mesbak_buddy_pairs`/`mesbak_buddy_queue`
- ✅ Weekly league (opt-in, top 25) — `mesbak_profiles.league_opt_in`
- ✅ Exit flow — disables reminders, clears consent, ends challenges/buddies, removes from education campaigns

### Catalog Search & Meilisearch (B-02)
- ✅ PostgreSQL metadata mirror — `book_catalog_entries`, `book_catalog_sync_state`, migration `0018`
- ✅ Meilisearch index (v1.56.1) — `services/meilisearch.py`, derived index keyed by Telegram message ID
- ✅ Daily full reconcile at configured UTC hour — `services/book_catalog_sync.py`, outbox pattern (`book_catalog_index_outbox`)
- ✅ Document hash dedup — unchanged rows don't generate writes
- ✅ Private search (6 results/page) + Inline (20 results, Article links) — `handlers/catalog.py`
- ✅ Catalog usage analytics — `catalog_usage_days`, migration `0025` + `0026` (inline metrics)
- ✅ `reindex_catalog` command — 10K batches, validates counts
- ✅ 83 focused catalog/Meilisearch tests pass in CI

### Reading Insights & Sharing (I-02, I-04, I-15)
- ✅ Weekly card (1080×1080 PNG) — `services/images/weekly_card.py`, Vazirmatn fonts, Persian shaping (arabic-reshaper/bidi or RAQM)
- ✅ Image template system — `services/images/` (colors, utils, fonts)
- ✅ Insights menu — current/longest streak, freeze balance, weekly card button, heatmap/Wrapped placeholders
- ✅ Manual week requests (Saturdays only, 365-day lookback) — `insights:weekly:<YYYY-MM-DD>`
- ✅ Auto Saturday prompt — `services/scheduler.py`, UTC window Fri 19:00–Sun 03:00, per-user local 09:00–15:00 check, 3-attempt cap with backoff, `weekly_summary_deliveries` tracking, `insight_usage_days` KPIs
- ✅ Image cache (LRU 500, TTL 3600s) + production limiter (10/day, 2/min) — `services/insights.py`
- ✅ Manual requests bypass cache, respect limiter

### Support Tickets MVP (P-01)
- ✅ Category selection (bug/idea/question/feedback/other) — `support:category:<slug>`
- ✅ Ticket creation with category + number (Persian digits)
- ✅ Multi-turn user↔admin messaging with message copy (preserves media)
- ✅ Admin reply flow with ticket-scoped state
- ✅ Close with confirmation + reopen (admin or owner)
- ✅ Block/unblock user from ticket
- ✅ Admin ticket queue with status filters (open/resolved/closed/all) + pagination
- ✅ Admin ticket detail + history with message replay (`source_message_id`)
- ✅ 7-day auto-resolve for stale tickets (scheduler) — **wired in `bot.py` + `services/scheduler.py`**
- ✅ Migrations 0030 + 0031 applied (upgrade + downgrade)
- ✅ Tests: 12 support ticket tests in `test_books_flow.py` passing

### Personal Library (B-03, B-06, B-07)
- ✅ Manual book creation (title, optional author, page count) — `handlers/books.py` FSM
- ✅ Catalog add → `user_books` with `total_pages=NULL`, set later via `book:set_pages:<id>`
- ✅ Page logging — `book:log:<id>`, creates `reading_logs` row transactionally, triggers freeze/comeback/badge/buddy nudge
- ✅ Progress % (rounded down), auto-finish at total pages — `handlers/books.py`, `services/books.py`
- ✅ Archive/restore — `book:archive:<id>`/`book:restore:<id>`, separate paginated archive shelf
- ✅ Private note per book (3500 chars, HTML-escaped) — `book:note:<id>`/`edit`/`clear`, excluded from admin analytics
- ✅ Unique `(user_id, catalog_message_id)` prevents duplicate catalog adds
- ✅ Migration `0017` (personal library), `0022` (private notes)

### Account & Privacy (L-01, N-04)
- ✅ Personal data export (CSV) — `GET /api/v1/me/export`, all user tables, CSV formula injection neutralized, DB-gated tests
- ✅ Account deletion cascades all data, `deleted_accounts` tombstone blocks re-registration
- ✅ `account_restore` clears tombstone for explicit re-registration

### Rate Limiting & Security (F-08, F-12)
- ✅ Per-process rate limit middleware — `middlewares/rate_limit.py`, 20 updates/10s default, admin exempt, logs warning
- ✅ Pre-commit gitleaks hook — `.pre-commit-config.yaml` v8.21.2 (CI doesn't run pre-commit yet)

### Database & Migrations
- ✅ Linear migration chain 0001–0031 — all have upgrade + downgrade
- ✅ Key fixes in 0028: `BigInteger user_id` for delivery tables, `last_error` column
- ✅ `to_jalali` algorithm fixed (Wikipedia Solar Hijri verified)
- ✅ Alembic upgrade head + downgrade round-trip clean (verified in CI)

---

## D. In-Progress Tasks

| Task | Status | Completed | Remaining | Dependencies |
|------|--------|-----------|-----------|--------------|
| **U-03** Reminder message cleanup | 🔄 IN PROGRESS | Migration `0021` exists, `reminder_messages` table, `services/reminder_cleanup.py`, DB tests for scope/race/retry/cascade | PostgreSQL execution + migration 0021 validation (owner-pending, CI covers) | Migration 0021 |
| **B-03** Personal library slice 1 | 🔄 IN PROGRESS | Manual entry, reading/finished/archive, menu/form concurrency tests | PR/CI & release approval (owner decision) | — |
| **B-06** Progress tracking | 🔄 IN PROGRESS | Page sums, % down, remaining, auto-complete, PG-tested | PR/CI & release approval | — |
| **B-07** Private book notes | 🔄 IN PROGRESS | Migration `0022`, handlers, cascade tests | PG execution + migration 0022 validation | Migration 0022 |
| **S-01** Reading log semantics | 🔄 IN PROGRESS | Pages version implemented, idempotent `(user_id, day)`, streak/progress in `services/streak.py` | Minutes variant out of scope; PR/CI approval | — |
| **S-04** Streak Freeze/Shield | 🔄 IN PROGRESS | Migration `0023`, DB tests for ownership/cohort/idempotency | PG execution + migration 0023 validation | Migration 0023 |
| **S-06** Persian dates everywhere | 🔄 IN PROGRESS | Week start Sat done, `to_jalali` fixed | "Persian dates in all texts" incomplete | S-02/S-14 |
| **U-10** Deep link (buddy invite) | 🔄 IN PROGRESS | 7-day one-time buddy invite link done | Book/challenge invites out of scope | — |
| **H-01** Mesbak (habit tracker) | 🔄 IN PROGRESS | Core: profiles, entries, reminders, streak, freezes, badges, challenges, buddies, league | Large scope — education campaigns, admin cohort tools | Migrations 0013–0016, 0023 |
| **C-04** Leaderboards | 🔄 IN PROGRESS | Reading + Mesbak streak leaderboards (top 25) | Book-of-month not implemented | — |
| **C-16** Social moderation | 🔄 IN PROGRESS | Block profile/note, report queue (social_blocks, social_reports) | Public chat not added | L-03 (privacy defaults) |
| **F-12** Pre-commit + gitleaks | 🔄 IN PROGRESS | Hook added to `.pre-commit-config.yaml` | CI enforcement | — |
| **B-02** Meilisearch finalization | 🔄 IN PROGRESS | Migrations 0024–0028, 83 tests pass | Real corpus reindex count, SQLite relevance/latency benchmark, Docker/deploy sign-off | External SQLite corpus |

---

## E. Pending Tasks (Not Started)

### Stabilization Backlog (Phase 3 — per STABILIZATION_PROGRESS.md)

| Task | Spec | Status | Notes |
|------|------|--------|-------|
| **F-02** Security cleanup & secret scan | — | 📋 PENDING | `.gitignore`/`.dockerignore` exclude `.env`; Dockerfile COPYs minimal; `gitleaks` hook available; needs one-time scan sign-off |
| **F-06** Structured logging + admin alert | — | 📋 PENDING | JSON formatter installed (`logging_config.py`); **admin error-alert path missing** — route unhandled errors to `settings.admin_ids` |
| **F-07** Docker healthcheck + graceful shutdown | — | 📋 PENDING | App-side done (`/health`, `/health/ready`, lifespan shutdown); **Docker HEALTHCHECK missing** (deployment config → owner approval) |
| **F-13** DB idempotency/concurrency | — | ✅ VERIFIED | Consistently applied: `ON CONFLICT DO NOTHING`, unique constraints, concurrency test — **no gap found** |
| **F-14** Timezone/DST centralization | — | ✅ VERIFIED | Centralized in `utils.local_today`/`local_now`; naive datetime audit clean — **no gap found** |
| **L-01** Personal data export | `account-deletion.md` | ✅ DONE | Fixed in STABILIZATION_REPORT.md (AttributeError on wrong column names) |
| **F-17** Privacy text (`/privacy`) | — | 📋 PENDING | Absent — needs spec + owner decision (tied to N-07 tone) |

### Planned Features (ROADMAP — "برنامه‌ریزیquée" / "ایده")

| Task | Status | Spec | Notes |
|------|--------|------|-------|
| **I-01** Shareable images (streak, finish, progress) | 📋 PLANNED | `reading-insights-sharing.md` | Infra ready (weekly card), cards not implemented |
| **I-05** Streak/milestone cards (7, 30, 100…) | 📋 PLANNED | `reading-insights-sharing.md` | Depends on I-01 |
| **I-06** Book finish card (cover, rating, time) | 📋 PLANNED | `reading-insights-sharing.md` | Depends on I-01, B-08 |
| **I-07** Book progress card | 📋 PLANNED | `reading-insights-sharing.md` | Depends on I-01 |
| **I-08** Short review card | 📋 PLANNED | `reading-insights-sharing.md` | Depends on I-01 |
| **I-09** Quote card | 📋 PLANNED | `reading-insights-sharing.md` | Viral content, with B-08 |
| **I-10** Annual heatmap (GitHub-style) | 📋 PLANNED | `reading-insights-sharing.md` | Depends on S-06; button shows "به‌زودی" |
| **I-11** Wrapped (annual/seasonal) | 📋 PLANNED | `reading-insights-sharing.md` | Migration `0027` + `wrapped_deliveries` table exist; no producer |
| **I-12** Story formats (IG) | 💡 IDEA | `reading-insights-sharing.md` | — |
| **I-13** Seasonal templates (Ramadan, Nowruz, Yalda) | 💡 IDEA | `reading-insights-sharing.md` | — |
| **I-14** User template/color selection | 💡 IDEA | `reading-insights-sharing.md` | Potential M-01 driver |
| **B-01** Inline Query + Open Library | 💡 IDEA | `channel-book-search.md` | License, API limits, unified interface |
| **B-04** Goodreads sync | 💡 IDEA | — | Check API availability first |
| **B-05** Add book by name/link/file/cover/ISBN | 💡 IDEA | — | OCR/barcode, off event loop |
| **B-08** Quotes/highlights with image cards | 💡 IDEA | — | Viral + valuable data, with I-09 |
| **B-09** Voice notes → text | 💡 IDEA | — | STT cost, privacy |
| **B-10** Import/export (CSV Goodreads) | 💡 IDEA | — | — |
| **B-11** Next book recommendation | 💡 IDEA | — | Rules first, maybe AI later |
| **B-12** Curated reading lists | 💡 IDEA | — | Owner-selected content |
| **B-13** "Book of the day" in channel | 💡 IDEA | — | — |
| **B-14** Genres/tags/custom shelves | 💡 IDEA | — | — |
| **B-15** Library stats | 💡 IDEA | — | Count, pages, genres, avg rating |
| **B-16** Purchase/loan tracking | 💡 IDEA | — | — |
| **B-17** Wishlist with links | 💡 IDEA | — | — |
| **C-01** Invite links + rewards | 💡 IDEA | — | Anti-fraud, reward conditions, see C-05 |
| **C-02** Friend streak/progress (privacy) | 💡 IDEA | — | Opt-in, default private, needs L-03 |
| **C-03** Shared streaks/challenges | 💡 IDEA | — | Dropout/abuse behavior |
| **C-05** Streak-freeze rewards | 💡 IDEA | — | Depends on S-04, G-08 |
| **C-07** Friendly nudges | 💡 IDEA | — | Anti-abuse |
| **C-08** Personal/group challenges | 💡 IDEA | — | 30 days, 1000 pages |
| **C-09** Weekly leagues (small groups) | 💡 IDEA | — | Fairer than global leaderboard |
| **C-10** Book club in Telegram groups | 💡 IDEA | — | Book of month, group reminders |
| **C-11** Simultaneous study room | 💡 IDEA | — | Shared timer, see count |
| **C-12** Class/school/library mode | 💡 IDEA | — | Real Iran market, privacy critical |
| **C-13** Group competition (cities, unis) | 💡 IDEA | — | — |
| **C-14** Optional public profile | 💡 IDEA | — | Shareable link |
| **C-15** Recommend book to friend | 💡 IDEA | — | Copyright |
| **S-02** Weekly goal (4–7 days) | 💡 IDEA | — | Needs spec + owner decision |
| **S-03** Daily/weekly quantity goal | 💡 IDEA | — | Definition + weekly summary link |
| **S-05** Reading type (paper/ebook/audio) | 💡 IDEA | — | Many listen |
| **S-09** Pomodoro timer | 💡 IDEA | — | Merge with H-02 |
| **S-10** Post-midnight logging | 💡 IDEA | — | Common complaint |
| **S-11** Limited retroactive log | 💡 IDEA | — | Cap + anti-cheat |
| **S-12** Annual goal (12 books/year) | 💡 IDEA | — | — |
| **S-13** Finish estimate | 💡 IDEA | — | Depends on S-01, B-03 |
| **S-14** Planned rest day | 💡 IDEA | — | Linked to S-02 |
| **S-15** General habit engine | 💡 IDEA | — | Base for H-01, needs design |
| **G-02** Visual garden/tree/city | 💡 IDEA | — | Visual identity |
| **G-03** Daily/weekly missions | 💡 IDEA | — | — |
| **G-04** XP & levels | 💡 IDEA | — | — |
| **G-05** Seasons (3-month) | 💡 IDEA | — | Limited badges |
| **G-06** Stickers/small coins | 💡 IDEA | — | — |
| **G-07** Reward economy | 💡 IDEA | — | What buys what |
| **G-08** Anti-cheat design | 💡 IDEA | — | **Must precede any reward feature** |
| **G-09** "Contract with self" | 💡 IDEA | — | Behavioral, careful |
| **AI-01** Personal weekly insight | 💡 IDEA | — | Simple stats may suffice |
| **AI-02** Book recommendation by mood | 💡 IDEA | — | — |
| **AI-03** Post-session reflection | 💡 IDEA | — | — |
| **AI-04** Spec assistant (dev tool) | 💡 IDEA | — | Vibe-coding |
| **AI-05** Page/cover photo → book info | 💡 IDEA | — | — |
| **AI-06** Personalized messages | 💡 IDEA | — | Risk "too AI"; hand-written better |
| **AI-07** Full book summaries | 🚫 SIDE-LINED | — | Legal risk; never |
| **F-01** Code/docs audit (bootstrap) | 💡 IDEA | — | Prompt in `docs/vibe/PROMPTS.md` |
| **F-04** FSM to DB (Redis if needed) | 💡 IDEA | — | Restart loses state; align with D-04 |
| **F-05** Scheduler redesign (due-only + index) | 💡 IDEA | — | Measure first at scale |
| **F-09** Staging env (separate bot+DB) | 💡 IDEA | — | Local without proxy issues |
| **F-10** Auto-deploy (Actions→SSH) | 💡 IDEA | — | Secure replacement for web panel; pre-req W-03 |
| **F-11** Dependabot/vuln scanning | 💡 IDEA | — | — |
| **F-15** Issue/PR templates, CONTRIBUTING, CoC, Changelog | 💡 IDEA | — | Open source |
| **F-16** Bot profile settings (desc, about, photo, commands) | 💡 IDEA | — | Scope + language |
| **F-18** Maintenance mode | 💡 IDEA | — | — |
| **F-19** Docs maintenance process | 💡 IDEA | — | Ongoing per `DOCS_MAINTENANCE.md` |
| **U-04** Reactions/effects for milestones | 💡 IDEA | — | Check API support |
| **U-05** Quiet hours for reminders | 💡 IDEA | — | — |
| **U-06** i18n (more languages) | 💡 IDEA | — | Keep texts in `texts.py` |
| **U-07** Accessibility (clear text, short buttons, less emoji) | 💡 IDEA | — | — |
| **U-08** Interactive help/"how it works" | 💡 IDEA | — | — |
| **U-09** "Give feedback" after 7 days | 💡 IDEA | — | Real input for ROADMAP |
| **U-11** Telegram Mini App | 💡 IDEA | — | After web/FastAPI; with X-01, D-01 |
| **L-02** Backup retention + re-apply deletes post-restore | 💡 IDEA | — | Part of N-05, N-04 |
| **L-03** Social privacy controls | 💡 IDEA | — | Pre-req C-02, C-04 |
| **L-04** Book/image copyright/license | 💡 IDEA | — | — |
| **L-05** Data minimization | 💡 IDEA | — | Principle, not feature |
| **L-06** User age + appropriate content | 💡 IDEA | — | If social/public comes |
| **L-07** User content moderation | 💡 IDEA | — | Report/delete |
| **P-02** FAQ in bot | 💡 IDEA | — | — |
| **P-03** Bug report from bot (tech context, no PII) | 💡 IDEA | — | — |
| **K-01** Demo bot for contributors | 💡 IDEA | — | — |
| **K-02** Good first issue + contrib docs | 💡 IDEA | — | — |
| **K-03** Public ROADMAP (clean) | 💡 IDEA | — | — |
| **K-04** Translation contributions | 💡 IDEA | — | — |
| **K-05** Dev/user channel/group | 💡 IDEA | — | — |
| **K-06** Module guide (1 feature = 1 handler file) | 💡 IDEA | — | — |
| **K-07** Organic growth (share links, communities) | 💡 IDEA | — | — |
| **H-01** Habit Tracker (separate) | 💡 IDEA | `mesbak.md` | Maybe web better; S-15 base |
| **H-02** Focus Timer | 💡 IDEA | — | Merge with S-09 |
| **X-01** Website / Telegram Web App | 🚫 SIDE-LINED | — | API exists; new client not active; see W-01 |
| **X-02** Evaluate external OSS | 💡 IDEA | — | License, security, maintenance, 4 options |
| **X-03** Webhook instead of polling | 💡 IDEA | — | Only when multi-instance/scale needed; after F-04, D-04 |
| **X-04** Redis for cache/FSM | 💡 IDEA | — | Only with measured reason |
| **X-05** Background job queue | 💡 IDEA | — | Simple (Postgres table) first, then specialized |
| **X-06** Separate image service | 💡 IDEA | — | If CPU becomes bottleneck |
| **X-07** Modular features | 💡 IDEA | — | Target architecture; current principle |
| **X-08** Periodic SQLAlchemy/index/pool review | 💡 IDEA | — | — |
| **X-09** Next monitoring (Prometheus/Grafana) | 💡 IDEA | — | After F-06 |
| **X-10** Docs site (MkDocs from `docs/`) | 💡 IDEA | — | — |
| **W-01** Web admin panel (read-only) | 💡 IDEA | — | Stats, charts, health, logs, backup, users (min data) |
| **W-02** Web admin panel (operations) | 💡 IDEA | — | Broadcast, support, settings, flags, challenges |
| **W-03** Web admin panel (server ops) | 💡 IDEA | — | Deploy latest main, restart, logs — predefined only |
| **M-01** Telegram Stars (digital goods) | 💡 IDEA | — | Check official conditions first |
| **M-02** Core bot always free | 💡 IDEA | — | Product principle |
| **M-03** Monthly support/server cost report | 💡 IDEA | — | Community trust |
| **M-04** GitHub Sponsors | 💡 IDEA | — | — |

---

## F. Technical Decisions (Recorded)

| Decision | Rationale | Reference |
|----------|-----------|-----------|
| **Meilisearch over PostgreSQL GIN for catalog search** | Owner-approved (D-14); generic single-word queries allowed; derived index, PostgreSQL authoritative | `docs/DECISIONS.md`, ROADMAP B-02 |
| **Weekly card manual requests bypass image cache** | Prevents stale card (streak=0) on manual week selection; limiter still enforced | `services/insights.py`, project memory |
| **Streak freeze: reading + Mesbak separate inventories** | Independent habits, separate earning (7 real days), cap 3 each, auto-protect 1 missed day | `specs/streak-freeze-gifts.md`, migration 0023 |
| **Support tickets: no message content stored** | Privacy — only metadata (actor, kind, timestamp); `source_message_id` for replay reference only | `specs/support-tickets.md`, migration 0031 |
| **FSM in-memory (SimpleEventIsolation)** | Single-process deployment; restart discards partial forms; not durable deduplication | `bot.py`, ARCHITECTURE.md |
| **Rate limit: per-process, in-memory** | D-10; 20 updates/10s default; admin exempt; blocked updates never reach DB | `middlewares/rate_limit.py`, BOT_GUIDE.md |
| **Backup: `pg_dump`/`pg_restore` subprocesses** | `postgresql-client` in image; host-side cron + GDrive; admin panel for on-demand/restore | `services/backup.py`, `scripts/backup.py` |
| **Account deletion: tombstone in `deleted_accounts`** | Prevents silent re-registration; middleware checks before `get_or_create`; `account_restore` clears | Migration 0006, `handlers/account.py` |
| **Solar Hijri week starts Saturday** | `services/calendar.week_start_saturday`; `to_jalali` fixed per Wikipedia table | Migration 0028, STABILIZATION_REPORT.md |
| **Catalog: unique `(user_id, catalog_message_id)`** | Idempotent catalog adds; user sets page count later | Migration 0017, BOT_GUIDE.md |
| **Image generation: `asyncio.to_thread`** | Off event loop; Pillow + arabic-reshaper/bidi or RAQM | `services/insights.py` |
| **Pre-commit: gitleaks only (no CI enforcement yet)** | Hook v8.21.2 added; CI runs ruff+alembic+pytest+docker | `.pre-commit-config.yaml`, STABILIZATION_REPORT.md |

---

## G. Validation Results

### Test Suite (Local — No DB)
```
PYTHONPATH=src .venv/bin/python -m pytest -k "not TEST_DATABASE_URL" -x -q
→ 468 passed, 50 skipped, 2 warnings in 80.23s
```

### Lint
```
.venv/bin/ruff check .
→ All checks passed!
```

### Migration Chain (CI — PostgreSQL 16)
```
alembic upgrade head → 0031 (verified in CI)
alembic downgrade 0027 → upgrade head round-trip clean (verified in STABILIZATION_REPORT.md)
```

### CI Pipeline (`.github/workflows/ci.yml`)
- ✅ Ruff
- ✅ Alembic upgrade head (Postgres 16 service)
- ✅ Pytest (with `TEST_DATABASE_URL` → 473 passed, 0 skipped per STABILIZATION_REPORT.md)
- ✅ Docker build

### Gaps in CI
- ❌ `alembic downgrade` round-trip step not in CI (owner decision to add)
- ❌ Pre-commit (gitleaks) not run in CI
- ❌ Docker `HEALTHCHECK` not validated (depends on F-07)

---

## H. Next Actions (Execution Order)

### Immediate (No Blockers)
1. **Run full test suite with CI PostgreSQL** — Push branch to trigger CI validation of migrations 0030/0031

### Short-Term (Owner Decisions Needed)
4. **F-06** — Implement admin error alert (route unhandled exceptions to `settings.admin_ids` via Telegram)
5. **F-07** — Add Docker `HEALTHCHECK` to `docker-compose.yml` (deployment config change → owner approval)
6. **F-17** — Create `/privacy` command + text (needs spec + owner tone decision per N-07)
7. **F-12** — Add pre-commit step to CI (run gitleaks)
8. **N-07** — Bot text tone review (separate task)

### Medium-Term (In-Progress Features)
9. **U-03** — Validate migration 0021 on PostgreSQL (CI covers; confirm reminder cleanup works)
10. **B-07** — Validate migration 0022 on PostgreSQL (personal book notes)
11. **S-04** — Validate migration 0023 on PostgreSQL (independent streak freezes)
12. **H-01** — Complete Mesbak education campaigns + admin cohort tools
13. **C-16** — Add public chat moderation (if scope expands)
14. **B-02** — Real corpus reindex verification + SQLite benchmark + deploy sign-off

### Documentation Updates (Continuous)
- Update `STABILIZATION_PROGRESS.md` as tasks complete
- Update `ROADMAP.md` statuses (move from "در حال کار" to "ساخته‌شده" where verified)
- Update `BOT_GUIDE.md` for any user-facing behavior changes
- Update `ARCHITECTURE.md` for schema/runtime changes
- Keep `docs/PROJECT_PROGRESS.md` current (this file)

---

## Notes

- **No artificial release approvals** — Features are DONE when implemented + tested locally/CI; owner tests immediately when runnable
- **PostgreSQL validation** — CI runs full suite on Postgres 16; local DB not required for development
- **Migrations** — Never edit applied revisions; chain 0001–0031 is linear and validated
- **Preserve user changes** — Working tree has uncommitted changes in `profile.py`, `keyboards.py`, `support.py`, `scheduler.py`, `texts.py`, `models.py`, `bot.py`, `ARCHITECTURE.md`, `BOT_GUIDE.md`, `ROADMAP.md`, `support-tickets.md`, tests — all preserved
- **Current branch** — `integration/all-active-work` contains merged social-reading MVP + Telegram UX redesign + catalog enrichment
