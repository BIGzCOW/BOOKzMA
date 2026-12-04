Admin analytics count starts and UTC daily interactions from deployment onward, and report reading logs separately. A user who enters through `/mesbak` without `/start` is also recorded as a starter. The dashboard also reports onboarding completions, streak-at-risk alerts, comeback users, badge holders, active/total study-buddy pairs, deleted accounts, active/finished personal books, books added/archived and page-count changes in seven days, page sessions/pages logged in seven days, open/new support tickets, user messages/admin replies and blocked users, plus D1/D7/D30 return rates for sufficiently observed cohorts.
# Bot and API Guide (Current)

This guide records behavior verified in `src/BOOKzMA/`, migrations, and configuration. See [ARCHITECTURE.md](ARCHITECTURE.md) for runtime topology and [docs/LOCAL_DEV.md](docs/LOCAL_DEV.md) for the local developer launcher.

## Commands and Bot Interface

Home در گفت‌وگوی خصوصی، وضعیت امروز و حداکثر سه کتابی را که واقعاً برایشان صفحه ثبت شده نشان می‌دهد؛ هر کتاب میان‌بر مستقیم ثبت صفحه دارد. اگر کتاب شروع‌شده‌ای نباشد، راه ورود به قفسه دیده می‌شود؛ اگر کتاب‌های بیشتری باشند، لینک همهٔ کتاب‌ها نمایش داده می‌شود. ثبت صفحه بعد از ثبت مطالعهٔ روزانه هم در دسترس می‌ماند. عنوان کتاب در Home گروهی query یا نمایش داده نمی‌شود.

`bot.py` keeps `/start` (and `/admin` for admins) registered as handlers but clears the Telegram command menu (`set_my_commands([])`) so the Mini App link can occupy the menu button; the reply keyboard is the primary navigation. The primary keyboard focuses on core daily actions—**ثبت مطالعه، کتاب‌های من، پیدا کردن کتاب**—with **خانه** and **بیشتر** in the final row. Secondary destinations such as Insights stay in **بیشتر**, avoiding duplicate entry points. Admin command scopes are cleared along with the public menu; ticket management is available only through the admin menu button. The primary Persian reply keyboard is intent-based: its first row has **ثبت مطالعه** and **کتاب‌های من**, its second row has **پیدا کردن کتاب**, and its final row has **خانه** and **بیشتر**. Primary text labels and legacy aliases are handled by the same existing feature flows. **بیشتر** uses paired secondary destinations for Profile, Study Buddy, Mesbak, Weekly Summary, Insights, Leaderboard, Support, project support, and the admin entry for allowlisted admins. Profile opens a reply-keyboard submenu; profile settings contain Reminders and Timezone. Mesbak opens its own reply-keyboard submenu with Today, Mesbak Buddies, Reports, Settings, Challenges, League, Back, and Home. Back returns to More rather than bypassing navigation. Settings and time-selection screens return to Settings, and the Today screen offers both Back to Mesbak and Home. Reports opens 7-day/30-day choices; Settings contains Daily Goal, Reminder Times, Exit Mesbak, Back to Mesbak, and Home. Exit from either the reply keyboard or the inline settings callback disables Mesbak and restores the primary reply keyboard. Each submenu has a Home action. Home's inline keyboard focuses on the next useful action: while today's reading is incomplete it shows the primary success-style reading button, and after recording today it switches to library and insights actions while avoiding duplicate registration. Contextual flows continue to use inline keyboards. Existing library, Insights, More, and reading labels remain accepted for compatibility. Callback buttons use Telegram's success, danger, and primary styles; URL buttons omit `style` and use the Telegram client's default link appearance. Admin entry points are checked against `ADMIN_TELEGRAM_IDS` in handlers, independently of menu visibility.

`/start` retains the optional onboarding, returning-reader welcome, and study-buddy invite flow. Its first-run screen has a direct button to the independent Mesbak section. Buddy invitations use one-time `mesbakbuddy_<token>` deep links. Users can also open the section through `/mesbak` or the reply keyboard without completing reading onboarding.

Callback payloads implemented in handlers/keyboards:

| Payload | Behavior |
| --- | --- |
| `onb:<HHMM>` | Onboarding: add the chosen preset reminder and mark the intro complete (validated against `PRESET_TIMES`) |
| `onb:skip` | Onboarding: skip the first reminder and mark the intro complete |
| `home` | Clear FSM state and render home |
| `check_join` | Recheck required channel membership |
| `read` | Record today's reading idempotently; after a new reading, offer an optional nudge only when an eligible buddy has not read today |
| `weekly` | Show seven-day summary |
| `insights` | Open the reading-insights menu (streak, longest streak, freeze balance and the card buttons) |
| `insights:weekly` | Render this week's card as a photo |
| `insights:weekly:<YYYY-MM-DD>` | Render a past week's card; the date must be a Saturday, must not be in the future, and must be within the 365-day lookback, otherwise an alert explains the limit and no image is generated |
| `insights:weekly:toggle` | Toggle the automatic Saturday weekly-summary prompt (`users.weekly_summary_opt_out`) |
| `insights:heatmap` / `insights:wrapped` | Legacy callbacks show an unavailable notice; these planned screens are not offered in the active Insights menu |
| `books` / `books:p:<page>` | Open or paginate the current user's non-archived personal books |
| `books:archive` / `books:archive:p:<page>` | View and paginate the current user's archived books |
| `catalog:search` / `catalog:p:<offset>` | Search the main-channel book catalog privately and paginate results |
| `catalog:open:<message_id>` / `catalog:back` | Show a catalog result or return to the last search |
| `catalog:add:<message_id>` / `catalog:download:<message_id>` | Add a result to the personal library or copy its channel post to the user |
| `book:add` / `book:author_skip` | Start manual book creation or skip its optional author |
| `book:open:<id>` | Show an owned book's page progress |
| `book:note:<id>` / `book:note:edit:<id>` / `book:note:clear:<id>` | View, edit, or clear the current user's private note for an owned book |
| `book:log:<id>` | Request pages read for an owned active book |
| `book:set_pages:<id>` | Set the page count of an active catalog book that was added without one |
| `book:archive:<id>` / `book:archive_go:<id>` | Confirm and archive an owned book without deleting its history |
| `book:restore:<id>` | Restore an owned archived book to its previous inferred status |
| `support:ticket` | Start a private support message; the bot forwards it to configured admins |
| `support:category:<slug>` | Pick a category and open or continue the user's open ticket; the saved ticket category and number remain authoritative |
| `support:continue:<ticket_id>` | Continue an open ticket; an old button on a non-open ticket is replaced with an explicit reopen action |
| `support:reply:<ticket_id>` | Admin-only reply flow for an open ticket |
| `support:block:<ticket_id>` | Admin-only toggle to block/unblock that ticket's user |
| `support:close:<ticket_id>` | Ask for close confirmation (admin-only) |
| `support:close_confirm:<ticket_id>` / `support:close_cancel:<ticket_id>` | Confirm closing or cancel the close flow (admin-only); confirmation prompts for an optional final text/media comment |
| `support:close_skip:<ticket_id>` | Close after confirmation without a final comment (admin-only); the categorized notice replies to the first user request |
| `support:reopen:<ticket_id>` | Reopen a ticket (`status=open`, admin or ticket owner) |
| `support:admin:tickets[:<open|resolved|closed|all>:<page>]` | Open/filter/page through the admin ticket queue (admin-only) |
| `support:admin:ticket:<ticket_id>[:<filter>:<page>]` | Show ticket detail and return to the originating queue page (admin-only) |
| `support:admin:history:<ticket_id>:<filter>:<ticket_page>:<history_page>` | Replay five referenced user/admin messages from oldest to newest (admin-only) |
| `rem` | Open reminder management |
| `rem_add:<HHMM>` | Add one of the configured preset times |
| `rem_del:<id>` | Delete the current user's reminder |
| `rem_custom` | Request a custom reminder time |
| `tz` | Show timezone choices |
| `tz_set:<index>` | Set one of the configured timezone choices |
| `leaderboard:toggle` | Toggle the user's public leaderboard presence |
| `leaderboard` | Show the top 25 current reading streaks (display names only) |
| `mesbak:open` | Open the optional independent Mesbak section |
| `mesbak:join:<goal>` | Join with a daily goal from 1 to 5 and default reminder times |
| `mesbak:exit` | Leave the section, stop reminders and future cohort delivery, close social opt-ins, and restore the primary reply keyboard |
| `mesbak:done:<YYYYMMDD>:<slot>` | Record one dated occurrence; stale-day and duplicate callbacks are rejected |
| `mesbak:goal:<goal>` | Schedule a new daily goal for the next local day |
| `mesbak:time:<slot>` / `mesbak:settime:<slot>:<HHMM>` | View or change one occurrence reminder |
| `mesbak:weekly` / `mesbak:monthly` | Show 7-day or 30-day completion and streak reports |
| `mesbak:challenge:start:<7|30>` | Start one personal consecutive-day challenge |
| `mesbak:league` / `mesbak:league:toggle` | View the top 25 members or opt in/out of the Mesbak-only weekly league |
| `mesbak:buddy:invite` / `mesbak:buddy:open:<id>` / `mesbak:buddy:nudge:all` / `mesbak:buddy:nudge:<id>` / `mesbak:buddy:end:<id>` | Invite, open one buddy's screen, nudge all incomplete buddies, nudge, or end a separate Mesbak buddy pair |
| `mesbak:buddy:random:join` / `mesbak:buddy:random:leave` | Join or leave the anonymous FIFO Mesbak matching queue; users may hold several buddies at once, and matching never pairs two users who already have an active pair |
| `account_del:start` | Start the account-deletion wizard from the profile |
| `account_del:why` | Show the deletion-reason choices |
| `account_del:reason:<index>` | Record a reason (validated against `DELETE_REASONS`) and ask for the typed confirmation word |
| `account_del:go` | Final confirmation: delete the account and all of its data only after the typed confirmation state has been reached; replayed callbacks are rejected |
| `account_del:cancel` | Cancel the deletion flow at any step and return to the profile |
| `account_restore` | Explicit re-registration: clear the deletion tombstone and start fresh |
| `buddy:invite` | Create a seven-day, one-time link for a known friend; neither user may be in the anonymous queue when pairing |
| `buddy:join` | Join the study-buddy FIFO queue and match with the oldest waiting user inside a locked transaction |
| `buddy:leave` | Leave the buddy queue |
| `buddy:list` | Return to the list of the user's active study buddies |
| `buddy:open:<pair_id>` | Open a pair owned by the current user |
| `buddy:nudge:all` | Nudge all active buddies who have not read today and have not already been nudged today; show sent/skipped counts |
| `buddy:nudge:dismiss` | Dismiss the optional post-reading nudge prompt |
| `buddy:nudge:<pair_id>` | Send that buddy a nudge; capped at one per pair per local day |
| `buddy:end:<pair_id>` | End that pair; other buddy relationships remain active |
| `admin:stats` | Show admin analytics; server-side admin check required |
| `admin:broadcast` | Start a text or media campaign draft; server-side admin check required |
| `broadcast:audience:<all|mesbak>` | Select all reachable users or active Mesbak members for a campaign |
| `admin:backup` | Open the backup menu (latest backup, on-demand backup, restore); server-side admin check required |
| `admin:backup_now` | Run an on-demand `pg_dump` through `services/backup.py`; server-side admin check required |
| `admin:backup_restore` | List local backup files; server-side admin check required |
| `admin:restore_ask:<index>` | Show the destructive-restore warning for the listed backup (index into the current `list_backups` order, never free text) |
| `admin:restore_ready:<index>` | Ask for the typed confirmation word and arm the restore FSM state |
| `broadcast:start:<id>` | Confirm an owned campaign |
| `broadcast:status:<id>` | Show counts for an owned campaign |
| `broadcast:cancel:<id>` | Cancel an owned campaign |

FSM states include `handlers.books.AddBook.waiting_for_title/waiting_for_author/waiting_for_total_pages`, `handlers.books.LogPages.waiting_for_pages`, `handlers.books.SetBookPages.waiting_for_total_pages`, `handlers.books.EditBookNote.waiting_for_note`, `handlers.catalog.SearchCatalog.waiting_for_query`, `handlers.reminders.AddTime.waiting`, `handlers.profile.SupportClose.waiting_for_comment`, the Mesbak reminder-time state, `handlers.admin.NewBroadcast.waiting_for_content/waiting_for_link`, `handlers.admin.BackupRestore.waiting_for_confirm`, and `handlers.account.DeleteAccount.waiting_word/waiting_confirm`; FSM storage remains in-memory. A restart discards an unfinished book form without persisting partial data. The existing onboarding flow remains stateless callback-driven and needs no FSM state. Arbitrary reminder times are parsed as 24-hour `HH[:MM]` with Persian or Arabic digits accepted.

Personal-library menus, forms, and personal-book callbacks are private-chat only. The shelf paginates at eight books per page and summarizes total, reading, finished, planned, unstarted, and archived counts; a book counts as reading in that summary only after at least one page is logged. Up to five started-book titles are shown. Archived books remain available from the paginated archive shelf; restore returns finished books to `finished`, catalog-planned books with no page count to `planned`, and other books to `reading`, preserving page logs and `archived_at` history. Each book may have one private, owner-only note up to 3,500 characters; note text is HTML-escaped and excluded from admin analytics. There is no cap on a user's total or active books. Catalog Inline Mode is a separate group-capable sharing flow and always returns an Article linking to the channel post, never the file itself. Catalog text search uses Meilisearch and remains separate from the personal shelf. Existing menu buttons and commands take precedence over book inputs; navigating to another screen discards the pending book form, including its selected book ID. Unknown slash commands are not accepted as book titles or authors. Per-user/chat FSM event isolation ensures a concurrent or replayed final form message cannot create a second book after successful submission; a restart loses the form rather than resubmitting it. This is a single-process FSM guarantee, not durable deduplication for arbitrary future clients.

Support messages use the configured `ADMIN_TELEGRAM_IDS` allowlist. Each category selection creates a new ticket with its own number; the bot explicitly says subsequent messages stay in that thread, while the ticket's reply button resumes that specific ticket. Ticket numbers are rendered with Persian digits (for example `#۸`); Telegram user IDs remain separately labeled and copyable, and `@username` is shown when available. No phone number is requested or stored. For each user message, admins first receive a ticket header with reply/status controls, then the copied user message appears as a reply under that header. The reply button carries the original user's message ID, so the admin's response is sent back as a Telegram reply to that exact user message. Admins can open a paginated history from ticket details; it replays messages from Telegram using stored chat/message references and never stores message bodies, captions, file IDs, or media. Messages sent before revision `0031` have no reference and cannot be replayed. Admin replies may contain text or media and return to the same ticket. Successful sends clear the temporary reply state and remove the obsolete cancel button from the prompt. The admin queue is available only from the admin menu, defaults to open tickets, and provides status filters, counts and eight-item pages sorted by recent activity. The selected filter appears in the queue header so Telegram refreshes the list and buttons. Closing requires confirmation, updates admin controls, and notifies the owner with the Persian ticket number, category and reopen button. Resolved/closed tickets expose reopening rather than a stale reply action. PostgreSQL stores ticket status, category, close timestamp, message actor/kind/time, and nullable source message IDs; account deletion cascades ticket metadata and blocks. Tickets with no activity for seven days are automatically moved to `resolved`, logged as a `status_change` event and notified after the database commit with ticket number and category. Replies require the bot to be able to message that user.

The channel catalog is a PostgreSQL metadata mirror plus a derived Meilisearch index. The SQLite source is opened read-only in a worker thread and scanned in short batches once daily at the configured UTC hour; the bot does not sync on startup. Only valid main-channel rows are mirrored. Filename/caption-derived documents are hashed so unchanged rows do not generate PostgreSQL or Meilisearch writes; source removals and edits are reconciled. PostgreSQL commits each mirror change and a deduplicated `book_catalog_index_outbox` operation atomically, then Meilisearch task completion is awaited before the outbox row is acknowledged. `raw_data`, file contents, and other source channels are excluded. Search reads Meilisearch; PostgreSQL remains the source for result details, private actions, and `user_books.catalog_message_id`. Run `python -m BOOKzMA.reindex_catalog` manually for initial indexing or recovery; it uses 10K-document batches and validates counts without blocking app startup. `/setinline` must be enabled in BotFather. Inline always returns Article links to the original post, never cached documents. Private result delivery remains `copyMessage` and does not download/re-upload the file.

Catalog queries require at least two characters; generic one-word queries are allowed. Private search shows six numbered results per page with a compact caption snippet and MIME/size metadata; each Persian-numbered button maps to the matching result. Inline shows 20 and uses a bounded numeric offset. The PostgreSQL `search_text`/GIN vector remains as legacy rollback data but is not used by the search handlers.

Catalog books are added to the user's `user_books` with `total_pages = NULL`. The user may set the page count later using `book:set_pages:<id>`; page logging is rejected until then. Manual book creation still asks for the page count during its existing form. A unique `(user_id, catalog_message_id)` constraint makes repeated catalog additions idempotent.

Account deletion (`N-04`) is a four-step wizard started from the profile: a warning screen, a deletion-reason choice, a typed confirmation word (`حذف`), and a final button. Deletion removes the `users` row (cascading to all related tables) and inserts a `deleted_accounts` tombstone in the same transaction. The membership middleware intercepts tombstoned users before handlers run — they get a neutral start prompt (no mention of a previous account) and no activity or start is recorded for them; the `account_restore` callback clears the tombstone. The API exposes the same behavior through `DELETE /api/v1/me`, and authenticated requests for tombstoned users return 401 until they re-register via the bot.

Database backup and restore (`N-05`, decision D-09): the admin panel's backup section runs `pg_dump -Fc` over TCP to the database from inside the bot container (the image installs `postgresql-client`) into `BACKUP_DIR` (`/backups` in Compose, bind-mounted from `BOOKZMA_BACKUP_DIR` on the host), keeping only `BACKUP_KEEP_LOCAL` (default 1) newest dumps named `bookzma-YYYY-MM-DD-HHMMSS.dump`. Restore is destructive: warning screen, typed confirmation word (`بازیابی`), then `pg_restore --clean --no-owner --no-acl` against the current database; a restart (`docker compose restart bot`) is recommended afterwards and stated in the completion message. Restore file names are validated against the backup-name pattern (no path traversal) and can only be selected by index from the real file listing. All backup callbacks re-check the admin allowlist server-side. Daily scheduling and Google Drive upload are host-side (`scripts/backup.py`); see [docs/BACKUP.md](docs/BACKUP.md) for the runbook.

## HTTP API

The existing FastAPI app is in `api.py`; the container runs it through Uvicorn. Authentication validates Telegram Web App `initData`, then returns an HS256 bearer token derived from the bot token with a one-hour lifetime. Protected routes identify users from that token.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Process-level status response |
| `POST /api/v1/auth/telegram` | Exchange signed Telegram `initData` for a bearer token |
| `GET /api/v1/me` | Read/create the authenticated user profile |
| `PUT /api/v1/me/timezone` | Update timezone |
| `DELETE /api/v1/me` | Delete the authenticated account and all of its data; later requests return 401 |
| `GET /api/v1/me/export` | Stream the authenticated user's data as CSV (profile, reading log, reminders, freezes, badges, Mesbak entries and page logs); user-controlled text is neutralized against CSV formula injection |
| `GET /api/v1/me/weekly-summary` | Read the seven-day summary |
| `POST /api/v1/me/read` | Record today's reading |
| `GET /api/v1/me/reminders` | List the authenticated user's reminders |
| `POST /api/v1/me/reminders` | Add a reminder; returns conflict for duplicate/limit |
| `DELETE /api/v1/me/reminders/{reminder_id}` | Delete the authenticated user's reminder |
| `GET /api/v1/me/stats` | Aggregate counts: books by status, pages read, streak, longest streak, freeze balance, badges |
| `GET /api/v1/me/badges` | List the user's earned badges with Persian labels |
| `GET /api/v1/me/leaderboard` | Read-only streak leaderboard (top 25, opt-outs excluded) with the caller's rank |
| `GET /api/v1/me/reading` | Today's local date, whether today is read, current streak and the seven-day summary |
| `GET /api/v1/me/library` | List the user's books (`offset`, `limit` capped at 50, `archived`) with progress |
| `POST /api/v1/me/library` | Add a book (title, optional author/total pages/catalog message); 422 on invalid title |
| `GET /api/v1/me/library/{book_id}` | Read one owned book's progress; 404 for other users' books |
| `PUT /api/v1/me/library/{book_id}` | Update owned book title/author/note/total pages; 404 for other users' books |
| `POST /api/v1/me/library/{book_id}/archive` | Archive an owned book; 404 otherwise |
| `POST /api/v1/me/library/{book_id}/restore` | Restore an owned archived book; 404 otherwise |
| `POST /api/v1/me/library/{book_id}/pages` | Log pages read with an `idempotency_key`; the server derives a deterministic `source_message_id` so retries are idempotent, different keys are independent, and over-total/again-status return 409 |
| `GET /api/v1/me/catalog/search` | Search the Meilisearch catalog (`q`, `offset`, `limit`); 503 when Meilisearch is unavailable |
| `POST /api/v1/me/catalog/add/{message_id}` | Add a catalog entry to the user's library; 404 for unknown entries |
| `GET /api/v1/me/insights/card` | Render the weekly reading card as `image/png`; 429 when the production limiter blocks |
| `GET /api/v1/me/mesbak/profile` | Read the Mesbak profile (enabled, daily goal, league opt-in) |
| `POST /api/v1/me/mesbak/profile` | Configure Mesbak (daily goal 1–5 and 1–5 reminder times); 422 on invalid schedule |
| `GET /api/v1/me/mesbak/entries` | Slots recorded for a local day (`day` defaults to today) |
| `POST /api/v1/me/mesbak/entries` | Record a Mesbak slot; 409 when inactive, 422 for an invalid slot |
| `GET /api/v1/me/mesbak/stats` | Completed days and Mesbak badges |
| `GET /api/v1/me/mesbak/reminders` | List Mesbak reminder slots |
| `POST /api/v1/me/mesbak/reminders` | Set a Mesbak reminder time for a slot; 409 when inactive/duplicate |
| `DELETE /api/v1/me/mesbak/reminders/{slot}` | Delete a Mesbak reminder slot |
| `GET /api/v1/me/buddies` | List active study-buddy pairs |
| `DELETE /api/v1/me/buddies/{pair_id}` | End an owned active buddy pair; 404 otherwise |
| `GET /api/v1/me/support/tickets` | List the user's own support tickets (metadata only) |
| `POST /api/v1/me/support/tickets` | Create a support ticket (optional category) |
| `GET /api/v1/me/support/tickets/{ticket_id}` | Read one owned ticket's metadata and message count; 404 for other users' tickets |
| `PUT /api/v1/me/support/tickets/{ticket_id}/reopen` | Reopen an owned ticket; 404 otherwise |

`WEB_ORIGINS` is a comma-separated CORS allowlist; CORS middleware is only installed when it contains an origin. `/docs` is FastAPI's interactive schema UI. The health route does not check database or Telegram health. The API routes do not use the bot's channel-membership middleware.

### Telegram Mini App

The same FastAPI process serves the Mini App static bundle from `src/BOOKzMA/static/` at `/app/` (`index.html`, `app.js`, `styles.css`). The bundle loads the Telegram WebApp SDK from `https://telegram.org`, exchanges `Telegram.WebApp.initData` at `POST /api/v1/auth/telegram`, keeps the one-hour JWT in memory only (never `localStorage`), and re-authenticates on 401. All `/api/v1/me/*` routes authorize from the JWT `sub`; the frontend never sends a `user_id`, and every repository query filters by the authenticated ID. Responses carry `Content-Security-Policy` (`script-src 'self' https://telegram.org`, `frame-ancestors 'none'`), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and `Referrer-Policy: no-referrer`. An in-memory fixed-window limiter (per process, no Redis) guards every route — by IP for the auth endpoint and by user ID elsewhere; the weekly card reuses the insights `ProductionLimiter` (10/day, 2/min). Page logging is idempotent via a client `idempotency_key` mapped to a deterministic synthetic `source_message_id` on the existing `page_logs` unique constraint, so no migration is needed. Catalog file copy, buddy invites/nudges, Mesbak nudges, support message bodies, account restore, and admin actions stay Bot-only.

## Data and Limits

