import pytest

from apps.programmes import rules


@pytest.mark.parametrize(
    "muac,oedema,age,expected",
    [
        (110, False, 12, ("SAM", "OTP")),
        (130, True, 12, ("SAM", "OTP")),
        (115, False, 12, ("MAM", "TSFP")),
        (124, False, 30, ("MAM", "TSFP")),
        (125, False, 30, ("NORMAL", None)),
        (100, False, 3, ("NORMAL", None)),
        (100, False, 60, ("NORMAL", None)),
    ],
)
def test_classify_child(muac, oedema, age, expected):
    a = rules.classify_child(muac, oedema, age)
    assert (a.status, a.programme) == expected


def test_classify_pbwg():
    assert rules.classify_pbwg(229).programme == "TSFP"
    assert rules.classify_pbwg(230).programme is None


@pytest.mark.parametrize("weight,sachets", [(3.5, 11), (4.0, 14), (6.0, 18), (12.5, 35)])
def test_rutf_table(weight, sachets):
    assert rules.rutf_sachets_per_week(weight) == sachets


def test_rutf_refers_very_low_weight():
    with pytest.raises(ValueError, match="inpatient"):
        rules.rutf_sachets_per_week(3.2)


def test_ration_for():
    assert rules.ration_for("OTP", 7, 6.0) == 18
    assert rules.ration_for("OTP", 14, 6.0) == 36
    assert rules.ration_for("TSFP", 14) == 14
    with pytest.raises(ValueError):
        rules.ration_for("OTP", 7)
    with pytest.raises(ValueError):
        rules.ration_for("XYZ", 7)


def test_discharge_outcome():
    assert rules.discharge_outcome("OTP", "child", [110, 126, 127], False, 4) == "cured"
    assert rules.discharge_outcome("OTP", "child", [110, 126, 127], True, 4) is None
    assert rules.discharge_outcome("TSFP", "child", [118, 120], False, 16) == "non_response"
    assert rules.discharge_outcome("TSFP", "pbwg", [231, 232], False, 4) == "cured"
    assert rules.discharge_outcome("OTP", "child", [], False, 4) is None
