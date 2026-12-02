# BOOKzMA Social Reading — Product Vision & Roadmap

**Last updated:** 2026-12-02  
**Branch:** `feat/social-reading-platform`  
**Latest commit:** `897512d` — feat: implement Book Hub (social page per book)

---

## 1. Product Mission

> **BOOKzMA should become: A home for readers — a reading product with a meaningful social layer, not a generic social network with books.**

The product should help readers:
- Discover books
- Discover one another
- Share meaningful reflections
- Build reading relationships
- Participate in shared reading experiences

The experience should be **thoughtful, warm, useful, beautiful, privacy-conscious, and distinctly designed for readers**.

---

## 2. Guiding Principles

| Principle | What it means |
|-----------|---------------|
| **Privacy by default** | No exposure of private books, notes, or reading history without explicit consent |
| **Opt-in discovery** | Social visibility requires deliberate action; sensible defaults protect private readers |
| **Block relationships respected** | Blocking affects discovery, interactions, and visibility everywhere |
| **Moderation everywhere** | Report and hide tools wherever users can interact |
| **No popularity contests** | No follower counts, no public leaderboards by default, no engagement manipulation |
| **No manipulative mechanics** | No streaks for social performance, no notification spam, no dark patterns |
| **Reader value > engagement metrics** | Every feature must serve the reader's experience first |

---

## 3. Complete Feature Vision

### 3.1 Reader Identity & Profiles

**Core idea:** A reader profile that represents *who you are as a reader*, not a generic social profile.

| Capability | Status | Notes |
|------------|--------|-------|
| Public reader profile (opt-in) | 📋 Planned | Controlled by `ReadingPrivacySettings.discoverable` + `profile_visibility` |
| Biography & interests | 📋 Planned | Free-text bio, favorite genres/authors |
| Currently reading / completed books | ✅ Partial | Implemented via `ReaderProfile` + `book_hub_readers`; visibility gated by privacy settings |
| Reading history & statistics | 📋 Planned | Aggregate stats, genre breakdown, reading velocity |
| Public notes & reflections | ✅ Implemented | `ReadingNote` with `visibility="readers"` shown in Book Hub |
| Profile customization | 📋 Planned | Avatar, banner, reading motto |
| Privacy controls | ✅ Implemented | Migration 0029: `discoverable`, `profile_visibility`, `show_progress`, `show_activity`, `show_current_books`, `show_finished_books` |

**Current implementation (commit e3c9ae1):**
- `ReaderMatch`, `ReaderProfile` dataclasses in `repositories/social_reading.py`
- `same_book_readers()`, `reader_profile_for_book()` queries with block/privacy filtering
- Handlers: `on_social_readers`, `on_social_reader_profile` in `handlers/social_reading.py`
- Keyboards: `social_readers_kb`, `social_reader_profile_kb` in `keyboards.py`
- Texts: `social_reader_profile`, `social_profile_menu` in `texts.py`

---

### 3.2 Discover Readers

**Core idea:** Help readers find each other through shared books and interests — always explainable, never creepy.

| Capability | Status | Dependencies |
|------------|--------|--------------|
| "People reading this book" (Book Hub readers list) | ✅ Implemented | Book Hub, privacy settings |
| Readers with similar interests | 📋 Planned | Genre overlap, author overlap, co-reading history |
| Shared reading history | 📋 Planned | "You both read X books in common" |
| Explainable recommendations | 📋 Planned | Show *why* someone is recommended (shared book, genre, author) |
| Privacy-aware filters | ✅ Partial | Block lists respected; discoverable + profile_visibility gating |

**Current implementation (Book Hub):**
- `book_hub_readers()` with `status_filter` ("reading", "finished", None)
- `count_book_hub_readers()` for pagination
- Filters respect `ReadingPrivacySettings` and `SocialBlock` in both directions

---

### 3.3 Book Hub — Social Page Per Book

**Core idea:** Every book gets a social page showing who's reading it, what they think, and discussions — with spoiler protection.

