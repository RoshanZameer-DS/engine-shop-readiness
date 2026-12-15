"""Engine shop material readiness: from a remaining-life forecast to a kit-ready date with a range.

REAL input : the FD001 remaining-life forecast (cycles left, with an 80% band) from the engine forecast project.
SIMULATED  : the parts catalogue, vendors, lead times, stock, open orders and part certificates.
            Nothing here is Emirates, or any real shop's, data. The logic is the point, not the numbers.

Chain: forecast -> induction date (with band) -> bill of materials -> stock, open orders, new orders
       -> Monte Carlo of arrival dates -> "will this kit be ready when the engine needs it?"
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# (part number, description, module, qty per visit, vendor, lead days, needed N days after induction,
#  life-limited, SB applies, PMA part, unit cost USD)
CATALOG = [
    ("FAN-1001", "Fan blade set", "Fan", 24, "Vendor A", 70, 25, True, False, False, 5200),
    ("FAN-1002", "Fan disc", "Fan", 1, "OEM", 120, 25, True, True, False, 96000),
    ("FAN-1003", "Fan case liner", "Fan", 1, "Vendor B", 45, 20, False, False, True, 8800),
    ("LPC-2001", "LPC stator vane set", "LPC", 4, "Vendor A", 55, 28, False, False, True, 3100),
    ("LPC-2002", "LPC rotor disc", "LPC", 1, "OEM", 130, 28, True, True, False, 74000),
    ("LPC-2003", "LPC seal kit", "LPC", 3, "Vendor C", 25, 22, False, False, False, 950),
    ("HPC-3001", "HPC blade set stage 3-9", "HPC", 7, "OEM", 110, 32, True, True, False, 31000),
    ("HPC-3002", "HPC stator set", "HPC", 7, "Vendor A", 75, 32, False, True, False, 6400),
    ("HPC-3003", "HPC rotor drum", "HPC", 1, "OEM", 150, 32, True, True, False, 142000),
    ("HPC-3004", "HPC bleed valve", "HPC", 2, "Vendor D", 40, 30, False, False, True, 4200),
    ("HPC-3005", "HPC bearing", "HPC", 2, "Vendor B", 60, 30, False, False, False, 7600),
    ("CMB-4001", "Combustor liner", "Combustor", 1, "OEM", 100, 35, False, True, False, 58000),
    ("CMB-4002", "Fuel nozzle", "Combustor", 20, "Vendor C", 65, 35, False, True, False, 2100),
    ("CMB-4003", "Igniter plug", "Combustor", 2, "Vendor D", 20, 30, False, False, True, 600),
    ("HPT-5001", "HPT blade set", "HPT", 80, "OEM", 125, 40, True, True, False, 2600),
    ("HPT-5002", "HPT nozzle guide vane", "HPT", 1, "OEM", 115, 40, False, True, False, 46000),
    ("HPT-5003", "HPT disc", "HPT", 1, "OEM", 160, 40, True, True, False, 118000),
    ("HPT-5004", "HPT shroud segments", "HPT", 40, "Vendor A", 70, 38, False, False, False, 420),
    ("LPT-6001", "LPT blade set", "LPT", 60, "Vendor A", 90, 42, True, False, False, 1500),
    ("LPT-6002", "LPT stator set", "LPT", 4, "Vendor B", 80, 42, False, False, False, 5600),
    ("LPT-6003", "LPT shaft", "LPT", 1, "OEM", 140, 42, True, True, False, 67000),
    ("GBX-7001", "Accessory gearbox seal kit", "Gearbox", 1, "Vendor C", 18, 18, False, False, False, 1300),
    ("GBX-7002", "Gearbox bearing set", "Gearbox", 1, "Vendor B", 50, 20, False, False, False, 8200),
    ("GBX-7003", "Oil pump", "Gearbox", 1, "Vendor D", 60, 20, False, False, True, 12500),
    ("ENG-8001", "Gasket and O-ring kit", "Engine-wide", 1, "Vendor C", 10, 15, False, False, False, 700),
    ("ENG-8002", "Fastener kit", "Engine-wide", 1, "Vendor C", 12, 15, False, False, False, 1100),
    ("ENG-8003", "Sensor and harness set", "Engine-wide", 1, "Vendor D", 35, 45, False, False, True, 9800),
    ("ENG-8004", "Heat shield set", "Engine-wide", 1, "Vendor B", 30, 40, False, False, False, 3600),
]
COLS = ["pn", "desc", "module", "qty", "vendor", "lead", "need_offset", "llp", "sb", "pma", "cost"]
CATALOG_DF = pd.DataFrame(CATALOG, columns=COLS)


@dataclass
class Params:
    cycles_per_day: float = 0.6     # widebody engine: about 0.6 flight cycles a day
    pull_now: float = 30            # forecast cycles left at or below this: quick-turn induction
    plan_visit: float = 60          # at or below this: high-time (planned) induction
    transport_days: int = 3         # removal to shop induction
    lead_stretch: float = 1.0       # 1.0 normal, 0.7 expedited, 1.3 supply disruption
    lead_spread: float = 0.25       # lead-time uncertainty (log sd)
    draws: int = 400
    count_held_parts: bool = False  # True: count parts that fail the release gate as usable stock
    min_llp_cycles: int = 4000      # minimum cycles a life-limited part must have left to be released
    seed: int = 7


def load_forecast(path: str) -> pd.DataFrame:
    """unit, pred, lo, hi: cycles left (mean of the last 3 forecasts) with the 80% band."""
    return pd.read_csv(path)


def induction_plan(fc: pd.DataFrame, p: Params) -> pd.DataFrame:
    """Engines that need a shop visit, with an induction day and band (days from today)."""
    d = fc[fc["pred"] <= p.plan_visit].copy()
    d["kind"] = np.where(d["pred"] <= p.pull_now, "Quick turn", "High time")
    d["induct"] = d["pred"] / p.cycles_per_day + p.transport_days
    d["induct_lo"] = d["lo"].clip(lower=0) / p.cycles_per_day + p.transport_days
    d["induct_hi"] = d["hi"] / p.cycles_per_day + p.transport_days
    d["induct_sd"] = ((d["induct_hi"] - d["induct_lo"]) / 2.563).clip(lower=0.5)
    return d.sort_values("induct").reset_index(drop=True)


def coverage(seed: int = 7) -> dict:
    """Per part: share of the horizon's demand held as stock and as open orders (simulated).
    About 1 part in 10 is deliberately scarce, so the plan has real shortages to find."""
    r = np.random.default_rng(seed + 100)
    out = {}
    for c in CATALOG:
        if r.random() < 0.1:
            out[c[0]] = (r.uniform(0.1, 0.3), r.uniform(0.1, 0.3))
        else:
            out[c[0]] = (r.uniform(0.4, 0.9), r.uniform(0.2, 0.5))
    return out


def make_parts(seed: int = 7, p: Params | None = None, n_visits: int = 35) -> pd.DataFrame:
    """Simulated serialized on-hand parts with certificate, AD, SB, PMA and life data.
    Stock per part is a share of the demand of `n_visits` shop visits (see `coverage`)."""
    p = p or Params()
    r = np.random.default_rng(seed)
    rows = []
    for c in CATALOG:
        pn, desc, module, qty, vendor, lead, off, llp, sb, pma, cost = c
        frac = coverage(seed)[pn][0]
        n = int(round(qty * n_visits * frac))
        for i in range(n):
            csn = int(r.integers(500, 17000)) if llp else 0
            rows.append(dict(
                pn=pn, sn=f"{pn[-4:]}{int(r.integers(10000, 99999))}", module=module,
                ad_open=bool(r.random() < 0.03),
                sb_missing=bool(sb and r.random() < 0.08),
                cert_missing=bool(r.random() < 0.02),
                rev_wrong=bool(r.random() < 0.03),
                pma=bool(pma), pma_unapproved=bool(pma and r.random() < 0.15),
                llp=bool(llp), llp_left=(20000 - csn) if llp else None,
            ))
    return pd.DataFrame(rows)


def release_gate(parts: pd.DataFrame, p: Params) -> pd.DataFrame:
    """Hold reasons per part: open AD, SB not incorporated, no certificate, wrong revision,
    PMA part without customer approval, life-limited part below the minimum cycles left."""
    d = parts.copy()
    def reasons(r):
        out = []
        if r.ad_open: out.append("AD not complied")
        if r.sb_missing: out.append("SB not incorporated")
        if r.cert_missing: out.append("No airworthiness certificate")
        if r.rev_wrong: out.append("Wrong revision level")
        if r.pma_unapproved: out.append("PMA part, customer approval missing")
        if r.llp and r.llp_left is not None and r.llp_left < p.min_llp_cycles:
            out.append(f"Life-limited, {int(r.llp_left)} cycles left (< {p.min_llp_cycles})")
        return "; ".join(out)
    d["hold_reason"] = d.apply(reasons, axis=1)
    d["status"] = np.where(d["hold_reason"] == "", "PASS", "HOLD")
    return d


def make_open_orders(seed: int = 7, n_visits: int = 35) -> pd.DataFrame:
    """Simulated open purchase orders: qty and promised arrival day (from today), sized from `coverage`."""
    r = np.random.default_rng(seed + 1)
    cv = coverage(seed)
    rows = []
    for c in CATALOG:
        q = int(round(c[3] * n_visits * cv[c[0]][1]))
        if q > 0:
            rows.append(dict(pn=c[0], po_qty=q, po_eta=int(r.integers(10, max(14, int(c[5] * 0.9))))))
    return pd.DataFrame(rows)


def plan_readiness(plan: pd.DataFrame, gated: pd.DataFrame, orders: pd.DataFrame, p: Params):
    """Allocate stock and orders to engines in induction order, then simulate arrival dates.

    Returns (engines, lines): one row per engine and one per engine x part with lateness odds.
    Lateness = the part arrives after the day the shop needs it (induction day + the part's need offset).
    """
    r = np.random.default_rng(p.seed)
    n, D = len(plan), p.draws
    usable = gated if p.count_held_parts else gated[gated["status"] == "PASS"]
    stock = usable.groupby("pn").size().to_dict()
    po = orders.set_index("pn")[["po_qty", "po_eta"]].to_dict("index")

    # arrival samples per part: open order (promised day plus slip) and a new order placed today
    po_arr, new_arr = {}, {}
    for c in CATALOG_DF.itertuples():
        lead = c.lead * p.lead_stretch
        new_arr[c.pn] = lead * r.lognormal(0, p.lead_spread, D)
        if c.pn in po:
            eta = po[c.pn]["po_eta"]
            po_arr[c.pn] = eta + np.maximum(0, r.normal(0, 0.2 * max(eta, 7), D))

    induct = np.maximum(
        p.transport_days,
        plan["induct"].to_numpy()[:, None] + plan["induct_sd"].to_numpy()[:, None] * r.standard_normal((n, D)),
    )
    left_stock, left_po = dict(stock), {k: v["po_qty"] for k, v in po.items()}

    lines, slip_max, ready = [], np.full((n, D), -np.inf), np.zeros((n, D))
    for i, e in plan.iterrows():
        for c in CATALOG_DF.itertuples():
            q = c.qty
            take_s = min(q, left_stock.get(c.pn, 0)); left_stock[c.pn] = left_stock.get(c.pn, 0) - take_s; q -= take_s
            take_p = min(q, left_po.get(c.pn, 0)); left_po[c.pn] = left_po.get(c.pn, 0) - take_p; q -= take_p
            arr = np.zeros(D)
            if take_p: arr = np.maximum(arr, po_arr[c.pn])
            if q: arr = np.maximum(arr, new_arr[c.pn])
            source = "New order" if q else ("Open order" if take_p else "Stock")
            need = induct[i] + c.need_offset
            slip = arr - need
            slip_max[i] = np.maximum(slip_max[i], slip)
            ready[i] = np.maximum(ready[i], arr)
            lines.append(dict(unit=int(e.unit), pn=c.pn, desc=c.desc, module=c.module, vendor=c.vendor,
                              qty=c.qty, source=source, short=int(q), cost=c.cost * c.qty,
                              arrive_p50=float(np.percentile(arr, 50)), arrive_p90=float(np.percentile(arr, 90)),
                              need_p50=float(np.percentile(need, 50)),
                              p_late=float((slip > 0).mean()), slip_p90=float(max(0.0, np.percentile(slip, 90)))))
    L = pd.DataFrame(lines)

    E = plan.copy()
    E["p_late"] = (slip_max > 0).mean(axis=1)
    E["slip_p50"] = np.maximum(0, np.percentile(slip_max, 50, axis=1))
    E["slip_p90"] = np.maximum(0, np.percentile(slip_max, 90, axis=1))
    E["kit_ready_p50"] = np.percentile(ready, 50, axis=1)
    E["kit_ready_p90"] = np.percentile(ready, 90, axis=1)
    E["induct_p50"] = np.percentile(induct, 50, axis=1)
    E["status"] = pd.cut(E["p_late"], [-1, 0.15, 0.5, 2], labels=["On track", "At risk", "Late"]).astype(str)
    worst = L.sort_values("p_late", ascending=False).groupby("unit").first()
    E["critical_part"] = E["unit"].map(worst["pn"] + " " + worst["desc"])
    E["critical_vendor"] = E["unit"].map(worst["vendor"])
    return E, L


def vendor_chase(L: pd.DataFrame, threshold: float = 0.3) -> pd.DataFrame:
    """Which vendors to chase first: lines likely to be late, ranked by value and engines affected."""
    risky = L[(L["p_late"] >= threshold) & (L["source"] != "Stock")]
    if risky.empty:
        return pd.DataFrame(columns=["vendor", "lines", "engines", "value_usd", "worst_slip_days_p90"])
    g = risky.groupby("vendor").agg(lines=("pn", "count"), engines=("unit", "nunique"),
                                    value_usd=("cost", "sum"), worst_slip_days_p90=("slip_p90", "max"))
    return g.sort_values(["engines", "value_usd"], ascending=False).reset_index()
