# Facebook Ads: Campaign Performance and Budget Allocation

**Which audiences turn ad spend into customers, and how should the budget move?**

An anonymised company's Facebook ad export: 1,143 ads across 3 campaigns, each targeted at
an age band, a gender and an interest, with its impressions, clicks, spend, enquiries and purchases.
This project reads it the way a media analyst would for a campaign review: set the KPIs, find where
cost per purchase differs, check the differences are real and not a side effect of targeting, and
size what a budget shift would be worth. Deliverables are an Excel workbook with a budget calculator
and a 10-slide deck.

## The answer

The main campaign (1178, 94.8% of spend) gives its largest share of budget to the
audience that is most expensive per purchase. 45-49 year olds take 34.2% of spend and bring
19.4% of purchases at **113** per purchase; 30-34 year olds take 26.6% and bring
45.3% at **37**. Click-through rate hides this, because the expensive audiences click
the most. Moving 20% of the two worst audiences' spend to the two cheapest adds an estimated
**34 to 68 purchases (3.9% to 7.8%) at the same total spend**.

## Deliverables

| File | What it is |
|---|---|
| `reports/FB_Ads_Performance_Dashboard.xlsx` | Dashboard with KPI tiles and native charts; Campaigns, Age, Gender, Segments and Interests sheets where every KPI is a formula over raw counts, with cost per purchase colour-scaled; a **Budget shift** sheet where the share moved and a cost penalty are editable inputs. |
| `reports/FB_Ads_Insights.pptx` | 10-slide deck: summary, campaign KPIs, four findings, budget scenario, recommendations, appendix. |
| `sql/kpis.sql` | KPI queries, run with DuckDB. |
| `reports/tables/*.csv`, `reports/results.json` | Every number in this README and the deck. |

## The data

Kaggle's *Sales Conversion Optimization* dataset (`KAG_conversion_data.csv`): **1,143 ads x 11
fields**, 691 ad sets, 3 campaigns, 40 Facebook interest codes, 213,434,828 impressions,
38,165 clicks, 3,264 enquiries and 1,079 purchases on 58,705 of spend. The source does not state the
currency, so spend is shown in its own units.

| Field | Meaning here |
|---|---|
| Total_Conversion | **Enquiries**: people who enquired about the product after seeing the ad |
| Approved_Conversion | **Purchases**: people who went on to buy. The KPI the budget is judged on |
| interest | Facebook interest code; names are not given |

Data checks (`src/load.py`): 207 ads have zero clicks, and 204 of them still have
enquiries; 218 ads have more enquiries than clicks. Facebook credits conversions to people who
saw an ad and converted later without clicking, so conversions are never divided by clicks here.
The same 207 zero-click ads also have zero spend. 1,135 of all 1,143 ads (99.3%) have at least one
enquiry, one of them on just 87 impressions. Real delivery rarely looks like that, so treat the export's
conversion credit as generous. Cost per purchase (spend / purchases) is the main KPI.
No rows were dropped.

## KPIs by campaign

| Campaign | Ads | Ad sets | Spend | Spend share | CTR | CPC | Purchases | Cost / purchase | Approval rate |
|---|---|---|---|---|---|---|---|---|---|
| 1178 | 625 | 277 | 55,662 | 94.8% | 0.018% | 1.54 | 872 | 63.83 | 32.7% |
| 936 | 464 | 367 | 2,893 | 4.9% | 0.024% | 1.46 | 183 | 15.81 | 34.1% |
| 916 | 54 | 47 | 150 | 0.3% | 0.023% | 1.32 | 24 | 6.24 | 41.4% |

Campaigns 936 and 916 look far cheaper (15.8 and 6.2 per purchase) but together spent
5.2% of the budget. Part of that is credit on ads that spent nothing: in campaign 936,
176 of 464 ads have zero spend and carry 65 of its purchases (36%). Counting only
ads that spent money, 936 costs 24.5 per purchase and 916 costs 9.4. In campaign 1178 the same
adjustment barely moves the number (3 purchases on zero-spend ads). Both small campaigns are still
cheaper than 1178, but cost per purchase usually rises with spend, so they are candidates to test at a
bigger budget and give no guarantee that the low cost would hold. About a third of enquiries become purchases in every
campaign (33.1% overall), so audiences differ in how many buyers they reach, not in how well they close.
The rest of the analysis is inside campaign 1178, so that differences between products and creatives
across campaigns do not mix into the audience comparison.

## Finding 1: cost per purchase climbs with age, and so does spend