| Capability | Status | Implementation |
|------------|--------|----------------|
| Main Book Hub view | ✅ Implemented | `book_hub_stats()` → `BookHubStats(reading_count, finished_count, notes_count, total_pages_read)` |
| Current readers list | ✅ Implemented | `book_hub_readers()` with pagination, status filter tabs |
| Completed readers list | ✅ Implemented | Same function, `status_filter="finished"` |
| Public notes & reviews | ✅ Implemented | `visible_notes_for_book()` → `VisibleReadingNote` with spoiler detection |
| Note detail view | ✅ Implemented | `get_visible_reading_note()` + `book_hub_note_detail_kb` |
| Spoiler warnings & reveal | ✅ Implemented | `is_spoiler(page_number, viewer_pages_read)` hides text until "Reveal" |
| Note creation (private/readers) | ✅ Implemented | `on_book_hub_note_choose` → `on_book_hub_note_choice` → FSM `SocialReadingNote.waiting_for_text` |
| Note hide (author) | ✅ Implemented | `hide_reading_note()` sets status="removed" |
| Note report (any reader) | ✅ Implemented | `report_target()` → admin queue |
| Entry point from book detail | ✅ Implemented | "📚 کتاب‌هاب" button in `book_detail_with_pages_kb` → `bookhub:main:{book_id}` |

**Current implementation (commit 897512d):**
- **Repository layer** (`repositories/social_reading.py:571-800`):
  - `BookHubStats`, `BookHubReader` dataclasses
  - `book_hub_stats()`, `book_hub_readers()`, `count_book_hub_readers()`, `get_book_hub_catalog_info()`
- **Keyboards** (`keyboards.py:1237-1345`):
  - `book_hub_kb()` — main view with Readers/Notes/Add Note/Back
  - `book_hub_readers_kb()` — paginated list with status filter tabs (Reading/Finished/All)
  - `book_hub_notes_kb()` — paginated notes list
  - `book_hub_note_detail_kb()` — note actions (Reveal/Hide/Report/Back)
  - `book_hub_note_kb()` — choose Private vs Readers note
- **Texts** (`texts.py:1295-1348`):
  - `book_hub_main()` — main view template
  - `book_hub_reader_name()` — reader line with progress/activity visibility
  - `book_hub_notes_preview()` — note preview with spoiler handling
- **Handlers** (`handlers/social_reading.py:657-1088`):
  - Regex patterns: `BOOK_HUB_MAIN_RE`, `BOOK_HUB_READERS_RE`, `BOOK_HUB_NOTES_RE`, `BOOK_HUB_READER_RE`, `BOOK_HUB_NOTE_CHOOSE_RE`, `BOOK_HUB_NOTE_RE`, `BOOK_HUB_NOTE_VIEW_RE`, `BOOK_HUB_NOTE_HIDE_RE`, `BOOK_HUB_NOTE_REVEAL_RE`
  - Callbacks: `on_book_hub_main`, `on_book_hub_readers`, `on_book_hub_notes`, `on_book_hub_reader`, `on_book_hub_note_choose`, `on_book_hub_note_choice`, `on_book_hub_note_view`, `on_book_hub_note_hide`, `on_book_hub_note_reveal`

**Limitations (not yet verified/implemented):**
- ❌ PostgreSQL validation (requires TEST_DATABASE_URL)
- ❌ Telegram E2E validation
- ❌ Pagination edge cases (empty states, large offsets)
- ❌ Spoiler detection for chapter references (only page_number currently)
- ❌ Note reactions (❤️, 👏, 💭)
- ❌ Sorting options (newest, most reacted, most discussed)

---

### 3.4 Reading Notes & Discussions

**Core idea:** Rich, page-aware reflections that can be private, shared with readers, or public — with spoiler safety built in.

| Capability | Status | Notes |
|------------|--------|-------|
| Private notes (owner only) | ✅ Implemented | `ReadingNote.visibility="private"` |
| Readers-visible notes | ✅ Implemented | `ReadingNote.visibility="readers"` — shown in Book Hub |
| Page/chapter references | ✅ Partial | `page_number` field; chapter mapping not yet implemented |
| Quotes with source | 📋 Planned | Separate quote entity with citation |
| Reviews (structured) | 📋 Planned | Rating + long-form review, separate from notes |
| Reactions on notes | 📋 Planned | ❤️ 👏 💭 🎉 — aggregate counts, no identities |
| Spoiler warnings (auto) | ✅ Implemented | Based on viewer's `pages_read` vs note's `page_number` |
| Spoiler reveal control | ✅ Implemented | "Reveal" button shows full text; "Hide" re-masks |
| Report & moderation | ✅ Implemented | `report_target("note", ...)` → admin queue with hide action |
| Threaded discussions | 📋 Planned | Replies to notes, nested under Book Hub |