| Table | Current shape and invariant |
| --- | --- |
| `users` | Telegram ID primary key; optional display name/username; timezone defaults to `Asia/Tehran`; first-start and onboarding-completion timestamps; comeback state (`broken_streak_days`, `comeback_bonus_days`, `comeback_base_day`); leaderboard opt-out and permanent broadcast-unavailable flags; `weekly_summary_opt_out` opts out of the automatic Saturday prompt; `first_read_date` is reserved for Wrapped/heatmap and is not written yet |
| `reading_logs` | `(user_id, day)` composite primary key; user foreign key cascades on delete |
| `user_books` | User-owned books with title, optional author, optional private note (up to 3,500 characters), optional total pages (1–100,000 when set), optional source `catalog_message_id`, `reading`/`finished`/`archived` status, page-count-set and lifecycle timestamps; no per-user book-count cap; a unique `(user_id, catalog_message_id)` prevents duplicate catalog additions |
| `support_tickets` | Open/closed ticket metadata for a user; message contents and attachments are not stored |
| `support_events` | Ticket ID, actor ID, event kind (`user_message`/`admin_reply`) and timestamp only; cascades with ticket deletion |
| `support_blocks` | User ID and blocking admin ID; account deletion cascades the block |
| `page_logs` | Page increments for a book and local day; positive bounded pages and unique `(user_book_id, source_message_id)` make Telegram message retries idempotent; cascades through the owned book |
| `book_catalog_entries` | PostgreSQL mirror of main `BOOKzMA` channel metadata only; message ID primary key, source-row ID, filename/caption/media metadata, optional legacy Bot API file ID, indexed-document hash and dormant `search_text`/GIN vector for rollback; no file bytes or raw Telethon payload |
| `book_catalog_sync_state` | Singleton `main` high-water source row, last successful full reconcile time, and last exception class |
| `book_catalog_index_outbox` | One deduplicated pending upsert/delete per Telegram message ID; stores only the Meilisearch metadata document, revision, attempts and last exception class |
| `catalog_usage_days` | Daily catalog usage aggregates: private `searches`, `result_pages`, `results_shown`, `empty_searches`, `downloads_succeeded`/`failed`; inline `inline_searches`, `inline_results_shown`, `inline_empty_searches`; all non-negative integers with per-day primary key |
| `streak_freezes` | Habit-specific (`reading`/`mesbak`) earned/used/gifted quantities; real events are unique by user/habit/kind/day; gifts link to an audited operation; cascades with user deletion |
| `freeze_gift_operations` | Admin, habit, audience, requested amount, preview/result totals, status and timestamps; no user names or message content |
| `freeze_gift_recipients` | Per-operation user snapshot, preview/credited amounts and result; user and operation FKs cascade |
| `activity_days` | One row per user and UTC date; cascades with user deletion |
| `streak_alerts` | Daily dedup for streak-at-risk alerts; composite `(user_id, day)` primary key; cascades with user deletion |
| `badges` | Awarded achievement badges: integer id, user foreign key, `code` from `services/badges.py`, local awarded day; unique `(user_id, code)`; cascades with user deletion |
| `buddy_queue` | Study-buddy FIFO waiting list: user primary key, join timestamp; cascades with user deletion |
| `buddy_pairs` | Buddy pairs with `active`/`ended` status, ended-by metadata, and the last nudge date used for the one-nudge-per-day cap. A partial unique index on `(user_a, user_b)` prevents duplicate active relationships while allowing each user to have multiple buddies; rows cascade on user deletion, which silently frees the surviving partner. |
| `buddy_invites` | One active link per inviter; stores a SHA-256 token hash and seven-day expiry only. Successful pairing consumes the link; existing buddy pairs remain active, users in the anonymous queue do not change state, and account deletion cascades invitations. |
| `deleted_accounts` | Deletion tombstone: Telegram ID primary key (no foreign key), deletion timestamp, optional reason code from `DELETE_REASONS`; prevents silent re-registration |
| `broadcast_campaigns` | Admin-owned campaign with audience, optional photo/video and HTTPS button, and delivery state |
| `broadcast_deliveries` | Per-campaign/per-user state, attempt count and last error; cascades on user/campaign deletion. Users with permanent Telegram delivery failures are excluded from later broadcasts. |
| `reminders` | Integer primary key; user foreign key; time; last-sent date; retry date/count/deadline; unique `(user_id, remind_at)` |
| `reminder_messages` | Delivered reminder IDs by user, habit, schedule and local date; cleanup-pending/retry state; message text is not stored; cascades with user deletion; tracking rows expire after 48 hours |
| `mesbak_profiles` | One opt-in profile per user; active flag, goal 1–5, next-day goal change, and separate league opt-in |
| `mesbak_entries` | `(user_id, local day, occurrence slot)` primary key; goal snapshot; unique slot writes make duplicate callbacks idempotent |
| `mesbak_reminders` | Up to five independent local times, one per goal slot; unique per user/time with separate send/retry state |
| `mesbak_badges` | Independent 7/30/100-day streak badges; unique `(user_id, code)` |
| `mesbak_challenges` | One active personal 7- یا 30-day consecutive completion challenge per user; canceled after a missed, closed local day |
| `mesbak_buddy_invites` / `mesbak_buddy_pairs` | Hashed, one-time, seven-day invite tokens; independent opt-in pairs (several simultaneous buddies allowed) and once-per-day nudges |
| `mesbak_buddy_queue` | One waiting row per active Mesbak member; removed on match, leaving the queue, Mesbak opt-out, or account deletion |
| `weekly_summary_deliveries` | `(user_id, week_start)` primary key for the automatic Saturday prompt; `prompted_at`, `delivered_at`, `attempts`, `next_attempt_at`, `status` (`pending`/`prompted`/`sent`/`failed`) and `last_error`; `user_id` is `BigInteger` like `users.id` and cascades on account deletion |
| `wrapped_deliveries` | Per-user, per-year Wrapped tracking with `status`, `attempts`, `next_attempt_at`, `last_error`, `generated_at`, `delivered_at`; unique `(user_id, year)`; table exists from `0027` but no producer is implemented yet |
| `insight_usage_days` | Daily insight KPIs keyed by `(day, kind)`: `generated`, `delivered`, `failed`, `prompts_sent`, all non-negative; `prompts_sent` for `kind = weekly` is written by the scheduler on the UTC date of the send |

Reading streak is computed from read dates plus explicitly used reading Freeze dates; Freeze days are not reported as reading. Reading starts with zero freezes, earns one per seven consecutive real reading days, and holds at most three. Mesbak has a separate zero-starting balance, earns one per seven consecutive real completed-goal days, and also caps at three. Each habit may protect one missed local day when activity resumes the next day and the preceding day was real; protected days preserve only that habit's streak and never count as activity or reward progress. Admin gifts are previewed and confirmed, target all current users for reading or active Mesbak members for Mesbak, top up only to three, create no activity rows, and send no user broadcast. Weekly reading summaries cover today and the preceding six local dates. Reading reminders are capped at five per user; presets are `08:00`, `13:00`, `18:00`, `21:00`, and `23:00`. Successful reading reminder sends store their Telegram message ID; after a same-day reading is recorded, other reading reminders are deleted, while the callback message being used for registration is retained and updated. Cleanup failures retry from the durable delivery table; old tracking rows expire after 48 hours.

Personal-library progress is derived from page-log sums rather than a mutable counter. Users may log several reading sessions for the same book/local day; every distinct Telegram message is counted once. The book row is locked while checking remaining pages, and reaching the declared total automatically marks it finished. Only a successful positive page log creates the existing idempotent `reading_logs` row in the same transaction and runs the same freeze, comeback, badge, reminder-suppression, and buddy-nudge behavior as the `read` callback; adding a book, setting its total pages, or archiving it does not register a reading day. Archiving retains the book and page logs and moves it to a separate paginated archive shelf; unarchiving archived books and correcting page logs are not implemented. Catalog-added books show direct post and file-download buttons in their details.

The displayed progress percentage is rounded down: 199/200 pages shows 99%, and 100% is shown only once the declared total has been reached.

Comeback streak (`S-07`): when a displayed streak of three or more days breaks, the next reading day opens a comeback window on `users` (`broken_streak_days`, `comeback_base_day`, `comeback_bonus_days`). Three consecutive reading days award half of the broken streak (floor, capped at 30) as a bonus. Surfaces that display the streak (home, profile, weekly summary, leaderboard, reminder pushes, read toast) show the raw streak plus the bonus via `displayed_streak`; the bonus becomes inert once the chain that earned it breaks and never affects `longest_streak`, freeze earning, or admin analytics (which use the raw streak). A frozen day covering the break keeps the streak alive, so no comeback window opens.

Streak-at-risk alerts (`S-08`): a third background loop (`services/risk_alert.py`, 60-second interval) messages users at 21:00–21:10 local time when their raw streak is at least two days, the chain is intact through yesterday, and today is unread. Sends are deduplicated per user and local day in `streak_alerts`; a send failure marks the day as alerted anyway, and a downtime window longer than ten minutes skips that day entirely.

Reading Insights (`I-02`, `I-15`): the `📊 بینش مطالعه` menu shows the current/longest streak and freeze balance and offers a weekly card, a heatmap, a Wrapped screen, and an opt-out toggle. The weekly card is rendered to a 1080×1080 PNG in `services/images/` (Persian shaping plus the bundled Vazirmatn font) and sent as a photo; `services/insights.py` keeps an in-process LRU image cache (500 entries, 3600-second TTL) and an in-process production limiter of 10 cards per user per day and 2 per user per minute. Manually requested cards bypass the image cache so they always show fresh readings, but they still consume the limiter; generation runs in `asyncio.to_thread`, and a failure or a rejected limit returns a Persian fallback message rather than an exception. Manual week requests accept only Saturdays inside a 365-day lookback. The heatmap and Wrapped screens are not implemented and their buttons only announce that. The automatic weekly prompt is driven by `services/scheduler.py` (30-second loop): it runs only inside the UTC window that can cover Saturday 09:00–15:00 in any timezone (Friday 19:00 to Sunday 03:00 UTC), targets the Saturday that just ended, loads users with neither `broadcast_unavailable` nor `weekly_summary_opt_out`, re-checks the local Saturday 09:00–15:00 window per user, sends at most three attempts with `next_attempt_at` backoff, commits per user so a restart cannot double-send, and increments `insight_usage_days.prompts_sent` for the UTC date of the send.

## Commands and Bot Interface

Home در گفت‌وگوی خصوصی، وضعیت امروز و حداکثر سه کتابی را که واقعاً برایشان صفحه ثبت شده نشان می‌دهد؛ هر کتاب میان‌بر مستقیم ثبت صفحه دارد. اگر کتاب شروع‌شده‌ای نباشد، راه ورود به قفسه دیده می‌شود؛ اگر کتاب‌های بیشتری باشند، لینک همهٔ کتاب‌ها نمایش داده می‌شود. ثبت صفحه بعد از ثبت مطالعهٔ روزانه هم در دسترس می‌ماند. عنوان کتاب در Home گروهی query یا نمایش داده نمی‌شود.

`bot.py` keeps `/start` (and `/admin` for admins) registered as handlers but clears the Telegram command menu (`set_my_commands([])`) so the Mini App link can occupy the menu button; the reply keyboard is the primary navigation. The primary keyboard focuses on core daily actions—**ثبت مطالعه، کتاب‌های من، پیدا کردن کتاب**—with **خانه** and **بیشتر** in the final row. Secondary destinations such as Insights stay in **بیشتر**, avoiding duplicate entry points. Admin command scopes are cleared along with the public menu; ticket management is available only through the admin menu button. The primary Persian reply keyboard is intent-based: its first row has **ثبت مطالعه** and **کتاب‌های من**, its second row has **پیدا کردن کتاب**, and its final row has **خانه** and **بیشتر**. Primary text labels and legacy aliases are handled by the same existing feature flows. **بیشتر** uses paired secondary destinations for Profile, Study Buddy, Mesbak, Weekly Summary, Insights, Leaderboard, Support, project support, and the admin entry for allowlisted admins. Profile opens a reply-keyboard submenu; profile settings contain Reminders and Timezone. Mesbak opens its own reply-keyboard submenu with Today, Mesbak Buddies, Reports, Settings, Challenges, League, Back, and Home. Back returns to More rather than bypassing navigation. Settings and time-selection screens return to Settings, and the Today screen offers both Back to Mesbak and Home. Reports opens 7-day/30-day choices; Settings contains Daily Goal, Reminder Times, Exit Mesbak, Back to Mesbak, and Home. Exit from either the reply keyboard or the inline settings callback disables Mesbak and restores the primary reply keyboard. Each submenu has a Home action. Home's inline keyboard focuses on the next useful action: while today's reading is incomplete it shows the primary success-style reading button, and after recording today it switches to library and insights actions while avoiding duplicate registration. Contextual flows continue to use inline keyboards. Existing library, Insights, More, and reading labels remain accepted for compatibility. Callback buttons use Telegram's success, danger, and primary styles; URL buttons omit `style` and use the Telegram client's default link appearance. Admin entry points are checked against `ADMIN_TELEGRAM_IDS` in handlers, independently of menu visibility.

`/start` retains the optional onboarding, returning-reader welcome, and study-buddy invite flow. Its first-run screen has a direct button to the independent Mesbak section. Buddy invitations use one-time `mesbakbuddy_<token>` deep links. Users can also open the section through `/mesbak` or the reply keyboard without completing reading onboarding.

Callback payloads implemented in handlers/keyboards:

| Payload | Behavior |
| --- | --- |
| `onb:<HHMM>` | Onboarding: add the chosen preset reminder and mark the intro complete (validated against `PRESET_TIMES`) |
| `onb:skip` | Onboarding: skip the first reminder and mark the intro complete |
| `home` | Clear FSM state and render home |
| `check_join` | Recheck required channel membership |
| `read` | Record today's reading idempotently; after a new reading, offer an optional nudge only when an eligible buddy has not read today |
| `weekly` | Show seven-day summary |
| `insights` | Open the reading-insights menu (streak, longest streak, freeze balance and the card buttons) |
| `insights:weekly` | Render this week's card as a photo |
| `insights:weekly:<YYYY-MM-DD>` | Render a past week's card; the date must be a Saturday, must not be in the future, and must be within the 365-day lookback, otherwise an alert explains the limit and no image is generated |
| `insights:weekly:toggle` | Toggle the automatic Saturday weekly-summary prompt (`users.weekly_summary_opt_out`) |
| `insights:heatmap` / `insights:wrapped` | Legacy callbacks show an unavailable notice; these planned screens are not offered in the active Insights menu |
| `books` / `books:p:<page>` | Open or paginate the current user's non-archived personal books |
| `books:archive` / `books:archive:p:<page>` | View and paginate the current user's archived books |
| `catalog:search` / `catalog:p:<offset>` | Search the main-channel book catalog privately and paginate results |
| `catalog:open:<message_id>` / `catalog:back` | Show a catalog result or return to the last search |
| `catalog:add:<message_id>` / `catalog:download:<message_id>` | Add a result to the personal library or copy its channel post to the user |
| `book:add` / `book:author_skip` | Start manual book creation or skip its optional author |
| `book:open:<id>` | Show an owned book's page progress |
| `book:note:<id>` / `book:note:edit:<id>` / `book:note:clear:<id>` | View, edit, or clear the current user's private note for an owned book |
| `book:log:<id>` | Request pages read for an owned active book |
| `book:set_pages:<id>` | Set the page count of an active catalog book that was added without one |
| `book:archive:<id>` / `book:archive_go:<id>` | Confirm and archive an owned book without deleting its history |
| `book:restore:<id>` | Restore an owned archived book to its previous inferred status |
| `support:ticket` | Start a private support message; the bot forwards it to configured admins |
| `support:category:<slug>` | Pick a category and open or continue the user's open ticket; the saved ticket category and number remain authoritative |
| `support:continue:<ticket_id>` | Continue an open ticket; an old button on a non-open ticket is replaced with an explicit reopen action |
| `support:reply:<ticket_id>` | Admin-only reply flow for an open ticket |
| `support:block:<ticket_id>` | Admin-only toggle to block/unblock that ticket's user |
| `support:close:<ticket_id>` | Ask for close confirmation (admin-only) |
| `support:close_confirm:<ticket_id>` / `support:close_cancel:<ticket_id>` | Confirm closing or cancel the close flow (admin-only); confirmation prompts for an optional final text/media comment |
| `support:close_skip:<ticket_id>` | Close after confirmation without a final comment (admin-only); the categorized notice replies to the first user request |
| `support:reopen:<ticket_id>` | Reopen a ticket (`status=open`, admin or ticket owner) |
| `support:admin:tickets[:<open|resolved|closed|all>:<page>]` | Open/filter/page through the admin ticket queue (admin-only) |
| `support:admin:ticket:<ticket_id>[:<filter>:<page>]` | Show ticket detail and return to the originating queue page (admin-only) |
| `support:admin:history:<ticket_id>:<filter>:<ticket_page>:<history_page>` | Replay five referenced user/admin messages from oldest to newest (admin-only) |
| `rem` | Open reminder management |
| `rem_add:<HHMM>` | Add one of the configured preset times |
| `rem_del:<id>` | Delete the current user's reminder |
| `rem_custom` | Request a custom reminder time |
| `tz` | Show timezone choices |
| `tz_set:<index>` | Set one of the configured timezone choices |
| `leaderboard:toggle` | Toggle the user's public leaderboard presence |
| `leaderboard` | Show the top 25 current reading streaks (display names only) |
| `mesbak:open` | Open the optional independent Mesbak section |
| `mesbak:join:<goal>` | Join with a daily goal from 1 to 5 and default reminder times |
| `mesbak:exit` | Leave the section, stop reminders and future cohort delivery, close social opt-ins, and restore the primary reply keyboard |
| `mesbak:done:<YYYYMMDD>:<slot>` | Record one dated occurrence; stale-day and duplicate callbacks are rejected |
| `mesbak:goal:<goal>` | Schedule a new daily goal for the next local day |
| `mesbak:time:<slot>` / `mesbak:settime:<slot>:<HHMM>` | View or change one occurrence reminder |
| `mesbak:weekly` / `mesbak:monthly` | Show 7-day or 30-day completion and streak reports |
| `mesbak:challenge:start:<7|30>` | Start one personal consecutive-day challenge |
| `mesbak:league` / `mesbak:league:toggle` | View the top 25 members or opt in/out of the Mesbak-only weekly league |
| `mesbak:buddy:invite` / `mesbak:buddy:open:<id>` / `mesbak:buddy:nudge:all` / `mesbak:buddy:nudge:<id>` / `mesbak:buddy:end:<id>` | Invite, open one buddy's screen, nudge all incomplete buddies, nudge, or end a separate Mesbak buddy pair |
| `mesbak:buddy:random:join` / `mesbak:buddy:random:leave` | Join or leave the anonymous FIFO Mesbak matching queue; users may hold several buddies at once, and matching never pairs two users who already have an active pair |
| `account_del:start` | Start the account-deletion wizard from the profile |
| `account_del:why` | Show the deletion-reason choices |
| `account_del:reason:<index>` | Record a reason (validated against `DELETE_REASONS`) and ask for the typed confirmation word |
| `account_del:go` | Final confirmation: delete the account and all of its data only after the typed confirmation state has been reached; replayed callbacks are rejected |
| `account_del:cancel` | Cancel the deletion flow at any step and return to the profile |
| `account_restore` | Explicit re-registration: clear the deletion tombstone and start fresh |
| `buddy:invite` | Create a seven-day, one-time link for a known friend; neither user may be in the anonymous queue when pairing |
| `buddy:join` | Join the study-buddy FIFO queue and match with the oldest waiting user inside a locked transaction |
| `buddy:leave` | Leave the buddy queue |
| `buddy:list` | Return to the list of the user's active study buddies |
| `buddy:open:<pair_id>` | Open a pair owned by the current user |
| `buddy:nudge:all` | Nudge all active buddies who have not read today and have not already been nudged today; show sent/skipped counts |
| `buddy:nudge:dismiss` | Dismiss the optional post-reading nudge prompt |
| `buddy:nudge:<pair_id>` | Send that buddy a nudge; capped at one per pair per local day |
| `buddy:end:<pair_id>` | End that pair; other buddy relationships remain active |
| `admin:stats` | Show admin analytics; server-side admin check required |
| `admin:broadcast` | Start a text or media campaign draft; server-side admin check required |
| `broadcast:audience:<all|mesbak>` | Select all reachable users or active Mesbak members for a campaign |
| `admin:backup` | Open the backup menu (latest backup, on-demand backup, restore); server-side admin check required |
| `admin:backup_now` | Run an on-demand `pg_dump` through `services/backup.py`; server-side admin check required |
| `admin:backup_restore` | List local backup files; server-side admin check required |
| `admin:restore_ask:<index>` | Show the destructive-restore warning for the listed backup (index into the current `list_backups` order, never free text) |
| `admin:restore_ready:<index>` | Ask for the typed confirmation word and arm the restore FSM state |
| `broadcast:start:<id>` | Confirm an owned campaign |
| `broadcast:status:<id>` | Show counts for an owned campaign |
| `broadcast:cancel:<id>` | Cancel an owned campaign |

FSM states include `handlers.books.AddBook.waiting_for_title/waiting_for_author/waiting_for_total_pages`, `handlers.books.LogPages.waiting_for_pages`, `handlers.books.SetBookPages.waiting_for_total_pages`, `handlers.books.EditBookNote.waiting_for_note`, `handlers.catalog.SearchCatalog.waiting_for_query`, `handlers.reminders.AddTime.waiting`, `handlers.profile.SupportClose.waiting_for_comment`, the Mesbak reminder-time state, `handlers.admin.NewBroadcast.waiting_for_content/waiting_for_link`, `handlers.admin.BackupRestore.waiting_for_confirm`, and `handlers.account.DeleteAccount.waiting_word/waiting_confirm`; FSM storage remains in-memory. A restart discards an unfinished book form without persisting partial data. The existing onboarding flow remains stateless callback-driven and needs no FSM state. Arbitrary reminder times are parsed as 24-hour `HH[:MM]` with Persian or Arabic digits accepted.

Personal-library menus, forms, and personal-book callbacks are private-chat only. The shelf paginates at eight books per page and summarizes total, reading, finished, planned, unstarted, and archived counts; a book counts as reading in that summary only after at least one page is logged. Up to five started-book titles are shown. Archived books remain available from the paginated archive shelf; restore returns finished books to `finished`, catalog-planned books with no page count to `planned`, and other books to `reading`, preserving page logs and `archived_at` history. Each book may have one private, owner-only note up to 3,500 characters; note text is HTML-escaped and excluded from admin analytics. There is no cap on a user's total or active books. Catalog Inline Mode is a separate group-capable sharing flow and always returns an Article linking to the channel post, never the file itself. Catalog text search uses Meilisearch and remains separate from the personal shelf. Existing menu buttons and commands take precedence over book inputs; navigating to another screen discards the pending book form, including its selected book ID. Unknown slash commands are not accepted as book titles or authors. Per-user/chat FSM event isolation ensures a concurrent or replayed final form message cannot create a second book after successful submission; a restart loses the form rather than resubmitting it. This is a single-process FSM guarantee, not durable deduplication for arbitrary future clients.

Support messages use the configured `ADMIN_TELEGRAM_IDS` allowlist. Each category selection creates a new ticket with its own number; the bot explicitly says subsequent messages stay in that thread, while the ticket's reply button resumes that specific ticket. Ticket numbers are rendered with Persian digits (for example `#۸`); Telegram user IDs remain separately labeled and copyable, and `@username` is shown when available. No phone number is requested or stored. For each user message, admins first receive a ticket header with reply/status controls, then the copied user message appears as a reply under that header. The reply button carries the original user's message ID, so the admin's response is sent back as a Telegram reply to that exact user message. Admins can open a paginated history from ticket details; it replays messages from Telegram using stored chat/message references and never stores message bodies, captions, file IDs, or media. Messages sent before revision `0031` have no reference and cannot be replayed. Admin replies may contain text or media and return to the same ticket. Successful sends clear the temporary reply state and remove the obsolete cancel button from the prompt. The admin queue is available only from the admin menu, defaults to open tickets, and provides status filters, counts and eight-item pages sorted by recent activity. The selected filter appears in the queue header so Telegram refreshes the list and buttons. Closing requires confirmation, updates admin controls, and notifies the owner with the Persian ticket number, category and reopen button. Resolved/closed tickets expose reopening rather than a stale reply action. PostgreSQL stores ticket status, category, close timestamp, message actor/kind/time, and nullable source message IDs; account deletion cascades ticket metadata and blocks. Tickets with no activity for seven days are automatically moved to `resolved`, logged as a `status_change` event and notified after the database commit with ticket number and category. Replies require the bot to be able to message that user.

The channel catalog is a PostgreSQL metadata mirror plus a derived Meilisearch index. The SQLite source is opened read-only in a worker thread and scanned in short batches once daily at the configured UTC hour; the bot does not sync on startup. Only valid main-channel rows are mirrored. Filename/caption-derived documents are hashed so unchanged rows do not generate PostgreSQL or Meilisearch writes; source removals and edits are reconciled. PostgreSQL commits each mirror change and a deduplicated `book_catalog_index_outbox` operation atomically, then Meilisearch task completion is awaited before the outbox row is acknowledged. `raw_data`, file contents, and other source channels are excluded. Search reads Meilisearch; PostgreSQL remains the source for result details, private actions, and `user_books.catalog_message_id`. Run `python -m BOOKzMA.reindex_catalog` manually for initial indexing or recovery; it uses 10K-document batches and validates counts without blocking app startup. `/setinline` must be enabled in BotFather. Inline always returns Article links to the original post, never cached documents. Private result delivery remains `copyMessage` and does not download/re-upload the file.

Catalog queries require at least two characters; generic one-word queries are allowed. Private search shows six numbered results per page with a compact caption snippet and MIME/size metadata; each Persian-numbered button maps to the matching result. Inline shows 20 and uses a bounded numeric offset. The PostgreSQL `search_text`/GIN vector remains as legacy rollback data but is not used by the search handlers.

