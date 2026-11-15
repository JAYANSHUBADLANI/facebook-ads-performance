-- KPI queries for the Facebook ad export, run by src/analysis.py on data/processed/ads.parquet.
-- Each block starts with "-- name: <table>".
--
-- KPI definitions
--   CTR                = clicks / impressions
--   CPC                = spend / clicks
--   CPM                = spend / impressions * 1000
--   enquiry cost       = spend / enquiries (Total_Conversion in the source)
--   cost per purchase  = spend / purchases (Approved_Conversion), the KPI the budget is judged on
--   approval rate      = purchases / enquiries
-- Conversions are counted by Facebook's attribution, which includes people who saw an ad and
-- converted later without clicking, so purchases are divided by spend, never by clicks.

-- name: totals
SELECT COUNT(*) AS ads, SUM(impressions) AS impressions, SUM(clicks) AS clicks, SUM(spend) AS spend,
       SUM(enquiries) AS enquiries, SUM(purchases) AS purchases,
       SUM(clicks) * 1.0 / SUM(impressions) AS ctr, SUM(spend) / SUM(clicks) AS cpc,
       SUM(spend) / SUM(impressions) * 1000 AS cpm, SUM(spend) / SUM(enquiries) AS cost_per_enquiry,
       SUM(spend) / SUM(purchases) AS cost_per_purchase, SUM(purchases) * 1.0 / SUM(enquiries) AS approval_rate
FROM ads;

-- name: by_campaign
SELECT campaign_id, COUNT(*) AS ads, COUNT(DISTINCT ad_set_id) AS ad_sets,
       SUM(impressions) AS impressions, SUM(clicks) AS clicks, SUM(spend) AS spend,
       SUM(spend) / SUM(SUM(spend)) OVER () AS spend_share,
       SUM(enquiries) AS enquiries, SUM(purchases) AS purchases,
       SUM(clicks) * 1.0 / SUM(impressions) AS ctr, SUM(spend) / NULLIF(SUM(clicks), 0) AS cpc,
       SUM(spend) / NULLIF(SUM(purchases), 0) AS cost_per_purchase,
       SUM(purchases) * 1.0 / NULLIF(SUM(enquiries), 0) AS approval_rate
FROM ads GROUP BY campaign_id ORDER BY spend DESC;

-- name: by_age
SELECT age_band, COUNT(*) AS ads, SUM(impressions) AS impressions, SUM(clicks) AS clicks, SUM(spend) AS spend,
       SUM(spend) / SUM(SUM(spend)) OVER () AS spend_share,
       SUM(enquiries) AS enquiries, SUM(purchases) AS purchases,
       SUM(purchases) * 1.0 / SUM(SUM(purchases)) OVER () AS purchase_share,
       SUM(clicks) * 1.0 / SUM(impressions) AS ctr, SUM(spend) / NULLIF(SUM(clicks), 0) AS cpc,
       SUM(spend) / NULLIF(SUM(purchases), 0) AS cost_per_purchase,
       SUM(purchases) * 1.0 / NULLIF(SUM(enquiries), 0) AS approval_rate
FROM main_campaign GROUP BY age_band ORDER BY age_band;

-- name: by_gender
SELECT gender, COUNT(*) AS ads, SUM(impressions) AS impressions, SUM(clicks) AS clicks, SUM(spend) AS spend,
       SUM(spend) / SUM(SUM(spend)) OVER () AS spend_share,
       SUM(enquiries) AS enquiries, SUM(purchases) AS purchases,
       SUM(purchases) * 1.0 / SUM(SUM(purchases)) OVER () AS purchase_share,
       SUM(clicks) * 1.0 / SUM(impressions) AS ctr, SUM(spend) / NULLIF(SUM(clicks), 0) AS cpc,
       SUM(spend) / NULLIF(SUM(purchases), 0) AS cost_per_purchase,
       SUM(purchases) * 1.0 / NULLIF(SUM(enquiries), 0) AS approval_rate
FROM main_campaign GROUP BY gender ORDER BY gender;

-- name: by_segment
SELECT age_band, gender, COUNT(*) AS ads, SUM(impressions) AS impressions, SUM(clicks) AS clicks,
       SUM(spend) AS spend, SUM(spend) / SUM(SUM(spend)) OVER () AS spend_share,
       SUM(enquiries) AS enquiries, SUM(purchases) AS purchases,
       SUM(clicks) * 1.0 / SUM(impressions) AS ctr,
       SUM(spend) / NULLIF(SUM(purchases), 0) AS cost_per_purchase
FROM main_campaign GROUP BY age_band, gender ORDER BY cost_per_purchase;

-- name: by_interest
SELECT interest_id, COUNT(*) AS ads, SUM(impressions) AS impressions, SUM(clicks) AS clicks, SUM(spend) AS spend,
       SUM(spend) / SUM(SUM(spend)) OVER () AS spend_share, SUM(enquiries) AS enquiries, SUM(purchases) AS purchases,
       SUM(clicks) * 1.0 / SUM(impressions) AS ctr,
       SUM(spend) / NULLIF(SUM(purchases), 0) AS cost_per_purchase
FROM main_campaign GROUP BY interest_id ORDER BY spend DESC;

-- name: funnel
SELECT 'Impressions' AS stage, 1 AS step, SUM(impressions) AS volume FROM ads
UNION ALL SELECT 'Clicks', 2, SUM(clicks) FROM ads
UNION ALL SELECT 'Enquiries', 3, SUM(enquiries) FROM ads
UNION ALL SELECT 'Purchases', 4, SUM(purchases) FROM ads
ORDER BY step;
