import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import shop  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def build(**kw):
    p = shop.Params(**kw)
    fc = shop.load_forecast(str(ROOT / "data" / "fd001_forecast.csv"))
    plan = shop.induction_plan(fc, p)
    parts = shop.release_gate(shop.make_parts(p.seed, p, len(plan)), p)
    orders = shop.make_open_orders(p.seed, len(plan))
    E, L = shop.plan_readiness(plan, parts, orders, p)
    return p, plan, parts, E, L


def test_plan_only_includes_engines_that_need_a_visit():
    p, plan, *_ = build()
    assert (plan["pred"] <= p.plan_visit).all()
    assert set(plan["kind"]) <= {"Quick turn", "High time"}
    assert plan["induct"].is_monotonic_increasing


def test_slower_flying_means_later_induction():
    _, a, *_ = build(cycles_per_day=1.2)
    _, b, *_ = build(cycles_per_day=0.6)
    assert b["induct"].mean() > a["induct"].mean()


def test_release_gate_holds_defective_parts():
    p, _, parts, *_ = build()
    held = parts[parts.status == "HOLD"]
    assert len(held) > 0 and (held.hold_reason != "").all()
    assert (parts[parts.status == "PASS"].hold_reason == "").all()
    llp_low = parts[(parts.llp) & (parts.llp_left < p.min_llp_cycles)]
    assert (llp_low.status == "HOLD").all()


def test_expediting_suppliers_does_not_make_things_later():
    *_, E1, _ = build(lead_stretch=1.0)
    *_, E2, _ = build(lead_stretch=0.6)
    assert E2["p_late"].mean() <= E1["p_late"].mean() + 1e-9


def test_counting_held_parts_as_stock_cannot_make_it_worse():
    *_, Ea, _ = build(count_held_parts=False)
    *_, Eb, _ = build(count_held_parts=True)
    assert Eb["p_late"].mean() <= Ea["p_late"].mean() + 1e-9


def test_probabilities_and_ranges_are_sane():
    *_, E, L = build()
    assert ((E.p_late >= 0) & (E.p_late <= 1)).all()
    assert (E.kit_ready_p90 >= E.kit_ready_p50).all()
    assert (L.arrive_p90 >= L.arrive_p50).all()
    assert set(E.status) <= {"On track", "At risk", "Late"}


def test_same_seed_same_answer():
    *_, E1, _ = build(seed=5)
    *_, E2, _ = build(seed=5)
    assert np.allclose(E1.p_late, E2.p_late)