Catalog books are added to the user's `user_books` with `total_pages = NULL`. The user may set the page count later using `book:set_pages:<id>`; page logging is rejected until then. Manual book creation still asks for the page count during its existing form. A unique `(user_id, catalog_message_id)` constraint makes repeated catalog additions idempotent.

Account deletion (`N-04`) is a four-step wizard started from the profile: a warning screen, a deletion-reason choice, a typed confirmation word (`حذف`), and a final button. Deletion removes the `users` row (cascading to all related tables) and inserts a `deleted_accounts` tombstone in the same transaction. The membership middleware intercepts tombstoned users before handlers run — they get a neutral start prompt (no mention of a previous account) and no activity or start is recorded for them; the `account_restore` callback clears the tombstone. The API exposes the same behavior through `DELETE /api/v1/me`, and authenticated requests for tombstoned users return 401 until they re-register via the bot.

Database backup and restore (`N-05`, decision D-09): the admin panel's backup section runs `pg_dump -Fc` over TCP to the database from inside the bot container (the image installs `postgresql-client`) into `BACKUP_DIR` (`/backups` in Compose, bind-mounted from `BOOKZMA_BACKUP_DIR` on the host), keeping only `BACKUP_KEEP_LOCAL` (default 1) newest dumps named `bookzma-YYYY-MM-DD-HHMMSS.dump`. Restore is destructive: warning screen, typed confirmation word (`بازیابی`), then `pg_restore --clean --no-owner --no-acl` against the current database; a restart (`docker compose restart bot`) is recommended afterwards and stated in the completion message. Restore file names are validated against the backup-name pattern (no path traversal) and can only be selected by index from the real file listing. All backup callbacks re-check the admin allowlist server-side. Daily scheduling and Google Drive upload are host-side (`scripts/backup.py`); see [docs/BACKUP.md](docs/BACKUP.md) for the runbook.

## HTTP API

The existing FastAPI app is in `api.py`; the container runs it through Uvicorn. Authentication validates Telegram Web App `initData`, then returns an HS256 bearer token derived from the bot token with a one-hour lifetime. Protected routes identify users from that token.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Process-level status response |
| `POST /api/v1/auth/telegram` | Exchange signed Telegram `initData` for a bearer token |
| `GET /api/v1/me` | Read/create the authenticated user profile |
| `PUT /api/v1/me/timezone` | Update timezone |
| `DELETE /api/v1/me` | Delete the authenticated account and all of its data; later requests return 401 |
| `GET /api/v1/me/export` | Stream the authenticated user's data as CSV (profile, reading log, reminders, freezes, badges, Mesbak entries and page logs); user-controlled text is neutralized against CSV formula injection |
| `GET /api/v1/me/weekly-summary` | Read the seven-day summary |
| `POST /api/v1/me/read` | Record today's reading |
| `GET /api/v1/me/reminders` | List the authenticated user's reminders |
| `POST /api/v1/me/reminders` | Add a reminder; returns conflict for duplicate/limit |
| `DELETE /api/v1/me/reminders/{reminder_id}` | Delete the authenticated user's reminder |

`WEB_ORIGINS` is a comma-separated CORS allowlist; CORS middleware is only installed when it contains an origin. `/docs` is FastAPI's interactive schema UI. The health route does not check database or Telegram health. The API routes do not use the bot's channel-membership middleware.

## Data and Limits

| Table | Current shape and invariant |
| --- | --- |
| `users` | Telegram ID primary key; optional display name/username; timezone defaults to `Asia/Tehran`; first-start and onboarding-completion timestamps; comeback state (`broken_streak_days`, `comeback_bonus_days`, `comeback_base_day`); leaderboard opt-out and permanent broadcast-unavailable flags; `weekly_summary_opt_out` opts out of the automatic Saturday prompt; `first_read_date` is reserved for Wrapped/heatmap and is not written yet |
| `reading_logs` | `(user_id, day)` composite primary key; user foreign key cascades on delete |
| `user_books` | User-owned books with title, optional author, optional private note (up to 3,500 characters), optional total pages (1–100,000 when set), optional source `catalog_message_id`, `reading`/`finished`/`archived` status, page-count-set and lifecycle timestamps; no per-user book-count cap; a unique `(user_id, catalog_message_id)` prevents duplicate catalog additions |
| `support_tickets` | Open/closed ticket metadata for a user; message contents and attachments are not stored |
| `support_events` | Ticket ID, actor ID, event kind (`user_message`/`admin_reply`) and timestamp only; cascades with ticket deletion |
| `support_blocks` | User ID and blocking admin ID; account deletion cascades the block |
| `page_logs` | Page increments for a book and local day; positive bounded pages and unique `(user_book_id, source_message_id)` make Telegram message retries idempotent; cascades through the owned book |
| `book_catalog_entries` | PostgreSQL mirror of main `BOOKzMA` channel metadata only; message ID primary key, source-row ID, filename/caption/media metadata, optional legacy Bot API file ID, indexed-document hash and dormant `search_text`/GIN vector for rollback; no file bytes or raw Telethon payload |
| `book_catalog_sync_state` | Singleton `main` high-water source row, last successful full reconcile time, and last exception class |
| `book_catalog_index_outbox` | One deduplicated pending upsert/delete per Telegram message ID; stores only the Meilisearch metadata document, revision, attempts and last exception class |
| `catalog_usage_days` | Daily catalog usage aggregates: private `searches`, `result_pages`, `results_shown`, `empty_searches`, `downloads_succeeded`/`failed`; inline `inline_searches`, `inline_results_shown`, `inline_empty_searches`; all non-negative integers with per-day primary key |
| `streak_freezes` | Habit-specific (`reading`/`mesbak`) earned/used/gifted quantities; real events are unique by user/habit/kind/day; gifts link to an audited operation; cascades with user deletion |
| `freeze_gift_operations` | Admin, habit, audience, requested amount, preview/result totals, status and timestamps; no user names or message content |
| `freeze_gift_recipients` | Per-operation user snapshot, preview/credited amounts and result; user and operation FKs cascade |
| `activity_days` | One row per user and UTC date; cascades with user deletion |
| `streak_alerts` | Daily dedup for streak-at-risk alerts; composite `(user_id, day)` primary key; cascades with user deletion |
| `badges` | Awarded achievement badges: integer id, user foreign key, `code` from `services/badges.py`, local awarded day; unique `(user_id, code)`; cascades with user deletion |
| `buddy_queue` | Study-buddy FIFO waiting list: user primary key, join timestamp; cascades with user deletion |
| `buddy_pairs` | Buddy pairs with `active`/`ended` status, ended-by metadata, and the last nudge date used for the one-nudge-per-day cap. A partial unique index on `(user_a, user_b)` prevents duplicate active relationships while allowing each user to have multiple buddies; rows cascade on user deletion, which silently frees the surviving partner. |
| `buddy_invites` | One active link per inviter; stores a SHA-256 token hash and seven-day expiry only. Successful pairing consumes the link; existing buddy pairs remain active, users in the anonymous queue do not change state, and account deletion cascades invitations. |
| `deleted_accounts` | Deletion tombstone: Telegram ID primary key (no foreign key), deletion timestamp, optional reason code from `DELETE_REASONS`; prevents silent re-registration |
| `broadcast_campaigns` | Admin-owned campaign with audience, optional photo/video and HTTPS button, and delivery state |
| `broadcast_deliveries` | Per-campaign/per-user state, attempt count and last error; cascades on user/campaign deletion. Users with permanent Telegram delivery failures are excluded from later broadcasts. |
| `reminders` | Integer primary key; user foreign key; time; last-sent date; retry date/count/deadline; unique `(user_id, remind_at)` |
| `reminder_messages` | Delivered reminder IDs by user, habit, schedule and local date; cleanup-pending/retry state; message text is not stored; cascades with user deletion; tracking rows expire after 48 hours |
| `mesbak_profiles` | One opt-in profile per user; active flag, goal 1–5, next-day goal change, and separate league opt-in |
| `mesbak_entries` | `(user_id, local day, occurrence slot)` primary key; goal snapshot; unique slot writes make duplicate callbacks idempotent |
| `mesbak_reminders` | Up to five independent local times, one per goal slot; unique per user/time with separate send/retry state |
| `mesbak_badges` | Independent 7/30/100-day streak badges; unique `(user_id, code)` |
| `mesbak_challenges` | One active personal 7- یا 30-day consecutive completion challenge per user; canceled after a missed, closed local day |
| `mesbak_buddy_invites` / `mesbak_buddy_pairs` | Hashed, one-time, seven-day invite tokens; independent opt-in pairs (several simultaneous buddies allowed) and once-per-day nudges |
| `mesbak_buddy_queue` | One waiting row per active Mesbak member; removed on match, leaving the queue, Mesbak opt-out, or account deletion |
| `weekly_summary_deliveries` | `(user_id, week_start)` primary key for the automatic Saturday prompt; `prompted_at`, `delivered_at`, `attempts`, `next_attempt_at`, `status` (`pending`/`prompted`/`sent`/`failed`) and `last_error`; `user_id` is `BigInteger` like `users.id` and cascades on account deletion |
| `wrapped_deliveries` | Per-user, per-year Wrapped tracking with `status`, `attempts`, `next_attempt_at`, `last_error`, `generated_at`, `delivered_at`; unique `(user_id, year)`; table exists from `0027` but no producer is implemented yet |
| `insight_usage_days` | Daily insight KPIs keyed by `(day, kind)`: `generated`, `delivered`, `failed`, `prompts_sent`, all non-negative; `prompts_sent` for `kind = weekly` is written by the scheduler on the UTC date of the send |

Reading streak is computed from read dates plus explicitly used reading Freeze dates; Freeze days are not reported as reading. Reading starts with zero freezes, earns one per seven consecutive real reading days, and holds at most three. Mesbak has a separate zero-starting balance, earns one per seven consecutive real completed-goal days, and also caps at three. Each habit may protect one missed local day when activity resumes the next day and the preceding day was real; protected days preserve only that habit's streak and never count as activity or reward progress. Admin gifts are previewed and confirmed, target all current users for reading or active Mesbak members for Mesbak, top up only to three, create no activity rows, and send no user broadcast. Weekly reading summaries cover today and the preceding six local dates. Reading reminders are capped at five per user; presets are `08:00`, `13:00`, `18:00`, `21:00`, and `23:00`. Successful reading reminder sends store their Telegram message ID; after a same-day reading is recorded, other reading reminders are deleted, while the callback message being used for registration is retained and updated. Cleanup failures retry from the durable delivery table; old tracking rows expire after 48 hours.

Personal-library progress is derived from page-log sums rather than a mutable counter. Users may log several reading sessions for the same book/local day; every distinct Telegram message is counted once. The book row is locked while checking remaining pages, and reaching the declared total automatically marks it finished. Only a successful positive page log creates the existing idempotent `reading_logs` row in the same transaction and runs the same freeze, comeback, badge, reminder-suppression, and buddy-nudge behavior as the `read` callback; adding a book, setting its total pages, or archiving it does not register a reading day. Archiving retains the book and page logs and moves it to a separate paginated archive shelf; unarchiving archived books and correcting page logs are not implemented. Catalog-added books show direct post and file-download buttons in their details.

The displayed progress percentage is rounded down: 199/200 pages shows 99%, and 100% is shown only once the declared total has been reached.

Comeback streak (`S-07`): when a displayed streak of three or more days breaks, the next reading day opens a comeback window on `users` (`broken_streak_days`, `comeback_base_day`, `comeback_bonus_days`). Three consecutive reading days award half of the broken streak (floor, capped at 30) as a bonus. Surfaces that display the streak (home, profile, weekly summary, leaderboard, reminder pushes, read toast) show the raw streak plus the bonus via `displayed_streak`; the bonus becomes inert once the chain that earned it breaks and never affects `longest_streak`, freeze earning, or admin analytics (which use the raw streak). A frozen day covering the break keeps the streak alive, so no comeback window opens.

Streak-at-risk alerts (`S-08`): a third background loop (`services/risk_alert.py`, 60-second interval) messages users at 21:00–21:10 local time when their raw streak is at least two days, the chain is intact through yesterday, and today is unread. Sends are deduplicated per user and local day in `streak_alerts`; a send failure marks the day as alerted anyway, and a downtime window longer than ten minutes skips that day entirely.

Reading Insights (`I-02`, `I-15`): the `📊 بینش مطالعه` menu shows the current/longest streak and freeze balance and offers a weekly card, a heatmap, a Wrapped screen, and an opt-out toggle. The weekly card is rendered to a 1080×1080 PNG in `services/images/` (Persian shaping plus the bundled Vazirmatn font) and sent as a photo; `services/insights.py` keeps an in-process LRU image cache (500 entries, 3600-second TTL) and an in-process production limiter of 10 cards per user per day and 2 per user per minute. Manually requested cards bypass the image cache so they always show fresh readings, but they still consume the limiter; generation runs in `asyncio.to_thread`, and a failure or a rejected limit returns a Persian fallback message rather than an exception. Manual week requests accept only Saturdays inside a 365-day lookback. The heatmap and Wrapped screens are not implemented and their buttons only announce that. The automatic weekly prompt is driven by `services/scheduler.py` (30-second loop): it runs only inside the UTC window that can cover Saturday 09:00–15:00 in any timezone (Friday 19:00 to Sunday 03:00 UTC), targets the Saturday that just ended, loads users with neither `broadcast_unavailable` nor `weekly_summary_opt_out`, re-checks the local Saturday 09:00–15:00 window per user, sends at most three attempts with `next_attempt_at` backoff, commits per user so a restart cannot double-send, and increments `insight_usage_days.prompts_sent` for the UTC date of the send.

## Commands and Bot Interface

Home در گفت‌وگوی خصوصی، وضعیت امروز و حداکثر سه کتابی را که واقعاً برایشان صفحه ثبت شده نشان می‌دهد؛ هر کتاب میان‌بر مستقیم ثبت صفحه دارد. اگر کتاب شروع‌شده‌ای نباشد، راه ورود به قفسه دیده می‌شود؛ اگر کتاب‌های بیشتری باشند، لینک همهٔ کتاب‌ها نمایش داده می‌شود. ثبت صفحه بعد از ثبت مطالعهٔ روزانه هم در دسترس می‌ماند. عنوان کتاب در Home گروهی query یا نمایش داده نمی‌شود.

`bot.py` keeps `/start` (and `/admin` for admins) registered as handlers but clears the Telegram command menu (`set_my_commands([])`) so the Mini App link can occupy the menu button; the reply keyboard is the primary navigation. The primary keyboard focuses on core daily actions—**ثبت مطالعه، کتاب‌های من، پیدا کردن کتاب**—with **خانه** and **بیشتر** in the final row. Secondary destinations such as Insights stay in **بیشتر**, avoiding duplicate entry points. Admin command scopes are cleared along with the public menu; ticket management is available only through the admin menu button. The primary Persian reply keyboard is intent-based: its first row has **ثبت مطالعه** and **کتاب‌های من**, its second row has **پیدا کردن کتاب**, and its final row has **خانه** and **بیشتر**. Primary text labels and legacy aliases are handled by the same existing feature flows. **بیشتر** uses paired secondary destinations for Profile, Study Buddy, Mesbak, Weekly Summary, Insights, Leaderboard, Support, project support, and the admin entry for allowlisted admins. Profile opens a reply-keyboard submenu; profile settings contain Reminders and Timezone. Mesbak opens its own reply-keyboard submenu with Today, Mesbak Buddies, Reports, Settings, Challenges, League, Back, and Home. Back returns to More rather than bypassing navigation. Settings and time-selection screens return to Settings, and the Today screen offers both Back to Mesbak and Home. Reports opens 7-day/30-day choices; Settings contains Daily Goal, Reminder Times, Exit Mesbak, Back to Mesbak, and Home. Exit from either the reply keyboard or the inline settings callback disables Mesbak and restores the primary reply keyboard. Each submenu has a Home action. Home's inline keyboard focuses on the next useful action: while today's reading is incomplete it shows the primary success-style reading button, and after recording today it switches to library and insights actions while avoiding duplicate registration. Contextual flows continue to use inline keyboards. Existing library, Insights, More, and reading labels remain accepted for compatibility. Callback buttons use Telegram's success, danger, and primary styles; URL buttons omit `style` and use the Telegram client's default link appearance. Admin entry points are checked against `ADMIN_TELEGRAM_IDS` in handlers, independently of menu visibility.

`/start` retains the optional onboarding, returning-reader welcome, and study-buddy invite flow. Its first-run screen has a direct button to the independent Mesbak section. Buddy invitations use one-time `mesbakbuddy_<token>` deep links. Users can also open the section through `/mesbak` or the reply keyboard without completing reading onboarding.

Callback payloads implemented in handlers/keyboards:

| Payload | Behavior |
| --- | --- |
| `onb:<HHMM>` | Onboarding: add the chosen preset reminder and mark the intro complete (validated against `PRESET_TIMES`) |
| `onb:skip` | Onboarding: skip the first reminder and mark the intro complete |
| `home` | Clear FSM state and render home |
| `check_join` | Recheck required channel membership |
| `read` | Record today's reading idempotently; after a new reading, offer an optional nudge only when an eligible buddy has not read today |
| `weekly` | Show seven-day summary |
| `insights` | Open the reading-insights menu (streak, longest streak, freeze balance and the card buttons) |
| `insights:weekly` | Render this week's card as a photo |
| `insights:weekly:<YYYY-MM-DD>` | Render a past week's card; the date must be a Saturday, must not be in the future, and must be within the 365-day lookback, otherwise an alert explains the limit and no image is generated |
| `insights:weekly:toggle` | Toggle the automatic Saturday weekly-summary prompt (`users.weekly_summary_opt_out`) |
| `insights:heatmap` / `insights:wrapped` | Legacy callbacks show an unavailable notice; these planned screens are not offered in the active Insights menu |
| `books` / `books:p:<page>` | Open or paginate the current user's non-archived personal books |
| `books:archive` / `books:archive:p:<page>` | View and paginate the current user's archived books |
| `catalog:search` / `catalog:p:<offset>` | Search the main-channel book catalog privately and paginate results |
| `catalog:open:<message_id>` / `catalog:back` | Show a catalog result or return to the last search |
| `catalog:add:<message_id>` / `catalog:download:<message_id>` | Add a result to the personal library or copy its channel post to the user |
| `book:add` / `book:author_skip` | Start manual book creation or skip its optional author |
| `book:open:<id>` | Show an owned book's page progress |
| `book:note:<id>` / `book:note:edit:<id>` / `book:note:clear:<id>` | View, edit, or clear the current user's private note for an owned book |
| `book:log:<id>` | Request pages read for an owned active book |
| `book:set_pages:<id>` | Set the page count of an active catalog book that was added without one |
| `book:archive:<id>` / `book:archive_go:<id>` | Confirm and archive an owned book without deleting its history |
| `book:restore:<id>` | Restore an owned archived book to its previous inferred status |
| `support:ticket` | Start a private support message; the bot forwards it to configured admins |
| `support:category:<slug>` | Pick a category and open or continue the user's open ticket; the saved ticket category and number remain authoritative |
| `support:continue:<ticket_id>` | Continue an open ticket; an old button on a non-open ticket is replaced with an explicit reopen action |
| `support:reply:<ticket_id>` | Admin-only reply flow for an open ticket |
| `support:block:<ticket_id>` | Admin-only toggle to block/unblock that ticket's user |
| `support:close:<ticket_id>` | Ask for close confirmation (admin-only) |
| `support:close_confirm:<ticket_id>` / `support:close_cancel:<ticket_id>` | Confirm closing or cancel the close flow (admin-only); confirmation prompts for an optional final text/media comment |
| `support:close_skip:<ticket_id>` | Close after confirmation without a final comment (admin-only); the categorized notice replies to the first user request |
| `support:reopen:<ticket_id>` | Reopen a ticket (`status=open`, admin or ticket owner) |
| `support:admin:tickets[:<open|resolved|closed|all>:<page>]` | Open/filter/page through the admin ticket queue (admin-only) |
| `support:admin:ticket:<ticket_id>[:<filter>:<page>]` | Show ticket detail and return to the originating queue page (admin-only) |
| `support:admin:history:<ticket_id>:<filter>:<ticket_page>:<history_page>` | Replay five referenced user/admin messages from oldest to newest (admin-only) |
| `rem` | Open reminder management |
| `rem_add:<HHMM>` | Add one of the configured preset times |
| `rem_del:<id>` | Delete the current user's reminder |
| `rem_custom` | Request a custom reminder time |
| `tz` | Show timezone choices |
| `tz_set:<index>` | Set one of the configured timezone choices |
| `leaderboard:toggle` | Toggle the user's public leaderboard presence |
| `leaderboard` | Show the top 25 current reading streaks (display names only) |
| `mesbak:open` | Open the optional independent Mesbak section |
| `mesbak:join:<goal>` | Join with a daily goal from 1 to 5 and default reminder times |
| `mesbak:exit` | Leave the section, stop reminders and future cohort delivery, close social opt-ins, and restore the primary reply keyboard |
| `mesbak:done:<YYYYMMDD>:<slot>` | Record one dated occurrence; stale-day and duplicate callbacks are rejected |
| `mesbak:goal:<goal>` | Schedule a new daily goal for the next local day |
| `mesbak:time:<slot>` / `mesbak:settime:<slot>:<HHMM>` | View or change one occurrence reminder |
| `mesbak:weekly` / `mesbak:monthly` | Show 7-day or 30-day completion and streak reports |
| `mesbak:challenge:start:<7|30>` | Start one personal consecutive-day challenge |
| `mesbak:league` / `mesbak:league:toggle` | View the top 25 members or opt in/out of the Mesbak-only weekly league |
| `mesbak:buddy:invite` / `mesbak:buddy:open:<id>` / `mesbak:buddy:nudge:all` / `mesbak:buddy:nudge:<id>` / `mesbak:buddy:end:<id>` | Invite, open one buddy's screen, nudge all incomplete buddies, nudge, or end a separate Mesbak buddy pair |
| `mesbak:buddy:random:join` / `mesbak:buddy:random:leave` | Join or leave the anonymous FIFO Mesbak matching queue; users may hold several buddies at once, and matching never pairs two users who already have an active pair |
| `account_del:start` | Start the account-deletion wizard from the profile |
| `account_del:why` | Show the deletion-reason choices |
| `account_del:reason:<index>` | Record a reason (validated against `DELETE_REASONS`) and ask for the typed confirmation word |
| `account_del:go` | Final confirmation: delete the account and all of its data only after the typed confirmation state has been reached; replayed callbacks are rejected |
| `account_del:cancel` | Cancel the deletion flow at any step and return to the profile |
| `account_restore` | Explicit re-registration: clear the deletion tombstone and start fresh |
| `buddy:invite` | Create a seven-day, one-time link for a known friend; neither user may be in the anonymous queue when pairing |
| `buddy:join` | Join the study-buddy FIFO queue and match with the oldest waiting user inside a locked transaction |
| `buddy:leave` | Leave the buddy queue |
| `buddy:list` | Return to the list of the user's active study buddies |
| `buddy:open:<pair_id>` | Open a pair owned by the current user |
| `buddy:nudge:all` | Nudge all active buddies who have not read today and have not already been nudged today; show sent/skipped counts |
| `buddy:nudge:dismiss` | Dismiss the optional post-reading nudge prompt |
| `buddy:nudge:<pair_id>` | Send that buddy a nudge; capped at one per pair per local day |
| `buddy:end:<pair_id>` | End that pair; other buddy relationships remain active |
| `admin:stats` | Show admin analytics; server-side admin check required |
| `admin:broadcast` | Start a text or media campaign draft; server-side admin check required |
| `broadcast:audience:<all|mesbak>` | Select all reachable users or active Mesbak members for a campaign |
| `admin:backup` | Open the backup menu (latest backup, on-demand backup, restore); server-side admin check required |
| `admin:backup_now` | Run an on-demand `pg_dump` through `services/backup.py`; server-side admin check required |
| `admin:backup_restore` | List local backup files; server-side admin check required |
| `admin:restore_ask:<index>` | Show the destructive-restore warning for the listed backup (index into the current `list_backups` order, never free text) |
| `admin:restore_ready:<index>` | Ask for the typed confirmation word and arm the restore FSM state |
| `broadcast:start:<id>` | Confirm an owned campaign |
| `broadcast:status:<id>` | Show counts for an owned campaign |
| `broadcast:cancel:<id>` | Cancel an owned campaign |

FSM states include `handlers.books.AddBook.waiting_for_title/waiting_for_author/waiting_for_total_pages`, `handlers.books.LogPages.waiting_for_pages`, `handlers.books.SetBookPages.waiting_for_total_pages`, `handlers.books.EditBookNote.waiting_for_note`, `handlers.catalog.SearchCatalog.waiting_for_query`, `handlers.reminders.AddTime.waiting`, `handlers.profile.SupportClose.waiting_for_comment`, the Mesbak reminder-time state, `handlers.admin.NewBroadcast.waiting_for_content/waiting_for_link`, `handlers.admin.BackupRestore.waiting_for_confirm`, and `handlers.account.DeleteAccount.waiting_word/waiting_confirm`; FSM storage remains in-memory. A restart discards an unfinished book form without persisting partial data. The existing onboarding flow remains stateless callback-driven and needs no FSM state. Arbitrary reminder times are parsed as 24-hour `HH[:MM]` with Persian or Arabic digits accepted.

