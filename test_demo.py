"""Offline checks for the public demo. Run with: python -m pytest -q"""
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

import demo_data

TODAY = pd.Timestamp("2026-12-30")


def run_app():
    return AppTest.from_file("app.py", default_timeout=60).run()


def segmented(app, option):
    return next(c for c in app.get("button_group") if option in c.options)


def assert_ok(app):
    assert not app.exception, [e.message for e in app.exception]
    assert not app.error


def test_first_page_shows_tables_and_charts():
    app = run_app()
    assert_ok(app)
    titles = [s.value for s in app.subheader]
    assert "Active / Open Positions" in titles
    assert "Recent Closed Activity" in titles
    assert "Daily Net P&L" in titles


def viewing_range(app):
    return next(m.value for m in app.markdown if "Viewing Range" in m.value)


@pytest.mark.parametrize("timeframe", ["Daily", "Weekly", "Monthly", "YTD"])
def test_every_timeframe(timeframe):
    app = run_app()
    assert "All History" in viewing_range(app)
    segmented(app, "YTD").set_value(timeframe).run()
    assert_ok(app)
    assert "All History" not in viewing_range(app)


@pytest.mark.parametrize("day", ["2027-01-01", "2027-01-04"])
def test_early_january(monkeypatch, day):
    monkeypatch.setattr(pd.Timestamp, "now", lambda tz=None: pd.Timestamp(day))
    app = run_app()
    assert_ok(app)
    assert any("Needs 30 days of YTD history" in m.value for m in app.markdown)
    segmented(app, "YTD").set_value("YTD").run()
    assert_ok(app)
    assert "Jan 01, 2027" in viewing_range(app)


def test_portfolio_tracker_view_has_history():
    app = run_app()
    segmented(app, "Portfolio Tracker").set_value("Portfolio Tracker").run()
    assert_ok(app)
    assert "Total Portfolio Value" in [s.value for s in app.subheader]
    assert not app.info


def test_filters():
    app = run_app()
    app.multiselect[0].set_value(["SPY"]).run()
    assert_ok(app)


@pytest.mark.parametrize("day", ["2027-01-01", "2027-01-02", "2028-02-29", "2027-07-04", "2026-12-30"])
def test_data_is_consistent_on_any_day(day):
    data = demo_data.generate_demo_data(day)
    closed = data["closed"]
    assert len(closed) > 50
    assert closed["Close Date"].max() < pd.Timestamp(day) + pd.Timedelta(days=1)
    assert (closed["Open Date"] < closed["Close Date"]).all()
    assert (closed["DTE at Open"] > closed["Days Open"]).all()
    assert (closed["Capital Risked"] > 0).all()
    assert (closed["Gross P&L"] >= -closed["Capital Risked"]).all()
    assert set(closed["Outcome"]) == {"WIN", "LOSS"}
    pd.testing.assert_series_equal(closed["Net P&L"], closed["Gross P&L"] - closed["Fees"], check_names=False)
    account = f"Tastytrade - {demo_data.ACCOUNT}"
    history = data["balance_history"]
    assert history[history["account_name"] == account]["balance"].iloc[-1] == data["live_balances"][demo_data.ACCOUNT]


def test_same_day_gives_same_data():
    first, second = (demo_data.generate_demo_data(TODAY)["closed"] for _ in range(2))
    pd.testing.assert_frame_equal(first, second)