---

### 3.5 Book Clubs

**Core idea:** Structured shared reading with schedules, discussions, and moderation.

| Capability | Status | Dependencies |
|------------|--------|--------------|
| Public/private clubs | 📋 Planned | Discovery, membership, moderation |
| Club creation | 📋 Planned | Name, description, book, schedule, privacy |
| Membership & roles | 📋 Planned | Owner, moderators, members; invite links |
| Shared reading schedule | 📋 Planned | Chapter milestones, target dates |
| Club discussions | 📋 Planned | Threaded, spoiler-aware per milestone |
| Club progress dashboard | 📋 Planned | Aggregate progress, member status |
| Notifications | 📋 Planned | Milestone reminders, discussion activity |

---

### 3.6 Silent Reading Sessions

**Core idea:** Scheduled, low-pressure shared reading time — presence without performance.

| Capability | Status | Dependencies |
|------------|--------|--------------|
| Scheduled reading rooms | 📋 Planned | Time, duration, optional book/theme |
| Participant presence | 📋 Planned | "X readers in the room" (anonymous or named) |
| Session duration | 📋 Planned | Configurable (25/50/90 min) |
| Personal progress | 📋 Planned | Private page logging during session |
| Post-session reflection | 📋 Planned | Optional prompt: "How did it go?" |

---

### 3.7 Reading Letters & Connections

**Core idea:** Thoughtful, asynchronous communication between readers — not chat, not comments.

| Capability | Status | Dependencies |
|------------|--------|--------------|
| Book recommendation letters | 📋 Planned | Send to specific reader or "readers of this book" |
| Responses to reflections | 📋 Planned | Reply to a public note with a letter |
| Shared-book conversations | 📋 Planned | Private thread seeded by a book |
| Reading invitations | 📋 Planned | "Want to read this together?" with schedule proposal |

---

### 3.8 Reading Timeline

**Core idea:** A personal, beautiful record of your reading journey — milestones, notes, moments.

| Capability | Status | Dependencies |
|------------|--------|--------------|
| Books started/completed | 📋 Planned | `first_read_date` (reserved in migration 0027) |
| Reading milestones | 📋 Planned | 10/50/100 books, 1000/5000/10000 pages |
| Notes & reflections on timeline | 📋 Planned | Filter by book, period, type |
| Important moments | 📋 Planned | Comeback streaks, first finished, shared reads |
| Export / printable | 📋 Planned | Beautiful PDF or image export |

---

### 3.9 Reading Insights & Wrapped

**Core idea:** Personal and community reading patterns — weekly, monthly, annually.

| Capability | Status | Notes |
|------------|--------|-------|
| Weekly card (1080×1080) | ✅ Implemented | `I-02`: `services/images/weekly_card.py`, auto-Saturday send, manual history |
| Monthly summary | 📋 Planned | Aggregate of 4 weekly cards + insights |
| Annual Wrapped | 📋 Planned | Migration 0027: `wrapped_deliveries` table exists; no producer |
| Personal reading patterns | 📋 Planned | Best time, velocity, genre trends, author loyalty |
| Genre/author insights | 📋 Planned | "You read 40% Persian contemporary fiction" |
| Community reading trends | 📋 Planned | "This week: 2.3K readers started 'X'" |
| Book-specific insights | 📋 Planned | "Readers finish this in 12 days on average" |
| Heatmap (GitHub-style) | 📋 Planned | `I-10`: migration 0027 reserveds; button shows "coming soon" |

---

### 3.10 Additional Ideas (Unprioritized Backlog)

