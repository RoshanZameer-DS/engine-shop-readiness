"""Engine Shop Material Readiness Planner (demo), control-room redesign.

Real input: remaining-life forecast of 100 NASA turbofan engines (FD001) from the engine forecast project.
Simulated: parts, vendors, lead times, stock, open orders, part certificates. Read the About tab.
Logic is unchanged from the original app (src/shop.py); this file and style.py only change the presentation.
"""
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "app"))
import shop  # noqa: E402
import style  # noqa: E402

st.set_page_config(page_title="Engine Shop Material Readiness", layout="wide")
st.markdown(style.CSS, unsafe_allow_html=True)
st.markdown(style.hero_html(), unsafe_allow_html=True)

with st.sidebar:
    st.header("Assumptions")
    today = st.date_input("Planning date", date.today())
    cpd = st.slider("Flight cycles per day (widebody about 0.6)", 0.3, 2.0, 0.6, 0.1)
    pull_now = st.slider("Quick turn: cycles left at or below", 10, 50, 30, 5)
    plan_visit = st.slider("High time: cycles left at or below", 40, 90, 60, 5)
    stretch = st.slider("Supplier lead times (1.0 normal, 0.6 expedited, 1.4 disruption)", 0.5, 1.5, 1.0, 0.1)
    spread = st.slider("Lead-time uncertainty", 0.05, 0.5, 0.25, 0.05)
    held = st.checkbox("Count parts on HOLD as usable stock", False,
                       help="Off by default: a part that fails the release check cannot go into a kit.")
    min_llp = st.slider("Life-limited parts: minimum cycles left", 1000, 8000, 4000, 500)
    seed = st.number_input("Simulation seed", 1, 999, 7)

p = shop.Params(cycles_per_day=cpd, pull_now=pull_now, plan_visit=plan_visit, lead_stretch=stretch,
                lead_spread=spread, count_held_parts=held, min_llp_cycles=min_llp, seed=int(seed))


@st.cache_data(show_spinner="Simulating arrival dates...")
def run(p: shop.Params):
    fc = shop.load_forecast(str(ROOT / "data" / "fd001_forecast.csv"))
    plan = shop.induction_plan(fc, p)
    parts = shop.release_gate(shop.make_parts(p.seed, p, len(plan)), p)
    orders = shop.make_open_orders(p.seed, len(plan))
    E, L = shop.plan_readiness(plan, parts, orders, p)
    return plan, parts, E, L


plan, parts, E, L = run(p)
day = lambda x: pd.Timestamp(today) + pd.to_timedelta(x, unit="D")  # noqa: E731
fmt = lambda s: s.dt.strftime("%d %b %Y")  # noqa: E731


def status_cell(v):
    col = style.STATUS.get(v)
    return f"background-color:{col};color:#0b1626;font-weight:700" if col else ""


c = E["status"].value_counts()
chase = shop.vendor_chase(L)
st.markdown(style.kpi_strip([
    ("Engines needing a visit", len(E), f"{(E.kind == 'Quick turn').sum()} quick turn", None),
    ("On track", int(c.get("On track", 0)), "kit ready in time", style.STATUS["On track"]),
    ("At risk", int(c.get("At risk", 0)), "watch the critical part", style.STATUS["At risk"]),
    ("Late", int(c.get("Late", 0)), "act on the order list", style.STATUS["Late"]),
    ("Parts on hold", int((parts.status == "HOLD").sum()), f"of {len(parts):,} on hand", None),
]), unsafe_allow_html=True)

t1, t2, t3, t4, t5 = st.tabs(["Induction plan", "Order and chase list", "Engine kit", "Release check", "About"])

