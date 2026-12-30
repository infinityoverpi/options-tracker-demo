# demo_data.py
"""Made-up portfolio data for the public demo.

Nothing here comes from a real account. The trades are invented, but they go
through the same data_engine code that handles real broker history (strategy
naming, capital at risk, ROI, win/loss), so the demo exercises the real maths and
its columns always match what the dashboard expects.
"""
import random

import pandas as pd

from data_engine import finalize_chain, format_inventory

ACCOUNT = "Demo Margin"
RETIREMENT = "Retirement - Demo IRA"
STARTING_DEPOSIT = 50_000.0
HISTORY_DAYS = 365
COMMISSION_PER_CONTRACT = 1.00
FEES_PER_CONTRACT = 0.14
MARKET_CLOSED = {(1, 1), (7, 4), (12, 25)}

# Round, illustrative share prices. Not market data.
PRICES = {"SPY": 600, "QQQ": 500, "IWM": 220, "AAPL": 230, "MSFT": 450, "AMD": 150, "NVDA": 140}

# name: (legs as (type, strike distance from price in %, quantity), opening cash per 1-lot)
STRUCTURES = {
    "iron_condor": ([("P", -7, 1), ("P", -5, -1), ("C", 5, -1), ("C", 7, 1)], 0.0060),
    "put_vertical": ([("P", -6, 1), ("P", -4, -1)], 0.0050),
    "short_put": ([("P", -6, -1)], 0.0110),
    "short_strangle": ([("P", -8, -1), ("C", 8, -1)], 0.0150),
    "long_call": ([("C", 2, 1)], -0.0200),
}
INDEX_ETFS = ["SPY", "QQQ", "IWM"]
STOCKS = ["AAPL", "MSFT", "AMD", "NVDA"]


def _is_trading_day(day):
    return day.weekday() < 5 and (day.month, day.day) not in MARKET_CLOSED


def _last_trading_day(day):
    while not _is_trading_day(day):
        day -= pd.Timedelta(days=1)
    return day


def _friday_after(day):
    return day + pd.Timedelta(days=(4 - day.weekday()) % 7)


def _occ_symbol(ticker, expiry, opt_type, strike):
    return f"{ticker:<6}{expiry:%y%m%d}{opt_type}{int(strike * 1000):08d}"


def _open_position(structure, ticker, opened_at, dte):
    """Return (option legs, opening cash) for a 1-lot of the structure."""
    legs, cash_pct = STRUCTURES[structure]
    price = PRICES[ticker]
    expiry = _friday_after(opened_at.normalize() + pd.Timedelta(days=dte))
    inventory = {
        _occ_symbol(ticker, expiry, opt_type, round(price * (1 + pct / 100) / 5) * 5): float(qty)
        for opt_type, pct, qty in legs
    }
    return inventory, round(price * 100 * cash_pct, 0)


def _closed_trades(today, rng):
    realized = []
    last_close = _last_trading_day(today)
    day = today - pd.Timedelta(days=HISTORY_DAYS)
    while day <= last_close:
        # Roughly two trades a week, and always one on the latest trading day.
        if _is_trading_day(day) and (day == last_close or rng.random() < 0.4):
            structure = rng.choice(list(STRUCTURES))
            ticker = rng.choice(STOCKS if structure in ("short_put", "long_call") else INDEX_ETFS)
            closed_at = day + pd.Timedelta(hours=15, minutes=rng.randrange(0, 55))
            opened_at = _last_trading_day(day - pd.Timedelta(days=rng.randrange(4, 25))) + pd.Timedelta(hours=10, minutes=30)
            legs, cash = _open_position(structure, ticker, opened_at, dte=45)

            if rng.random() < 0.70:
                gross = abs(cash) * rng.uniform(0.25, 0.60)
            else:
                # A long option can't lose more than it cost.
                gross = -abs(cash) * (rng.uniform(0.3, 0.8) if cash < 0 else rng.uniform(0.6, 1.3))
            gross = round(gross, 0)
            contracts = sum(abs(q) for q in legs.values())
            commissions = contracts * COMMISSION_PER_CONTRACT
            other_fees = round(contracts * 2 * FEES_PER_CONTRACT, 2)

            finalize_chain({
                "account_id": ACCOUNT, "underlying": ticker, "opened_at": opened_at,
                "opening_cash": cash, "opening_legs": legs, "Gross_PL": gross,
                "Total_Commissions": commissions, "Total_Other_Fees": other_fees,
                "Running_PL": gross - commissions - other_fees,
            }, closed_at, realized)
        day += pd.Timedelta(days=1)
    return pd.DataFrame(realized)


def _open_trades(today):
    rows = []
    for structure, label, ticker, days_ago, floating in [
        ("iron_condor", "Iron Condor", "SPY", 12, 118.0),
        ("short_put", "Short Put", "AMD", 6, 45.0),
        ("put_vertical", "Put Vertical", "QQQ", 3, -62.0),
        ("long_call", "Long Call", "NVDA", 2, 31.0),
    ]:
        opened_at = _last_trading_day(today - pd.Timedelta(days=days_ago)) + pd.Timedelta(hours=10, minutes=30)
        legs, _ = _open_position(structure, ticker, opened_at, dte=45)
        contracts = sum(abs(q) for q in legs.values())
        fees = round(contracts * (COMMISSION_PER_CONTRACT + FEES_PER_CONTRACT), 2)
        rows.append({
            "Account": ACCOUNT, "Underlying": ticker, "Strategy": label, "Open Date": opened_at,
            "Inventory": format_inventory(legs), "Floating Gross P&L": floating,
            "Fees Paid": fees, "Floating Net P&L": floating - fees,
        })
    return pd.DataFrame(rows)


def _balance_history(df_res, today, margin_balance, rng):
    """One balance per account per week, ending today."""
    dates = pd.date_range(end=today, periods=HISTORY_DAYS // 7, freq="7D")
    rows, retirement = [], 80_000.0
    for day in dates:
        realized = df_res.loc[df_res["Close Date"] < day + pd.Timedelta(days=1), "Net P&L"].sum()
        balance = margin_balance if day == today else STARTING_DEPOSIT + realized
        retirement *= 1 + rng.uniform(-0.012, 0.016)
        rows.append((day, f"Tastytrade - {ACCOUNT}", round(balance, 2), "Demo"))
        rows.append((day, RETIREMENT, round(retirement, 2), "Demo"))
    return pd.DataFrame(rows, columns=["date", "account_name", "balance", "source"])


def generate_demo_data(today):
    """Build every table the dashboard reads. The same day always gives the same data."""
    today = pd.Timestamp(today).normalize()
    rng = random.Random(7)

    df_res = _closed_trades(today, rng)
    df_open = _open_trades(today)
    margin_balance = round(STARTING_DEPOSIT + df_res["Net P&L"].sum() + df_open["Floating Net P&L"].sum(), 2)

    return {
        "closed": df_res,
        "open": df_open,
        "deposits": pd.DataFrame({"account_id": [ACCOUNT], "net_deposit": [STARTING_DEPOSIT]}),
        "live_balances": {ACCOUNT: margin_balance},
        "maintenance": {ACCOUNT: 17_400.0},
        "balance_history": _balance_history(df_res, today, margin_balance, rng),
    }
