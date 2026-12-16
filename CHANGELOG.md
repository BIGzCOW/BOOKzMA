# Changelog

All notable changes to BOOKzMA are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Help Center restructure: new 5-category tutorial system (`finding_books`, `file_issues`, `bot_usage`, `library_intro`, `important_links`) with submenus for search methods (channel, optimal, inline, group), file issues, bot usage, and library intro; `/help` command and `📚 آموزش‌ها` button now share identical entry point; long texts auto-split across messages (e.g., TUTORIAL_FINDING_BOOKS ~4893 chars → 2 messages); all existing tutorial content preserved exactly; JOIN_GATE updated to clarify channels are official not ads.
- Group librarian (GL-01, D-15): opt-in per-group `/search`/`/librarian` over the shared
  Meilisearch catalog with owner-only DB-backed pagination, link-only book detail (no file
  copies into groups), explicit-intent natural-phrase detection (`all_messages` mode), per-group rate profiles,
  the `/bookzma` group command with welcome message, an `every_message` detection mode,
  natural-phrase unwrapping in `/search`, a bounded `open` profile and a More-menu entry
  for verified group admins (migrations `0033`/`0034`),
  forum topic policies, private `glcfg_` deep-link configuration for group admins, and
  admin-dashboard librarian KPIs. Migration `0036` restores the three detection modes
  (`command`/`all_messages`/`every_message`) after the merged two-mode logic (`0035`)
  failed in real group use. Topic capture now activates the topic and also works in the
  General topic, which follows the same topic policy as other topics (fixing
  `every_message` in selected topics); the `all_messages` mode is labeled
  «دستور + عبارت‌های آماده». Thread-less forum messages are treated as General
  (thread 1), so capture works in General and it is always listed in the topics
  screen; duplicate/rate-blocked explicit phrases in `all_messages` mode now
  answer with a short hint instead of silence. Group result pages show total
  found and page X of Y; ambient triggers also fire on replies in topics.
  Groups can now choose the result list format in private config
  (`glcfg:fmt:full|summary`, migration `0037`): «کامل» (default)
  shows 6 per page with caption, file size and owner hint, with a `-----`
  separator line between items; «خلاصه» shows a
  title-only list, 3 per page, without caption/size/hint.
  Migration `0032` adds the six
  `librarian_*` tables;
  groups register disabled and are enabled only by a group admin.
- `CHANGELOG.md` at repo root to track stabilization and Reading Insights work.
- Secret-scanning hook (`gitleaks` v8.21.2) in `.pre-commit-config.yaml` (F-12).
- Spec `docs/specs/reading-insights-sharing.md` covering Reading Insights & Sharing
  (I-01, I-02, I-04–I-11; prerequisite I-15).
- `docs/STABILIZATION_REPORT.md` with evidence-based status and owner-pending checklist.
- Reading Insights surface shipped with PR #25 and hardened here: `insights` menu callbacks,
  the PNG weekly card (`services/images/`), the image cache and production limiter (I-15),
  and the automatic Saturday prompt (`services/scheduler.py` + `weekly_summary_deliveries`).
- Migration `0028_delivery_tables_model_alignment.py`: repairs `0027` on already-applied
  databases — `user_id` becomes `BigInteger` on `weekly_summary_deliveries` and
  `wrapped_deliveries` (an `Integer` column rejected real Telegram IDs above 2**31), and
  `weekly_summary_deliveries.last_error` is added for failed prompt attempts.
- New tests: `tests/test_calendar.py`, `tests/test_weekly_scheduler.py`,
  `tests/test_weekly_deliveries_db.py`, `tests/test_insights_handlers.py`.

### Changed
- `docs/ROADMAP.md`: I-01, I-02, I-04–I-11 moved from «ایده» to «برنامه‌ریزی‌شده»;
  F-12 and L-01 marked «در حال کار» with notes.

### Fixed
- Group join gate spam: the channel-membership `JOIN_GATE` no longer fires inside
  groups at all. The membership middleware now exempts every group/supergroup event
  (librarian searches in any detection mode including ambient `every_message` texts,
  Telegram service messages such as member joins, and callbacks), so channel
  membership is only enforced in private chats.
- L-01: `GET /api/v1/me/export` referenced non-existent model attributes and would crash;
  corrected to real columns (ReadingLog.day, Reminder fields, StreakFreeze.day/kind,
  Badge.code/awarded_day, MesbakEntry day/slot/daily_goal, PageLog.user_book_id/pages_read).
- L-01 residual: the export still crashed on `PageLog.user_id` and `ReadingLog.id` (neither
  attribute exists). The page-log query now joins `user_books` and the reading-log row writes
  `ReadingLog.user_id`; the CSV header for that section is `user_id,day,created_at`.
- L-01 hardening: neutralize CSV formula injection for the user-controlled `username` field
  (`csv_safe` prefix) in the export; covered by the DB-gated test.
- `services/calendar.py::to_jalali` returned invalid Jalali dates (for example
  `(1403, 11, 69)`) because of its `day <= 79` branch. It now uses the algorithm verified
  against the Wikipedia Solar Hijri table, is the single implementation shared with the
  weekly-card renderer, and `jalali_year_start` searches a wider window and raises instead of
  silently returning a wrong date.
- Weekly prompt targeting: the "week that just ended" was derived from the UTC date, so a user
  at UTC+10…UTC+14 (Friday 19:00–24:00 UTC) was pointed at the week before last.
  `scheduler.weekly_prompt_week_start()` now maps every instant of the prompt window to the
  local Saturday it belongs to.
- Weekly prompt delivery: bounded to three attempts with `next_attempt_at` backoff, gated on
  the UTC window that can cover any timezone, filtered by `broadcast_unavailable` and
  `weekly_summary_opt_out`, committed per user so a restart cannot double-send, and failures
  are logged with `log.exception` while the user sees a generic Persian message.
- Weekly prompt validation: `insights:weekly:<date>` now rejects non-Saturdays, future weeks,
  dates older than 365 days and malformed input with `texts.insights_invalid_week()` instead
  of rendering an arbitrary date.

### Docs
- Reconciled roadmap/audit statuses against actual code (see STABILIZATION_REPORT.md).
- Expanded `docs/specs/reading-insights-sharing.md` with a smallest-safe implementation path
  (I-15 first, then weekly card reusing `weekly_summary()`, then shared image foundation, then
  milestone/heatmap/wrapped) and reuse notes.
- STABILIZATION_REPORT.md: added CI assessment (existing ci.yml already runs ruff + alembic
  upgrade + pytest on Postgres + docker build) and a change/security review.

### Tests
- Added DB-gated `test_export_my_data_streams_csv_with_real_columns` and a schema test for
  `/api/v1/me/export` in `tests/test_account_api.py` (L-01); it runs when `TEST_DATABASE_URL`
  points at a disposable PostgreSQL and now passes.
- `tests/conftest.py` owns the single shared `bot_dispatcher` fixture: `get_router()` can only
  run once per session because the module routers are singletons, so `test_books_flow` and
  `test_insights_handlers` share it.

### Migration
- `0027_reading_insights_v2` merged with PR #25; `0028` added here to align it with the
  SQLAlchemy models without editing an applied revision.

---
Branch for this cycle: `fix/insights-stabilization` (created from `main` @ `b812c7a`, the merge
of PR #25 `feat/stabilization-and-insights-2026-11`).