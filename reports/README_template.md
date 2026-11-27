# Facebook Ads: Campaign Performance and Budget Allocation

**Which audiences turn ad spend into customers, and how should the budget move?**

An anonymised company's Facebook ad export: {{ads}} ads across {{camps}} campaigns, each targeted at
an age band, a gender and an interest, with its impressions, clicks, spend, enquiries and purchases.
This project reads it the way a media analyst would for a campaign review: set the KPIs, find where
cost per purchase differs, check the differences are real and not a side effect of targeting, and
size what a budget shift would be worth. Deliverables are an Excel workbook with a budget calculator
and a 10-slide deck.

## The answer

The main campaign ({{main}}, {{main_share}} of spend) gives its largest share of budget to the
audience that is most expensive per purchase. 45-49 year olds take {{a45_spend}} of spend and bring
{{a45_pur}} of purchases at **{{a45_cpp}}** per purchase; 30-34 year olds take {{a30_spend}} and bring
{{a30_pur}} at **{{a30_cpp}}**. Click-through rate hides this, because the expensive audiences click
the most. Moving 20% of the two worst audiences' spend to the two cheapest adds an estimated
**{{net15}} to {{net1}} purchases ({{up15}} to {{up1}}) at the same total spend**.

## Deliverables

| File | What it is |
|---|---|
| `reports/FB_Ads_Performance_Dashboard.xlsx` | Dashboard with KPI tiles and native charts; Campaigns, Age, Gender, Segments and Interests sheets where every KPI is a formula over raw counts, with cost per purchase colour-scaled; a **Budget shift** sheet where the share moved and a cost penalty are editable inputs. |
| `reports/FB_Ads_Insights.pptx` | 10-slide deck: summary, campaign KPIs, four findings, budget scenario, recommendations, appendix. |
| `sql/kpis.sql` | KPI queries, run with DuckDB. |
| `reports/tables/*.csv`, `reports/results.json` | Every number in this README and the deck. |

## The data

Kaggle's *Sales Conversion Optimization* dataset (`KAG_conversion_data.csv`): **{{ads}} ads x {{cols}}
fields**, {{ad_sets}} ad sets, {{camps}} campaigns, {{interests}} Facebook interest codes, {{imp}} impressions,
{{clicks}} clicks, {{enq}} enquiries and {{pur}} purchases on {{spend}} of spend. The source does not state the
currency, so spend is shown in its own units.

| Field | Meaning here |
|---|---|
| Total_Conversion | **Enquiries**: people who enquired about the product after seeing the ad |
| Approved_Conversion | **Purchases**: people who went on to buy. The KPI the budget is judged on |
| interest | Facebook interest code; names are not given |

Data checks (`src/load.py`): {{zero_click}} ads have zero clicks, and {{enq_no_click}} of them still have
enquiries; {{enq_gt_click}} ads have more enquiries than clicks. Facebook credits conversions to people who
saw an ad and converted later without clicking, so conversions are never divided by clicks here.
The same {{zero_spend}} zero-click ads also have zero spend. {{enq_ads}} of all {{ads}} ads ({{enq_ads_share}}) have at least one
enquiry, one of them on just 87 impressions. Real delivery rarely looks like that, so treat the export's
conversion credit as generous. Cost per purchase (spend / purchases) is the main KPI.
No rows were dropped.

## KPIs by campaign

| Campaign | Ads | Ad sets | Spend | Spend share | CTR | CPC | Purchases | Cost / purchase | Approval rate |
|---|---|---|---|---|---|---|---|---|---|
{{camp_rows}}

