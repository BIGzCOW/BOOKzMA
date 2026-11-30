# Stabilization Report

Status date: 2026-11-27
Branch: `feat/stabilization-and-insights-2026-11` (from `main` @ `4cfd622`)

## Environment constraints (why some items are owner-pending)

This session ran in an environment where runtime validation is not possible:

- **No usable Python runtime for project deps:** the venv's interpreter now resolves to
  system Python 3.13, but all installed packages (pydantic_core, etc.) are compiled for
  Python 3.14 and the 3.14 binary is absent. `pytest` and `alembic` cannot import the app.
- **No PostgreSQL / Docker:** `psql`, `pg_ctl`, `initdb`, `docker` are all unavailable and
  `TEST_DATABASE_URL` is unset.

Only the standalone `ruff` binary works. Therefore DB-backed pytest, `alembic upgrade head`
on a disposable Postgres, and Docker healthcheck validation are **owner-pending** and must be
run in CI (`.github/workflows/ci.yml` already provisions Postgres 16 and runs
`ruff check . && alembic upgrade head && pytest`) or on the owner's disposable DB.

## Changes made this session (ruff-clean)

- **L-01 (personal data export) — bug fixed.** `GET /api/v1/me/export` in
  `src/BOOKzMA/api.py` referenced model attributes that do not exist and would raise
  `AttributeError` at runtime. Corrected to the real columns:
  - `ReadingLog.read_date` → `day`
  - `Reminder` (no `created_at`/`deleted_at`) → `remind_at`, `last_sent_on`, `attempt_count`
  - `StreakFreeze.freeze_date`/`source` → `day`/`kind` (+ `quantity`)
  - `Badge.earned_at`/`badge_type` → `awarded_day`/`code`
  - `MesbakEntry.text`/composite PK → `day`, `slot`, `daily_goal`, `created_at`
  - `PageLog.book_id`/`page` → `user_book_id`/`pages_read`
- **F-12 (secret scanning) — gitleaks hook added** to `.pre-commit-config.yaml`
  (`gitleaks/gitleaks` v8.21.2). Note: CI does not yet run pre-commit; enforcing in CI is a
  follow-up.

## Evidence-based status of remaining items (no code change required to close, pending runtime)

- **F-02 Security cleanup:** No hardcoded real secrets in tracked files. `.gitignore`/
  `.dockerignore` exclude `.env`/secrets; `Dockerfile` COPYs only `requirements.txt`, `src`,
  `migrations`, `alembic.ini` and runs non-root. Effectively satisfied; final sign-off is a
  one-time `gitleaks` scan (now available via the new hook).
- **F-06 Structured logging:** `logging_config.py` JSON formatter installed in `api.py`/`bot.py`.
  Remaining gap: admin error-alert path (route unhandled errors to `settings.admin_ids`) — small,
  owner-pending (new behavior, needs runtime test).
- **F-07 Healthcheck & graceful shutdown:** app-side complete (`/health`, `/health/ready`,
  lifespan shutdown closes bot/Meili/engine). Remaining gap: Docker/compose `HEALTHCHECK`
  (deployment-config change → owner approval per AGENTS.md).
- **F-13 DB idempotency/concurrency:** consistently applied (`ON CONFLICT DO NOTHING` in
  `readings.mark_read`, `risk_alert`; unique constraints on badges/reminders/freezes/page logs;
  concurrency test `test_readings_db.py`). No gap found.
- **F-14 Time-zone/DST:** centralized in `utils.local_today`/`local_now`; scattered
  `datetime.now(timezone.utc)` usages are tz-aware audit timestamps (correct). No naive datetime
  found. Minor: `handlers/admin.py` uses `local_today("UTC")` intentionally.
- **F-17 Privacy text:** absent (no `/privacy`). New feature surface → needs spec + owner
  decision (N-07 tone). Owner-pending.
- **U-03 / B-07 / S-04 migrations (0021/0022/0023):** all have upgrade + downgrade; chain
  0020→0021→0022→0023→0024 intact. `0023` downgrade intentionally raises if gift/Mesbak data
  exists (data-safety guard). DB execution still owner-pending (no Postgres here).
- **S-01 / B-06 reading semantics/progress:** implemented; `mark_read` idempotent per
  `(user_id, day)`; streak/progress in `services/streak.py`; tests `test_readings_db.py` (DB-gated)
  and `test_streak.py` (unit). DB execution owner-pending.
- **N-01:** owner already verified live ("all cases passed" per ROADMAP); checklist to be kept
  in-progress until re-verified after this branch merges.

## Owner-pending validation checklist (run in CI or on disposable DB)

CI (`.github/workflows/ci.yml`) already provisions Postgres 16 and runs
`ruff check .` → `alembic upgrade head` → `pytest`, plus a `docker build`. So the items below
**do run in GitHub Actions on every PR** and do not need a new workflow; they only need the
owner to push the branch / open a PR (no commit was made this session). Remaining gaps to add
to CI later (owner decision): an `alembic downgrade` round-trip step and a container
`HEALTHCHECK` (the latter depends on F-07).

- [ ] `ruff check . && pytest` with `TEST_DATABASE_URL` (covered by CI).
- [ ] `alembic upgrade head` on disposable Postgres for 0021–0026 (covered by CI).
- [ ] Docker build (covered by CI); `HEALTHCHECK` pending F-07.
- [ ] One-time `gitleaks` scan sign-off (F-02) — hook now available locally.
- [ ] Decide F-06 admin alert, F-07 Docker healthcheck, F-17 privacy text.

## Change review (correctness & security)

- `src/BOOKzMA/api.py` export: behind `require_identity` (JWT) + `_load_user` (rejects deleted);
  every query scoped to `user.id`; CSV via stdlib `csv.writer`. CSV formula injection for the
  user-controlled `username` is now neutralized via a `csv_safe` prefix (`'`); covered by the
  DB-gated export test. No secrets logged.
- `.pre-commit-config.yaml`: gitleaks pinned to `v8.21.2`; local hook only (CI does not run
  pre-commit yet).
- `tests/test_account_api.py`: fake token, random high user_id, FK-safe cleanup; DB-gated so it
  skips without `TEST_DATABASE_URL`.

## Reading Insights & Sharing (Phase C)

- Spec created: `docs/specs/reading-insights-sharing.md` (I-01, I-02, I-04–I-11, prereq I-15).
- `docs/ROADMAP.md`: I-01, I-02, I-04–I-11 moved from «ایده» to «برنامه‌ریزی‌شده».
- Implementation (Phase D) remains gated on: stabilization completion + owner approval of the
  spec + approval of new dependencies (Pillow, arabic-reshaper, python-bidi, Vazirmatn font).