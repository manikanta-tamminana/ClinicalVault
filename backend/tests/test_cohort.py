from datetime import date

from clinicalvault.domain.cohort import age_on, released_count


def test_exact_birthday_age():
    assert age_on(date(2000, 2, 29), date(2018, 2, 28)) == 17
    assert age_on(date(2000, 2, 29), date(2018, 3, 1)) == 18


def test_suppression_is_generic():
    assert released_count(0) == released_count(1) == released_count(9)
    assert "count" not in released_count(9)
    assert released_count(10)["count"] == 10