with t1:
    st.subheader("Which engines come in, and will the kit be ready?")
    st.markdown(style.legend_html(), unsafe_allow_html=True)
    fig = go.Figure()
    d = E.sort_values("induct", ascending=False)
    for status in ["On track", "At risk", "Late"]:
        g = d[d["status"] == status]
        if g.empty:
            continue
        xs, ys = [], []
        for r in g.itertuples():
            xs += [day(r.induct_lo), day(r.induct_hi), None]
            ys += [str(r.unit), str(r.unit), None]
        col = style.STATUS[status]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=col, width=5),
                                 opacity=0.4, showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(
            x=day(g["induct"]), y=g["unit"].astype(str), mode="markers", name=status,
            marker=dict(color=col, size=11, symbol=style.SYMBOL[status], line=dict(color="#0b1626", width=1)),
            customdata=g[["kind", "p_late", "critical_part"]].to_numpy(),
            hovertemplate=("<b>Engine %{y}</b> (%{customdata[0]})<br>Induction %{x|%d %b %Y}"
                           "<br>Chance a part is late %{customdata[1]:.0%}<br>Most at risk: %{customdata[2]}<extra></extra>")))
    fig.add_shape(type="line", x0=pd.Timestamp(today), x1=pd.Timestamp(today), y0=0, y1=1, yref="paper",
                  line=dict(color=style.AMBER, width=1.5, dash="dash"))
    fig.add_annotation(x=pd.Timestamp(today), y=1, yref="paper", text="Planning date", showarrow=False,
                       yanchor="bottom", xanchor="left", font=dict(color=style.AMBER, size=12))
    style.style_fig(fig, max(460, 17 * len(d)))
    fig.update_layout(xaxis_title="Induction date", yaxis_title="Engine", yaxis=dict(type="category"))
    st.plotly_chart(fig, use_container_width=True)
    T = pd.DataFrame({
        "Engine": E["unit"], "Type": E["kind"], "Induction": fmt(day(E["induct"])),
        "Band": fmt(day(E["induct_lo"])) + " to " + fmt(day(E["induct_hi"])),
        "Kit ready (P50)": fmt(day(E["kit_ready_p50"])), "Kit ready (P90)": fmt(day(E["kit_ready_p90"])),
        "Chance a part is late": (E["p_late"] * 100).round(0),
        "Worst slip (P90, days)": E["slip_p90"].round(0).astype(int),
        "Status": E["status"], "Most at risk": E["critical_part"], "Vendor": E["critical_vendor"]})
    st.dataframe(T.style.map(status_cell, subset=["Status"]), hide_index=True, use_container_width=True,
                 column_config={"Chance a part is late": st.column_config.ProgressColumn(
                     "Chance a part is late", min_value=0, max_value=100, format="%d%%")})
    st.caption("Kit ready = the day the last part of the kit arrives. P50 is the middle case, P90 the cautious case. "
               "A part is late if it arrives after the day the shop needs it (induction plus that part's need offset).")

with t2:
    st.subheader("Who to chase, and what to order today")
    st.write("**Vendors with parts likely to be late** (30% or more chance, parts not already in stock)")
    if chase.empty:
        st.success("No vendor has parts above the risk threshold.")
    else:
        st.dataframe(chase.rename(columns={"vendor": "Vendor", "lines": "Part lines", "engines": "Engines affected",
                                           "value_usd": "Value (USD)", "worst_slip_days_p90": "Worst slip P90 (days)"})
                     .round(0), hide_index=True, use_container_width=True)
    new = L[(L.source == "New order") & (L.p_late >= 0.3)]
    st.write("**Parts to order today** (nothing in stock or on order covers these engines)")
    if new.empty:
        st.success("Nothing to order today.")
    else:
        o = new.groupby(["pn", "desc", "vendor"]).agg(
            engines=("unit", "nunique"), qty=("short", "sum"), earliest_need=("need_p50", "min"),
            arrive_p50=("arrive_p50", "median"), arrive_p90=("arrive_p90", "max"), value=("cost", "sum")).reset_index()
        o["Needed by"] = fmt(day(o["earliest_need"]))
        o["Arrives (P50)"] = fmt(day(o["arrive_p50"]))
        o["Arrives (P90)"] = fmt(day(o["arrive_p90"]))
        o = o.sort_values("earliest_need")
        st.dataframe(o[["pn", "desc", "vendor", "engines", "qty", "Needed by", "Arrives (P50)", "Arrives (P90)", "value"]]
                     .rename(columns={"pn": "Part", "desc": "Description", "vendor": "Vendor", "engines": "Engines",
                                      "qty": "Qty short", "value": "Value (USD)"}).round(0),
                     hide_index=True, use_container_width=True)
        st.caption("Try the sidebar: set supplier lead times to 0.6 (expedite) and watch the late count fall.")