Personal-library menus, forms, and personal-book callbacks are private-chat only. The shelf paginates at eight books per page and summarizes total, reading, finished, planned, unstarted, and archived counts; a book counts as reading in that summary only after at least one page is logged. Up to five started-book titles are shown. Archived books remain available from the paginated archive shelf; restore returns finished books to `finished`, catalog-planned books with no page count to `planned`, and other books to `reading`, preserving page logs and `archived_at` history. Each book may have one private, owner-only note up to 3,500 characters; note text is HTML-escaped and excluded from admin analytics. There is no cap on a user's total or active books. Catalog Inline Mode is a separate group-capable sharing flow and always returns an Article linking to the channel post, never the file itself. Catalog text search uses Meilisearch and remains separate from the personal shelf. Existing menu buttons and commands take precedence over book inputs; navigating to another screen discards the pending book form, including its selected book ID. Unknown slash commands are not accepted as book titles or authors. Per-user/chat FSM event isolation ensures a concurrent or replayed final form message cannot create a second book after successful submission; a restart loses the form rather than resubmitting it. This is a single-process FSM guarantee, not durable deduplication for arbitrary future clients.

Support messages use the configured `ADMIN_TELEGRAM_IDS` allowlist. Each category selection creates a new ticket with its own number; the bot explicitly says subsequent messages stay in that thread, while the ticket's reply button resumes that specific ticket. Ticket numbers are rendered with Persian digits (for example `#۸`); Telegram user IDs remain separately labeled and copyable, and `@username` is shown when available. No phone number is requested or stored. For each user message, admins first receive a ticket header with reply/status controls, then the copied user message appears as a reply under that header. The reply button carries the original user's message ID, so the admin's response is sent back as a Telegram reply to that exact user message. Admins can open a paginated history from ticket details; it replays messages from Telegram using stored chat/message references and never stores message bodies, captions, file IDs, or media. Messages sent before revision `0031` have no reference and cannot be replayed. Admin replies may contain text or media and return to the same ticket. Successful sends clear the temporary reply state and remove the obsolete cancel button from the prompt. The admin queue is available only from the admin menu, defaults to open tickets, and provides status filters, counts and eight-item pages sorted by recent activity. The selected filter appears in the queue header so Telegram refreshes the list and buttons. Closing requires confirmation, updates admin controls, and notifies the owner with the Persian ticket number, category and reopen button. Resolved/closed tickets expose reopening rather than a stale reply action. PostgreSQL stores ticket status, category, close timestamp, message actor/kind/time, and nullable source message IDs; account deletion cascades ticket metadata and blocks. Tickets with no activity for seven days are automatically moved to `resolved`, logged as a `status_change` event and notified after the database commit with ticket number and category. Replies require the bot to be able to message that user.

The channel catalog is a PostgreSQL metadata mirror plus a derived Meilisearch index. The SQLite source is opened read-only in a worker thread and scanned in short batches once daily at the configured UTC hour; the bot does not sync on startup. Only valid main-channel rows are mirrored. Filename/caption-derived documents are hashed so unchanged rows do not generate PostgreSQL or Meilisearch writes; source removals and edits are reconciled. PostgreSQL commits each mirror change and a deduplicated `book_catalog_index_outbox` operation atomically, then Meilisearch task completion is awaited before the outbox row is acknowledged. `raw_data`, file contents, and other source channels are excluded. Search reads Meilisearch; PostgreSQL remains the source for result details, private actions, and `user_books.catalog_message_id`. Run `python -m BOOKzMA.reindex_catalog` manually for initial indexing or recovery; it uses 10K-document batches and validates counts without blocking app startup. `/setinline` must be enabled in BotFather. Inline always returns Article links to the original post, never cached documents. Private result delivery remains `copyMessage` and does not download/re-upload the file.

Catalog queries require at least two characters; generic one-word queries are allowed. Private search shows six numbered results per page with a compact caption snippet and MIME/size metadata; each Persian-numbered button maps to the matching result. Inline shows 20 and uses a bounded numeric offset. The PostgreSQL `search_text`/GIN vector remains as legacy rollback data but is not used by the search handlers.

Catalog books are added to the user's `user_books` with `total_pages = NULL`. The user may set the page count later using `book:set_pages:<id>`; page logging is rejected until then. Manual book creation still asks for the page count during its existing form. A unique `(user_id, catalog_message_id)` constraint makes repeated catalog additions idempotent.

Account deletion (`N-04`) is a four-step wizard started from the profile: a warning screen, a deletion-reason choice, a typed confirmation word (`حذف`), and a final button. Deletion removes the `users` row (cascading to all related tables) and inserts a `deleted_accounts` tombstone in the same transaction. The membership middleware intercepts tombstoned users before handlers run — they get a neutral start prompt (no mention of a previous account) and no activity or start is recorded for them; the `account_restore` callback clears the tombstone. The API exposes the same behavior through `DELETE /api/v1/me`, and authenticated requests for tombstoned users return 401 until they re-register via the bot.

Database backup and restore (`N-05`, decision D-09): the admin panel's backup section runs `pg_dump -Fc` over TCP to the database from inside the bot container (the image installs `postgresql-client`) into `BACKUP_DIR` (`/backups` in Compose, bind-mounted from `BOOKZMA_BACKUP_DIR` on the host), keeping only `BACKUP_KEEP_LOCAL` (default 1) newest dumps named `bookzma-YYYY-MM-DD-HHMMSS.dump`. Restore is destructive: warning screen, typed confirmation word (`بازیابی`), then `pg_restore --clean --no-owner --no-acl` against the current database; a restart (`docker compose restart bot`) is recommended afterwards and stated in the completion message. Restore file names are validated against the backup-name pattern (no path traversal) and can only be selected by index from the real file listing. All backup callbacks re-check the admin allowlist server-side. Daily scheduling and Google Drive upload are host-side (`scripts/backup.py`); see [docs/BACKUP.md](docs/BACKUP.md) for the runbook.

## HTTP API

The existing FastAPI app is in `api.py`; the container runs it through Uvicorn. Authentication validates Telegram Web App `initData`, then returns an HS256 bearer token derived from the bot token with a one-hour lifetime. Protected routes identify users from that token.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Process-level status response |
| `POST /api/v1/auth/telegram` | Exchange signed Telegram `initData` for a bearer token |
| `GET /api/v1/me` | Read/create the authenticated user profile |
| `PUT /api/v1/me/timezone` | Update timezone |
| `DELETE /api/v1/me` | Delete the authenticated account and all of its data; later requests return 401 |
| `GET /api/v1/me/export` | Stream the authenticated user's data as CSV (profile, reading log, reminders, freezes, badges, Mesbak entries and page logs); user-controlled text is neutralized against CSV formula injection |
| `GET /api/v1/me/weekly-summary` | Read the seven-day summary |
| `POST /api/v1/me/read` | Record today's reading |
| `GET /api/v1/me/reminders` | List the authenticated user's reminders |
| `POST /api/v1/me/reminders` | Add a reminder; returns conflict for duplicate/limit |
| `DELETE /api/v1/me/reminders/{reminder_id}` | Delete the authenticated user's reminder |

`WEB_ORIGINS` is a comma-separated CORS allowlist; CORS middleware is only installed when it contains an origin. `/docs` is FastAPI's interactive schema UI. The health route does not check database or Telegram health. The API routes do not use the bot's channel-membership middleware.

## Data and Limits

| Table | Current shape and invariant |
| --- | --- |
| `users` | Telegram ID primary key; optional display name/username; timezone defaults to `Asia/Tehran`; first-start and onboarding-completion timestamps; comeback state (`broken_streak_days`, `comeback_bonus_days`, `comeback_base_day`); leaderboard opt-out and permanent broadcast-unavailable flags; `weekly_summary_opt_out` opts out of the automatic Saturday prompt; `first_read_date` is reserved for Wrapped/heatmap and is not written yet |
| `reading_logs` | `(user_id, day)` composite primary key; user foreign key cascades on delete |
| `user_books` | User-owned books with title, optional author, optional private note (up to 3,500 characters), optional total pages (1–100,000 when set), optional source `catalog_message_id`, `reading`/`finished`/`archived` status, page-count-set and lifecycle timestamps; no per-user book-count cap; a unique `(user_id, catalog_message_id)` prevents duplicate catalog additions |
| `support_tickets` | Open/closed ticket metadata for a user; message contents and attachments are not stored |
| `support_events` | Ticket ID, actor ID, event kind (`user_message`/`admin_reply`) and timestamp only; cascades with ticket deletion |
| `support_blocks` | User ID and blocking admin ID; account deletion cascades the block |
| `page_logs` | Page increments for a book and local day; positive bounded pages and unique `(user_book_id, source_message_id)` make Telegram message retries idempotent; cascades through the owned book |
| `book_catalog_entries` | PostgreSQL mirror of main `BOOKzMA` channel metadata only; message ID primary key, source-row ID, filename/caption/media metadata, optional legacy Bot API file ID, indexed-document hash and dormant `search_text`/GIN vector for rollback; no file bytes or raw Telethon payload |
| `book_catalog_sync_state` | Singleton `main` high-water source row, last successful full reconcile time, and last exception class |
| `book_catalog_index_outbox` | One deduplicated pending upsert/delete per Telegram message ID; stores only the Meilisearch metadata document, revision, attempts and last exception class |
| `catalog_usage_days` | Daily catalog usage aggregates: private `searches`, `result_pages`, `results_shown`, `empty_searches`, `downloads_succeeded`/`failed`; inline `inline_searches`, `inline_results_shown`, `inline_empty_searches`; all non-negative integers with per-day primary key |
| `streak_freezes` | Habit-specific (`reading`/`mesbak`) earned/used/gifted quantities; real events are unique by user/habit/kind/day; gifts link to an audited operation; cascades with user deletion |
| `freeze_gift_operations` | Admin, habit, audience, requested amount, preview/result totals, status and timestamps; no user names or message content |
| `freeze_gift_recipients` | Per-operation user snapshot, preview/credited amounts and result; user and operation FKs cascade |
| `activity_days` | One row per user and UTC date; cascades with user deletion |
| `streak_alerts` | Daily dedup for streak-at-risk alerts; composite `(user_id, day)` primary key; cascades with user deletion |
| `badges` | Awarded achievement badges: integer id, user foreign key, `code` from `services/badges.py`, local awarded day; unique `(user_id, code)`; cascades with user deletion |
| `buddy_queue` | Study-buddy FIFO waiting list: user primary key, join timestamp; cascades with user deletion |
| `buddy_pairs` | Buddy pairs with `active`/`ended` status, ended-by metadata, and the last nudge date used for the one-nudge-per-day cap. A partial unique index on `(user_a, user_b)` prevents duplicate active relationships while allowing each user to have multiple buddies; rows cascade on user deletion, which silently frees the surviving partner. |
| `buddy_invites` | One active link per inviter; stores a SHA-256 token hash and seven-day expiry only. Successful pairing consumes the link; existing buddy pairs remain active, users in the anonymous queue do not change state, and account deletion cascades invitations. |
| `deleted_accounts` | Deletion tombstone: Telegram ID primary key (no foreign key), deletion timestamp, optional reason code from `DELETE_REASONS`; prevents silent re-registration |
| `broadcast_campaigns` | Admin-owned campaign with audience, optional photo/video and HTTPS button, and delivery state |
| `broadcast_deliveries` | Per-campaign/per-user state, attempt count and last error; cascades on user/campaign deletion. Users with permanent Telegram delivery failures are excluded from later broadcasts. |
| `reminders` | Integer primary key; user foreign key; time; last-sent date; retry date/count/deadline; unique `(user_id, remind_at)` |
| `reminder_messages` | Delivered reminder IDs by user, habit, schedule and local date; cleanup-pending/retry state; message text is not stored; cascades with user deletion; tracking rows expire after 48 hours |
| `mesbak_profiles` | One opt-in profile per user; active flag, goal 1–5, next-day goal change, and separate league opt-in |
| `mesbak_entries` | `(user_id, local day, occurrence slot)` primary key; goal snapshot; unique slot writes make duplicate callbacks idempotent |
| `mesbak_reminders` | Up to five independent local times, one per goal slot; unique per user/time with separate send/retry state |
| `mesbak_badges` | Independent 7/30/100-day streak badges; unique `(user_id, code)` |
| `mesbak_challenges` | One active personal 7- یا 30-day consecutive completion challenge per user; canceled after a missed, closed local day |
| `mesbak_buddy_invites` / `mesbak_buddy_pairs` | Hashed, one-time, seven-day invite tokens; independent opt-in pairs (several simultaneous buddies allowed) and once-per-day nudges |
| `mesbak_buddy_queue` | One waiting row per active Mesbak member; removed on match, leaving the queue, Mesbak opt-out, or account deletion |
| `weekly_summary_deliveries` | `(user_id, week_start)` primary key for the automatic Saturday prompt; `prompted_at`, `delivered_at`, `attempts`, `next_attempt_at`, `status` (`pending`/`prompted`/`sent`/`failed`) and `last_error`; `user_id` is `BigInteger` like `users.id` and cascades on account deletion |
| `wrapped_deliveries` | Per-user, per-year Wrapped tracking with `status`, `attempts`, `next_attempt_at`, `last_error`, `generated_at`, `delivered_at`; unique `(user_id, year)`; table exists from `0027` but no producer is implemented yet |
| `insight_usage_days` | Daily insight KPIs keyed by `(day, kind)`: `generated`, `delivered`, `failed`, `prompts_sent`, all non-negative; `prompts_sent` for `kind = weekly` is written by the scheduler on the UTC date of the send |

Reading streak is computed from read dates plus explicitly used reading Freeze dates; Freeze days are not reported as reading. Reading starts with zero freezes, earns one per seven consecutive real reading days, and holds at most three. Mesbak has a separate zero-starting balance, earns one per seven consecutive real completed-goal days, and also caps at three. Each habit may protect one missed local day when activity resumes the next day and the preceding day was real; protected days preserve only that habit's streak and never count as activity or reward progress. Admin gifts are previewed and confirmed, target all current users for reading or active Mesbak members for Mesbak, top up only to three, create no activity rows, and send no user broadcast. Weekly reading summaries cover today and the preceding six local dates. Reading reminders are capped at five per user; presets are `08:00`, `13:00`, `18:00`, `21:00`, and `23:00`. Successful reading reminder sends store their Telegram message ID; after a same-day reading is recorded, other reading reminders are deleted, while the callback message being used for registration is retained and updated. Cleanup failures retry from the durable delivery table; old tracking rows expire after 48 hours.

Personal-library progress is derived from page-log sums rather than a mutable counter. Users may log several reading sessions for the same book/local day; every distinct Telegram message is counted once. The book row is locked while checking remaining pages, and reaching the declared total automatically marks it finished. Only a successful positive page log creates the existing idempotent `reading_logs` row in the same transaction and runs the same freeze, comeback, badge, reminder-suppression, and buddy-nudge behavior as the `read` callback; adding a book, setting its total pages, or archiving it does not register a reading day. Archiving retains the book and page logs and moves it to a separate paginated archive shelf; unarchiving archived books and correcting page logs are not implemented. Catalog-added books show direct post and file-download buttons in their details.

The displayed progress percentage is rounded down: 199/200 pages shows 99%, and 100% is shown only once the declared total has been reached.

Comeback streak (`S-07`): when a displayed streak of three or more days breaks, the next reading day opens a comeback window on `users` (`broken_streak_days`, `comeback_base_day`, `comeback_bonus_days`). Three consecutive reading days award half of the broken streak (floor, capped at 30) as a bonus. Surfaces that display the streak (home, profile, weekly summary, leaderboard, reminder pushes, read toast) show the raw streak plus the bonus via `displayed_streak`; the bonus becomes inert once the chain that earned it breaks and never affects `longest_streak`, freeze earning, or admin analytics (which use the raw streak). A frozen day covering the break keeps the streak alive, so no comeback window opens.

Streak-at-risk alerts (`S-08`): a third background loop (`services/risk_alert.py`, 60-second interval) messages users at 21:00–21:10 local time when their raw streak is at least two days, the chain is intact through yesterday, and today is unread. Sends are deduplicated per user and local day in `streak_alerts`; a send failure marks the day as alerted anyway, and a downtime window longer than ten minutes skips that day entirely.

Reading Insights (`I-02`, `I-15`): the `📊 بینش مطالعه` menu shows the current/longest streak and freeze balance and offers a weekly card, a heatmap, a Wrapped screen, and an opt-out toggle. The weekly card is rendered to a 1080×1080 PNG in `services/images/` (Persian shaping plus the bundled Vazirmatn font) and sent as a photo; `services/insights.py` keeps an in-process LRU image cache (500 entries, 3600-second TTL) and an in-process production limiter of 10 cards per user per day and 2 per user per minute. Manually requested cards bypass the image cache so they always show fresh readings, but they still consume the limiter; generation runs in `asyncio.to_thread`, and a failure or a rejected limit returns a Persian fallback message rather than an exception. Manual week requests accept only Saturdays inside a 365-day lookback. The heatmap and Wrapped screens are not implemented and their buttons only announce that. The automatic weekly prompt is driven by `services/scheduler.py` (30-second loop): it runs only inside the UTC window that can cover Saturday 09:00–15:00 in any timezone (Friday 19:00 to Sunday 03:00 UTC), targets the Saturday that just ended, loads users with neither `broadcast_unavailable` nor `weekly_summary_opt_out`, re-checks the local Saturday 09:00–15:00 window per user, sends at most three attempts with `next_attempt_at` backoff, commits per user so a restart cannot double-send, and increments `insight_usage_days.prompts_sent` for the UTC date of the send.

## Commands and Bot Interface

Home در گفت‌وگوی خصوصی، وضعیت امروز و حداکثر سه کتابی را که واقعاً برایشان صفحه ثبت شده نشان می‌دهد؛ هر کتاب میان‌بر مستقیم ثبت صفحه دارد. اگر کتاب شروع‌شده‌ای نباشد، راه ورود به قفسه دیده می‌شود؛ اگر کتاب‌های بیشتری باشند، لینک همهٔ کتاب‌ها نمایش داده می‌شود. ثبت صفحه بعد از ثبت مطالعهٔ روزانه هم در دسترس می‌ماند. عنوان کتاب در Home گروهی query یا نمایش داده نمی‌شود.

`bot.py` keeps `/start` (and `/admin` for admins) registered as handlers but clears the Telegram command menu (`set_my_commands([])`) so the Mini App link can occupy the menu button; the reply keyboard is the primary navigation. The primary keyboard focuses on core daily actions—**ثبت مطالعه، کتاب‌های من، پیدا کردن کتاب**—with **خانه** and **بیشتر** in the final row. Secondary destinations such as Insights stay in **بیشتر**, avoiding duplicate entry points. Admin command scopes are cleared along with the public menu; ticket management is available only through the admin menu button. The primary Persian reply keyboard is intent-based: its first row has **ثبت مطالعه** and **کتاب‌های من**, its second row has **پیدا کردن کتاب**, and its final row has **خانه** and **بیشتر**. Primary text labels and legacy aliases are handled by the same existing feature flows. **بیشتر** uses paired secondary destinations for Profile, Study Buddy, Mesbak, Weekly Summary, Insights, Leaderboard, Support, project support, and the admin entry for allowlisted admins. Profile opens a reply-keyboard submenu; profile settings contain Reminders and Timezone. Mesbak opens its own reply-keyboard submenu with Today, Mesbak Buddies, Reports, Settings, Challenges, League, Back, and Home. Back returns to More rather than bypassing navigation. Settings and time-selection screens return to Settings, and the Today screen offers both Back to Mesbak and Home. Reports opens 7-day/30-day choices; Settings contains Daily Goal, Reminder Times, Exit Mesbak, Back to Mesbak, and Home. Exit from either the reply keyboard or the inline settings callback disables Mesbak and restores the primary reply keyboard. Each submenu has a Home action. Home's inline keyboard focuses on the next useful action: while today's reading is incomplete it shows the primary success-style reading button, and after recording today it switches to library and insights actions while avoiding duplicate registration. Contextual flows continue to use inline keyboards. Existing library, Insights, More, and reading labels remain accepted for compatibility. Callback buttons use Telegram's success, danger, and primary styles; URL buttons omit `style` and use the Telegram client's default link appearance. Admin entry points are checked against `ADMIN_TELEGRAM_IDS` in handlers, independently of menu visibility.

`/start` retains the optional onboarding, returning-reader welcome, and study-buddy invite flow. Its first-run screen has a direct button to the independent Mesbak section. Buddy invitations use one-time `mesbakbuddy_<token>` deep links. Users can also open the section through `/mesbak` or the reply keyboard without completing reading onboarding.

Callback payloads implemented in handlers/keyboards:

| Payload | Behavior |
| --- | --- |
| `onb:<HHMM>` | Onboarding: add the chosen preset reminder and mark the intro complete (validated against `PRESET_TIMES`) |
| `onb:skip` | Onboarding: skip the first reminder and mark the intro complete |
| `home` | Clear FSM state and render home |
| `check_join` | Recheck required channel membership |
| `read` | Record today's reading idempotently; after a new reading, offer an optional nudge only when an eligible buddy has not read today |
| `weekly` | Show seven-day summary |
| `insights` | Open the reading-insights menu (streak, longest streak, freeze balance and the card buttons) |
| `insights:weekly` | Render this week's card as a photo |
| `insights:weekly:<YYYY-MM-DD>` | Render a past week's card; the date must be a Saturday, must not be in the future, and must be within the 365-day lookback, otherwise an alert explains the limit and no image is generated |
| `insights:weekly:toggle` | Toggle the automatic Saturday weekly-summary prompt (`users.weekly_summary_opt_out`) |
| `insights:heatmap` / `insights:wrapped` | Legacy callbacks show an unavailable notice; these planned screens are not offered in the active Insights menu |
| `books` / `books:p:<page>` | Open or paginate the current user's non-archived personal books |
| `books:archive` / `books:archive:p:<page>` | View and paginate the current user's archived books |
| `catalog:search` / `catalog:p:<offset>` | Search the main-channel book catalog privately and paginate results |
| `catalog:open:<message_id>` / `catalog:back` | Show a catalog result or return to the last search |
| `catalog:add:<message_id>` / `catalog:download:<message_id>` | Add a result to the personal library or copy its channel post to the user |
| `book:add` / `book:author_skip` | Start manual book creation or skip its optional author |
| `book:open:<id>` | Show an owned book's page progress |
| `book:note:<id>` / `book:note:edit:<id>` / `book:note:clear:<id>` | View, edit, or clear the current user's private note for an owned book |
| `book:log:<id>` | Request pages read for an owned active book |
| `book:set_pages:<id>` | Set the page count of an active catalog book that was added without one |
| `book:archive:<id>` / `book:archive_go:<id>` | Confirm and archive an owned book without deleting its history |
| `book:restore:<id>` | Restore an owned archived book to its previous inferred status |
| `support:ticket` | Start a private support message; the bot forwards it to configured admins |
| `support:category:<slug>` | Pick a category and open or continue the user's open ticket; the saved ticket category and number remain authoritative |
| `support:continue:<ticket_id>` | Continue an open ticket; an old button on a non-open ticket is replaced with an explicit reopen action |
| `support:reply:<ticket_id>` | Admin-only reply flow for an open ticket |
| `support:block:<ticket_id>` | Admin-only toggle to block/unblock that ticket's user |
| `support:close:<ticket_id>` | Ask for close confirmation (admin-only) |
| `support:close_confirm:<ticket_id>` / `support:close_cancel:<ticket_id>` | Confirm closing or cancel the close flow (admin-only); confirmation prompts for an optional final text/media comment |
| `support:close_skip:<ticket_id>` | Close after confirmation without a final comment (admin-only); the categorized notice replies to the first user request |
| `support:reopen:<ticket_id>` | Reopen a ticket (`status=open`, admin or ticket owner) |
| `support:admin:tickets[:<open|resolved|closed|all>:<page>]` | Open/filter/page through the admin ticket queue (admin-only) |
| `support:admin:ticket:<ticket_id>[:<filter>:<page>]` | Show ticket detail and return to the originating queue page (admin-only) |
| `support:admin:history:<ticket_id>:<filter>:<ticket_page>:<history_page>` | Replay five referenced user/admin messages from oldest to newest (admin-only) |
| `rem` | Open reminder management |
| `rem_add:<HHMM>` | Add one of the configured preset times |
| `rem_del:<id>` | Delete the current user's reminder |
| `rem_custom` | Request a custom reminder time |
| `tz` | Show timezone choices |
| `tz_set:<index>` | Set one of the configured timezone choices |
| `leaderboard:toggle` | Toggle the user's public leaderboard presence |
| `leaderboard` | Show the top 25 current reading streaks (display names only) |
| `mesbak:open` | Open the optional independent Mesbak section |
| `mesbak:join:<goal>` | Join with a daily goal from 1 to 5 and default reminder times |
| `mesbak:exit` | Leave the section, stop reminders and future cohort delivery, close social opt-ins, and restore the primary reply keyboard |
| `mesbak:done:<YYYYMMDD>:<slot>` | Record one dated occurrence; stale-day and duplicate callbacks are rejected |
| `mesbak:goal:<goal>` | Schedule a new daily goal for the next local day |
| `mesbak:time:<slot>` / `mesbak:settime:<slot>:<HHMM>` | View or change one occurrence reminder |
| `mesbak:weekly` / `mesbak:monthly` | Show 7-day or 30-day completion and streak reports |
| `mesbak:challenge:start:<7|30>` | Start one personal consecutive-day challenge |
| `mesbak:league` / `mesbak:league:toggle` | View the top 25 members or opt in/out of the Mesbak-only weekly league |
| `mesbak:buddy:invite` / `mesbak:buddy:open:<id>` / `mesbak:buddy:nudge:all` / `mesbak:buddy:nudge:<id>` / `mesbak:buddy:end:<id>` | Invite, open one buddy's screen, nudge all incomplete buddies, nudge, or end a separate Mesbak buddy pair |
| `mesbak:buddy:random:join` / `mesbak:buddy:random:leave` | Join or leave the anonymous FIFO Mesbak matching queue; users may hold several buddies at once, and matching never pairs two users who already have an active pair |
| `account_del:start` | Start the account-deletion wizard from the profile |
| `account_del:why` | Show the deletion-reason choices |
| `account_del:reason:<index>` | Record a reason (validated against `DELETE_REASONS`) and ask for the typed confirmation word |
| `account_del:go` | Final confirmation: delete the account and all of its data only after the typed confirmation state has been reached; replayed callbacks are rejected |
| `account_del:cancel` | Cancel the deletion flow at any step and return to the profile |
| `account_restore` | Explicit re-registration: clear the deletion tombstone and start fresh |
| `buddy:invite` | Create a seven-day, one-time link for a known friend; neither user may be in the anonymous queue when pairing |
| `buddy:join` | Join the study-buddy FIFO queue and match with the oldest waiting user inside a locked transaction |
| `buddy:leave` | Leave the buddy queue |
| `buddy:list` | Return to the list of the user's active study buddies |
| `buddy:open:<pair_id>` | Open a pair owned by the current user |
| `buddy:nudge:all` | Nudge all active buddies who have not read today and have not already been nudged today; show sent/skipped counts |
| `buddy:nudge:dismiss` | Dismiss the optional post-reading nudge prompt |
| `buddy:nudge:<pair_id>` | Send that buddy a nudge; capped at one per pair per local day |
| `buddy:end:<pair_id>` | End that pair; other buddy relationships remain active |
| `admin:stats` | Show admin analytics; server-side admin check required |
| `admin:broadcast` | Start a text or media campaign draft; server-side admin check required |
| `broadcast:audience:<all|mesbak>` | Select all reachable users or active Mesbak members for a campaign |
| `admin:backup` | Open the backup menu (latest backup, on-demand backup, restore); server-side admin check required |
| `admin:backup_now` | Run an on-demand `pg_dump` through `services/backup.py`; server-side admin check required |
| `admin:backup_restore` | List local backup files; server-side admin check required |
| `admin:restore_ask:<index>` | Show the destructive-restore warning for the listed backup (index into the current `list_backups` order, never free text) |
| `admin:restore_ready:<index>` | Ask for the typed confirmation word and arm the restore FSM state |
| `broadcast:start:<id>` | Confirm an owned campaign |
| `broadcast:status:<id>` | Show counts for an owned campaign |
| `broadcast:cancel:<id>` | Cancel an owned campaign |

