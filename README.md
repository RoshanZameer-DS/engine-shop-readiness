# Engine Shop Material Readiness Planner

A planning demo for an engine maintenance shop: **from a remaining-life forecast to a kit-ready date with a range.**

It answers the question a production or material planner asks every morning: *which engines are coming in, and will the parts be here when the shop needs them?*

> **Real input, simulated supply.** The engine forecast is real output from my
> [engine forecast project](https://github.com/RoshanZameer-DS/aviation-engine-predictive-maintenance)
> (100 NASA C-MAPSS FD001 test engines, which are themselves simulated engines). The parts catalogue, vendors, lead times,
> stock, open orders and part certificates are **made up** (seeded). This is not any airline's or shop's data.

## What it does

1. **Induction plan.** Forecast cycles left divided by cycles per day gives each engine an induction date with an 80% band.
   Engines forecast to need a visit are split into *quick turn* (30 cycles or fewer) and *high time* (to 60 cycles). That split is my assumption.
2. **Kit readiness.** Each visit needs a 28-line bill of materials. Stock goes to the earliest engines first, then open
   orders, then new orders placed today. Arrival dates are simulated 400 times (lead-time uncertainty, open-order slip,
   the induction date band). Every date is a range: kit ready P50 and P90.
3. **Chase and order list.** Which vendors have parts likely to be late, and which parts to order today.
4. **Release check.** Each serialized part is checked for open AD, SB not incorporated, missing certificate, wrong revision,
   PMA part without customer approval, and life-limited parts below a minimum of cycles left. A part on HOLD does not count as stock.

Change the sliders (cycles per day, supplier lead times, expedite or disruption) and the whole plan re-prices.

## What it shows (default settings, seed 7)

35 of 100 engines need a visit. The first ones are covered by stock. The later ones go late because of a few long-lead OEM
parts (rotor discs, shafts) with nothing in stock or on order. Expediting suppliers (lead times at 0.6) moves many of them from late to at risk. That is the point: it tells a planner **what to order today**.

## Honest limits

- No connection to any ERP, supplier or real parts data; the supply side is a simulation with invented numbers.
- It does not inspect parts, supervise people or issue labels. A "late" flag is a signal for a human, not a decision.
- Dates are ranges, never promises. One engine type, one fleet, constant flying rate.
- The forecast here is the mean of the last three forecasts per engine, so counts differ slightly from the engine project dashboard (18 quick turn here vs 19 pull now there).

## Run it

```
pip install -r requirements.txt
streamlit run app/streamlit_app.py
pytest -q tests          # needs requirements-dev.txt
```

## Layout

- `src/shop.py`: induction plan, simulated supply, release check, readiness simulation
- `app/streamlit_app.py`: the dashboard
- `data/fd001_forecast.csv`: the real forecast (unit, cycles left, 80% band)
- `tests/test_core.py`: 7 tests (plan logic, release gate, expedite and hold effects, ranges, reproducibility)
