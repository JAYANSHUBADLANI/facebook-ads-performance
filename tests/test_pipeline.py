import math
import sys
from pathlib import Path

import duckdb
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import analysis  # noqa: E402
import load  # noqa: E402

HEADER = "ad_id,xyz_campaign_id,fb_campaign_id,age,gender,interest,Impressions,Clicks,Spent,Total_Conversion,Approved_Conversion"
ROWS = ["1,1178,10,30-34,M,15,1000,2,3.0,2,1",
        "2,1178,10,45-49,F,16,5000,9,12.5,1,0",
        "3,936,11,35-39,F,15,800,0,0,1,1"]


@pytest.fixture()
def built(tmp_path):
    raw = tmp_path / "raw.csv"
    raw.write_text(HEADER + "\n" + "\n".join(ROWS) + "\n")
    out = tmp_path / "ads.parquet"
    stats = load.build(raw, out)
    return stats, duckdb.connect().execute(f"SELECT * FROM '{out}' ORDER BY ad_id").df()


def test_columns_renamed_and_gender_spelled_out(built):
    _, df = built
    assert df["gender"].tolist() == ["Male", "Female", "Female"]
    assert df[["enquiries", "purchases"]].sum().tolist() == [4, 2]


def test_attribution_quirks_are_counted(built):
    stats, _ = built
    assert stats["zero_click_ads"] == 1 and stats["enquiries_without_clicks"] == 1
    assert stats["purchases_above_enquiries"] == 0
    assert stats["zero_spend_ads"] == 1 and stats["ads_with_enquiries"] == 3


def test_zero_spend_purchases_are_split_out(built, tmp_path):
    con = duckdb.connect()
    con.execute(f"CREATE VIEW ads AS SELECT * FROM '{tmp_path / 'ads.parquet'}'")
    z = analysis.zero_spend_check(con, save=False)
    # campaign 936's only ad spent nothing but holds a purchase, so it has no paid-ads cost
    assert z[936]["zero_spend_purchases"] == 1 and z[936]["zero_spend_purchase_share"] == 1.0
    assert math.isnan(z[936]["cpp_paid_ads_only"])
    assert z[1178]["zero_spend_ads"] == 0
    assert z[1178]["cpp_paid_ads_only"] == pytest.approx(15.5 / 1)


def test_bootstrap_ratio_matches_point_estimate_and_brackets_it():
    df = pd.DataFrame({"g": ["a"] * 40 + ["b"] * 40, "spend": [10.0] * 80,
                       "purchases": [1, 0] * 20 + [1] * 40})
    out = analysis.boot_cpp(df, "g").set_index("g")
    assert out.loc["a", "cost_per_purchase"] == pytest.approx(20.0)
    assert out.loc["b", "cost_per_purchase"] == pytest.approx(10.0)
    assert out.loc["a", "cpp_low"] < 20 < out.loc["a", "cpp_high"]


def test_budget_scenario_keeps_spend_and_adds_purchases_when_receivers_cheaper():
    seg = pd.DataFrame({"age_band": ["30-34", "30-34", "45-49", "45-49"], "gender": ["Male", "Female", "Male", "Female"],
                        "spend": [100.0, 100.0, 100.0, 100.0], "purchases": [10, 5, 2, 1]})
    seg["cost_per_purchase"] = seg["spend"] / seg["purchases"]
    s = analysis.budget_scenario(seg)
    assert s["moved_spend"] == pytest.approx(40.0)
    assert s["lost_purchases"] == pytest.approx(0.2 * 100 / 50 + 0.2 * 100 / 100)
    assert s["penalty_1.0"]["net_extra_purchases"] > s["penalty_1.5"]["net_extra_purchases"] > 0


def test_sql_queries_parse():
    q = analysis.load_queries()
    assert {"totals", "by_campaign", "by_age", "by_gender", "by_segment", "funnel"} <= set(q)