FSM states include `handlers.books.AddBook.waiting_for_title/waiting_for_author/waiting_for_total_pages`, `handlers.books.LogPages.waiting_for_pages`, `handlers.books.SetBookPages.waiting_for_total_pages`, `handlers.books.EditBookNote.waiting_for_note`, `handlers.catalog.SearchCatalog.waiting_for_query`, `handlers.reminders.AddTime.waiting`, `handlers.profile.SupportClose.waiting_for_comment`, the Mesbak reminder-time state, `handlers.admin.NewBroadcast.waiting_for_content/waiting_for_link`, `handlers.admin.BackupRestore.waiting_for_confirm`, and `handlers.account.DeleteAccount.waiting_word/waiting_confirm`; FSM storage remains in-memory. A restart discards an unfinished book form without persisting partial data. The existing onboarding flow remains stateless callback-driven and needs no FSM state. Arbitrary reminder times are parsed as 24-hour `HH[:MM]` with Persian or Arabic digits accepted.

Personal-library menus, forms, and personal-book callbacks are private-chat only. The shelf paginates at eight books per page and summarizes total, reading, finished, planned, unstarted, and archived counts; a book counts as reading in that summary only after at least one page is logged. Up to five started-book titles are shown. Archived books remain available from the paginated archive shelf; restore returns finished books to `finished`, catalog-planned books with no page count to `planned`, and other books to `reading`, preserving page logs and `archived_at` history. Each book may have one private, owner-only note up to 3,500 characters; note text is HTML-escaped and excluded from admin analytics. There is no cap on a user's total or active books. Catalog Inline Mode is a separate group-capable sharing flow and always returns an Article linking to the channel post, never the file itself. Catalog text search uses Meilisearch and remains separate from the personal shelf. Existing menu buttons and commands take precedence over book inputs; navigating to another screen discards the pending book form, including its selected book ID. Unknown slash commands are not accepted as book titles or authors. Per-user/chat FSM event isolation ensures a concurrent or replayed final form message cannot create a second book after successful submission; a restart loses the form rather than resubmitting it. This is a single-process FSM guarantee, not durable deduplication for arbitrary future clients.

Support messages use the configured `ADMIN_TELEGRAM_IDS` allowlist. Each category selection creates a new ticket with its own number; the bot explicitly says subsequent messages stay in that thread, while the ticket's reply button resumes that specific ticket. Ticket numbers are rendered with Persian digits (for example `#۸`); Telegram user IDs remain separately labeled and copyable, and `@username` is shown when available. No phone number is requested or stored. For each user message, admins first receive a ticket header with reply/status controls, then the copied user message appears as a reply under that header. The reply button carries the original user's message ID, so the admin's response is sent back as a Telegram reply to that exact user message. Admins can open a paginated history from ticket details; it replays messages from Telegram using stored chat/message references and never stores message bodies, captions, file IDs, or media. Messages sent before revision `0031` have no reference and cannot be replayed. Admin replies may contain text or media and return to the same ticket. Successful sends clear the temporary reply state and remove the obsolete cancel button from the prompt. The admin queue is available only from the admin menu, defaults to open tickets, and provides status filters, counts and eight-item pages sorted by recent activity. The selected filter appears in the queue header so Telegram refreshes the list and buttons. Closing requires confirmation, updates admin controls, and notifies the owner with the Persian ticket number, category and reopen button. Resolved/closed tickets expose reopening rather than a stale reply action. PostgreSQL stores ticket status, category, close timestamp, message actor/kind/time, and nullable source message IDs; account deletion cascades ticket metadata and blocks. Tickets with no activity for seven days are automatically moved to `resolved`, logged as a `status_change` event and notified after the database commit with ticket number and category. Replies require the bot to be able to message that user.

The channel catalog is a PostgreSQL metadata mirror plus a derived Meilisearch index. The SQLite source is opened read-only in a worker thread and scanned in short batches once daily at the configured UTC hour; the bot does not sync on startup. Only valid main-channel rows are mirrored. Filename/caption-derived documents are hashed so unchanged rows do not generate PostgreSQL or Meilisearch writes; source removals and edits are reconciled. PostgreSQL commits each mirror change and a deduplicated `book_catalog_index_outbox` operation atomically, then Meilisearch task completion is awaited before the outbox row is acknowledged. `raw_data`, file contents, and other source channels are excluded. Search reads Meilisearch; PostgreSQL remains the source for result details, private actions, and `user_books.catalog_message_id`. Run `python -m BOOKzMA.reindex_catalog` manually for initial indexing or recovery; it uses 10K-document batches and validates counts without blocking app startup. `/setinline` must be enabled in BotFather. Inline always returns Article links to the original post, never cached documents. Private result delivery remains `copyMessage` and does not download/re-upload the file.

Catalog queries require at least two characters; generic one-word queries are allowed. Private search shows six numbered results per page with a compact caption snippet and MIME/size metadata; each Persian-numbered button maps to the matching result. Inline shows 20 and uses a bounded numeric offset. The PostgreSQL `search_text`/GIN vector remains as legacy rollback data but is not used by the search handlers.

Catalog books are added to the user's `user_books` with `total_pages = NULL`. The user may set the page count later using `book:set_pages:<id>`; page logging is rejected until then. Manual book creation still asks for the page count during its existing form. A unique `(user_id, catalog_message_id)` constraint makes repeated catalog additions idempotent.

Account deletion (`N-04`) is a four-step wizard started from the profile: a warning screen, a deletion-reason choice, a typed confirmation word (`حذف`), and a final button. Deletion removes the `users` row (cascading to all related tables) and inserts a `deleted_accounts` tombstone in the same transaction. The membership middleware intercepts tombstoned users before handlers run — they get a neutral start prompt (no mention of a previous account) and no activity or start is recorded for them; the `account_restore` callback clears the tombstone. The API exposes the same behavior through `DELETE /api/v1/me`, and authenticated requests for tombstoned users return 401 until they re-register via the bot.

Database backup and restore (`N-05`, decision D-09): the admin panel's backup section runs `pg_dump -Fc` over TCP to the database from inside the bot container (the image installs `postgresql-client`) into `BACKUP_DIR` (`/backups` in Compose, bind-mounted from `BOOKZMA_BACKUP_DIR` on the host), keeping only `BACKUP_KEEP_LOCAL` (default 1) newest dumps named `bookzma-YYYY-MM-DD-HHMMSS.dump`. Restore is destructive: warning screen, typed confirmation word (`بازیابی`), then `pg_restore --clean --no-owner --no-acl` against the current database; a restart (`docker compose restart bot`) is recommended afterwards and stated in the completion message. Restore file names are validated against the backup-name pattern (no path traversal) and can only be selected by index from the real file listing. All backup callbacks re-check the admin allowlist server-side. Daily scheduling and Google Drive upload are host-side (`scripts/backup.py`); see [docs/BACKUP.md](docs/BACKUP.md) for the runbook.

## HTTP API

The existing FastAPI app is in `api.py`; the container runs it through Uvicorn. Authentication validates Telegram Web App `initData`, then returns an HS256 bearer token derived from the bot token with a one-hour lifetime. Protected routes identify users from that token.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Process-level status response |
| `POST /api/v1/auth/telegram` | Exchange signed Telegram `initData` for a bearer token |
| `GET /api/v1/me` | Read/create the authenticated user profile |
| `PUT /api/v1/me/timezone` | Update timezone |
| `DELETE /api/v1/me` | Delete the authenticated account and all of its data; later requests return 401 |
| `GET /api/v1/me/export` | Stream the authenticated user's data as CSV (profile, reading log, reminders, freezes, badges, Mesbak entries and page logs); user-controlled text is neutralized against CSV formula injection |
| `GET /api/v1/me/weekly-summary` | Read the seven-day summary |
| `POST /api/v1/me/read` | Record today's reading |
| `GET /api/v1/me/reminders` | List the authenticated user's reminders |
| `POST /api/v1/me/reminders` | Add a reminder; returns conflict for duplicate/limit |
| `DELETE /api/v1/me/reminders/{reminder_id}` | Delete the authenticated user's reminder |

`WEB_ORIGINS` is a comma-separated CORS allowlist; CORS middleware is only installed when it contains an origin. `/docs` is FastAPI's interactive schema UI. The health route does not check database or Telegram health. The API routes do not use the bot's channel-membership middleware.

## Data and Limits

| Table | Current shape and invariant |
| --- | --- |
| `users` | Telegram ID primary key; optional display name/username; timezone defaults to `Asia/Tehran`; first-start and onboarding-completion timestamps; comeback state (`broken_streak_days`, `comeback_bonus_days`, `comeback_base_day`); leaderboard opt-out and permanent broadcast-unavailable flags; `weekly_summary_opt_out` opts out of the automatic Saturday prompt; `first_read_date` is reserved for Wrapped/heatmap and is not written yet |
| `reading_logs` | `(user_id, day)` composite primary key; user foreign key cascades on delete |
| `user_books` | User-owned books with title, optional author, optional private note (up to 3,500 characters), optional total pages (1–100,000 when set), optional source `catalog_message_id`, `reading`/`finished`/`archived` status, page-count-set and lifecycle timestamps; no per-user book-count cap; a unique `(user_id, catalog_message_id)` prevents duplicate catalog additions |
| `support_tickets` | Open/closed ticket metadata for a user; message contents and attachments are not stored |
| `support_events` | Ticket ID, actor ID, event kind (`user_message`/`admin_reply`) and timestamp only; cascades with ticket deletion |
| `support_blocks` | User ID and blocking admin ID; account deletion cascades the block |
| `page_logs` | Page increments for a book and local day; positive bounded pages and unique `(user_book_id, source_message_id)` make Telegram message retries idempotent; cascades through the owned book |
| `book_catalog_entries` | PostgreSQL mirror of main `BOOKzMA` channel metadata only; message ID primary key, source-row ID, filename/caption/media metadata, optional legacy Bot API file ID, indexed-document hash and dormant `search_text`/GIN vector for rollback; no file bytes or raw Telethon payload |
| `book_catalog_sync_state` | Singleton `main` high-water source row, last successful full reconcile time, and last exception class |
| `book_catalog_index_outbox` | One deduplicated pending upsert/delete per Telegram message ID; stores only the Meilisearch metadata document, revision, attempts and last exception class |
| `catalog_usage_days` | Daily catalog usage aggregates: private `searches`, `result_pages`, `results_shown`, `empty_searches`, `downloads_succeeded`/`failed`; inline `inline_searches`, `inline_results_shown`, `inline_empty_searches`; all non-negative integers with per-day primary key |
| `streak_freezes` | Habit-specific (`reading`/`mesbak`) earned/used/gifted quantities; real events are unique by user/habit/kind/day; gifts link to an audited operation; cascades with user deletion |
| `freeze_gift_operations` | Admin, habit, audience, requested amount, preview/result totals, status and timestamps; no user names or message content |
| `freeze_gift_recipients` | Per-operation user snapshot, preview/credited amounts and result; user and operation FKs cascade |
| `activity_days` | One row per user and UTC date; cascades with user deletion |
| `streak_alerts` | Daily dedup for streak-at-risk alerts; composite `(user_id, day)` primary key; cascades with user deletion |
| `badges` | Awarded achievement badges: integer id, user foreign key, `code` from `services/badges.py`, local awarded day; unique `(user_id, code)`; cascades with user deletion |
| `buddy_queue` | Study-buddy FIFO waiting list: user primary key, join timestamp; cascades with user deletion |
| `buddy_pairs` | Buddy pairs with `active`/`ended` status, ended-by metadata, and the last nudge date used for the one-nudge-per-day cap. A partial unique index on `(user_a, user_b)` prevents duplicate active relationships while allowing each user to have multiple buddies; rows cascade on user deletion, which silently frees the surviving partner. |
| `buddy_invites` | One active link per inviter; stores a SHA-256 token hash and seven-day expiry only. Successful pairing consumes the link; existing buddy pairs remain active, users in the anonymous queue do not change state, and account deletion cascades invitations. |
| `deleted_accounts` | Deletion tombstone: Telegram ID primary key (no foreign key), deletion timestamp, optional reason code from `DELETE_REASONS`; prevents silent re-registration |
| `broadcast_campaigns` | Admin-owned campaign with audience, optional photo/video and HTTPS button, and delivery state |
| `broadcast_deliveries` | Per-campaign/per-user state, attempt count and last error; cascades on user/campaign deletion. Users with permanent Telegram delivery failures are excluded from later broadcasts. |
| `reminders` | Integer primary key; user foreign key; time; last-sent date; retry date/count/deadline; unique `(user_id, remind_at)` |
| `reminder_messages` | Delivered reminder IDs by user, habit, schedule and local date; cleanup-pending/retry state; message text is not stored; cascades with user deletion; tracking rows expire after 48 hours |
| `mesbak_profiles` | One opt-in profile per user; active flag, goal 1–5, next-day goal change, and separate league opt-in |
| `mesbak_entries` | `(user_id, local day, occurrence slot)` primary key; goal snapshot; unique slot writes make duplicate callbacks idempotent |
| `mesbak_reminders` | Up to five independent local times, one per goal slot; unique per user/time with separate send/retry state |
| `mesbak_badges` | Independent 7/30/100-day streak badges; unique `(user_id, code)` |
| `mesbak_challenges` | One active personal 7- یا 30-day consecutive completion challenge per user; canceled after a missed, closed local day |
| `mesbak_buddy_invites` / `mesbak_buddy_pairs` | Hashed, one-time, seven-day invite tokens; independent opt-in pairs (several simultaneous buddies allowed) and once-per-day nudges |
| `mesbak_buddy_queue` | One waiting row per active Mesbak member; removed on match, leaving the queue, Mesbak opt-out, or account deletion |
| `weekly_summary_deliveries` | `(user_id, week_start)` primary key for the automatic Saturday prompt; `prompted_at`, `delivered_at`, `attempts`, `next_attempt_at`, `status` (`pending`/`prompted`/`sent`/`failed`) and `last_error`; `user_id` is `BigInteger` like `users.id` and cascades on account deletion |
| `wrapped_deliveries` | Per-user, per-year Wrapped tracking with `status`, `attempts`, `next_attempt_at`, `last_error`, `generated_at`, `delivered_at`; unique `(user_id, year)`; table exists from `0027` but no producer is implemented yet |
| `insight_usage_days` | Daily insight KPIs keyed by `(day, kind)`: `generated`, `delivered`, `failed`, `prompts_sent`, all non-negative; `prompts_sent` for `kind = weekly` is written by the scheduler on the UTC date of the send |

Reading streak is computed from read dates plus explicitly used reading Freeze dates; Freeze days are not reported as reading. Reading starts with zero freezes, earns one per seven consecutive real reading days, and holds at most three. Mesbak has a separate zero-starting balance, earns one per seven consecutive real completed-goal days, and also caps at three. Each habit may protect one missed local day when activity resumes the next day and the preceding day was real; protected days preserve only that habit's streak and never count as activity or reward progress. Admin gifts are previewed and confirmed, target all current users for reading or active Mesbak members for Mesbak, top up only to three, create no activity rows, and send no user broadcast. Weekly reading summaries cover today and the preceding six local dates. Reading reminders are capped at five per user; presets are `08:00`, `13:00`, `18:00`, `21:00`, and `23:00`. Successful reading reminder sends store their Telegram message ID; after a same-day reading is recorded, other reading reminders are deleted, while the callback message being used for registration is retained and updated. Cleanup failures retry from the durable delivery table; old tracking rows expire after 48 hours.

Personal-library progress is derived from page-log sums rather than a mutable counter. Users may log several reading sessions for the same book/local day; every distinct Telegram message is counted once. The book row is locked while checking remaining pages, and reaching the declared total automatically marks it finished. Only a successful positive page log creates the existing idempotent `reading_logs` row in the same transaction and runs the same freeze, comeback, badge, reminder-suppression, and buddy-nudge behavior as the `read` callback; adding a book, setting its total pages, or archiving it does not register a reading day. Archiving retains the book and page logs and moves it to a separate paginated archive shelf; unarchiving archived books and correcting page logs are not implemented. Catalog-added books show direct post and file-download buttons in their details.

The displayed progress percentage is rounded down: 199/200 pages shows 99%, and 100% is shown only once the declared total has been reached.

Comeback streak (`S-07`): when a displayed streak of three or more days breaks, the next reading day opens a comeback window on `users` (`broken_streak_days`, `comeback_base_day`, `comeback_bonus_days`). Three consecutive reading days award half of the broken streak (floor, capped at 30) as a bonus. Surfaces that display the streak (home, profile, weekly summary, leaderboard, reminder pushes, read toast) show the raw streak plus the bonus via `displayed_streak`; the bonus becomes inert once the chain that earned it breaks and never affects `longest_streak`, freeze earning, or admin analytics (which use the raw streak). A frozen day covering the break keeps the streak alive, so no comeback window opens.

Streak-at-risk alerts (`S-08`): a third background loop (`services/risk_alert.py`, 60-second interval) messages users at 21:00–21:10 local time when their raw streak is at least two days, the chain is intact through yesterday, and today is unread. Sends are deduplicated per user and local day in `streak_alerts`; a send failure marks the day as alerted anyway, and a downtime window longer than ten minutes skips that day entirely.

Reading Insights (`I-02`, `I-15`): the `📊 بینش مطالعه` menu shows the current/longest streak and freeze balance and offers a weekly card, a heatmap, a Wrapped screen, and an opt-out toggle. The weekly card is rendered to a 1080×1080 PNG in `services/images/` (Persian shaping plus the bundled Vazirmatn font) and sent as a photo; `services/insights.py` keeps an in-process LRU image cache (500 entries, 3600-second TTL) and an in-process production limiter of 10 cards per user per day and 2 per user per minute. Manually requested cards bypass the image cache so they always show fresh readings, but they still consume the limiter; generation runs in `asyncio.to_thread`, and a failure or a rejected limit returns a Persian fallback message rather than an exception. Manual week requests accept only Saturdays inside a 365-day lookback. The heatmap and Wrapped screens are not implemented and their buttons only announce that. The automatic weekly prompt is driven by `services/scheduler.py` (30-second loop): it runs only inside the UTC window that can cover Saturday 09:00–15:00 in any timezone (Friday 19:00 to Sunday 03:00 UTC), targets the Saturday that just ended, loads users with neither `broadcast_unavailable` nor `weekly_summary_opt_out`, re-checks the local Saturday 09:00–15:00 window per user, sends at most three attempts with `next_attempt_at` backoff, commits per user so a restart cannot double-send, and increments `insight_usage_days.prompts_sent` for the UTC date of the send.

## Commands and Bot Interface

Home در گفت‌وگوی خصوصی، وضعیت امروز و حداکثر سه کتابی را که واقعاً برایشان صفحه ثبت شده نشان می‌دهد؛ هر کتاب میان‌بر مستقیم ثبت صفحه دارد. اگر کتاب شروع‌شده‌ای نباشد، راه ورود به قفسه دیده می‌شود؛ اگر کتاب‌های بیشتری باشند، لینک همهٔ کتاب‌ها نمایش داده می‌شود. ثبت صفحه بعد از ثبت مطالعهٔ روزانه هم در دسترس می‌ماند. عنوان کتاب در Home گروهی query یا نمایش داده نمی‌شود.

`bot.py` keeps `/start` (and `/admin` for admins) registered as handlers but clears the Telegram command menu (`set_my_commands([])`) so the Mini App link can occupy the menu button; the reply keyboard is the primary navigation. The primary keyboard focuses on core daily actions—**ثبت مطالعه، کتاب‌های من، پیدا کردن کتاب**—with **خانه** and **بیشتر** in the final row. Secondary destinations such as Insights stay in **بیشتر**, avoiding duplicate entry points. Admin command scopes are cleared along with the public menu; ticket management is available only through the admin menu button. The primary Persian reply keyboard is intent-based: its first row has **ثبت مطالعه** and **کتاب‌های من**, its second row has **پیدا کردن کتاب**, and its final row has **خانه** and **بیشتر**. Primary text labels and legacy aliases are handled by the same existing feature flows. **بیشتر** uses paired secondary destinations for Profile, Study Buddy, Mesbak, Weekly Summary, Insights, Leaderboard, Support, project support, and the admin entry for allowlisted admins. Profile opens a reply-keyboard submenu; profile settings contain Reminders and Timezone. Mesbak opens its own reply-keyboard submenu with Today, Mesbak Buddies, Reports, Settings, Challenges, League, Back, and Home. Back returns to More rather than bypassing navigation. Settings and time-selection screens return to Settings, and the Today screen offers both Back to Mesbak and Home. Reports opens 7-day/30-day choices; Settings contains Daily Goal, Reminder Times, Exit Mesbak, Back to Mesbak, and Home. Exit from either the reply keyboard or the inline settings callback disables Mesbak and restores the primary reply keyboard. Each submenu has a Home action. Home's inline keyboard focuses on the next useful action: while today's reading is incomplete it shows the primary success-style reading button, and after recording today it switches to library and insights actions while avoiding duplicate registration. Contextual flows continue to use inline keyboards. Existing library, Insights, More, and reading labels remain accepted for compatibility. Callback buttons use Telegram's success, danger, and primary styles; URL buttons omit `style` and use the Telegram client's default link appearance. Admin entry points are checked against `ADMIN_TELEGRAM_IDS` in handlers, independently of menu visibility.

`/start` retains the optional onboarding, returning-reader welcome, and study-buddy invite flow. Its first-run screen has a direct button to the independent Mesbak section. Buddy invitations use one-time `mesbakbuddy_<token>` deep links. Users can also open the section through `/mesbak` or the reply keyboard without completing reading onboarding.

Callback payloads implemented in handlers/keyboards:

