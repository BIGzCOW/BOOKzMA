from datetime import date, timedelta

from BOOKzMA.services.streak import compute_streak, longest_streak, week_strip, weekly_summary
from BOOKzMA.services.streak_freezes import missed_day_to_protect, should_earn_freeze

TODAY = date(2026, 10, 21)


def ago(n):
    return TODAY - timedelta(days=n)


def test_empty():
    assert compute_streak([], TODAY) == 0


def test_today_and_before():
    assert compute_streak([ago(0), ago(1), ago(2)], TODAY) == 3


def test_only_yesterday_keeps_streak():
    assert compute_streak([ago(1), ago(2)], TODAY) == 2


def test_missed_a_day_resets():
    assert compute_streak([ago(2), ago(3)], TODAY) == 0


def test_freeze_bridges_one_missed_day():
    assert compute_streak([ago(0), ago(2)], TODAY, [ago(1)]) == 3


def test_freeze_does_not_bridge_multiple_missed_days():
    assert compute_streak([ago(0), ago(3)], TODAY, [ago(2)]) == 1


def test_gap_stops_the_count():
    assert compute_streak([ago(0), ago(1), ago(3), ago(4)], TODAY) == 2


def test_duplicates_ignored():
    assert compute_streak([ago(0), ago(0), ago(1)], TODAY) == 2


def test_longest():
    assert longest_streak([]) == 0
    assert longest_streak([ago(0), ago(1), ago(5), ago(6), ago(7), ago(8)]) == 4
    assert longest_streak([ago(0), ago(2)], [ago(1)]) == 3


def test_week_strip():
    assert week_strip([ago(0), ago(1)], TODAY) == "▫️ ▫️ ▫️ ▫️ ▫️ ✅ ✅"
    assert week_strip([ago(1)], TODAY) == "▫️ ▫️ ▫️ ▫️ ▫️ ✅ 🟡"
    assert week_strip([ago(0)], TODAY, [ago(1)]) == "▫️ ▫️ ▫️ ▫️ ▫️ 🛡️ ✅"


def test_weekly_summary_counts_only_the_last_seven_days():
    # TODAY = 2026-10-21 (Wednesday), Saturday-start week: 2026-10-17 (Sat) to 2026-10-23 (Fri)
    # ago(0)=2026-10-21 (Wed), ago(2)=2026-10-19 (Mon), ago(6)=2026-10-15 (Sat), ago(7)=2026-10-14 (Fri)
    # Only ago(0), ago(2) fall within the week (ago(6)=10-15 is before week start 10-17; ago(7) is before)
    summary = weekly_summary([ago(0), ago(2), ago(6), ago(7)], TODAY)

    # Week starts on Saturday 2026-10-17
    week_start = date(2026, 10, 17)
    week_end = date(2026, 10, 23)
    assert summary["start"] == week_start
    assert summary["end"] == week_end
    assert summary["days_read"] == 2  # ago(0), ago(2)
    assert summary["streak"] == 1
    assert len(summary["days"]) == 7


def test_weekly_summary_keeps_freeze_out_of_read_count():
    # TODAY = 2026-10-21 (Wednesday), Saturday-start week: 2026-10-17 (Sat) to 2026-10-23 (Fri)
    # ago(0)=2026-10-21 (Wed), ago(1)=2026-10-20 (Tue), ago(2)=2026-10-19 (Mon)
    summary = weekly_summary([ago(0), ago(2)], TODAY, [ago(1)])

    week_start = date(2026, 10, 17)
    week_end = date(2026, 10, 23)
    assert summary["start"] == week_start
    assert summary["end"] == week_end
    assert summary["days_read"] == 2
    assert summary["streak"] == 3
    # Day index 5 in the week (0=Sat, 5=Thu) should be ago(1) which is Tue 2026-10-20
    # Wait, let me check: week_days = [Sat, Sun, Mon, Tue, Wed, Thu, Fri]
    # index 0: 10-17 (Sat), 1: 10-18 (Sun), 2: 10-19 (Mon), 3: 10-20 (Tue), 4: 10-21 (Wed), 5: 10-22 (Thu), 6: 10-23 (Fri)
    # ago(1) = 2026-10-20 (Tue) = index 3
    assert summary["days"][3] == {"date": ago(1), "read": False, "frozen": True}


def test_freeze_protects_only_one_missed_day_after_reading_resumes():
    assert missed_day_to_protect([ago(0), ago(2)], TODAY) == ago(1)
    assert missed_day_to_protect([ago(0), ago(3)], TODAY) is None
    assert missed_day_to_protect([ago(2)], TODAY) is None


def test_freeze_reward_requires_seven_real_reads_and_room_in_inventory():
    assert should_earn_freeze(7, 0)
    assert should_earn_freeze(14, 1)
    assert not should_earn_freeze(6, 0)
    assert should_earn_freeze(7, 2)
    assert not should_earn_freeze(7, 3)
