import pytest

SEASON_ENDPOINTS = ["/me", "/config", "/achievements", "/entries", "/entries/days"]


@pytest.mark.parametrize("path", SEASON_ENDPOINTS)
@pytest.mark.parametrize("value", ["1999", "2101", "9999", "-1", "x", ""])
def test_out_of_range_season_is_422_everywhere(client, auth, path, value):
    assert client.get(f"{path}?season={value}", headers=auth()).status_code == 422


@pytest.mark.parametrize("path", SEASON_ENDPOINTS)
@pytest.mark.parametrize("value", ["2000", "2100"])
def test_range_bounds_pass_validation_everywhere(client, auth, path, value):
    assert client.get(f"{path}?season={value}", headers=auth()).status_code == 404


@pytest.mark.parametrize("path", SEASON_ENDPOINTS)
def test_openapi_declares_the_same_season_bounds(client, path):
    operation = client.app.openapi()["paths"][path]["get"]
    (param,) = [p for p in operation["parameters"] if p["name"] == "season"]
    bounds = {
        branch["minimum"]: branch["maximum"]
        for branch in param["schema"]["anyOf"]
        if branch.get("type") == "integer"
    }
    assert bounds == {2000: 2100}
