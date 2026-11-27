"""Load the raw Facebook ad export into a clean, typed ad-level table.

One row per ad. Fields: ad and campaign IDs, the audience it targeted (age band,
gender, Facebook interest code), and its delivery and results: impressions, clicks,
spend, total conversions (people who enquired about the product) and approved
conversions (people who went on to buy). Output: data/processed/ads.parquet
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "KAG_conversion_data.csv"
OUT = ROOT / "data" / "processed" / "ads.parquet"

BUILD_SQL = """
CREATE OR REPLACE TABLE ads AS
SELECT
    CAST(ad_id AS BIGINT)               AS ad_id,
    CAST(xyz_campaign_id AS INTEGER)    AS campaign_id,
    CAST(fb_campaign_id AS INTEGER)     AS ad_set_id,
    age                                 AS age_band,
    CASE gender WHEN 'M' THEN 'Male' WHEN 'F' THEN 'Female' END AS gender,
    CAST(interest AS INTEGER)           AS interest_id,
    CAST(Impressions AS BIGINT)         AS impressions,
    CAST(Clicks AS INTEGER)             AS clicks,
    CAST(Spent AS DOUBLE)               AS spend,
    CAST(Total_Conversion AS INTEGER)   AS enquiries,
    CAST(Approved_Conversion AS INTEGER) AS purchases
FROM read_csv(?, header = true)
"""


def build(raw: Path = RAW, out: Path = OUT) -> dict:
    con = duckdb.connect()
    con.execute(BUILD_SQL, [str(raw)])
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY ads TO '{out}' (FORMAT PARQUET)")
    s = con.execute("""
        SELECT COUNT(*), COUNT(DISTINCT ad_id), COUNT(DISTINCT ad_set_id), COUNT(DISTINCT campaign_id),
               COUNT(DISTINCT interest_id),
               SUM(CASE WHEN clicks = 0 THEN 1 ELSE 0 END),
               SUM(CASE WHEN clicks = 0 AND enquiries > 0 THEN 1 ELSE 0 END),
               SUM(CASE WHEN enquiries > clicks THEN 1 ELSE 0 END),
               SUM(CASE WHEN purchases > enquiries THEN 1 ELSE 0 END),
               SUM(CASE WHEN clicks > 0 AND spend = 0 THEN 1 ELSE 0 END),
               SUM(CASE WHEN spend = 0 THEN 1 ELSE 0 END),
               SUM(CASE WHEN enquiries > 0 THEN 1 ELSE 0 END)
        FROM ads""").fetchone()
    raw_cols = len(con.execute("SELECT * FROM read_csv(?, header = true) LIMIT 0", [str(raw)]).description)
    keys = ["ads", "unique_ads", "ad_sets", "campaigns", "interests", "zero_click_ads", "enquiries_without_clicks",
            "enquiries_above_clicks", "purchases_above_enquiries", "clicks_without_spend", "zero_spend_ads",
            "ads_with_enquiries"]
    return {"raw_columns": raw_cols, **dict(zip(keys, s))}


if __name__ == "__main__":
    print(build())
