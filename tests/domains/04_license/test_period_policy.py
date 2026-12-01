from datetime import date
from importlib import import_module


def test_matching_excludes_calendar_valid_but_unreasonable_periods():
    modeling=import_module('src.domains.04_license.modeling')
    assert modeling.eligible_period(date(2024,1,1),date(2025,1,1))
    assert not modeling.eligible_period(date(2024,1,1),date(9999,1,1))
    assert not modeling.eligible_period(date(206,1,1),date(2024,1,1))
    assert not modeling.eligible_period(date(2025,1,1),date(2024,1,1))
