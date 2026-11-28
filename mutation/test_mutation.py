# ai-disclosure: assisted by AI during Lab 5 implementation and verification
from datetime import datetime, timedelta
import pytest
import slaclock


def test_priority_of_matrix_and_vip():
    assert slaclock.priority_of(1, 1) == "P1"
    assert slaclock.priority_of(1, 2) == "P2"
    assert slaclock.priority_of(2, 1) == "P2"
    assert slaclock.priority_of(1, 3) == "P3"
    assert slaclock.priority_of(2, 2) == "P3"
    assert slaclock.priority_of(3, 1) == "P3"
    assert slaclock.priority_of(2, 3) == "P4"
    assert slaclock.priority_of(3, 2) == "P4"
    assert slaclock.priority_of(3, 3) == "P4"

    assert slaclock.priority_of(3, 3, vip=True) == "P2"
    assert slaclock.priority_of(3, 1, vip=True) == "P2"
    assert slaclock.priority_of(1, 1, vip=True) == "P1"

    for bad in (0, 4, 2.0, True, "1"):
        with pytest.raises(ValueError):
            slaclock.priority_of(bad, 1)
        with pytest.raises(ValueError):
            slaclock.priority_of(1, bad)


def test_targets_exact_lookup():
    assert slaclock.targets("P1") == (15, 240)
    assert slaclock.targets("P2") == (60, 480)
    assert slaclock.targets("P3") == (240, 1440)
    assert slaclock.targets("P4") == (480, 4320)

    for invalid in ("p1", " P1", "P5", "", "1"):
        with pytest.raises(ValueError):
            slaclock.targets(invalid)


def test_sla_state_boundaries():
    assert slaclock.sla_state(0, 15) == "ok"
    assert slaclock.sla_state(11, 15) == "ok"
    assert slaclock.sla_state(12, 15) == "warning"
    assert slaclock.sla_state(15, 15) == "warning"
    assert slaclock.sla_state(16, 15) == "breached"

    with pytest.raises(ValueError):
        slaclock.sla_state(-1, 15)
    with pytest.raises(ValueError):
        slaclock.sla_state(5, 0)
    with pytest.raises(ValueError):
        slaclock.sla_state(5, -10)


def test_business_time_and_intervals():
    # 2026-11-23 is Monday, 2026-11-28 is Saturday
    mon_before = datetime(2026, 11, 23, 7, 59, 59)
    mon_open = datetime(2026, 11, 23, 8, 0, 45)
    mon_pre_close = datetime(2026, 11, 23, 15, 59, 30)
    mon_close = datetime(2026, 11, 23, 16, 0, 0)
    sat_mid = datetime(2026, 11, 28, 10, 0, 0)

    assert slaclock.is_business_time(mon_before) is False
    assert slaclock.is_business_time(mon_open) is True
    assert slaclock.is_business_time(mon_pre_close) is True
    assert slaclock.is_business_time(mon_close) is False
    assert slaclock.is_business_time(sat_mid) is False

    assert slaclock.add_business_minutes(mon_open, 0) == datetime(2026, 11, 23, 8, 0)
    assert slaclock.add_business_minutes(mon_before, 0) == datetime(2026, 11, 23, 8, 0)
    assert slaclock.add_business_minutes(mon_close, 0) == datetime(2026, 11, 24, 8, 0)
    assert slaclock.add_business_minutes(mon_open, 480) == datetime(2026, 11, 23, 16, 0)
    assert slaclock.add_business_minutes(mon_open, 481) == datetime(2026, 11, 24, 8, 1)

    fri_afternoon = datetime(2026, 11, 27, 14, 0)
    due = slaclock.add_business_minutes(fri_afternoon, 240)
    assert due == datetime(2026, 11, 30, 10, 0)
    assert slaclock.business_minutes_between(fri_afternoon, due) == 240
    assert slaclock.business_minutes_between(fri_afternoon, fri_afternoon) == 0

    with pytest.raises(ValueError):
        slaclock.add_business_minutes(mon_open, -1)
    with pytest.raises(ValueError):
        slaclock.business_minutes_between(mon_open, mon_before)
    with pytest.raises(ValueError):
        slaclock.add_business_minutes(mon_open, (slaclock.MAX_DAYS + 2) * 480)


def test_escalation_tier_and_parse_duration():
    assert slaclock.escalation_tier("P4", False, 0) == 0
    assert slaclock.escalation_tier("P3", False, 1) == 0
    assert slaclock.escalation_tier("P3", False, 2) == 1
    assert slaclock.escalation_tier("P2", False, 0) == 1
    assert slaclock.escalation_tier("P2", True, 0) == 2
    assert slaclock.escalation_tier("P1", True, 0) == 3
    assert slaclock.escalation_tier("P1", True, 5) == 3

    with pytest.raises(ValueError):
        slaclock.escalation_tier("P5", False, 0)
    with pytest.raises(ValueError):
        slaclock.escalation_tier("P1", False, -1)

    assert slaclock.parse_duration("90m") == 90
    assert slaclock.parse_duration("4h") == 240
    assert slaclock.parse_duration("1h30m") == 90
    assert slaclock.parse_duration("2d") == 2880
    assert slaclock.parse_duration("1d4h") == 1680
    assert slaclock.parse_duration("1d0h5m") == 1445
    assert slaclock.parse_duration("  1h59m  ") == 119
    assert slaclock.parse_duration("60m") == 60
    assert slaclock.parse_duration("0h60m") == 60

    for bad_dur in ("", "0m", "1.5h", "30m1h", "-5m", "1 h", "1h60m", "1d60m"):
        with pytest.raises(ValueError):
            slaclock.parse_duration(bad_dur)