| Payload | Behavior |
| --- | --- |
| `onb:<HHMM>` | Onboarding: add the chosen preset reminder and mark the intro complete (validated against `PRESET_TIMES`) |
| `onb:skip` | Onboarding: skip the first reminder and mark the intro complete |
| `home` | Clear FSM state and render home |
| `check_join` | Recheck required channel membership |
| `read` | Record today's reading idempotently; after a new reading, offer an optional nudge only when an eligible buddy has not read today |
| `weekly` | Show seven-day summary |
| `insights` | Open the reading-insights menu (streak, longest streak, freeze balance and the card buttons) |
| `insights:weekly` | Render this week's card as a photo |
| `insights:weekly:<YYYY-MM-DD>` | Render a past week's card; the date must be a Saturday, must not be in the future, and must be within the 365-day lookback, otherwise an alert explains the limit and no image is generated |
| `insights:weekly:toggle` | Toggle the automatic Saturday weekly-summary prompt (`users.weekly_summary_opt_out`) |
| `insights:heatmap` / `insights:wrapped` | Legacy callbacks show an unavailable notice; these planned screens are not offered in the active Insights menu |
| `books` / `books:p:<page>` | Open or paginate the current user's non-archived personal books |
| `books:archive` / `books:archive:p:<page>` | View and paginate the current user's archived books |
| `catalog:search` / `catalog:p:<offset>` | Search the main-channel book catalog privately and paginate results |
| `catalog:open:<message_id>` / `catalog:back` | Show a catalog result or return to the last search |
| `catalog:add:<message_id>` / `catalog:download:<message_id>` | Add a result to the personal library or copy its channel post to the user |
| `book:add` / `book:author_skip` | Start manual book creation or skip its optional author |
| `book:open:<id>` | Show an owned book's page progress |
| `book:note:<id>` / `book:note:edit:<id>` / `book:note:clear:<id>` | View, edit, or clear the current user's private note for an owned book |
| `book:log:<id>` | Request pages read for an owned active book |
| `book:set_pages:<id>` | Set the page count of an active catalog book that was added without one |
| `book:archive:<id>` / `book:archive_go:<id>` | Confirm and archive an owned book without deleting its history |
| `book:restore:<id>` | Restore an owned archived book to its previous inferred status |
| `support:ticket` | Start a private support message; the bot forwards it to configured admins |
| `support:category:<slug>` | Pick a category and open or continue the user's open ticket; the saved ticket category and number remain authoritative |
| `support:continue:<ticket_id>` | Continue an open ticket; an old button on a non-open ticket is replaced with an explicit reopen action |
| `support:reply:<ticket_id>` | Admin-only reply flow for an open ticket |
| `support:block:<ticket_id>` | Admin-only toggle to block/unblock that ticket's user |
| `support:close:<ticket_id>` | Ask for close confirmation (admin-only) |
| `support:close_confirm:<ticket_id>` / `support:close_cancel:<ticket_id>` | Confirm closing or cancel the close flow (admin-only); confirmation prompts for an optional final text/media comment |
| `support:close_skip:<ticket_id>` | Close after confirmation without a final comment (admin-only); the categorized notice replies to the first user request |
| `support:reopen:<ticket_id>` | Reopen a ticket (`status=open`, admin or ticket owner) |
| `support:admin:tickets[:<open|resolved|closed|all>:<page>]` | Open/filter/page through the admin ticket queue (admin-only) |
| `support:admin:ticket:<ticket_id>[:<filter>:<page>]` | Show ticket detail and return to the originating queue page (admin-only) |
| `support:admin:history:<ticket_id>:<filter>:<ticket_page>:<history_page>` | Replay five referenced user/admin messages from oldest to newest (admin-only) |
| `rem` | Open reminder management |
| `rem_add:<HHMM>` | Add one of the configured preset times |
| `rem_del:<id>` | Delete the current user's reminder |
| `rem_custom` | Request a custom reminder time |
| `tz` | Show timezone choices |
| `tz_set:<index>` | Set one of the configured timezone choices |
| `leaderboard:toggle` | Toggle the user's public leaderboard presence |
| `leaderboard` | Show the top 25 current reading streaks (display names only) |
| `mesbak:open` | Open the optional independent Mesbak section |
| `mesbak:join:<goal>` | Join with a daily goal from 1 to 5 and default reminder times |
| `mesbak:exit` | Leave the section, stop reminders and future cohort delivery, close social opt-ins, and restore the primary reply keyboard |
| `mesbak:done:<YYYYMMDD>:<slot>` | Record one dated occurrence; stale-day and duplicate callbacks are rejected |
| `mesbak:goal:<goal>` | Schedule a new daily goal for the next local day |
| `mesbak:time:<slot>` / `mesbak:settime:<slot>:<HHMM>` | View or change one occurrence reminder |
| `mesbak:weekly` / `mesbak:monthly` | Show 7-day or 30-day completion and streak reports |
| `mesbak:challenge:start:<7|30>` | Start one personal consecutive-day challenge |
| `mesbak:league` / `mesbak:league:toggle` | View the top 25 members or opt in/out of the Mesbak-only weekly league |
| `mesbak:buddy:invite` / `mesbak:buddy:open:<id>` / `mesbak:buddy:nudge:all` / `mesbak:buddy:nudge:<id>` / `mesbak:buddy:end:<id>` | Invite, open one buddy's screen, nudge all incomplete buddies, nudge, or end a separate Mesbak buddy pair |
| `mesbak:buddy:random:join` / `mesbak:buddy:random:leave` | Join or leave the anonymous FIFO Mesbak matching queue; users may hold several buddies at once, and matching never pairs two users who already have an active pair |
| `account_del:start` | Start the account-deletion wizard from the profile |
| `account_del:why` | Show the deletion-reason choices |
| `account_del:reason:<index>` | Record a reason (validated against `DELETE_REASONS`) and ask for the typed confirmation word |
| `account_del:go` | Final confirmation: delete the account and all of its data only after the typed confirmation state has been reached; replayed callbacks are rejected |
| `account_del:cancel` | Cancel the deletion flow at any step and return to the profile |
| `account_restore` | Explicit re-registration: clear the deletion tombstone and start fresh |
| `buddy:invite` | Create a seven-day, one-time link for a known friend; neither user may be in the anonymous queue when pairing |
| `buddy:join` | Join the study-buddy FIFO queue and match with the oldest waiting user inside a locked transaction |
| `buddy:leave` | Leave the buddy queue |
| `buddy:list` | Return to the list of the user's active study buddies |
| `buddy:open:<pair_id>` | Open a pair owned by the current user |
| `buddy:nudge:all` | Nudge all active buddies who have not read today and have not already been nudged today; show sent/skipped counts |
| `buddy:nudge:dismiss` | Dismiss the optional post-reading nudge prompt |
| `buddy:nudge:<pair_id>` | Send that buddy a nudge; capped at one per pair per local day |
| `buddy:end:<pair_id>` | End that pair; other buddy relationships remain active |
| `admin:stats` | Show admin analytics; server-side admin check required |
| `admin:broadcast` | Start a text or media campaign draft; server-side admin check required |
| `broadcast:audience:<all|mesbak>` | Select all reachable users or active Mesbak members for a campaign |
| `admin:backup` | Open the backup menu (latest backup, on-demand backup, restore); server-side admin check required |
| `admin:backup_now` | Run an on-demand `pg_dump` through `services/backup.py`; server-side admin check required |
| `admin:backup_restore` | List local backup files; server-side admin check required |
| `admin:restore_ask:<index>` | Show the destructive-restore warning for the listed backup (index into the current `list_backups` order, never free text) |
| `admin:restore_ready:<index>` | Ask for the typed confirmation word and arm the restore FSM state |
| `broadcast:start:<id>` | Confirm an owned campaign |
| `broadcast:status:<id>` | Show counts for an owned campaign |
| `broadcast:cancel:<id>` | Cancel an owned campaign |

FSM states include `handlers.books.AddBook.waiting_for_title/waiting_for_author/waiting_for_total_pages`, `handlers.books.LogPages.waiting_for_pages`, `handlers.books.SetBookPages.waiting_for_total_pages`, `handlers.books.EditBookNote.waiting_for_note`, `handlers.catalog.SearchCatalog.waiting_for_query`, `handlers.reminders.AddTime.waiting`, `handlers.profile.SupportClose.waiting_for_comment`, the Mesbak reminder-time state, `handlers.admin.NewBroadcast.waiting_for_content/waiting_for_link`, `handlers.admin.BackupRestore.waiting_for_confirm`, and `handlers.account.DeleteAccount.waiting_word/waiting_confirm`; FSM storage remains in-memory. A restart discards an unfinished book form without persisting partial data. The existing onboarding flow remains stateless callback-driven and needs no FSM state. Arbitrary reminder times are parsed as 24-hour `HH[:MM]` with Persian or Arabic digits accepted.

Personal-library menus, forms, and personal-book callbacks are private-chat only. The shelf paginates at eight books per page and summarizes total, reading, finished, planned, unstarted, and archived counts; a book counts as reading in that summary only after at least one page is logged. Up to five started-book titles are shown. Archived books remain available from the paginated archive shelf; restore returns finished books to `finished`, catalog-planned books with no page count to `planned`, and other books to `reading`, preserving page logs and `archived_at` history. Each book may have one private, owner-only note up to 3,500 characters; note text is HTML-escaped and excluded from admin analytics. There is no cap on a user's total or active books. Catalog Inline Mode is a separate group-capable sharing flow and always returns an Article linking to the channel post, never the file itself. Catalog text search uses Meilisearch and remains separate from the personal shelf. Existing menu buttons and commands take precedence over book inputs; navigating to another screen discards the pending book form, including its selected book ID. Unknown slash commands are not accepted as book titles or authors. Per-user/chat FSM event isolation ensures a concurrent or replayed final form message cannot create a second book after successful submission; a restart loses the form rather than resubmitting it. This is a single-process FSM guarantee, not durable deduplication for arbitrary future clients.

Support messages use the configured `ADMIN_TELEGRAM_IDS` allowlist. Each category selection creates a new ticket with its own number; the bot explicitly says subsequent messages stay in that thread, while the ticket's reply button resumes that specific ticket. Ticket numbers are rendered with Persian digits (for example `#۸`); Telegram user IDs remain separately labeled and copyable, and `@username` is shown when available. No phone number is requested or stored. For each user message, admins first receive a ticket header with reply/status controls, then the copied user message appears as a reply under that header. The reply button carries the original user's message ID, so the admin's response is sent back as a Telegram reply to that exact user message. Admins can open a paginated history from ticket details; it replays messages from Telegram using stored chat/message references and never stores message bodies, captions, file IDs, or media. Messages sent before revision `0031` have no reference and cannot be replayed. Admin replies may contain text or media and return to the same ticket. Successful sends clear the temporary reply state and remove the obsolete cancel button from the prompt. The admin queue is available only from the admin menu, defaults to open tickets, and provides status filters, counts and eight-item pages sorted by recent activity. The selected filter appears in the queue header so Telegram refreshes the list and buttons. Closing requires confirmation, updates admin controls, and notifies the owner with the Persian ticket number, category and reopen button. Resolved/closed tickets expose reopening rather than a stale reply action. PostgreSQL stores ticket status, category, close timestamp, message actor/kind/time, and nullable source message IDs; account deletion cascades ticket metadata and blocks. Tickets with no activity for seven days are automatically moved to `resolved`, logged as a `status_change` event and notified after the database commit with ticket number and category. Replies require the bot to be able to message that user.

The channel catalog is a PostgreSQL metadata mirror plus a derived Meilisearch index. The SQLite source is opened read-only in a worker thread and scanned in short batches once daily at the configured UTC hour; the bot does not sync on startup. Only valid main-channel rows are mirrored. Filename/caption-derived documents are hashed so unchanged rows do not generate PostgreSQL or Meilisearch writes; source removals and edits are reconciled. PostgreSQL commits each mirror change and a deduplicated `book_catalog_index_outbox` operation atomically, then Meilisearch task completion is awaited before the outbox row is acknowledged. `raw_data`, file contents, and other source channels are excluded. Search reads Meilisearch; PostgreSQL remains the source for result details, private actions, and `user_books.catalog_message_id`. Run `python -m BOOKzMA.reindex_catalog` manually for initial indexing or recovery; it uses 10K-document batches and validates counts without blocking app startup. `/setinline` must be enabled in BotFather. Inline always returns Article links to the original post, never cached documents. Private result delivery remains `copyMessage` and does not download/re-upload the file.

Catalog queries require at least two characters; generic one-word queries are allowed. Private search shows six numbered results per page with a compact caption snippet and MIME/size metadata; each Persian-numbered button maps to the matching result. Inline shows 20 and uses a bounded numeric offset. The PostgreSQL `search_text`/GIN vector remains as legacy rollback data but is not used by the search handlers.

Catalog books are added to the user's `user_books` with `total_pages = NULL`. The user may set the page count later using `book:set_pages:<id>`; page logging is rejected until then. Manual book creation still asks for the page count during its existing form. A unique `(user_id, catalog_message_id)` constraint makes repeated catalog additions idempotent.

Account deletion (`N-04`) is a four-step wizard started from the profile: a warning screen, a deletion-reason choice, a typed confirmation word (`حذف`), and a final button. Deletion removes the `users` row (cascading to all related tables) and inserts a `deleted_accounts` tombstone in the same transaction. The membership middleware intercepts tombstoned users before handlers run — they get a neutral start prompt (no mention of a previous account) and no activity or start is recorded for them; the `account_restore` callback clears the tombstone. The API exposes the same behavior through `DELETE /api/v1/me`, and authenticated requests for tombstoned users return 401 until they re-register via the bot.

Database backup and restore (`N-05`, decision D-09): the admin panel's backup section runs `pg_dump -Fc` over TCP to the database from inside the bot container (the image installs `postgresql-client`) into `BACKUP_DIR` (`/backups` in Compose, bind-mounted from `BOOKZMA_BACKUP_DIR` on the host), keeping only `BACKUP_KEEP_LOCAL` (default 1) newest dumps named `bookzma-YYYY-MM-DD-HHMMSS.dump`. Restore is destructive: warning screen, typed confirmation word (`بازیابی`), then `pg_restore --clean --no-owner --no-acl` against the current database; a restart (`docker compose restart bot`) is recommended afterwards and stated in the completion message. Restore file names are validated against the backup-name pattern (no path traversal) and can only be selected by index from the real file listing. All backup callbacks re-check the admin allowlist server-side. Daily scheduling and Google Drive upload are host-side (`scripts/backup.py`); see [docs/BACKUP.md](docs/BACKUP.md) for the runbook.

## HTTP API

The existing FastAPI app is in `api.py`; the container runs it through Uvicorn. Authentication validates Telegram Web App `initData`, then returns an HS256 bearer token derived from the bot token with a one-hour lifetime. Protected routes identify users from that token.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Process-level status response |
| `POST /api/v1/auth/telegram` | Exchange signed Telegram `initData` for a bearer token |
| `GET /api/v1/me` | Read/create the authenticated user profile |
| `PUT /api/v1/me/timezone` | Update timezone |
| `DELETE /api/v1/me` | Delete the authenticated account and all of its data; later requests return 401 |
| `GET /api/v1/me/export` | Stream the authenticated user's data as CSV (profile, reading log, reminders, freezes, badges, Mesbak entries and page logs); user-controlled text is neutralized against CSV formula injection |
| `GET /api/v1/me/weekly-summary` | Read the seven-day summary |
| `POST /api/v1/me/read` | Record today's reading |
| `GET /api/v1/me/reminders` | List the authenticated user's reminders |
| `POST /api/v1/me/reminders` | Add a reminder; returns conflict for duplicate/limit |
| `DELETE /api/v1/me/reminders/{reminder_id}` | Delete the authenticated user's reminder |

`WEB_ORIGINS` is a comma-separated CORS allowlist; CORS middleware is only installed when it contains an origin. `/docs` is FastAPI's interactive schema UI. The health route does not check database or Telegram health. The API routes do not use the bot's channel-membership middleware.

## Data and Limits

| Table | Current shape and invariant |
| --- | --- |
| `users` | Telegram ID primary key; optional display name/username; timezone defaults to `Asia/Tehran`; first-start and onboarding-completion timestamps; comeback state (`broken_streak_days`, `comeback_bonus_days`, `comeback_base_day`); leaderboard opt-out and permanent broadcast-unavailable flags; `weekly_summary_opt_out` opts out of the automatic Saturday prompt; `first_read_date` is reserved for Wrapped/heatmap and is not written yet |
| `reading_logs` | `(user_id, day)` composite primary key; user foreign key cascades on delete |
| `user_books` | User-owned books with title, optional author, optional private note (up to 3,500 characters), optional total pages (1–100,000 when set), optional source `catalog_message_id`, `reading`/`finished`/`archived` status, page-count-set and lifecycle timestamps; no per-user book-count cap; a unique `(user_id, catalog_message_id)` prevents duplicate catalog additions |
| `support_tickets` | Open/closed ticket metadata for a user; message contents and attachments are not stored |
| `support_events` | Ticket ID, actor ID, event kind (`user_message`/`admin_reply`) and timestamp only; cascades with ticket deletion |
| `support_blocks` | User ID and blocking admin ID; account deletion cascades the block |
| `page_logs` | Page increments for a book and local day; positive bounded pages and unique `(user_book_id, source_message_id)` make Telegram message retries idempotent; cascades through the owned book |
| `book_catalog_entries` | PostgreSQL mirror of main `BOOKzMA` channel metadata only; message ID primary key, source-row ID, filename/caption/media metadata, optional legacy Bot API file ID, indexed-document hash and dormant `search_text`/GIN vector for rollback; no file bytes or raw Telethon payload |
| `book_catalog_sync_state` | Singleton `main` high-water source row, last successful full reconcile time, and last exception class |
| `book_catalog_index_outbox` | One deduplicated pending upsert/delete per Telegram message ID; stores only the Meilisearch metadata document, revision, attempts and last exception class |
| `catalog_usage_days` | Daily catalog usage aggregates: private `searches`, `result_pages`, `results_shown`, `empty_searches`, `downloads_succeeded`/`failed`; inline `inline_searches`, `inline_results_shown`, `inline_empty_searches`; all non-negative integers with per-day primary key |
| `streak_freezes` | Habit-specific (`reading`/`mesbak`) earned/used/gifted quantities; real events are unique by user/habit/kind/day; gifts link to an audited operation; cascades with user deletion |
| `freeze_gift_operations` | Admin, habit, audience, requested amount, preview/result totals, status and timestamps; no user names or message content |
| `freeze_gift_recipients` | Per-operation user snapshot, preview/credited amounts and result; user and operation FKs cascade |
| `activity_days` | One row per user and UTC date; cascades with user deletion |
| `streak_alerts` | Daily dedup for streak-at-risk alerts; composite `(user_id, day)` primary key; cascades with user deletion |
| `badges` | Awarded achievement badges: integer id, user foreign key, `code` from `services/badges.py`, local awarded day; unique `(user_id, code)`; cascades with user deletion |
| `buddy_queue` | Study-buddy FIFO waiting list: user primary key, join timestamp; cascades with user deletion |
| `buddy_pairs` | Buddy pairs with `active`/`ended` status, ended-by metadata, and the last nudge date used for the one-nudge-per-day cap. A partial unique index on `(user_a, user_b)` prevents duplicate active relationships while allowing each user to have multiple buddies; rows cascade on user deletion, which silently frees the surviving partner. |
| `buddy_invites` | One active link per inviter; stores a SHA-256 token hash and seven-day expiry only. Successful pairing consumes the link; existing buddy pairs remain active, users in the anonymous queue do not change state, and account deletion cascades invitations. |
| `deleted_accounts` | Deletion tombstone: Telegram ID primary key (no foreign key), deletion timestamp, optional reason code from `DELETE_REASONS`; prevents silent re-registration |
| `broadcast_campaigns` | Admin-owned campaign with audience, optional photo/video and HTTPS button, and delivery state |
| `broadcast_deliveries` | Per-campaign/per-user state, attempt count and last error; cascades on user/campaign deletion. Users with permanent Telegram delivery failures are excluded from later broadcasts. |
| `reminders` | Integer primary key; user foreign key; time; last-sent date; retry date/count/deadline; unique `(user_id, remind_at)` |
| `reminder_messages` | Delivered reminder IDs by user, habit, schedule and local date; cleanup-pending/retry state; message text is not stored; cascades with user deletion; tracking rows expire after 48 hours |
| `mesbak_profiles` | One opt-in profile per user; active flag, goal 1–5, next-day goal change, and separate league opt-in |
| `mesbak_entries` | `(user_id, local day, occurrence slot)` primary key; goal snapshot; unique slot writes make duplicate callbacks idempotent |
| `mesbak_reminders` | Up to five independent local times, one per goal slot; unique per user/time with separate send/retry state |
| `mesbak_badges` | Independent 7/30/100-day streak badges; unique `(user_id, code)` |
| `mesbak_challenges` | One active personal 7- یا 30-day consecutive completion challenge per user; canceled after a missed, closed local day |
| `mesbak_buddy_invites` / `mesbak_buddy_pairs` | Hashed, one-time, seven-day invite tokens; independent opt-in pairs (several simultaneous buddies allowed) and once-per-day nudges |
| `mesbak_buddy_queue` | One waiting row per active Mesbak member; removed on match, leaving the queue, Mesbak opt-out, or account deletion |
| `weekly_summary_deliveries` | `(user_id, week_start)` primary key for the automatic Saturday prompt; `prompted_at`, `delivered_at`, `attempts`, `next_attempt_at`, `status` (`pending`/`prompted`/`sent`/`failed`) and `last_error`; `user_id` is `BigInteger` like `users.id` and cascades on account deletion |
| `wrapped_deliveries` | Per-user, per-year Wrapped tracking with `status`, `attempts`, `next_attempt_at`, `last_error`, `generated_at`, `delivered_at`; unique `(user_id, year)`; table exists from `0027` but no producer is implemented yet |
| `insight_usage_days` | Daily insight KPIs keyed by `(day, kind)`: `generated`, `delivered`, `failed`, `prompts_sent`, all non-negative; `prompts_sent` for `kind = weekly` is written by the scheduler on the UTC date of the send |

Reading streak is computed from read dates plus explicitly used reading Freeze dates; Freeze days are not reported as reading. Reading starts with zero freezes, earns one per seven consecutive real reading days, and holds at most three. Mesbak has a separate zero-starting balance, earns one per seven consecutive real completed-goal days, and also caps at three. Each habit may protect one missed local day when activity resumes the next day and the preceding day was real; protected days preserve only that habit's streak and never count as activity or reward progress. Admin gifts are previewed and confirmed, target all current users for reading or active Mesbak members for Mesbak, top up only to three, create no activity rows, and send no user broadcast. Weekly reading summaries cover today and the preceding six local dates. Reading reminders are capped at five per user; presets are `08:00`, `13:00`, `18:00`, `21:00`, and `23:00`. Successful reading reminder sends store their Telegram message ID; after a same-day reading is recorded, other reading reminders are deleted, while the callback message being used for registration is retained and updated. Cleanup failures retry from the durable delivery table; old tracking rows expire after 48 hours.

Personal-library progress is derived from page-log sums rather than a mutable counter. Users may log several reading sessions for the same book/local day; every distinct Telegram message is counted once. The book row is locked while checking remaining pages, and reaching the declared total automatically marks it finished. Only a successful positive page log creates the existing idempotent `reading_logs` row in the same transaction and runs the same freeze, comeback, badge, reminder-suppression, and buddy-nudge behavior as the `read` callback; adding a book, setting its total pages, or archiving it does not register a reading day. Archiving retains the book and page logs and moves it to a separate paginated archive shelf; unarchiving archived books and correcting page logs are not implemented. Catalog-added books show direct post and file-download buttons in their details.

The displayed progress percentage is rounded down: 199/200 pages shows 99%, and 100% is shown only once the declared total has been reached.

Comeback streak (`S-07`): when a displayed streak of three or more days breaks, the next reading day opens a comeback window on `users` (`broken_streak_days`, `comeback_base_day`, `comeback_bonus_days`). Three consecutive reading days award half of the broken streak (floor, capped at 30) as a bonus. Surfaces that display the streak (home, profile, weekly summary, leaderboard, reminder pushes, read toast) show the raw streak plus the bonus via `displayed_streak`; the bonus becomes inert once the chain that earned it breaks and never affects `longest_streak`, freeze earning, or admin analytics (which use the raw streak). A frozen day covering the break keeps the streak alive, so no comeback window opens.

Streak-at-risk alerts (`S-08`): a third background loop (`services/risk_alert.py`, 60-second interval) messages users at 21:00–21:10 local time when their raw streak is at least two days, the chain is intact through yesterday, and today is unread. Sends are deduplicated per user and local day in `streak_alerts`; a send failure marks the day as alerted anyway, and a downtime window longer than ten minutes skips that day entirely.

