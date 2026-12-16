import pytest

from app.awards.formats import fmt_hours, fmt_int, fmt_kg, fmt_pct


@pytest.mark.parametrize(
    ("value", "shown"),
    [(504.0, "504"), (0.0, "0"), (1234.0, "1234")],
)
def test_integers_are_plain(value, shown):
    assert fmt_int(value) == shown


@pytest.mark.parametrize(
    ("value", "shown"),
    [
        (109.2, "109,2 kg"),
        (109.25, "109,3 kg"),
        (4.0, "4,0 kg"),
        (0.04, "0,0 kg"),
        (1090.26, "1090,3 kg"),
    ],
)
def test_kg_has_one_decimal_with_a_comma(value, shown):
    assert fmt_kg(value) == shown


@pytest.mark.parametrize(
    ("value", "shown"),
    [(71.0, "71%"), (70.5, "71%"), (62.5, "63%"), (22.9999, "23%"), (100.0, "100%")],
)
def test_percent_is_a_whole_number_rounded_half_up(value, shown):
    assert fmt_pct(value) == shown


@pytest.mark.parametrize(
    ("value", "shown"),
    [(3.4, "±3,4h"), (0.0, "±0,0h"), (4.35, "±4,4h"), (12.0, "±12,0h")],
)
def test_hours_have_a_plus_minus_sign_and_one_comma_decimal(value, shown):
    assert fmt_hours(value) == shown
