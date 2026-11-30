# Changelog

All notable changes to BOOKzMA are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `CHANGELOG.md` at repo root to track stabilization and Reading Insights work.
- Secret-scanning hook (`gitleaks` v8.21.2) in `.pre-commit-config.yaml` (F-12).
- Spec `docs/specs/reading-insights-sharing.md` covering Reading Insights & Sharing
  (I-01, I-02, I-04–I-11; prerequisite I-15).
- `docs/STABILIZATION_REPORT.md` with evidence-based status and owner-pending checklist.

### Changed
- `docs/ROADMAP.md`: I-01, I-02, I-04–I-11 moved from «ایده» to «برنامه‌ریزی‌شده»;
  F-12 and L-01 marked «در حال کار» with notes.

### Fixed
- L-01: `GET /api/v1/me/export` referenced non-existent model attributes and would crash;
  corrected to real columns (ReadingLog.day, Reminder fields, StreakFreeze.day/kind,
  Badge.code/awarded_day, MesbakEntry day/slot/daily_goal, PageLog.user_book_id/pages_read).
- L-01 hardening: neutralize CSV formula injection for the user-controlled `username` field
  (`csv_safe` prefix) in the export; covered by the DB-gated test.

### Docs
- Reconciled roadmap/audit statuses against actual code (see STABILIZATION_REPORT.md).
- Expanded `docs/specs/reading-insights-sharing.md` with a smallest-safe implementation path
  (I-15 first, then weekly card reusing `weekly_summary()`, then shared image foundation, then
  milestone/heatmap/wrapped) and reuse notes.
- STABILIZATION_REPORT.md: added CI assessment (existing ci.yml already runs ruff + alembic
  upgrade + pytest on Postgres + docker build) and a change/security review.

### Tests
- Added DB-gated `test_export_my_data_streams_csv_with_real_columns` and a schema test for
  `/api/v1/me/export` in `tests/test_account_api.py` (L-01). Not runnable here (no runtime/DB);
  runs in CI.

### Migration
- (none — Phase D migration 0027 is gated on owner approval)

---
Branch for this cycle: `feat/stabilization-and-insights-2026-11` (created from `main` @ `4cfd622`).