| Age | Spend | Share of spend | Purchases | Share of purchases | CTR | Cost / purchase | 95% interval |
|---|---|---|---|---|---|---|---|
| 30-34 | 14,786 | 26.6% | 395 | 45.3% | 0.014% | 37.4 | 32.4 to 43.7 |
| 35-39 | 10,705 | 19.2% | 167 | 19.2% | 0.017% | 64.1 | 54.3 to 76.3 |
| 40-44 | 11,123 | 20.0% | 141 | 16.2% | 0.019% | 78.9 | 63.6 to 100.1 |
| 45-49 | 19,049 | 34.2% | 169 | 19.4% | 0.021% | 112.7 | 93.4 to 139.8 |

![Spend vs purchases by age](reports/figures/spend_vs_purchases_by_age.png)

A purchase from a 45-49 year old costs 3.0x one from a 30-34 year old. The intervals come from
5,000 bootstrap resamples of ads within each age band and do not overlap.

| Gender | Spend | Share of spend | Purchases | CTR | Cost / purchase | 95% interval |
|---|---|---|---|---|---|---|
| Female | 32,052 | 57.6% | 391 | 0.020% | 82.0 | 71.7 to 95.1 |
| Male | 23,610 | 42.4% | 481 | 0.014% | 49.1 | 42.9 to 56.6 |

![Cost per purchase](reports/figures/cost_per_purchase.png)

## Finding 2: the gap is not explained by interest targeting

Different age bands were shown ads for different interests, so the age gap could be an interest effect.
A Poisson regression of purchases on age, gender and interest, with log(spend) as the offset
(613 ads with spend, robust standard errors), holds interest fixed. Rate ratios are purchases per
unit of spend relative to 30-34 men:

| Group | Rate ratio | 95% interval | p value |
|---|---|---|---|
| 35-39 | 0.58 | 0.47 to 0.73 | 2.8e-06 |
| 40-44 | 0.43 | 0.34 to 0.55 | 4.1e-12 |
| 45-49 | 0.33 | 0.27 to 0.42 | 1.8e-21 |
| Female | 0.61 | 0.52 to 0.72 | 1.2e-08 |

With interest held fixed, 45-49 year olds still buy 0.33x as much per unit of spend as 30-34 year olds,
and women 0.61x as much as men.

## Finding 3: click-through rate points the wrong way

Across the 8 age x gender audiences, CTR and cost per purchase rise together (Spearman +0.90,
p = 0.002): the audiences that click most are the most expensive per purchase. Across the 24
interests with at least 10 purchases the same direction holds, more weakly (Spearman +0.42, p = 0.04).
A campaign optimised or reported on clicks would move budget toward the wrong people.

![CTR vs cost](reports/figures/ctr_vs_cost_by_interest.png)

The cheapest audience, 30-34 Male, costs 30.8 per purchase; the most expensive, 45-49 Female, costs
137.8, a 4.5x spread.

![Segments](reports/figures/segment_heatmap.png)

## Finding 4: what a budget shift is worth

Scenario: move 20% of the spend of the two most expensive audiences (40-44 Female and 45-49 Female) to the two cheapest
(30-34 Male and 30-34 Female), split by their current spend, keeping total spend fixed. That moves 3,801; the donors
lose 33 purchases at their historical cost.

| Assumption for the receiving audiences | Net extra purchases | Uplift | Cost per purchase |
|---|---|---|---|
| Keep today's cost per purchase | +68 | 7.8% | 63.8 to 59.2 |
| Get 50% more expensive as spend grows | +34 | 3.9% | 63.8 to 61.4 |

![Budget scenario](reports/figures/budget_scenario.png)

The workbook's Budget shift sheet recalculates this for any share moved and any cost penalty.

## Recommendations

1. **Rebalance age targeting** from 40-49 toward 30-34, in steps of about 10% of budget, checking cost per purchase after each.
2. **Optimise and report on cost per purchase,** not clicks or CTR.
3. **Test campaign 936 at a larger budget** for a fixed period; it costs 24.5 per purchase on ads that spent money (15.8 with zero-spend ads counted), against 63.8 for 1178.
4. **Prune interest codes:** within the main campaign they range from 29 to 113 per purchase.
5. **Run a holdout test.** Conversions include view-through credit; an audience or geographic holdout would measure how many purchases the ads actually cause.

## How to run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
kaggle datasets download loveall/clicks-conversion-tracking -p data/raw --unzip
cd src && python run_all.py
pytest -q ../tests
```

The workbook is written with openpyxl, which stores formulas but not their results, so a freshly built
file shows empty cells in previews (Quick Look, phone, Drive) until a spreadsheet app recalculates it.
The committed copy was opened and saved once in Excel so the values are stored. Do the same after a rebuild.

## Limits

- Currency, dates and product are not in the source, so results are relative (which audience is cheaper), not absolute.
- One snapshot with no time dimension: no trend or pacing analysis is possible.
- The budget scenario assumes stable cost per purchase (or a fixed penalty); real audiences saturate, which is why the recommendation is to shift in steps.
- Interest codes have no names, so interest findings are about which codes to test, not what they mean.