Reading Insights (`I-02`, `I-15`): the `📊 بینش مطالعه` menu shows the current/longest streak and freeze balance and offers a weekly card, a heatmap, a Wrapped screen, and an opt-out toggle. The weekly card is rendered to a 1080×1080 PNG in `services/images/` (Persian shaping plus the bundled Vazirmatn font) and sent as a photo; `services/insights.py` keeps an in-process LRU image cache (500 entries, 3600-second TTL) and an in-process production limiter of 10 cards per user per day and 2 per user per minute. Manually requested cards bypass the image cache so they always show fresh readings, but they still consume the limiter; generation runs in `asyncio.to_thread`, and a failure or a rejected limit returns a Persian fallback message rather than an exception. Manual week requests accept only Saturdays inside a 365-day lookback. The heatmap and Wrapped screens are not implemented and their buttons only announce that. The automatic weekly prompt is driven by `services/scheduler.py` (30-second loop): it runs only inside the UTC window that can cover Saturday 09:00–15:00 in any timezone (Friday 19:00 to Sunday 03:00 UTC), targets the Saturday that just ended, loads users with neither `broadcast_unavailable` nor `weekly_summary_opt_out`, re-checks the local Saturday 09:00–15:00 window per user, sends at most three attempts with `next_attempt_at` backoff, commits per user so a restart cannot double-send, and increments `insight_usage_days.prompts_sent` for the UTC date of the send.

## Commands and Bot Interface

Home در گفت‌وگوی خصوصی، وضعیت امروز و حداکثر سه کتابی را که واقعاً برایشان صفحه ثبت شده نشان می‌دهد؛ هر کتاب میان‌بر مستقیم ثبت صفحه دارد. اگر کتاب شروع‌شده‌ای نباشد، راه ورود به قفسه دیده می‌شود؛ اگر کتاب‌های بیشتری باشند، لینک همهٔ کتاب‌ها نمایش داده می‌شود. ثبت صفحه بعد از ثبت مطالعهٔ روزانه هم در دسترس می‌ماند. عنوان کتاب در Home گروهی query یا نمایش داده نمی‌شود.

`bot.py` keeps `/start` (and `/admin` for admins) registered as handlers but clears the Telegram command menu (`set_my_commands([])`) so the Mini App link can occupy the menu button; the reply keyboard is the primary navigation. The primary keyboard focuses on core daily actions—**ثبت مطالعه، کتاب‌های من، پیدا کردن کتاب**—with **خانه** and **بیشتر** in the final row. Secondary destinations such as Insights stay in **بیشتر**, avoiding duplicate entry points. Admin command scopes are cleared along with the public menu; ticket management is available only through the admin menu button. The primary Persian reply keyboard is intent-based: its first row has **ثبت مطالعه** and **کتاب‌های من**, its second row has **پیدا کردن کتاب**, and its final row has **خانه** and **بیشتر**. Primary text labels and legacy aliases are handled by the same existing feature flows. **بیشتر** uses paired secondary destinations for Profile, Study Buddy, Mesbak, Weekly Summary, Insights, Leaderboard, Support, project support, and the admin entry for allowlisted admins. Profile opens a reply-keyboard submenu; profile settings contain Reminders and Timezone. Mesbak opens its own reply-keyboard submenu with Today, Mesbak Buddies, Reports, Settings, Challenges, League, Back, and Home. Back returns to More rather than bypassing navigation. Settings and time-selection screens return to Settings, and the Today screen offers both Back to Mesbak and Home. Reports opens 7-day/30-day choices; Settings contains Daily Goal, Reminder Times, Exit Mesbak, Back to Mesbak, and Home. Exit from either the reply keyboard or the inline settings callback disables Mesbak and restores the primary reply keyboard. Each submenu has a Home action. Home's inline keyboard focuses on the next useful action: while today's reading is incomplete it shows the primary success-style reading button, and after recording today it switches to library and insights actions while avoiding duplicate registration. Contextual flows continue to use inline keyboards. Existing library, Insights, More, and reading labels remain accepted for compatibility. Callback buttons use Telegram's success, danger, and primary styles; URL buttons omit `style` and use the Telegram client's default link appearance. Admin entry points are checked against `ADMIN_TELEGRAM_IDS` in handlers, independently of menu visibility.

`/start` retains the optional onboarding, returning-reader welcome, and study-buddy invite flow. Its first-run screen has a direct button to the independent Mesbak section. Buddy invitations use one-time `mesbakbuddy_<token>` deep links. Users can also open the section through `/mesbak` or the reply keyboard without completing reading onboarding.

Callback payloads implemented in handlers/keyboards:

| Payload | Behavior |
| --- | --- |
| `onb:<HHMM>` | Onboarding: add the chosen preset reminder and mark the intro complete (validated against `PRESET_TIMES`) |
| `onb:skip` | Onboarding: skip the first reminder and mark the intro complete |
| `home` | Clear FSM state and render home |
| `check_join` | Recheck required channel membership |
| `read` | Record today's reading idempotently; after a new reading, offer an optional nudge only when an eligible buddy has not read today |
| `weekly` | Show seven-day summary |
| `insights` | Open the reading-insights menu (streak, longest streak, freeze balance and the card buttons) |
| `insights:weekly` | Render this week's card as a photo |
| `insights:weekly:<YYYY-MM-DD>` | Render a past week's card; the date must be a Saturday, must not be in the future, and must be within the 365-day lookback, otherwise an alert explains the limit and no image is generated |
| `insights:weekly:toggle` | Toggle the automatic Saturday weekly-summary prompt (`users.weekly_summary_opt_out`) |
| `insights:heatmap` / `insights:wrapped` | Legacy callbacks show an unavailable notice; these planned screens are not offered in the active Insights menu |
| `books` / `books:p:<page>` | Open or paginate the current user's non-archived personal books |
| `books:archive` / `books:archive:p:<page>` | View and paginate the current user's archived books |
| `catalog:search` / `catalog:p:<offset>` | Search the main-channel book catalog privately and paginate results |
| `catalog:open:<message_id>` / `catalog:back` | Show a catalog result or return to the last search |
| `catalog:add:<message_id>` / `catalog:download:<message_id>` | Add a result to the personal library or copy its channel post to the user |
| `book:add` / `book:author_skip` | Start manual book creation or skip its optional author |
| `book:open:<id>` | Show an owned book's page progress |
| `book:note:<id>` / `book:note:edit:<id>` / `book:note:clear:<id>` | View, edit, or clear the current user's private note for an owned book |
| `book:log:<id>` | Request pages read for an owned active book |
| `book:set_pages:<id>` | Set the page count of an active catalog book that was added without one |
| `book:archive:<id>` / `book:archive_go:<id>` | Confirm and archive an owned book without deleting its history |
| `book:restore:<id>` | Restore an owned archived book to its previous inferred status |
| `support:ticket` | Start a private support message; the bot forwards it to configured admins |
| `support:category:<slug>` | Pick a category and open or continue the user's open ticket; the saved ticket category and number remain authoritative |
| `support:continue:<ticket_id>` | Continue an open ticket; an old button on a non-open ticket is replaced with an explicit reopen action |
| `support:reply:<ticket_id>` | Admin-only reply flow for an open ticket |
| `support:block:<ticket_id>` | Admin-only toggle to block/unblock that ticket's user |
| `support:close:<ticket_id>` | Ask for close confirmation (admin-only) |
| `support:close_confirm:<ticket_id>` / `support:close_cancel:<ticket_id>` | Confirm closing or cancel the close flow (admin-only); confirmation prompts for an optional final text/media comment |
| `support:close_skip:<ticket_id>` | Close after confirmation without a final comment (admin-only); the categorized notice replies to the first user request |
| `support:reopen:<ticket_id>` | Reopen a ticket (`status=open`, admin or ticket owner) |
| `support:admin:tickets[:<open|resolved|closed|all>:<page>]` | Open/filter/page through the admin ticket queue (admin-only) |
| `support:admin:ticket:<ticket_id>[:<filter>:<page>]` | Show ticket detail and return to the originating queue page (admin-only) |
| `support:admin:history:<ticket_id>:<filter>:<ticket_page>:<history_page>` | Replay five referenced user/admin messages from oldest to newest (admin-only) |
| `rem` | Open reminder management |
| `rem_add:<HHMM>` | Add one of the configured preset times |
| `rem_del:<id>` | Delete the current user's reminder |
| `rem_custom` | Request a custom reminder time |
| `tz` | Show timezone choices |
| `tz_set:<index>` | Set one of the configured timezone choices |
| `leaderboard:toggle` | Toggle the user's public leaderboard presence |
| `leaderboard` | Show the top 25 current reading streaks (display names only) |
| `mesbak:open` | Open the optional independent Mesbak section |
| `mesbak:join:<goal>` | Join with a daily goal from 1 to 5 and default reminder times |
| `mesbak:exit` | Leave the section, stop reminders and future cohort delivery, close social opt-ins, and restore the primary reply keyboard |
| `mesbak:done:<YYYYMMDD>:<slot>` | Record one dated occurrence; stale-day and duplicate callbacks are rejected |
| `mesbak:goal:<goal>` | Schedule a new daily goal for the next local day |
| `mesbak:time:<slot>` / `mesbak:settime:<slot>:<HHMM>` | View or change one occurrence reminder |
| `mesbak:weekly` / `mesbak:monthly` | Show 7-day or 30-day completion and streak reports |
| `mesbak:challenge:start:<7|30>` | Start one personal consecutive-day challenge |
| `mesbak:league` / `mesbak:league:toggle` | View the top 25 members or opt in/out of the Mesbak-only weekly league |
| `mesbak:buddy:invite` / `mesbak:buddy:open:<id>` / `mesbak:buddy:nudge:all` / `mesbak:buddy:nudge:<id>` / `mesbak:buddy:end:<id>` | Invite, open one buddy's screen, nudge all incomplete buddies, nudge, or end a separate Mesbak buddy pair |
| `mesbak:buddy:random:join` / `mesbak:buddy:random:leave` | Join or leave the anonymous FIFO Mesbak matching queue; users may hold several buddies at once, and matching never pairs two users who already have an active pair |
| `account_del:start` | Start the account-deletion wizard from the profile |
| `account_del:why` | Show the deletion-reason choices |
| `account_del:reason:<index>` | Record a reason (validated against `DELETE_REASONS`) and ask for the typed confirmation word |
| `account_del:go` | Final confirmation: delete the account and all of its data only after the typed confirmation state has been reached; replayed callbacks are rejected |
| `account_del:cancel` | Cancel the deletion flow at any step and return to the profile |
| `account_restore` | Explicit re-registration: clear the deletion tombstone and start fresh |
| `buddy:invite` | Create a seven-day, one-time link for a known friend; neither user may be in the anonymous queue when pairing |
| `buddy:join` | Join the study-buddy FIFO queue and match with the oldest waiting user inside a locked transaction |
| `buddy:leave` | Leave the buddy queue |
| `buddy:list` | Return to the list of the user's active study buddies |
| `buddy:open:<pair_id>` | Open a pair owned by the current user |
| `buddy:nudge:all` | Nudge all active buddies who have not read today and have not already been nudged today; show sent/skipped counts |
| `buddy:nudge:dismiss` | Dismiss the optional post-reading nudge prompt |
| `buddy:nudge:<pair_id>` | Send that buddy a nudge; capped at one per pair per local day |
| `buddy:end:<pair_id>` | End that pair; other buddy relationships remain active |
| `admin:stats` | Show admin analytics; server-side admin check required |
| `admin:broadcast` | Start a text or media campaign draft; server-side admin check required |
| `broadcast:audience:<all|mesbak>` | Select all reachable users or active Mesbak members for a campaign |
| `admin:backup` | Open the backup menu (latest backup, on-demand backup, restore); server-side admin check required |
| `admin:backup_now` | Run an on-demand `pg_dump` through `services/backup.py`; server-side admin check required |
| `admin:backup_restore` | List local backup files; server-side admin check required |
| `admin:restore_ask:<index>` | Show the destructive-restore warning for the listed backup (index into the current `list_backups` order, never free text) |
| `admin:restore_ready:<index>` | Ask for the typed confirmation word and arm the restore FSM state |
| `broadcast:start:<id>` | Confirm an owned campaign |
| `broadcast:status:<id>` | Show counts for an owned campaign |
| `broadcast:cancel:<id>` | Cancel an owned campaign |

FSM states include `handlers.books.AddBook.waiting_for_title/waiting_for_author/waiting_for_total_pages`, `handlers.books.LogPages.waiting_for_pages`, `handlers.books.SetBookPages.waiting_for_total_pages`, `handlers.books.EditBookNote.waiting_for_note`, `handlers.catalog.SearchCatalog.waiting_for_query`, `handlers.reminders.AddTime.waiting`, `handlers.profile.SupportClose.waiting_for_comment`, the Mesbak reminder-time state, `handlers.admin.NewBroadcast.waiting_for_content/waiting_for_link`, `handlers.admin.BackupRestore.waiting_for_confirm`, and `handlers.account.DeleteAccount.waiting_word/waiting_confirm`; FSM storage remains in-memory. A restart discards an unfinished book form without persisting partial data. The existing onboarding flow remains stateless callback-driven and needs no FSM state. Arbitrary reminder times are parsed as 24-hour `HH[:MM]` with Persian or Arabic digits accepted.

Personal-library menus, forms, and personal-book callbacks are private-chat only. The shelf paginates at eight books per page and summarizes total, reading, finished, planned, unstarted, and archived counts; a book counts as reading in that summary only after at least one page is logged. Up to five started-book titles are shown. Archived books remain available from the paginated archive shelf; restore returns finished books to `finished`, catalog-planned books with no page count to `planned`, and other books to `reading`, preserving page logs and `archived_at` history. Each book may have one private, owner-only note up to 3,500 characters; note text is HTML-escaped and excluded from admin analytics. There is no cap on a user's total or active books. Catalog Inline Mode is a separate group-capable sharing flow and always returns an Article linking to the channel post, never the file itself. Catalog text search uses Meilisearch and remains separate from the personal shelf. Existing menu buttons and commands take precedence over book inputs; navigating to another screen discards the pending book form, including its selected book ID. Unknown slash commands are not accepted as book titles or authors. Per-user/chat FSM event isolation ensures a concurrent or replayed final form message cannot create a second book after successful submission; a restart loses the form rather than resubmitting it. This is a single-process FSM guarantee, not durable deduplication for arbitrary future clients.

Support messages use the configured `ADMIN_TELEGRAM_IDS` allowlist. Each category selection creates a new ticket with its own number; the bot explicitly says subsequent messages stay in that thread, while the ticket's reply button resumes that specific ticket. Ticket numbers are rendered with Persian digits (for example `#۸`); Telegram user IDs remain separately labeled and copyable, and `@username` is shown when available. No phone number is requested or stored. For each user message, admins first receive a ticket header with reply/status controls, then the copied user message appears as a reply under that header. The reply button carries the original user's message ID, so the admin's response is sent back as a Telegram reply to that exact user message. Admins can open a paginated history from ticket details; it replays messages from Telegram using stored chat/message references and never stores message bodies, captions, file IDs, or media. Messages sent before revision `0031` have no reference and cannot be replayed. Admin replies may contain text or media and return to the same ticket. Successful sends clear the temporary reply state and remove the obsolete cancel button from the prompt. The admin queue is available only from the admin menu, defaults to open tickets, and provides status filters, counts and eight-item pages sorted by recent activity. The selected filter appears in the queue header so Telegram refreshes the list and buttons. Closing requires confirmation, updates admin controls, and notifies the owner with the Persian ticket number, category and reopen button. Resolved/closed tickets expose reopening rather than a stale reply action. PostgreSQL stores ticket status, category, close timestamp, message actor/kind/time, and nullable source message IDs; account deletion cascades ticket metadata and blocks. Tickets with no activity for seven days are automatically moved to `resolved`, logged as a `status_change` event and notified after the database commit with ticket number and category. Replies require the bot to be able to message that user.

The channel catalog is a PostgreSQL metadata mirror plus a derived Meilisearch index. The SQLite source is opened read-only in a worker thread and scanned in short batches once daily at the configured UTC hour; the bot does not sync on startup. Only valid main-channel rows are mirrored. Filename/caption-derived documents are hashed so unchanged rows do not generate PostgreSQL or Meilisearch writes; source removals and edits are reconciled. PostgreSQL commits each mirror change and a deduplicated `book_catalog_index_outbox` operation atomically, then Meilisearch task completion is awaited before the outbox row is acknowledged. `raw_data`, file contents, and other source channels are excluded. Search reads Meilisearch; PostgreSQL remains the source for result details, private actions, and `user_books.catalog_message_id`. Run `python -m BOOKzMA.reindex_catalog` manually for initial indexing or recovery; it uses 10K-document batches and validates counts without blocking app startup. `/setinline` must be enabled in BotFather. Inline always returns Article links to the original post, never cached documents. Private result delivery remains `copyMessage` and does not download/re-upload the file.

Catalog queries require at least two characters; generic one-word queries are allowed. Private search shows six numbered results per page with a compact caption snippet and MIME/size metadata; each Persian-numbered button maps to the matching result. Inline shows 20 and uses a bounded numeric offset. The PostgreSQL `search_text`/GIN vector remains as legacy rollback data but is not used by the search handlers.

Catalog books are added to the user's `user_books` with `total_pages = NULL`. The user may set the page count later using `book:set_pages:<id>`; page logging is rejected until then. Manual book creation still asks for the page count during its existing form. A unique `(user_id, catalog_message_id)` constraint makes repeated catalog additions idempotent.

Account deletion (`N-04`) is a four-step wizard started from the profile: a warning screen, a deletion-reason choice, a typed confirmation word (`حذف`), and a final button. Deletion removes the `users` row (cascading to all related tables) and inserts a `deleted_accounts` tombstone in the same transaction. The membership middleware intercepts tombstoned users before handlers run — they get a neutral start prompt (no mention of a previous account) and no activity or start is recorded for them; the `account_restore` callback clears the tombstone. The API exposes the same behavior through `DELETE /api/v1/me`, and authenticated requests for tombstoned users return 401 until they re-register via the bot.

Database backup and restore (`N-05`, decision D-09): the admin panel's backup section runs `pg_dump -Fc` over TCP to the database from inside the bot container (the image installs `postgresql-client`) into `BACKUP_DIR` (`/backups` in Compose, bind-mounted from `BOOKZMA_BACKUP_DIR` on the host), keeping only `BACKUP_KEEP_LOCAL` (default 1) newest dumps named `bookzma-YYYY-MM-DD-HHMMSS.dump`. Restore is destructive: warning screen, typed confirmation word (`بازیابی`), then `pg_restore --clean --no-owner --no-acl` against the current database; a restart (`docker compose restart bot`) is recommended afterwards and stated in the completion message. Restore file names are validated against the backup-name pattern (no path traversal) and can only be selected by index from the real file listing. All backup callbacks re-check the admin allowlist server-side. Daily scheduling and Google Drive upload are host-side (`scripts/backup.py`); see [docs/BACKUP.md](docs/BACKUP.md) for the runbook.

## HTTP API

The existing FastAPI app is in `api.py`; the container runs it through Uvicorn. Authentication validates Telegram Web App `initData`, then returns an HS256 bearer token derived from the bot token with a one-hour lifetime. Protected routes identify users from that token.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Process-level status response |
| `POST /api/v1/auth/telegram` | Exchange signed Telegram `initData` for a bearer token |
| `GET /api/v1/me` | Read/create the authenticated user profile |
| `PUT /api/v1/me/timezone` | Update timezone |
| `DELETE /api/v1/me` | Delete the authenticated account and all of its data; later requests return 401 |
| `GET /api/v1/me/export` | Stream the authenticated user's data as CSV (profile, reading log, reminders, freezes, badges, Mesbak entries and page logs); user-controlled text is neutralized against CSV formula injection |
| `GET /api/v1/me/weekly-summary` | Read the seven-day summary |
| `POST /api/v1/me/read` | Record today's reading |
| `GET /api/v1/me/reminders` | List the authenticated user's reminders |
| `POST /api/v1/me/reminders` | Add a reminder; returns conflict for duplicate/limit |
| `DELETE /api/v1/me/reminders/{reminder_id}` | Delete the authenticated user's reminder |

`WEB_ORIGINS` is a comma-separated CORS allowlist; CORS middleware is only installed when it contains an origin. `/docs` is FastAPI's interactive schema UI. The health route does not check database or Telegram health. The API routes do not use the bot's channel-membership middleware.

## Data and Limits

| Table | Current shape and invariant |
| --- | --- |
| `users` | Telegram ID primary key; optional display name/username; timezone defaults to `Asia/Tehran`; first-start and onboarding-completion timestamps; comeback state (`broken_streak_days`, `comeback_bonus_days`, `comeback_base_day`); leaderboard opt-out and permanent broadcast-unavailable flags; `weekly_summary_opt_out` opts out of the automatic Saturday prompt; `first_read_date` is reserved for Wrapped/heatmap and is not written yet |
| `reading_logs` | `(user_id, day)` composite primary key; user foreign key cascades on delete |
| `user_books` | User-owned books with title, optional author, optional private note (up to 3,500 characters), optional total pages (1–100,000 when set), optional source `catalog_message_id`, `reading`/`finished`/`archived` status, page-count-set and lifecycle timestamps; no per-user book-count cap; a unique `(user_id, catalog_message_id)` prevents duplicate catalog additions |
| `support_tickets` | Open/closed ticket metadata for a user; message contents and attachments are not stored |
| `support_events` | Ticket ID, actor ID, event kind (`user_message`/`admin_reply`) and timestamp only; cascades with ticket deletion |
| `support_blocks` | User ID and blocking admin ID; account deletion cascades the block |
| `page_logs` | Page increments for a book and local day; positive bounded pages and unique `(user_book_id, source_message_id)` make Telegram message retries idempotent; cascades through the owned book |
| `book_catalog_entries` | PostgreSQL mirror of main `BOOKzMA` channel metadata only; message ID primary key, source-row ID, filename/caption/media metadata, optional legacy Bot API file ID, indexed-document hash and dormant `search_text`/GIN vector for rollback; no file bytes or raw Telethon payload |
| `book_catalog_sync_state` | Singleton `main` high-water source row, last successful full reconcile time, and last exception class |
| `book_catalog_index_outbox` | One deduplicated pending upsert/delete per Telegram message ID; stores only the Meilisearch metadata document, revision, attempts and last exception class |
| `catalog_usage_days` | Daily catalog usage aggregates: private `searches`, `result_pages`, `results_shown`, `empty_searches`, `downloads_succeeded`/`failed`; inline `inline_searches`, `inline_results_shown`, `inline_empty_searches`; all non-negative integers with per-day primary key |
| `streak_freezes` | Habit-specific (`reading`/`mesbak`) earned/used/gifted quantities; real events are unique by user/habit/kind/day; gifts link to an audited operation; cascades with user deletion |
| `freeze_gift_operations` | Admin, habit, audience, requested amount, preview/result totals, status and timestamps; no user names or message content |
| `freeze_gift_recipients` | Per-operation user snapshot, preview/credited amounts and result; user and operation FKs cascade |
| `activity_days` | One row per user and UTC date; cascades with user deletion |
| `streak_alerts` | Daily dedup for streak-at-risk alerts; composite `(user_id, day)` primary key; cascades with user deletion |
| `badges` | Awarded achievement badges: integer id, user foreign key, `code` from `services/badges.py`, local awarded day; unique `(user_id, code)`; cascades with user deletion |
| `buddy_queue` | Study-buddy FIFO waiting list: user primary key, join timestamp; cascades with user deletion |
| `buddy_pairs` | Buddy pairs with `active`/`ended` status, ended-by metadata, and the last nudge date used for the one-nudge-per-day cap. A partial unique index on `(user_a, user_b)` prevents duplicate active relationships while allowing each user to have multiple buddies; rows cascade on user deletion, which silently frees the surviving partner. |
| `buddy_invites` | One active link per inviter; stores a SHA-256 token hash and seven-day expiry only. Successful pairing consumes the link; existing buddy pairs remain active, users in the anonymous queue do not change state, and account deletion cascades invitations. |
| `deleted_accounts` | Deletion tombstone: Telegram ID primary key (no foreign key), deletion timestamp, optional reason code from `DELETE_REASONS`; prevents silent re-registration |
| `broadcast_campaigns` | Admin-owned campaign with audience, optional photo/video and HTTPS button, and delivery state |
| `broadcast_deliveries` | Per-campaign/per-user state, attempt count and last error; cascades on user/campaign deletion. Users with permanent Telegram delivery failures are excluded from later broadcasts. |
| `reminders` | Integer primary key; user foreign key; time; last-sent date; retry date/count/deadline; unique `(user_id, remind_at)` |
| `reminder_messages` | Delivered reminder IDs by user, habit, schedule and local date; cleanup-pending/retry state; message text is not stored; cascades with user deletion; tracking rows expire after 48 hours |
| `mesbak_profiles` | One opt-in profile per user; active flag, goal 1–5, next-day goal change, and separate league opt-in |
| `mesbak_entries` | `(user_id, local day, occurrence slot)` primary key; goal snapshot; unique slot writes make duplicate callbacks idempotent |
| `mesbak_reminders` | Up to five independent local times, one per goal slot; unique per user/time with separate send/retry state |
| `mesbak_badges` | Independent 7/30/100-day streak badges; unique `(user_id, code)` |
| `mesbak_challenges` | One active personal 7- یا 30-day consecutive completion challenge per user; canceled after a missed, closed local day |
| `mesbak_buddy_invites` / `mesbak_buddy_pairs` | Hashed, one-time, seven-day invite tokens; independent opt-in pairs (several simultaneous buddies allowed) and once-per-day nudges |
| `mesbak_buddy_queue` | One waiting row per active Mesbak member; removed on match, leaving the queue, Mesbak opt-out, or account deletion |
| `weekly_summary_deliveries` | `(user_id, week_start)` primary key for the automatic Saturday prompt; `prompted_at`, `delivered_at`, `attempts`, `next_attempt_at`, `status` (`pending`/`prompted`/`sent`/`failed`) and `last_error`; `user_id` is `BigInteger` like `users.id` and cascades on account deletion |
| `wrapped_deliveries` | Per-user, per-year Wrapped tracking with `status`, `attempts`, `next_attempt_at`, `last_error`, `generated_at`, `delivered_at`; unique `(user_id, year)`; table exists from `0027` but no producer is implemented yet |
| `insight_usage_days` | Daily insight KPIs keyed by `(day, kind)`: `generated`, `delivered`, `failed`, `prompts_sent`, all non-negative; `prompts_sent` for `kind = weekly` is written by the scheduler on the UTC date of the send |