with t3:
    st.subheader("Kit status for one engine")
    unit = st.selectbox("Engine", E["unit"].tolist(),
                        format_func=lambda u: f"Engine {u}, {E.loc[E.unit == u, 'kind'].iat[0]}, "
                                              f"induction {day(E.loc[E.unit == u, 'induct'].iat[0]):%d %b %Y}")
    K = L[L.unit == unit].copy()
    row = E[E.unit == unit].iloc[0]
    st.write(f"**Status: {row.status}**. Chance a part is late: {row.p_late:.0%}. "
             f"Kit ready between {day(row.kit_ready_p50):%d %b} (P50) and {day(row.kit_ready_p90):%d %b %Y} (P90).")
    K["Needed by"] = fmt(day(K["need_p50"]))
    K["Arrives (P50)"] = fmt(day(K["arrive_p50"]))
    K["Arrives (P90)"] = fmt(day(K["arrive_p90"]))
    K["Chance late"] = (K["p_late"] * 100).round(0)
    st.dataframe(K.sort_values("Chance late", ascending=False)[
        ["pn", "desc", "module", "vendor", "qty", "source", "Needed by", "Arrives (P50)", "Arrives (P90)", "Chance late"]]
        .rename(columns={"pn": "Part", "desc": "Description", "module": "Module", "vendor": "Vendor", "qty": "Qty",
                         "source": "Covered by"}), hide_index=True, use_container_width=True,
        column_config={"Chance late": st.column_config.ProgressColumn(
            "Chance late", min_value=0, max_value=100, format="%d%%")})

with t4:
    st.subheader("Release check: can this part go into a kit?")
    st.write("Each serialized part is checked for AD compliance, SB status, airworthiness certificate, revision level, "
             "PMA customer approval and, for life-limited parts, cycles left. A part on HOLD is not counted as stock.")
    reasons = (parts[parts.status == "HOLD"]["hold_reason"].str.split("; ").explode()
               .str.replace(r"Life-limited.*", "Life-limited, below minimum cycles", regex=True).value_counts())
    bar = go.Figure(go.Bar(x=reasons.values[::-1], y=reasons.index[::-1], orientation="h",
                           marker_color=style.AMBER, hovertemplate="%{y}: %{x} parts<extra></extra>"))
    style.style_fig(bar, 300)
    bar.update_layout(xaxis_title="Parts on hold")
    st.plotly_chart(bar, use_container_width=True)
    f = st.radio("Show", ["HOLD", "PASS", "All"], horizontal=True)
    V = parts if f == "All" else parts[parts.status == f]
    V = V[["pn", "sn", "module", "status", "hold_reason"]].rename(
        columns={"pn": "Part", "sn": "Serial", "module": "Module", "status": "Status", "hold_reason": "Reason"})
    st.dataframe(V.style.map(lambda v: ("background-color:#ff6b6b;color:#0b1626;font-weight:700" if v == "HOLD" else
                                        "background-color:#3ecfb0;color:#0b1626;font-weight:700" if v == "PASS" else ""),
                             subset=["Status"]), hide_index=True, use_container_width=True)

with t5:
    st.subheader("What is real, what is simulated, what it cannot do")
    st.markdown("""
**Real:** the remaining-life forecast of the 100 NASA C-MAPSS FD001 test engines (mean of the last three forecasts, with the
80% band) from my [engine forecast project](https://roshanzameer-ds.github.io/aviation-engine-predictive-maintenance/).
The NASA data itself is simulated engine data.

**Simulated (made up, seeded, not any company's data):** the 28-line parts catalogue, vendors and lead times, stock, open
orders, and the part certificates and AD/SB/PMA flags. Change the seed and the supply picture changes.

**The chain:** forecast cycles left, divided by cycles per day, gives an induction date with a band. Each induction needs a
kit. Stock is allocated to the earliest engines first, then open orders, then new orders placed today. Arrival dates are
simulated 400 times (lead-time uncertainty, open-order slip, induction date band), so every date comes with a range.

**Quick turn / high time:** engines forecast to need a visit within the first (30 cycles) band are treated as quick turns;
the next band (to 60 cycles) as planned, high-time visits. That split is my assumption.

**Cannot do:** it is not connected to any ERP or supplier; it does not inspect parts, supervise people or issue labels;
a "late" flag is a planning signal for a human to act on, not a decision. Dates are ranges, never promises.
Costs and lead times are illustrative.
""")