| Idea | Category | Notes |
|------|----------|-------|
| Collaborative reading lists | Discovery | "Our 2024 favorites" — multi-author curation |
| Reading challenges between friends | Motivation | "First to 50 pages" — opt-in, time-boxed |
| Literary communities | Social | Genre-based, author-based, language-based |
| Reading prompts | Engagement | Daily/weekly reflective questions |
| Book postcards | Sharing | Beautiful image: quote + cover + reader name |
| Shared milestones | Celebration | "We both hit 100 books!" notification |
| Reader compatibility | Discovery | "You and X have 87% genre overlap" |
| Book journeys | Visualization | Map of books read over time/space |
| Curated community shelves | Discovery | "Staff picks", "Award winners", "Hidden gems" |
| Seasonal reading events | Engagement | "Summer of Sci-Fi", "Persian Classics Month" |
| Personal reading maps | Visualization | Geographic/genre/temporal map of reading |
| Community recommendations | Discovery | "Readers who liked X also loved Y" (privacy-safe) |

---

## 4. Current Implementation State — Honest Assessment

| Feature | Implemented | Tested (no DB) | PostgreSQL Verified | Telegram E2E Verified | Notes |
|---------|-------------|----------------|---------------------|----------------------|-------|
| **Reader Profiles** | ✅ | ✅ | ❌ | ❌ | Migration 0029 applied; DB tests in `test_social_reading_db.py` |
| **Social Moderation (Block/Report)** | ✅ | ✅ | ❌ | ❌ | Same as above |
| **Book Hub — Main View** | ✅ | ✅ | ❌ | ❌ | `book_hub_stats()`, `book_hub_kb()`, `book_hub_main()` |
| **Book Hub — Readers List** | ✅ | ✅ | ❌ | ❌ | `book_hub_readers()`, `book_hub_readers_kb()`, status filters |
| **Book Hub — Notes List** | ✅ | ✅ | ❌ | ❌ | `visible_notes_for_book()`, `book_hub_notes_kb()` |
| **Book Hub — Note Detail** | ✅ | ✅ | ❌ | ❌ | Spoiler reveal/hide, report, owner hide |
| **Book Hub — Note Creation** | ✅ | ✅ | ❌ | ❌ | Private vs Readers choice, FSM flow |
| **Book Hub — Entry Point** | ✅ | ✅ | ❌ | ❌ | Button in `book_detail_with_pages_kb` |
| **Reader Discovery (same book)** | ✅ | ✅ | ❌ | ❌ | Via Book Hub readers list |
| **Similar Interests Discovery** | ❌ | — | — | — | Not started |
| **Book Clubs** | ❌ | — | — | — | Not started |
| **Silent Reading Sessions** | ❌ | — | — | — | Not started |
| **Reading Letters** | ❌ | — | — | — | Not started |
| **Reading Timeline** | ❌ | — | — | — | Not started |
| **Wrapped/Heatmap** | ❌ | — | — | — | Tables exist (0027), no producers |
| **Weekly Card (I-02)** | ✅ | ✅ | ✅* | ✅* | *Verified in earlier sessions |

**Key gaps:**
- ❌ **No PostgreSQL validation** for any social reading feature (migrations 0029–0031, DB tests unrun)
- ❌ **No Telegram E2E validation** — all flows untested on real bot
- ❌ **Privacy defaults need owner decision** (Open Decision: C-02/L-03 in DECISIONS.md)
- ❌ **Spoiler detection only uses `page_number`** — no chapter mapping
- ❌ **No reactions on notes** — would need new model + migration
- ❌ **No threaded discussions** — would need new model + migration

---

## 5. Continuation Roadmap — Phased Plan

### Phase 1 — Stabilize Book Hub (Immediate Next)

| Task | Scope | Dependencies | Privacy | Acceptance Criteria | Status |
|------|-------|--------------|---------|---------------------|--------|
| PostgreSQL tests for Book Hub | Run `test_social_reading_db.py` with TEST_DATABASE_URL | CI or local Postgres | Block/privacy filters validated | All DB tests pass; migrations 0029–0031 upgrade/downgrade clean | ⏳ Blocked |
| Privacy & block checks | Verify `ReadingPrivacySettings` + `SocialBlock` respected in all queries | Phase 1.1 | Core requirement | No data leaks in any Book Hub view | ⏳ |
| Callback validation | Fuzz test all `bookhub:*` patterns; verify 64-byte limit | — | — | No crashes on malformed payloads | ⏳ |
| Pagination hardening | Empty states, large offsets, boundary conditions | — | — | Graceful UX at all pages | ⏳ |
| Telegram E2E validation | Manual walkthrough of all Book Hub flows on test bot | Phase 1.1 | — | All paths work on real Telegram | ⏳ |
| UX review | Owner review of copy, flow, button labels | — | — | Owner sign-off | ⏳ |

