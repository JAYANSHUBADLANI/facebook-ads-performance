"""Run the KPI queries, test the segment differences, size a budget shift, save outputs."""
import json
import re
from pathlib import Path

import duckdb
import matplotlib
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PARQUET = ROOT / "data" / "processed" / "ads.parquet"
SQL = ROOT / "sql" / "kpis.sql"
TABLES = ROOT / "reports" / "tables"
FIGS = ROOT / "reports" / "figures"
MAIN_CAMPAIGN = 1178          # the campaign carrying 95% of spend; segment analysis runs inside it
SHIFT_SHARE = 0.20            # share of the worst segments' spend moved in the scenario
PENALTIES = (1.0, 1.5)        # receiving segments at their current cost, and at 50% worse (diminishing returns)
N_BOOT = 5000
BLUE, GREY, ORANGE, DARK = "#1f5fa8", "#b8bec6", "#e07b24", "#2b2b2b"


def load_queries(path: Path = SQL) -> dict:
    blocks = re.split(r"^-- name:\s*(\w+)\s*$", path.read_text(), flags=re.M)
    return {blocks[i]: blocks[i + 1].strip().rstrip(";") for i in range(1, len(blocks), 2)}


def boot_cpp(df: pd.DataFrame, group: str, seed: int = 7) -> pd.DataFrame:
    """Cost per purchase per group with a 95% bootstrap interval, resampling ads within the group."""
    rng = np.random.default_rng(seed)
    rows = []
    for g, d in df.groupby(group):
        sp, pu = d["spend"].to_numpy(), d["purchases"].to_numpy()
        idx = rng.integers(0, len(d), size=(N_BOOT, len(d)))
        s, p = sp[idx].sum(1), pu[idx].sum(1)
        ratio = np.where(p > 0, s / np.maximum(p, 1), np.nan)
        rows.append({group: g, "cost_per_purchase": sp.sum() / pu.sum(),
                     "cpp_low": np.nanpercentile(ratio, 2.5), "cpp_high": np.nanpercentile(ratio, 97.5)})
    return pd.DataFrame(rows)


def poisson_rate_ratios(df: pd.DataFrame) -> dict:
    """Purchases per unit of spend by age and gender, holding interest fixed (Poisson, log-spend offset)."""
    d = df[df["spend"] > 0].copy()
    m = smf.glm("purchases ~ C(age_band, Treatment('30-34')) + C(gender, Treatment('Male')) + C(interest_id)",
                data=d, family=sm.families.Poisson(), offset=np.log(d["spend"])).fit(cov_type="HC1")
    out = {}
    for name in m.params.index:
        if name.startswith("C(age_band") or name.startswith("C(gender"):
            label = name.split("[T.")[1].rstrip("]")
            lo, hi = m.conf_int().loc[name]
            out[label] = {"rate_ratio": float(np.exp(m.params[name])), "low": float(np.exp(lo)),
                          "high": float(np.exp(hi)), "p_value": float(m.pvalues[name])}
    out["_n_ads"] = int(len(d))
    return out


def zero_spend_check(con, save: bool = True) -> dict:
    """Per campaign: how many ads have zero spend, the purchases credited to them, and cost per purchase without them.

    Facebook can credit conversions to an ad that recorded no spend (view-through or delayed attribution). Those
    purchases lower cost per purchase without costing anything, so the headline number is shown both ways.
    """
    df = con.execute("""
        SELECT campaign_id,
               SUM(CASE WHEN spend = 0 THEN 1 ELSE 0 END)          AS zero_spend_ads,
               SUM(CASE WHEN spend = 0 THEN purchases ELSE 0 END)  AS zero_spend_purchases,
               SUM(purchases)                                      AS purchases,
               SUM(spend) / NULLIF(SUM(CASE WHEN spend > 0 THEN purchases ELSE 0 END), 0) AS cpp_paid_ads_only
        FROM ads GROUP BY campaign_id ORDER BY campaign_id""").df()
    if save:
        df.to_csv(TABLES / "zero_spend_by_campaign.csv", index=False)
    return {int(row.campaign_id): {"zero_spend_ads": int(row.zero_spend_ads), "zero_spend_purchases": int(row.zero_spend_purchases),
                                   "zero_spend_purchase_share": float(row.zero_spend_purchases / row.purchases),
                                   "cpp_paid_ads_only": float(row.cpp_paid_ads_only)} for row in df.itertuples()}


