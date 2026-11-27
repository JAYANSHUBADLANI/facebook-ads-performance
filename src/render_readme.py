"""Write README.md from reports/README_template.md and reports/results.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def p(x, d=1):
    return f"{x * 100:.{d}f}%"


def render() -> Path:
    r = json.loads((ROOT / "reports" / "results.json").read_text())
    T, C, A, G, RR, S, I, SC, d = (r[k] for k in ["totals", "campaigns", "age", "gender", "rate_ratios", "segments", "interest", "scenario", "data"])
    main = C[str(r["main_campaign"])]
    Z = r["zero_spend"]
    camp_rows = "\n".join(f"| {cid} | {c['ads']:,.0f} | {c['ad_sets']:,.0f} | {c['spend']:,.0f} | {p(c['spend_share'])} | {p(c['ctr'], 3)} | "
                          f"{c['cpc']:.2f} | {c['purchases']:,.0f} | {c['cost_per_purchase']:.2f} | {p(c['approval_rate'])} |" for cid, c in C.items())
    age_rows = "\n".join(f"| {a} | {v['spend']:,.0f} | {p(v['spend_share'])} | {v['purchases']:,.0f} | {p(v['purchase_share'])} | {p(v['ctr'], 3)} | "
                         f"{v['cost_per_purchase']:.1f} | {r['age_ci'][a][0]:.1f} to {r['age_ci'][a][1]:.1f} |" for a, v in A.items())
    gen_rows = "\n".join(f"| {g} | {v['spend']:,.0f} | {p(v['spend_share'])} | {v['purchases']:,.0f} | {p(v['ctr'], 3)} | {v['cost_per_purchase']:.1f} | "
                         f"{r['gender_ci'][g][0]:.1f} to {r['gender_ci'][g][1]:.1f} |" for g, v in G.items())
    rr_rows = "\n".join(f"| {k} | {v['rate_ratio']:.2f} | {v['low']:.2f} to {v['high']:.2f} | {v['p_value']:.1e} |" for k, v in RR.items() if not k.startswith("_"))
    v = {
        "ads": f"{d['ads']:,}", "cols": d["raw_columns"], "ad_sets": d["ad_sets"], "camps": d["campaigns"], "interests": d["interests"],
        "imp": f"{T['impressions']:,.0f}", "imp_m": f"{T['impressions'] / 1e6:,.0f}", "clicks": f"{T['clicks']:,.0f}", "spend": f"{T['spend']:,.0f}",
        "enq": f"{T['enquiries']:,.0f}", "pur": f"{T['purchases']:,.0f}", "ctr": p(T["ctr"], 3), "cpc": f"{T['cpc']:.2f}",
        "cpp": f"{T['cost_per_purchase']:.2f}", "appr": p(T["approval_rate"]),
        "main": r["main_campaign"], "main_share": p(main["spend_share"]), "main_cpp": f"{main['cost_per_purchase']:.1f}",
        "camp_rows": camp_rows, "age_rows": age_rows, "gen_rows": gen_rows, "rr_rows": rr_rows,
        "a45_spend": p(A["45-49"]["spend_share"]), "a45_pur": p(A["45-49"]["purchase_share"]), "a45_cpp": f"{A['45-49']['cost_per_purchase']:.0f}",
        "a30_spend": p(A["30-34"]["spend_share"]), "a30_pur": p(A["30-34"]["purchase_share"]), "a30_cpp": f"{A['30-34']['cost_per_purchase']:.0f}",
        "age_mult": f"{A['45-49']['cost_per_purchase'] / A['30-34']['cost_per_purchase']:.1f}",
        "rr45": f"{RR['45-49']['rate_ratio']:.2f}", "rrf": f"{RR['Female']['rate_ratio']:.2f}", "rr_n": RR["_n_ads"],
        "best": S["best"], "best_cpp": f"{S['best_cpp']:.1f}", "worst": S["worst"], "worst_cpp": f"{S['worst_cpp']:.1f}",
        "seg_mult": f"{S['worst_cpp'] / S['best_cpp']:.1f}", "seg_rho": f"{S['ctr_vs_cpp_spearman']:+.2f}", "seg_p": f"{S['ctr_vs_cpp_p']:.3f}",
        "int_n": I["n_with_10plus_purchases"], "int_rho": f"{I['spearman_ctr_vs_cpp']:+.2f}", "int_p": f"{I['p_value']:.2f}",
        "int_min": f"{I['cpp_min']:.0f}", "int_max": f"{I['cpp_max']:.0f}",
        "moved": f"{SC['moved_spend']:,.0f}", "lost": f"{SC['lost_purchases']:.0f}", "donors": " and ".join(SC["donors"]), "receivers": " and ".join(SC["receivers"]),
        "net1": f"{SC['penalty_1.0']['net_extra_purchases']:.0f}", "up1": p(SC["penalty_1.0"]["uplift"]), "new1": f"{SC['penalty_1.0']['new_cost_per_purchase']:.1f}",
        "net15": f"{SC['penalty_1.5']['net_extra_purchases']:.0f}", "up15": p(SC["penalty_1.5"]["uplift"]), "new15": f"{SC['penalty_1.5']['new_cost_per_purchase']:.1f}",
        "zero_click": d["zero_click_ads"], "enq_no_click": d["enquiries_without_clicks"], "enq_gt_click": d["enquiries_above_clicks"],
        "c936": f"{C['936']['cost_per_purchase']:.1f}", "c916": f"{C['916']['cost_per_purchase']:.1f}",
        "small_share": p(C["936"]["spend_share"] + C["916"]["spend_share"]),
        "zero_spend": d["zero_spend_ads"], "enq_ads": f"{d['ads_with_enquiries']:,}", "enq_ads_share": p(d["ads_with_enquiries"] / d["ads"]),
        "z936_ads": Z["936"]["zero_spend_ads"], "n936_ads": f"{C['936']['ads']:,.0f}", "z936_pur": Z["936"]["zero_spend_purchases"],
        "z936_share": p(Z["936"]["zero_spend_purchase_share"], 0), "c936_paid": f"{Z['936']['cpp_paid_ads_only']:.1f}",
        "c916_paid": f"{Z['916']['cpp_paid_ads_only']:.1f}", "z1178_pur": Z[str(r["main_campaign"])]["zero_spend_purchases"],
    }
    text = (ROOT / "reports" / "README_template.md").read_text()
    for k, val in v.items():
        text = text.replace("{{" + k + "}}", str(val))
    assert "{{" not in text, text[text.index("{{"): text.index("{{") + 40]
    (ROOT / "README.md").write_text(text)
    return ROOT / "README.md"


if __name__ == "__main__":
    print(render())