---

### Phase 2 — Reader Profiles (Public Identity)

| Task | Scope | Dependencies | Privacy | Acceptance Criteria | Status |
|------|-------|--------------|---------|---------------------|--------|
| Public profile page | `/profile` or callback showing bio, stats, current/finished books | Phase 1 | Opt-in via `discoverable` + `profile_visibility` | Profile accessible only when user opts in | 📋 Planned |
| Privacy-aware reading identity | Show progress/activity per `show_progress`/`show_activity` | Phase 1 | Granular controls | Exact/approximate/none respected everywhere | 📋 Planned |
| Navigation from Book Hub | Reader name → profile (already works via `on_book_hub_reader`) | Phase 1 | Block respected | Blocked users cannot access profile | ✅ Partial |
| Public reading activity feed | Optional: recent finishes, notes, milestones | Phase 2.1 | Opt-in per item | User controls what appears | 📋 Planned |
| Profile customization | Bio, avatar, reading motto, favorite genres | Phase 2.1 | — | Editable in settings | 📋 Planned |

---

### Phase 3 — Discover Readers

| Task | Scope | Dependencies | Privacy | Acceptance Criteria | Status |
|------|-------|--------------|---------|---------------------|--------|
| Shared-book discovery | "People reading this book" — already in Book Hub | Phase 1 | Privacy settings | Only discoverable readers shown | ✅ Done |
| Similar interests | Genre/author overlap, co-reading history | Phase 2 | Opt-in discovery | Explainable: "You both read 3 books by X" | 📋 Planned |
| Explainable recommendations | Show *why* for each suggested reader | Phase 3.1 | — | No black-box "people you may know" | 📋 Planned |
| Privacy-aware filtering | Respect `discoverable`, blocks, `profile_visibility` | Phase 1 | Core | No leakage | 📋 Planned |

---

### Phase 4 — Book Discussions

| Task | Scope | Dependencies | Privacy | Acceptance Criteria | Status |
|------|-------|--------------|---------|---------------------|--------|
| Public notes & reflections | Already in Book Hub | Phase 1 | `visibility="readers"` | Spoiler-safe, reportable | ✅ Done |
| Reactions on notes | ❤️ 👏 💭 🎉 — aggregate counts | Phase 1 | Anonymous aggregates | No identity exposure | 📋 Planned |
| Spoiler-aware discussion flows | Auto-warn, reveal controls, chapter-aware | Phase 1 | Core | No accidental spoilers | ✅ Partial |
| Reporting & moderation | Already implemented for notes/profiles | Phase 1 | Admin queue | Admin can hide notes, dismiss reports | ✅ Done |
| Threaded replies to notes | Nested discussions under Book Hub | Phase 4.1 | Same as notes | Spoiler inheritance from parent | 📋 Planned |

---

### Phase 5 — Book Clubs

| Task | Scope | Dependencies | Privacy | Acceptance Criteria | Status |
|------|-------|--------------|---------|---------------------|--------|
| Club creation & membership | Name, book, schedule, public/private | Phase 2, 4 | Opt-in membership | Invite links, moderator roles | 📋 Planned |
| Shared reading schedules | Chapter milestones, target dates | Phase 5.1 | Club members only | Progress visible per milestone | 📋 Planned |
| Club discussions | Threaded, spoiler-aware per milestone | Phase 4 | Club members only | Moderation tools | 📋 Planned |
| Moderation & progress | Member management, progress dashboard | Phase 5.1 | — | Owner/moderator controls | 📋 Planned |

---

### Phase 6 — Shared Reading Experiences

| Task | Scope | Dependencies | Privacy | Acceptance Criteria | Status |
|------|-------|--------------|---------|---------------------|--------|
| Silent reading sessions | Scheduled rooms, presence, duration | Phase 2, 4 | Optional presence | No pressure, no performance | 📋 Planned |
| Reading letters | Async thoughtful communication | Phase 2 | Opt-in per conversation | Not chat; deliberate pace | 📋 Planned |
| Collaborative lists | Multi-author curation | Phase 3 | Opt-in | Beautiful shareable output | 📋 Planned |
| Shared challenges | Time-boxed, opt-in | Phase 2 | No public leaderboards | Private or buddy-only | 📋 Planned |

