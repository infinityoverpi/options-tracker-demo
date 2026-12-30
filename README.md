---
title: Options Tracker Demo
emoji: 📊
colorFrom: blue
colorTo: indigo
sdk: streamlit
sdk_version: 1.60.0
app_file: app.py
pinned: false
---

# Options Tracker Demo

A public demo of my options trading dashboard. It groups raw option transactions into
trades, names the strategy (iron condor, short put, vertical and so on), and reports
how they did.

**All data is made up.** No account, login or API key is needed.

## What to look at

- **Options Analytics**: realized and floating P&L, fees, win rate, profit factor,
  time-weighted return and premium capture, by day, week, month, year or all time.
  Filter by ticker or strategy.
- **Portfolio Tracker**: balances across accounts and their growth over time.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
```

Run the tests with `pip install pytest` and `python -m pytest -q`.

## How it's built

| File | What it does |
|---|---|
| `app.py` | The Streamlit page |
| `data_engine.py` | Reads option symbols, names strategies, works out capital at risk and ROI |
| `demo_data.py` | Invents a year of trades and runs them through `data_engine.py` |
| `ui_components.py` | Styling and metric cards |
| `api_client.py` | The live broker connection from the private version, for reference. The demo doesn't use it, and its packages aren't in `requirements.txt` |