def budget_scenario(seg: pd.DataFrame) -> dict:
    s = seg.sort_values("cost_per_purchase").reset_index(drop=True)
    receivers, donors = s.head(2), s.tail(2)
    moved = SHIFT_SHARE * donors["spend"].sum()
    lost = (SHIFT_SHARE * donors["spend"] / donors["cost_per_purchase"]).sum()
    w = receivers["spend"] / receivers["spend"].sum()
    out = {"moved_spend": float(moved), "lost_purchases": float(lost),
           "donors": [f"{a} {g}" for a, g in zip(donors["age_band"], donors["gender"])],
           "receivers": [f"{a} {g}" for a, g in zip(receivers["age_band"], receivers["gender"])],
           "baseline_purchases": float(s["purchases"].sum()), "baseline_spend": float(s["spend"].sum())}
    for pen in PENALTIES:
        gained = (moved * w / (receivers["cost_per_purchase"] * pen)).sum()
        net = gained - lost
        out[f"penalty_{pen}"] = {"gained": float(gained), "net_extra_purchases": float(net),
                                 "uplift": float(net / s["purchases"].sum()),
                                 "new_cost_per_purchase": float(s["spend"].sum() / (s["purchases"].sum() + net))}
    return out


def style(ax, title):
    ax.set_title(title, loc="left", fontsize=12, color=DARK, fontweight="bold")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)


def figures(t, age_ci, gender_ci, interest, scen):
    age = t["by_age"]
    fig, ax = plt.subplots(figsize=(9, 4.4)); x = np.arange(len(age))
    ax.bar(x - 0.2, age["spend_share"] * 100, 0.4, color=GREY, label="Share of spend")
    ax.bar(x + 0.2, age["purchase_share"] * 100, 0.4, color=BLUE, label="Share of purchases")
    ax.set_xticks(x, age["age_band"]); ax.set_ylabel("% of campaign total"); ax.legend(frameon=False)
    style(ax, "Budget goes to the oldest audience; purchases come from the youngest")
    fig.tight_layout(); fig.savefig(FIGS / "spend_vs_purchases_by_age.png", dpi=160); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(9, 4), gridspec_kw={"width_ratios": [2, 1]})
    for ax, d, col, ttl in ((axes[0], age_ci, "age_band", "By age"), (axes[1], gender_ci, "gender", "By gender")):
        err = np.vstack([d["cost_per_purchase"] - d["cpp_low"], d["cpp_high"] - d["cost_per_purchase"]])
        ax.bar(d[col], d["cost_per_purchase"], yerr=err, color=BLUE, ecolor=DARK, capsize=4)
        for i, v in enumerate(d["cost_per_purchase"]):
            ax.text(i, v * 0.5, f"{v:.0f}", ha="center", color="white", fontweight="bold")
        style(ax, ttl)
    axes[0].set_ylabel("Cost per purchase (bars: 95% interval)")
    fig.suptitle("Cost per purchase in the main campaign", x=0.02, ha="left", fontweight="bold", color=DARK)
    fig.tight_layout(); fig.savefig(FIGS / "cost_per_purchase.png", dpi=160); plt.close(fig)

    seg = t["by_segment"].pivot(index="age_band", columns="gender", values="cost_per_purchase")
    fig, ax = plt.subplots(figsize=(6, 4.2))
    im = ax.imshow(seg.values, cmap="Blues")
    ax.set_xticks(range(seg.shape[1]), seg.columns); ax.set_yticks(range(seg.shape[0]), seg.index)
    for i in range(seg.shape[0]):
        for j in range(seg.shape[1]):
            v = seg.values[i, j]
            ax.text(j, i, f"{v:.0f}", ha="center", va="center", color="white" if v > np.nanmean(seg.values) else DARK, fontsize=11)
    fig.colorbar(im, ax=ax, shrink=0.8, label="Cost per purchase")
    ax.set_title("Cost per purchase by audience", loc="left", fontweight="bold", color=DARK)
    fig.tight_layout(); fig.savefig(FIGS / "segment_heatmap.png", dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.scatter(interest["ctr"] * 100, interest["cost_per_purchase"], s=interest["spend"] / 40, color=BLUE, alpha=0.6, edgecolor="white")
    ax.set_xlabel("Click-through rate (%)"); ax.set_ylabel("Cost per purchase")
    style(ax, "Interests with a higher click-through rate tend to cost more per purchase (bubble = spend)")
    fig.tight_layout(); fig.savefig(FIGS / "ctr_vs_cost_by_interest.png", dpi=160); plt.close(fig)

    fu = t["funnel"]
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.barh(fu["stage"][::-1], np.log10(fu["volume"][::-1]), color=[ORANGE, BLUE, BLUE, BLUE])
    for i, v in enumerate(fu["volume"][::-1]):
        ax.text(np.log10(v) + 0.05, i, f"{v:,.0f}", va="center")
    ax.set_xlabel("Volume (log scale)"); ax.set_xticks([])
    style(ax, "Ad funnel, all three campaigns")
    fig.tight_layout(); fig.savefig(FIGS / "funnel.png", dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 3.8))
    base = scen["baseline_purchases"]
    vals = [base] + [base + scen[f"penalty_{p}"]["net_extra_purchases"] for p in PENALTIES]
    labels = ["Current split", "Shift 20%, receivers\nat today's cost", "Shift 20%, receivers\n50% more expensive"]
    ax.bar(labels, vals, color=[GREY, BLUE, BLUE])
    for i, v in enumerate(vals):
        ax.text(i, v + 5, f"{v:,.0f}", ha="center", fontweight="bold")
    ax.set_ylabel("Purchases, same total spend"); ax.set_ylim(0, max(vals) * 1.15)
    style(ax, "Same budget, more purchases: moving spend to the cheapest audiences")
    fig.tight_layout(); fig.savefig(FIGS / "budget_scenario.png", dpi=160); plt.close(fig)