---

### Phase 7 — Advanced Reading Identity & Insights

| Task | Scope | Dependencies | Privacy | Acceptance Criteria | Status |
|------|-------|--------------|---------|---------------------|--------|
| Reading timeline | Books, milestones, notes, moments | Phase 2 | Private by default | Exportable, beautiful | 📋 Planned |
| Annual Wrapped | Personal + community trends | Phase 3, 7.1 | Opt-in sharing | Migration 0027 table ready | 📋 Planned |
| Community insights | Aggregate trends, book insights | Phase 3 | Anonymized only | No individual exposure | 📋 Planned |
| Reader compatibility | Genre/author/reading overlap scores | Phase 3 | Opt-in discovery | Explainable, not creepy | 📋 Planned |
| Advanced discovery | "Readers like you also loved" | Phase 3, 7.4 | Privacy-safe | Collaborative filtering, anonymized | 📋 Planned |

---

## 6. Technical & Product Decisions (from DECISIONS.md)

### Preserved Decisions

| Decision | Summary | Revisit When |
|----------|---------|--------------|
| **D-01** | Existing FastAPI; defer expansion | Second client actively built |
| **D-03** | Streak derived from reads + freezes | Target-day/rest-day semantics needed |
| **D-04** | Long polling, single instance | Measured load requires replicas |
| **D-06** | Separate bounded Freezes (reading/Mesbak) | Owner changes cap/reward rules |
| **D-08** | Analytics from deployment onward | Historical retention needed |
| **D-11** | Known-friend + anonymous buddy paths | Reusable/group invitations requested |
| **D-12** | Independent Mesbak habit/cohort | Separate education preference requested |
| **D-14** | Meilisearch catalog search (B-02) | Real benchmark shows gaps |

### Open Decisions (Owner Only)

| Decision | Context | Status |
|----------|---------|--------|
| Weekly reading targets & rest days | S-02, S-06 | ⏳ Pending |
| Calendar basis: Persian/Jalali, Saturday-start, midnight boundary | S-06, S-10 | ⏳ Pending |
| "Active user" definition for analytics | A-05 | ⏳ Pending |
| Book search sources & copyright | B-01 | ⏳ Pending |
| **Social privacy defaults: what friends see, opt-in vs opt-out** | C-02, L-03 | ⏳ **Critical for Social Reading** |
| Reward model, anti-abuse, Telegram Stars | G-08, C-05, M-01, M-02 | ⏳ Pending |
| Backup encryption & off-site policy | L-02 | ⏳ Pending |
| MenuButton vs reply keyboard final combo | N-01, U-01 | ⏳ Pending |
| Web admin panel tier (W-01..W-03) | Tied to D-01 | ⏳ Pending |
| Brand tone of voice (casual vs formal) | N-07 | ⏳ Pending |
| DST reminder policy for non-existent local time | F-14 | ⏳ Pending |

---

## 7. Documentation Updates Needed

| Document | Required Updates |
|----------|------------------|
| **ROADMAP.md** | Add Social Reading phases; link to SOCIAL_READING_VISION.md and SOCIAL_READING_ROADMAP.md; update Book Hub status to ✅ Implemented |
| **BOT_GUIDE.md** | Document Book Hub callbacks, keyboards, FSM states (`SocialReadingNote.waiting_for_text`), privacy behavior |
| **ARCHITECTURE.md** | Note `ReadingNote`, `ReadingPrivacySettings`, `SocialBlock`, `SocialReport` models; migrations 0029–0031 |
| **EXECUTION_STATUS.md** | Record pause state; update Git status; mark Book Hub ✅ Implemented |
| **DECISIONS.md** | Add Book Hub implementation decisions; record privacy defaults as open decision |
| **SOCIAL_READING_ROADMAP.md** | Create from Phase 1–7 above |
| **SOCIAL_READING_VISION.md** | This document — keep as living reference |

---

## 8. Pause State & Resumption Guide

