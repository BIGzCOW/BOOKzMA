# Social Reading Idea Registry

Status values: DISCOVERED, UNDER_RESEARCH, ACCEPTED, PLANNED, IN_PROGRESS, IMPLEMENTED, TESTED, DEFERRED, REJECTED.

| ID | Name | Problem and value | Foundations | Complexity | Privacy/security/moderation | Priority | Status | Rationale |
|---|---|---|---|---|---|---|---|---|
| SR-01 | Opt-in reader privacy | Users need discovery without exposing private reading data | `reading_privacy_settings`, account deletion, blocks | M | Private default; server-side visibility checks | P0 | TESTED | PostgreSQL verifies defaults, cascade and activity-consent projection |
| SR-02 | Same-book reader discovery | Readers can find others reading the same title safely | Catalog/library canonical identity, privacy, block | M | Discoverability and bidirectional blocks; no exact private activity | P0 | TESTED | Bounded opt-in query and block exclusion verified on PostgreSQL |
| SR-03 | Page-aware reading notes | Preserve reflections and avoid unwanted spoilers | ReadingNotes, page logs, spoiler UX | M | Private default, public readers only, 1500-char limit | P0 | TESTED | Book entry, FSM submit, visibility, spoiler reveal and moderation paths covered by unit/flow/DB tests |
| SR-04 | User reports and blocks | Users need control and admins need a bounded moderation queue | SocialBlock/SocialReport, admin KPIs | M | No content in report model; report target IDs only | P0 | TESTED | Admin review/dismiss/hide queue, duplicate-safe reports and block filters verified |
| SR-05 | Reader Profile / Book Hub | Readers can inspect consented context and related book reflections | Same-book discovery, title visibility, notes | M | Only opted-in book titles/activity/progress; blocks remove access | P1 | IN_PROGRESS | Same-book profile card and title opt-ins implemented; broader Book Hub/discussion remains |
| SR-06 | Spoiler-aware discussions | Readers discuss by chapter without accidental spoilers | Reading notes, page/chapter boundaries | M | Explicit reveal, report and hide | P1 | IMPLEMENTED | Page-bound note preview and explicit reveal exist; chapter mapping is not supported |
| SR-07 | Book Clubs | Readers organize recurring reading with roles and schedules | Club, membership, moderation, delivery tables | L | Private/public membership, member limits, audit trail | P1 | DEFERRED | Requires a dedicated role and membership model |
| SR-08 | Silent reading sessions | Companionship without chat or public pressure | Scheduled session, participation, idempotency | M | Presence counts only; no required disclosure | P1 | DEFERRED | Existing scheduler can grow but needs a separate spec |
| SR-09 | Reader letters | Intentional asynchronous correspondence | Consent, relationship, block/report, rate limit | L | Opt-in only; no anonymous random inbox | P2 | DEFERRED | Highest abuse risk in Telegram |
| SR-10 | Explainable recommendations | Help readers discover books from meaningful similarities | Reading history, ratings, genres, clubs | L | No sensitive inference or popularity-only ranking | P1 | DISCOVERED | Catalog and library foundations exist |
| SR-11 | Reading postcards/prompts | Small contextual discussion starters | Cards, note/reflection, scheduler | M | Consent and bounded notifications | P2 | DISCOVERED | Reuse image infrastructure later |
| SR-12 | Heatmap | Visualize reading consistency | UTC/local activity, privacy | M | Private by default and account deletion | P1 | PLANNED | Existing insights menu reserves this screen |
| SR-13 | Wrapped | Annual/seasonal reading retrospective | Wrapped delivery table, reading analytics | L | Private first, export-safe, opt-out | P1 | PLANNED | Table exists but no producer |
| SR-14 | Reading activity trail | A bounded timeline of meaningful literary events | Reading events, privacy, clubs | L | Explicit visibility per event | P2 | DISCOVERED | Avoid an infinite engagement feed |
