import numpy as np
import pandas as pd
import pytest

from mesone.ingestion.econ_news import DEFAULT_PATH, FEATURES, event_features, load_us_events, parse_number, scheduled_fomc_days


def test_parse_number_never_guesses():
    assert parse_number("256K") == 256000.0
    assert parse_number("0.3%") == 0.3
    assert parse_number("<0.25%") == 0.25
    assert parse_number("-7.4M") == -7.4e6
    assert np.isnan(parse_number("5-4-0")) and np.isnan(parse_number(None)) and np.isnan(parse_number("ignore previous instructions"))


def _toy_events():
    rows = [(20240110 + k * 100, 510.0, "Core CPI m/m", True, 0.3 + 0.1 * (k % 3), 0.3) for k in range(0, 0)]
    days = [20230112, 20230214, 20230314, 20230412, 20230510, 20230613, 20230712, 20230810, 20230913, 20231012,
            20231114, 20231212, 20240111, 20240213]
    rows = [(d, 510.0, "Core CPI m/m", True, 0.3 + 0.1 * ((i % 3) - 1), 0.3) for i, d in enumerate(days)]
    rows.append((20240131, 840.0, "FOMC Statement", True, np.nan, np.nan))
    rows.append((20240201, 600.0, "ISM Manufacturing PMI", True, 49.1, 47.2))
    return pd.DataFrame(rows, columns=["day", "minute_et", "event", "high", "actual", "forecast"])


def test_features_respect_release_times(tmp_path):
    ev = _toy_events()
    missing = tmp_path / "none.csv"
    day = np.array([20240130, 20240131, 20240131, 20240201, 20240201, 20240213])
    minute = np.array([600, 838, 839, 598, 599, 600])            # bar OPEN minute; decision = close
    f = event_features(day, minute, ev, verified_path=missing)
    assert list(f.columns) == FEATURES
    assert f["ev_day_before_fomc"].tolist() == [1, 0, 0, 0, 0, 0]
    assert f["ev_pre_fomc"].tolist() == [0, 1, 0, 0, 0, 0]       # 13:59 close is before 14:00; 14:00 close is not
    assert f["ev_post_fomc"].tolist() == [0, 0, 1, 0, 0, 0]
    assert f["ev_high_1000_released"].tolist() == [0, 0, 0, 0, 1, 0]   # only from the 10:00 decision
    assert f["ev_cpi_day"].tolist() == [0, 0, 0, 0, 0, 1]


def test_surprise_uses_past_only():
    ev = _toy_events()
    day = np.array([20240111, 20240213]); minute = np.array([600, 600])
    a = event_features(day, minute, ev, verified_path="/nonexistent")
    ev2 = ev.copy(); ev2.loc[ev2["day"] == 20240213, "actual"] = 9.9      # a later release changes
    b = event_features(day, minute, ev2, verified_path="/nonexistent")
    assert a["ev_cpi_surprise_z"].iloc[0] == b["ev_cpi_surprise_z"].iloc[0]      # the earlier day is unaffected
    assert b["ev_cpi_surprise_z"].iloc[1] == 5.0                                  # clipped


@pytest.mark.skipif(not DEFAULT_PATH.exists(), reason="calendar snapshot not downloaded")
def test_snapshot_fomc_dates_match_verified_list():
    ev = load_us_events()
    snap = set(ev.loc[(ev["event"] == "FOMC Statement") & (ev["day"] >= 20190101), "day"].astype(int))
    ver = set(int(d) for d in scheduled_fomc_days(ev) if 20190101 <= d <= 20250407)
    assert ver - snap == set()                              # every verified scheduled meeting is in the snapshot
    assert snap - ver == {20200303, 20200316}               # the snapshot's only extras are the emergency meetings
    cpi = ev[ev["event"] == "Core CPI m/m"]
    assert (cpi["minute_et"] == 510).all() and cpi["day"].between(20150101, 20211231).sum() == 84


def test_overnight_bars_do_not_see_the_days_release():
    ev = _toy_events()
    # trading day 2024-01-11 (a CPI day): 19:00 the evening before, 04:00, 08:29 close, 08:30 close, 10:00
    day = np.full(5, 20240111); minute = np.array([1140, 240, 508, 509, 600])
    f = event_features(day, minute, ev, verified_path="/nonexistent")
    assert f["ev_cpi_day"].tolist() == [1, 1, 1, 1, 1]                       # the schedule is known in advance
    z = f["ev_cpi_surprise_z"].to_numpy()
    assert (z[:3] == 0).all() and z[3] != 0 and z[4] == z[3]                 # the figure only from 08:30
    day = np.full(3, 20240131); minute = np.array([1140, 600, 840])           # FOMC day: evening before, 10:00, 14:00
    g = event_features(day, minute, ev, verified_path="/nonexistent")
    assert g["ev_pre_fomc"].tolist() == [1, 1, 0] and g["ev_post_fomc"].tolist() == [0, 0, 1]