### What Was Done (This Session)
1. ✅ **Pushed branch** `feat/social-reading-platform` to GitHub (commit `897512d`)
2. ✅ **Book Hub fully implemented** — repository, keyboards, texts, handlers, entry point
3. ✅ **All non-DB tests pass** (`test_social_reading.py`: 19 passed)
4. ✅ **Ruff lint clean**
4. ✅ **Created SOCIAL_READING_VISION.md** (this document)
5. ✅ **Updated EXECUTION_STATUS.md** with honest pause state

### What Was NOT Done (Blocked/Deferred)
- ❌ PostgreSQL validation for social reading migrations (0029–0031)
- ❌ Telegram E2E validation of Book Hub flows
- ❌ Owner decisions on social privacy defaults (C-02/L-03)
- ❌ Reader Profiles public page
- ❌ Discover Readers (similar interests)
- ❌ Book Clubs, Silent Sessions, Reading Letters, Timeline, Wrapped

### Exact Resumption Point

When resuming, start with **Phase 1 — Stabilize Book Hub**:

```bash
# 1. Ensure branch is current
git checkout feat/social-reading-platform
git pull origin feat/social-reading-platform

# 2. Run PostgreSQL-backed tests (requires TEST_DATABASE_URL)
#    In CI: automatic on push
#    Locally: set up test Postgres and export TEST_DATABASE_URL
PYTHONPATH=src .venv/bin/python -m pytest tests/test_social_reading_db.py -x -q

# 3. Verify migrations 0029-0031 upgrade/downgrade
PYTHONPATH=.venv/lib64/python3.14/site-packages .venv/bin/python -m alembic upgrade head
PYTHONPATH=.venv/lib64/python3.14/site-packages .venv/bin/python -m alembic downgrade -1
PYTHONPATH=.venv/lib64/python3.14/site-packages .venv/bin/python -m alembic upgrade head

# 4. Manual Telegram E2E on test bot
#    - Open Book Hub from book detail
#    - Browse readers (all/reading/finished)
#    - Browse notes, reveal spoilers
#    - Create private note, create readers note
#    - Hide own note, report another's note
#    - Navigate to reader profile from Book Hub

# 5. Owner review: privacy defaults decision (C-02/L-03)
#    - What is default `discoverable`? (currently False)
#    - What is default `profile_visibility`? (currently "private")
#    - What is default `show_progress`? (currently "none")
#    - What is default `show_activity`? (currently "none")
#    - What is default `show_current_books`? (currently "none")
#    - What is default `show_finished_books`? (currently "none")

# 6. Proceed to Phase 2: Reader Profiles public page
```

---

## 9. Final Report

| Item | Value |
|------|-------|
| **Branch** | `feat/social-reading-platform` |
| **Latest local commit** | `897512d` — feat: implement Book Hub (social page per book) |
| **Latest remote commit** | `897512d` (push succeeded) |
| **Push status** | ✅ Success — `To github.com-bigcow:BIGzCOW/BOOKzMA.git  d01dbb0..897512d` |
| **Documentation created** | `docs/SOCIAL_READING_VISION.md` (this document) |
| **Documentation updated** | `EXECUTION_STATUS.md` (pause state), `docs/STABILIZATION_PROGRESS.md` (already current) |
| **Book Hub capabilities implemented** | Main view, readers list (filterable), notes list, note detail with spoiler reveal/hide, note creation (private/readers), note hide (author), note report, entry point from book detail |
| **Remaining Social Reading work** | Phase 1 (PostgreSQL/E2E validation), Phase 2 (Reader Profiles), Phase 3 (Discover Readers), Phase 4 (Discussions), Phase 5 (Book Clubs), Phase 6 (Shared Experiences), Phase 7 (Timeline/Wrapped/Insights) — see roadmap above |
| **Uncommitted changes** | None — working tree clean |
| **Recommended resumption point** | Phase 1: Run PostgreSQL tests (`test_social_reading_db.py`), validate migrations 0029–0031, manual Telegram E2E, owner privacy defaults decision |

---

**This is a handoff point, not the end.** The Social Reading vision is preserved in full. The branch is published. The implementation is real and tested (non-DB). When we resume, we pick up at Phase 1 with a clear path forward.

> *"A home for readers — a reading product with a meaningful social layer, not a generic social network with books."*