Reading streak is computed from read dates plus explicitly used reading Freeze dates; Freeze days are not reported as reading. Reading starts with zero freezes, earns one per seven consecutive real reading days, and holds at most three. Mesbak has a separate zero-starting balance, earns one per seven consecutive real completed-goal days, and also caps at three. Each habit may protect one missed local day when activity resumes the next day and the preceding day was real; protected days preserve only that habit's streak and never count as activity or reward progress. Admin gifts are previewed and confirmed, target all current users for reading or active Mesbak members for Mesbak, top up only to three, create no activity rows, and send no user broadcast. Weekly reading summaries cover today and the preceding six local dates. Reading reminders are capped at five per user; presets are `08:00`, `13:00`, `18:00`, `21:00`, and `23:00`. Successful reading reminder sends store their Telegram message ID; after a same-day reading is recorded, other reading reminders are deleted, while the callback message being used for registration is retained and updated. Cleanup failures retry from the durable delivery table; old tracking rows expire after 48 hours.

Personal-library progress is derived from page-log sums rather than a mutable counter. Users may log several reading sessions for the same book/local day; every distinct Telegram message is counted once. The book row is locked while checking remaining pages, and reaching the declared total automatically marks it finished. Only a successful positive page log creates the existing idempotent `reading_logs` row in the same transaction and runs the same freeze, comeback, badge, reminder-suppression, and buddy-nudge behavior as the `read` callback; adding a book, setting its total pages, or archiving it does not register a reading day. Archiving retains the book and page logs and moves it to a separate paginated archive shelf; unarchiving archived books and correcting page logs are not implemented. Catalog-added books show direct post and file-download buttons in their details.

The displayed progress percentage is rounded down: 199/200 pages shows 99%, and 100% is shown only once the declared total has been reached.

Comeback streak (`S-07`): when a displayed streak of three or more days breaks, the next reading day opens a comeback window on `users` (`broken_streak_days`, `comeback_base_day`, `comeback_bonus_days`). Three consecutive reading days award half of the broken streak (floor, capped at 30) as a bonus. Surfaces that display the streak (home, profile, weekly summary, leaderboard, reminder pushes, read toast) show the raw streak plus the bonus via `displayed_streak`; the bonus becomes inert once the chain that earned it breaks and never affects `longest_streak`, freeze earning, or admin analytics (which use the raw streak). A frozen day covering the break keeps the streak alive, so no comeback window opens.

Streak-at-risk alerts (`S-08`): a third background loop (`services/risk_alert.py`, 60-second interval) messages users at 21:00–21:10 local time when their raw streak is at least two days, the chain is intact through yesterday, and today is unread. Sends are deduplicated per user and local day in `streak_alerts`; a send failure marks the day as alerted anyway, and a downtime window longer than ten minutes skips that day entirely.

Reading Insights (`I-02`, `I-15`): the `📊 بینش مطالعه` menu shows the current/longest streak and freeze balance and offers a weekly card, a heatmap, a Wrapped screen, and an opt-out toggle. The weekly card is rendered to a 1080×1080 PNG in `services/images/` (Persian shaping plus the bundled Vazirmatn font) and sent as a photo; `services/insights.py` keeps an in-process LRU image cache (500 entries, 3600-second TTL) and an in-process production limiter of 10 cards per user per day and 2 per user per minute. Manually requested cards bypass the image cache so they always show fresh readings, but they still consume the limiter; generation runs in `asyncio.to_thread`, and a failure or a rejected limit returns a Persian fallback message rather than an exception. Manual week requests accept only Saturdays inside a 365-day lookback. The heatmap and Wrapped screens are not implemented and their buttons only announce that. The automatic weekly prompt is driven by `services/scheduler.py` (30-second loop): it runs only inside the UTC window that can cover Saturday 09:00–15:00 in any timezone (Friday 19:00 to Sunday 03:00 UTC), targets the Saturday that just ended, loads users with neither `broadcast_unavailable` nor `weekly_summary_opt_out`, re-checks the local Saturday 09:00–15:00 window per user, sends at most three attempts with `next_attempt_at` backoff, commits per user so a restart cannot double-send, and increments `insight_usage_days.prompts_sent` for the UTC date of the send.

## Commands and Bot Interface

Home در گفت‌وگوی خصوصی، وضعیت امروز و حداکثر سه کتابی را که واقعاً برایشان صفحه ثبت شده نشان می‌دهد؛ هر کتاب میان‌بر مستقیم ثبت صفحه دارد. اگر کتاب شروع‌شده‌ای نباشد، راه ورود به قفسه دیده می‌شود؛ اگر کتاب‌های بیشتری باشند، لینک همهٔ کتاب‌ها نمایش داده می‌شود. ثبت صفحه بعد از ثبت مطالعهٔ روزانه هم در دسترس می‌ماند. عنوان کتاب در Home گروهی query یا نمایش داده نمی‌شود.

`bot.py` keeps `/start` (and `/admin` for admins) registered as handlers but clears the Telegram command menu (`set_my_commands([])`) so the Mini App link can occupy the menu button; the reply keyboard is the primary navigation. The primary keyboard focuses on core daily actions—**ثبت مطالعه، کتاب‌های من، پیدا کردن کتاب**—with **خانه** and **بیشتر** in the final row. Secondary destinations such as Insights stay in **بیشتر**, avoiding duplicate entry points. Admin command scopes are cleared along with the public menu; ticket management is available only through the admin menu button. The primary Persian reply keyboard is intent-based: its first row has **ثبت مطالعه** and **کتاب‌های من**, its second row has **پیدا کردن کتاب**, and its final row has **خانه** and **بیشتر**. Primary text labels and legacy aliases are handled by the same existing feature flows. **بیشتر** uses paired secondary destinations for Profile, Study Buddy, Mesbak, Weekly Summary, Insights, Leaderboard, Support, project support, and the admin entry for allowlisted admins. Profile opens a reply-keyboard submenu; profile settings contain Reminders and Timezone. Mesbak opens its own reply-keyboard submenu with Today, Mesbak Buddies, Reports, Settings, Challenges, League, Back, and Home. Back returns to More rather than bypassing navigation. Settings and time-selection screens return to Settings, and the Today screen offers both Back to Mesbak and Home. Reports opens 7-day/30-day choices; Settings contains Daily Goal, Reminder Times, Exit Mesbak, Back to Mesbak, and Home. Exit from either the reply keyboard or the inline settings callback disables Mesbak and restores the primary reply keyboard. Each submenu has a Home action. Home's inline keyboard focuses on the next useful action: while today's reading is incomplete it shows the primary success-style reading button, and after recording today it switches to library and insights actions while avoiding duplicate registration. Contextual flows continue to use inline keyboards. Existing library, Insights, More, and reading labels remain accepted for compatibility. Callback buttons use Telegram's success, danger, and primary styles; URL buttons omit `style` and use the Telegram client's default link appearance. Admin entry points are checked against `ADMIN_TELEGRAM_IDS` in handlers, independently of menu visibility.

`/start` retains the optional onboarding, returning-reader welcome, and study-buddy invite flow. Its first-run screen has a direct button to the independent Mesbak section. Buddy invitations use one-time `mesbakbuddy_<token>` deep links. Users can also open the section through `/mesbak` or the reply keyboard without completing reading onboarding.

Callback payloads implemented in handlers/keyboards:

| Payload | Behavior |
| --- | --- |
| `onb:<HHMM>` | Onboarding: add the chosen preset reminder and mark the intro complete (validated against `PRESET_TIMES`) |
| `onb:skip` | Onboarding: skip the first reminder and mark the intro complete |
| `home` | Clear FSM state and render home |
| `check_join` | Recheck required channel membership |
| `read` | Record today's reading idempotently; after a new reading, offer an optional nudge only when an eligible buddy has not read today |
| `weekly` | Show seven-day summary |
| `insights` | Open the reading-insights menu (streak, longest streak, freeze balance and the card buttons) |
| `insights:weekly` | Render this week's card as a photo |
| `insights:weekly:<YYYY-MM-DD>` | Render a past week's card; the date must be a Saturday, must not be in the future, and must be within the 365-day lookback, otherwise an alert explains the limit and no image is generated |
| `insights:weekly:toggle` | Toggle the automatic Saturday weekly-summary prompt (`users.weekly_summary_opt_out`) |
| `insights:heatmap` / `insights:wrapped` | Legacy callbacks show an unavailable notice; these planned screens are not offered in the active Insights menu |
| `books` / `books:p:<page>` | Open or paginate the current user's non-archived personal books |
| `books:archive` / `books:archive:p:<page>` | View and paginate the current user's archived books |
| `catalog:search` / `catalog:p:<offset>` | Search the main-channel book catalog privately and paginate results |
| `catalog:open:<message_id>` / `catalog:back` | Show a catalog result or return to the last search |
| `catalog:add:<message_id>` / `catalog:download:<message_id>` | Add a result to the personal library or copy its channel post to the user |
| `book:add` / `book:author_skip` | Start manual book creation or skip its optional author |
| `book:open:<id>` | Show an owned book's page progress |
| `book:note:<id>` / `book:note:edit:<id>` / `book:note:clear:<id>` | View, edit, or clear the current user's private note for an owned book |
| `book:log:<id>` | Request pages read for an owned active book |
| `book:set_pages:<id>` | Set the page count of an active catalog book that was added without one |
| `book:archive:<id>` / `book:archive_go:<id>` | Confirm and archive an owned book without deleting its history |
| `book:restore:<id>` | Restore an owned archived book to its previous inferred status |
| `support:ticket` | Start a private support message; the bot forwards it to configured admins |
| `support:category:<slug>` | Pick a category and open or continue the user's open ticket; the saved ticket category and number remain authoritative |
| `support:continue:<ticket_id>` | Continue an open ticket; an old button on a non-open ticket is replaced with an explicit reopen action |
| `support:reply:<ticket_id>` | Admin-only reply flow for an open ticket |
| `support:block:<ticket_id>` | Admin-only toggle to block/unblock that ticket's user |
| `support:close:<ticket_id>` | Ask for close confirmation (admin-only) |
| `support:close_confirm:<ticket_id>` / `support:close_cancel:<ticket_id>` | Confirm closing or cancel the close flow (admin-only); confirmation prompts for an optional final text/media comment |
| `support:close_skip:<ticket_id>` | Close after confirmation without a final comment (admin-only); the categorized notice replies to the first user request |
| `support:reopen:<ticket_id>` | Reopen a ticket (`status=open`, admin or ticket owner) |
| `support:admin:tickets[:<open|resolved|closed|all>:<page>]` | Open/filter/page through the admin ticket queue (admin-only) |
| `support:admin:ticket:<ticket_id>[:<filter>:<page>]` | Show ticket detail and return to the originating queue page (admin-only) |
| `support:admin:history:<ticket_id>:<filter>:<ticket_page>:<history_page>` | Replay five referenced user/admin messages from oldest to newest (admin-only) |
| `rem` | Open reminder management |
| `rem_add:<HHMM>` | Add one of the configured preset times |
| `rem_del:<id>` | Delete the current user's reminder |
| `rem_custom` | Request a custom reminder time |
| `tz` | Show timezone choices |
| `tz_set:<index>` | Set one of the configured timezone choices |
| `leaderboard:toggle` | Toggle the user's public leaderboard presence |
| `leaderboard` | Show the top 25 current reading streaks (display names only) |
| `mesbak:open` | Open the optional independent Mesbak section |
| `mesbak:join:<goal>` | Join with a daily goal from 1 to 5 and default reminder times |
| `mesbak:exit` | Leave the section, stop reminders and future cohort delivery, close social opt-ins, and restore the primary reply keyboard |
| `mesbak:done:<YYYYMMDD>:<slot>` | Record one dated occurrence; stale-day and duplicate callbacks are rejected |
| `mesbak:goal:<goal>` | Schedule a new daily goal for the next local day |
| `mesbak:time:<slot>` / `mesbak:settime:<slot>:<HHMM>` | View or change one occurrence reminder |
| `mesbak:weekly` / `mesbak:monthly` | Show 7-day or 30-day completion and streak reports |
| `mesbak:challenge:start:<7|30>` | Start one personal consecutive-day challenge |
| `mesbak:league` / `mesbak:league:toggle` | View the top 25 members or opt in/out of the Mesbak-only weekly league |
| `mesbak:buddy:invite` / `mesbak:buddy:open:<id>` / `mesbak:buddy:nudge:all` / `mesbak:buddy:nudge:<id>` / `mesbak:buddy:end:<id>` | Invite, open one buddy's screen, nudge all incomplete buddies, nudge, or end a separate Mesbak buddy pair |
| `mesbak:buddy:random:join` / `mesbak:buddy:random:leave` | Join or leave the anonymous FIFO Mesbak matching queue; users may hold several buddies at once, and matching never pairs two users who already have an active pair |
| `account_del:start` | Start the account-deletion wizard from the profile |
| `account_del:why` | Show the deletion-reason choices |
| `account_del:reason:<index>` | Record a reason (validated against `DELETE_REASONS`) and ask for the typed confirmation word |
| `account_del:go` | Final confirmation: delete the account and all of its data only after the typed confirmation state has been reached; replayed callbacks are rejected |
| `account_del:cancel` | Cancel the deletion flow at any step and return to the profile |
| `account_restore` | Explicit re-registration: clear the deletion tombstone and start fresh |
| `buddy:invite` | Create a seven-day, one-time link for a known friend; neither user may be in the anonymous queue when pairing |
| `buddy:join` | Join the study-buddy FIFO queue and match with the oldest waiting user inside a locked transaction |
| `buddy:leave` | Leave the buddy queue |
| `buddy:list` | Return to the list of the user's active study buddies |
| `buddy:open:<pair_id>` | Open a pair owned by the current user |
| `buddy:nudge:all` | Nudge all active buddies who have not read today and have not already been nudged today; show sent/skipped counts |
| `buddy:nudge:dismiss` | Dismiss the optional post-reading nudge prompt |
| `buddy:nudge:<pair_id>` | Send that buddy a nudge; capped at one per pair per local day |
| `buddy:end:<pair_id>` | End that pair; other buddy relationships remain active |
| `admin:stats` | Show admin analytics; server-side admin check required |
| `admin:broadcast` | Start a text or media campaign draft; server-side admin check required |
| `broadcast:audience:<all|mesbak>` | Select all reachable users or active Mesbak members for a campaign |
| `admin:backup` | Open the backup menu (latest backup, on-demand backup, restore); server-side admin check required |
| `admin:backup_now` | Run an on-demand `pg_dump` through `services/backup.py`; server-side admin check required |
| `admin:backup_restore` | List local backup files; server-side admin check required |
| `admin:restore_ask:<index>` | Show the destructive-restore warning for the listed backup (index into the current `list_backups` order, never free text) |
| `admin:restore_ready:<index>` | Ask for the typed confirmation word and arm the restore FSM state |
| `broadcast:start:<id>` | Confirm an owned campaign |
| `broadcast:status:<id>` | Show counts for an owned campaign |
| `broadcast:cancel:<id>` | Cancel an owned campaign |

FSM states include `handlers.books.AddBook.waiting_for_title/waiting_for_author/waiting_for_total_pages`, `handlers.books.LogPages.waiting_for_pages`, `handlers.books.SetBookPages.waiting_for_total_pages`, `handlers.books.EditBookNote.waiting_for_note`, `handlers.catalog.SearchCatalog.waiting_for_query`, `handlers.reminders.AddTime.waiting`, `handlers.profile.SupportClose.waiting_for_comment`, the Mesbak reminder-time state, `handlers.admin.NewBroadcast.waiting_for_content/waiting_for_link`, `handlers.admin.BackupRestore.waiting_for_confirm`, and `handlers.account.DeleteAccount.waiting_word/waiting_confirm`; FSM storage remains in-memory. A restart discards an unfinished book form without persisting partial data. The existing onboarding flow remains stateless callback-driven and needs no FSM state. Arbitrary reminder times are parsed as 24-hour `HH[:MM]` with Persian or Arabic digits accepted.

Personal-library menus, forms, and personal-book callbacks are private-chat only. The shelf paginates at eight books per page and summarizes total, reading, finished, planned, unstarted, and archived counts; a book counts as reading in that summary only after at least one page is logged. Up to five started-book titles are shown. Archived books remain available from the paginated archive shelf; restore returns finished books to `finished`, catalog-planned books with no page count to `planned`, and other books to `reading`, preserving page logs and `archived_at` history. Each book may have one private, owner-only note up to 3,500 characters; note text is HTML-escaped and excluded from admin analytics. There is no cap on a user's total or active books. Catalog Inline Mode is a separate group-capable sharing flow and always returns an Article linking to the channel post, never the file itself. Catalog text search uses Meilisearch and remains separate from the personal shelf. Existing menu buttons and commands take precedence over book inputs; navigating to another screen discards the pending book form, including its selected book ID. Unknown slash commands are not accepted as book titles or authors. Per-user/chat FSM event isolation ensures a concurrent or replayed final form message cannot create a second book after successful submission; a restart loses the form rather than resubmitting it. This is a single-process FSM guarantee, not durable deduplication for arbitrary future clients.

Support messages use the configured `ADMIN_TELEGRAM_IDS` allowlist. Each category selection creates a new ticket with its own number; the bot explicitly says subsequent messages stay in that thread, while the ticket's reply button resumes that specific ticket. Ticket numbers are rendered with Persian digits (for example `#۸`); Telegram user IDs remain separately labeled and copyable, and `@username` is shown when available. No phone number is requested or stored. For each user message, admins first receive a ticket header with reply/status controls, then the copied user message appears as a reply under that header. The reply button carries the original user's message ID, so the admin's response is sent back as a Telegram reply to that exact user message. Admins can open a paginated history from ticket details; it replays messages from Telegram using stored chat/message references and never stores message bodies, captions, file IDs, or media. Messages sent before revision `0031` have no reference and cannot be replayed. Admin replies may contain text or media and return to the same ticket. Successful sends clear the temporary reply state and remove the obsolete cancel button from the prompt. The admin queue is available only from the admin menu, defaults to open tickets, and provides status filters, counts and eight-item pages sorted by recent activity. The selected filter appears in the queue header so Telegram refreshes the list and buttons. Closing requires confirmation, updates admin controls, and notifies the owner with the Persian ticket number, category and reopen button. Resolved/closed tickets expose reopening rather than a stale reply action. PostgreSQL stores ticket status, category, close timestamp, message actor/kind/time, and nullable source message IDs; account deletion cascades ticket metadata and blocks. Tickets with no activity for seven days are automatically moved to `resolved`, logged as a `status_change` event and notified after the database commit with ticket number and category. Replies require the bot to be able to message that user.

The channel catalog is a PostgreSQL metadata mirror plus a derived Meilisearch index. The SQLite source is opened read-only in a worker thread and scanned in short batches once daily at the configured UTC hour; the bot does not sync on startup. Only valid main-channel rows are mirrored. Filename/caption-derived documents are hashed so unchanged rows do not generate PostgreSQL or Meilisearch writes; source removals and edits are reconciled. PostgreSQL commits each mirror change and a deduplicated `book_catalog_index_outbox` operation atomically, then Meilisearch task completion is awaited before the outbox row is acknowledged. `raw_data`, file contents, and other source channels are excluded. Search reads Meilisearch; PostgreSQL remains the source for result details, private actions, and `user_books.catalog_message_id`. Run `python -m BOOKzMA.reindex_catalog` manually for initial indexing or recovery; it uses 10K-document batches and validates counts without blocking app startup. `/setinline` must be enabled in BotFather. Inline always returns Article links to the original post, never cached documents. Private result delivery remains `copyMessage` and does not download/re-upload the file.

Catalog queries require at least two characters; generic one-word queries are allowed. Private search shows six numbered results per page with a compact caption snippet and MIME/size metadata; each Persian-numbered button maps to the matching result. Inline shows 20 and uses a bounded numeric offset. The PostgreSQL `search_text`/GIN vector remains as legacy rollback data but is not used by the search handlers.

Catalog books are added to the user's `user_books` with `total_pages = NULL`. The user may set the page count later using `book:set_pages:<id>`; page logging is rejected until then. Manual book creation still asks for the page count during its existing form. A unique `(user_id, catalog_message_id)` constraint makes repeated catalog additions idempotent.

Account deletion (`N-04`) is a four-step wizard started from the profile: a warning screen, a deletion-reason choice, a typed confirmation word (`حذف`), and a final button. Deletion removes the `users` row (cascading to all related tables) and inserts a `deleted_accounts` tombstone in the same transaction. The membership middleware intercepts tombstoned users before handlers run — they get a neutral start prompt (no mention of a previous account) and no activity or start is recorded for them; the `account_restore` callback clears the tombstone. The API exposes the same behavior through `DELETE /api/v1/me`, and authenticated requests for tombstoned users return 401 until they re-register via the bot.

Database backup and restore (`N-05`, decision D-09): the admin panel's backup section runs `pg_dump -Fc` over TCP to the database from inside the bot container (the image installs `postgresql-client`) into `BACKUP_DIR` (`/backups` in Compose, bind-mounted from `BOOKZMA_BACKUP_DIR` on the host), keeping only `BACKUP_KEEP_LOCAL` (default 1) newest dumps named `bookzma-YYYY-MM-DD-HHMMSS.dump`. Restore is destructive: warning screen, typed confirmation word (`بازیابی`), then `pg_restore --clean --no-owner --no-acl` against the current database; a restart (`docker compose restart bot`) is recommended afterwards and stated in the completion message. Restore file names are validated against the backup-name pattern (no path traversal) and can only be selected by index from the real file listing. All backup callbacks re-check the admin allowlist server-side. Daily scheduling and Google Drive upload are host-side (`scripts/backup.py`); see [docs/BACKUP.md](docs/BACKUP.md) for the runbook.

## HTTP API

The existing FastAPI app is in `api.py`; the container runs it through Uvicorn. Authentication validates Telegram Web App `initData`, then returns an HS256 bearer token derived from the bot token with a one-hour lifetime. Protected routes identify users from that token.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Process-level status response |
| `POST /api/v1/auth/telegram` | Exchange signed Telegram `initData` for a bearer token |
| `GET /api/v1/me` | Read/create the authenticated user profile |
| `PUT /api/v1/me/timezone` | Update timezone |
| `DELETE /api/v1/me` | Delete the authenticated account and all of its data; later requests return 401 |
| `GET /api/v1/me/export` | Stream the authenticated user's data as CSV (profile, reading log, reminders, freezes, badges, Mesbak entries and page logs); user-controlled text is neutralized against CSV formula injection |
| `GET /api/v1/me/weekly-summary` | Read the seven-day summary |
| `POST /api/v1/me/read` | Record today's reading |
| `GET /api/v1/me/reminders` | List the authenticated user's reminders |
| `POST /api/v1/me/reminders` | Add a reminder; returns conflict for duplicate/limit |
| `DELETE /api/v1/me/reminders/{reminder_id}` | Delete the authenticated user's reminder |

`WEB_ORIGINS` is a comma-separated CORS allowlist; CORS middleware is only installed when it contains an origin. `/docs` is FastAPI's interactive schema UI. The health route does not check database or Telegram health. The API routes do not use the bot's channel-membership middleware.

## Data and Limits

| Table | Current shape and invariant |
| --- | --- |
| `users` | Telegram ID primary key; optional display name/username; timezone defaults to `Asia/Tehran`; first-start and onboarding-completion timestamps; comeback state (`broken_streak_days`, `comeback_bonus_days`, `comeback_base_day`); leaderboard opt-out and permanent broadcast-unavailable flags; `weekly_summary_opt_out` opts out of the automatic Saturday prompt; `first_read_date` is reserved for Wrapped/heatmap and is not written yet |
| `reading_logs` | `(user_id, day)` composite primary key; user foreign key cascades on delete |
| `user_books` | User-owned books with title, optional author, optional private note (up to 3,500 characters), optional total pages (1–100,000 when set), optional source `catalog_message_id`, `reading`/`finished`/`archived` status, page-count-set and lifecycle timestamps; no per-user book-count cap; a unique `(user_id, catalog_message_id)` prevents duplicate