Campaigns 936 and 916 look far cheaper ({{c936}} and {{c916}} per purchase) but together spent
{{small_share}} of the budget. Part of that is credit on ads that spent nothing: in campaign 936,
{{z936_ads}} of {{n936_ads}} ads have zero spend and carry {{z936_pur}} of its purchases ({{z936_share}}). Counting only
ads that spent money, 936 costs {{c936_paid}} per purchase and 916 costs {{c916_paid}}. In campaign {{main}} the same
adjustment barely moves the number ({{z1178_pur}} purchases on zero-spend ads). Both small campaigns are still
cheaper than {{main}}, but cost per purchase usually rises with spend, so they are candidates to test at a
bigger budget and give no guarantee that the low cost would hold. About a third of enquiries become purchases in every
campaign ({{appr}} overall), so audiences differ in how many buyers they reach, not in how well they close.
The rest of the analysis is inside campaign {{main}}, so that differences between products and creatives
across campaigns do not mix into the audience comparison.

## Finding 1: cost per purchase climbs with age, and so does spend

| Age | Spend | Share of spend | Purchases | Share of purchases | CTR | Cost / purchase | 95% interval |
|---|---|---|---|---|---|---|---|
{{age_rows}}

![Spend vs purchases by age](reports/figures/spend_vs_purchases_by_age.png)

A purchase from a 45-49 year old costs {{age_mult}}x one from a 30-34 year old. The intervals come from
5,000 bootstrap resamples of ads within each age band and do not overlap.

| Gender | Spend | Share of spend | Purchases | CTR | Cost / purchase | 95% interval |
|---|---|---|---|---|---|---|
{{gen_rows}}

![Cost per purchase](reports/figures/cost_per_purchase.png)

## Finding 2: the gap is not explained by interest targeting

Different age bands were shown ads for different interests, so the age gap could be an interest effect.
A Poisson regression of purchases on age, gender and interest, with log(spend) as the offset
({{rr_n}} ads with spend, robust standard errors), holds interest fixed. Rate ratios are purchases per
unit of spend relative to 30-34 men:

| Group | Rate ratio | 95% interval | p value |
|---|---|---|---|
{{rr_rows}}

With interest held fixed, 45-49 year olds still buy {{rr45}}x as much per unit of spend as 30-34 year olds,
and women {{rrf}}x as much as men.

## Finding 3: click-through rate points the wrong way

Across the 8 age x gender audiences, CTR and cost per purchase rise together (Spearman {{seg_rho}},
p = {{seg_p}}): the audiences that click most are the most expensive per purchase. Across the {{int_n}}
interests with at least 10 purchases the same direction holds, more weakly (Spearman {{int_rho}}, p = {{int_p}}).
A campaign optimised or reported on clicks would move budget toward the wrong people.

![CTR vs cost](reports/figures/ctr_vs_cost_by_interest.png)

The cheapest audience, {{best}}, costs {{best_cpp}} per purchase; the most expensive, {{worst}}, costs
{{worst_cpp}}, a {{seg_mult}}x spread.

![Segments](reports/figures/segment_heatmap.png)

## Finding 4: what a budget shift is worth

Scenario: move 20% of the spend of the two most expensive audiences ({{donors}}) to the two cheapest
({{receivers}}), split by their current spend, keeping total spend fixed. That moves {{moved}}; the donors
lose {{lost}} purchases at their historical cost.

| Assumption for the receiving audiences | Net extra purchases | Uplift | Cost per purchase |
|---|---|---|---|
| Keep today's cost per purchase | +{{net1}} | {{up1}} | {{main_cpp}} to {{new1}} |
| Get 50% more expensive as spend grows | +{{net15}} | {{up15}} | {{main_cpp}} to {{new15}} |

![Budget scenario](reports/figures/budget_scenario.png)

The workbook's Budget shift sheet recalculates this for any share moved and any cost penalty.

## Recommendations

1. **Rebalance age targeting** from 40-49 toward 30-34, in steps of about 10% of budget, checking cost per purchase after each.
2. **Optimise and report on cost per purchase,** not clicks or CTR.
3. **Test campaign 936 at a larger budget** for a fixed period; it costs {{c936_paid}} per purchase on ads that spent money ({{c936}} with zero-spend ads counted), against {{main_cpp}} for {{main}}.
4. **Prune interest codes:** within the main campaign they range from {{int_min}} to {{int_max}} per purchase.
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
