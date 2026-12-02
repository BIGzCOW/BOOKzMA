# Social Reading Requirements Traceability

| Requirement | Spec | Implementation | Migration | Tests | Status |
|---|---|---|---|---|---|
| Private social defaults | social-reading MVP | `ReadingPrivacySettings`, social profile keyboard | 0029 | unit + PostgreSQL tests passed | TESTED |
| Activity visibility consent | social-reading MVP | `show_activity` repository, setting callback, reader rendering | 0029 | unit + PostgreSQL projection test passed | TESTED |
| Opt-in same-book discovery | social-reading MVP | `same_book_readers`, `count_same_book_readers` | 0029 | PostgreSQL projection/privacy test passed | TESTED |
| Reader Profile and title sharing | social-reading MVP | `reader_profile_for_book`, title visibility toggles, same-book profile callback | 0029 | dispatcher, PostgreSQL consent/block, and 541-test full suite passed | TESTED |
| Social notes with page boundary | social-reading MVP | book notes entry, FSM input, `create_reading_note`, visibility and spoiler handlers | 0029 | unit, dispatcher, and PostgreSQL tests passed | TESTED |
| Bidirectional blocks | social-reading MVP | `SocialBlock`, block/unblock callbacks and query exclusions | 0029 | unit + PostgreSQL test passed | TESTED |
| Moderation reports | social-reading MVP | `SocialReport`, admin queue/detail, validated targets/reasons, duplicate detection, review/dismiss/hide | 0029 | handler + PostgreSQL tests passed | TESTED |
| Account deletion cascade | account deletion spec | FKs with ON DELETE CASCADE | 0029 | PostgreSQL account deletion suite passed | TESTED |
| Public Book Hub/discussions | roadmap C-10/C-16 | not yet implemented beyond book detail | none | none | PLANNED |
| Book Clubs | roadmap C-10 | not yet implemented | none | none | DEFERRED |
| Silent sessions | roadmap C-11 | not yet implemented | none | none | DEFERRED |