def main(load_stats: dict) -> dict:
    TABLES.mkdir(parents=True, exist_ok=True); FIGS.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"CREATE VIEW ads AS SELECT * FROM '{PARQUET}'")
    con.execute(f"CREATE VIEW main_campaign AS SELECT * FROM ads WHERE campaign_id = {MAIN_CAMPAIGN}")
    t = {}
    for name, q in load_queries().items():
        t[name] = con.execute(q).df()
        t[name].to_csv(TABLES / f"{name}.csv", index=False)
    mc = con.execute("SELECT * FROM main_campaign").df()
    age_ci, gender_ci = boot_cpp(mc, "age_band"), boot_cpp(mc, "gender")
    age_ci.to_csv(TABLES / "cost_per_purchase_age_ci.csv", index=False)
    gender_ci.to_csv(TABLES / "cost_per_purchase_gender_ci.csv", index=False)
    rr = poisson_rate_ratios(mc)
    interest = t["by_interest"][t["by_interest"]["purchases"] >= 10].copy()
    rho, rho_p = stats.spearmanr(interest["ctr"], interest["cost_per_purchase"])
    seg_corr = stats.spearmanr(t["by_segment"]["ctr"], t["by_segment"]["cost_per_purchase"])
    scen = budget_scenario(t["by_segment"])
    zero = zero_spend_check(con)
    figures(t, age_ci, gender_ci, interest, scen)

    tot, camp = t["totals"].iloc[0], t["by_campaign"].set_index("campaign_id")
    age, gen = t["by_age"].set_index("age_band"), t["by_gender"].set_index("gender")
    seg = t["by_segment"]
    r = {
        "data": load_stats,
        "totals": {k: float(tot[k]) for k in tot.index},
        "campaigns": {int(c): {k: float(camp.loc[c, k]) for k in ["ads", "ad_sets", "spend", "spend_share", "purchases", "ctr", "cpc", "cost_per_purchase", "approval_rate"]} for c in camp.index},
        "main_campaign": MAIN_CAMPAIGN,
        "age": {a: {k: float(age.loc[a, k]) for k in ["spend", "spend_share", "purchases", "purchase_share", "ctr", "cpc", "cost_per_purchase", "approval_rate"]} for a in age.index},
        "age_ci": {row.age_band: [float(row.cpp_low), float(row.cpp_high)] for row in age_ci.itertuples()},
        "gender": {g: {k: float(gen.loc[g, k]) for k in ["spend", "spend_share", "purchases", "purchase_share", "ctr", "cpc", "cost_per_purchase", "approval_rate"]} for g in gen.index},
        "gender_ci": {row.gender: [float(row.cpp_low), float(row.cpp_high)] for row in gender_ci.itertuples()},
        "rate_ratios": rr,
        "segments": {"best": f"{seg.iloc[0].age_band} {seg.iloc[0].gender}", "best_cpp": float(seg.iloc[0].cost_per_purchase),
                     "worst": f"{seg.iloc[-1].age_band} {seg.iloc[-1].gender}", "worst_cpp": float(seg.iloc[-1].cost_per_purchase),
                     "ctr_vs_cpp_spearman": float(seg_corr.statistic), "ctr_vs_cpp_p": float(seg_corr.pvalue)},
        "interest": {"n_with_10plus_purchases": int(len(interest)), "spearman_ctr_vs_cpp": float(rho), "p_value": float(rho_p),
                     "n_interests_main": int(len(t["by_interest"])),
                     "cpp_min": float(interest["cost_per_purchase"].min()), "cpp_max": float(interest["cost_per_purchase"].max())},
        "scenario": scen,
        "zero_spend": zero,
        "funnel": {row.stage: float(row.volume) for row in t["funnel"].itertuples()},
    }
    (ROOT / "reports" / "results.json").write_text(json.dumps(r, indent=2))
    return r


if __name__ == "__main__":
    from load import build
    print(json.dumps(main(build()), indent=2))
