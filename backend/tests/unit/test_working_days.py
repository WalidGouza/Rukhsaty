from datetime import date

import pytest

from app.modules.leave.service import InvalidDates, count_working_days

SAT_SUN = frozenset({6, 7})


def days(start, end, *, start_half=False, end_half=False, rest=SAT_SUN, holidays=()):
    return count_working_days(
        start, end, start_half=start_half, end_half=end_half, rest_days=rest, holidays=set(holidays)
    )


def test_br_leave_01_counts_working_days_only():
    # Monday 4 March 2030 to Sunday 17 March 2030: two working weeks
    assert days(date(2030, 3, 4), date(2030, 3, 17)) == 10


def test_br_leave_01_public_holidays_are_not_counted():
    assert days(date(2030, 3, 4), date(2030, 3, 8), holidays=[date(2030, 3, 6)]) == 4


def test_br_leave_01_rest_days_come_from_the_organization():
    # Sunday-only rest: Saturday counts
    assert days(date(2030, 3, 4), date(2030, 3, 10), rest=frozenset({7})) == 6


def test_br_leave_02_half_days_at_start_and_end():
    assert days(date(2030, 3, 4), date(2030, 3, 8), start_half=True) == 4.5
    assert days(date(2030, 3, 4), date(2030, 3, 8), start_half=True, end_half=True) == 4
    assert days(date(2030, 3, 4), date(2030, 3, 4), end_half=True) == 0.5


def test_br_leave_02_half_day_on_a_rest_day_takes_nothing_off():
    # Ends at noon on Saturday: Saturday never counted
    assert days(date(2030, 3, 4), date(2030, 3, 9), end_half=True) == 5


@pytest.mark.parametrize(
    ("start", "end", "start_half", "end_half"),
    [
        (date(2030, 3, 8), date(2030, 3, 4), False, False),  # ends before it starts
        (date(2030, 3, 4), date(2030, 3, 4), True, True),  # afternoon to noon, same day
        (date(2030, 1, 1), date(2031, 6, 1), False, False),  # longer than a year
    ],
)
def test_invalid_dates_are_refused(start, end, start_half, end_half):
    with pytest.raises(InvalidDates):
        days(start, end, start_half=start_half, end_half=end_half)
