"""Build reports/FB_Ads_Insights.pptx from results.json and the figures."""
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIGS = ROOT / "reports" / "figures"
OUT = ROOT / "reports" / "FB_Ads_Insights.pptx"
NAVY, GREY, BLUE = RGBColor(0x1F, 0x3B, 0x5C), RGBColor(0x55, 0x5B, 0x63), RGBColor(0x1F, 0x5F, 0xA8)


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def add_title(slide, text, sub=None):
    tb = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(12.3), Inches(0.9))
    tb.text_frame.word_wrap = True
    p = tb.text_frame.paragraphs[0]; p.text, p.font.size, p.font.bold, p.font.color.rgb = text, Pt(24), True, NAVY
    if sub:
        s = slide.shapes.add_textbox(Inches(0.5), Inches(1.05), Inches(12.3), Inches(0.4))
        q = s.text_frame.paragraphs[0]; q.text, q.font.size, q.font.color.rgb = sub, Pt(13), GREY
    ln = slide.shapes.add_connector(1, Inches(0.5), Inches(1.5), Inches(12.83), Inches(1.5))
    ln.line.color.rgb, ln.line.width = NAVY, Pt(1.5)


def bullets(slide, items, left, top, width, height, size=14):
    tf = slide.shapes.add_textbox(left, top, width, height).text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text, p.font.size, p.font.color.rgb, p.space_after = "• " + it, Pt(size), RGBColor(0x2B, 0x2B, 0x2B), Pt(10)


def footer(slide, n):
    p = slide.shapes.add_textbox(Inches(0.5), Inches(7.05), Inches(12.3), Inches(0.3)).text_frame.paragraphs[0]
    p.text, p.font.size, p.font.color.rgb = f"Facebook ad export, 1,143 ads in 3 campaigns. Spend in the source's currency units.  |  {n}", Pt(9), GREY


def picture_slide(prs, title, sub, fig, items, n, width=7.6):
    s = prs.slides.add_slide(prs.slide_layouts[6]); add_title(s, title, sub)
    s.shapes.add_picture(str(FIGS / fig), Inches(0.5), Inches(1.75), width=Inches(width))
    bullets(s, items, Inches(0.5 + width + 0.3), Inches(1.8), Inches(12.33 - width - 0.3 - 0.5), Inches(5)); footer(s, n)


def build() -> Path:
    r = json.loads((ROOT / "reports" / "results.json").read_text())
    T, C, A, G, RR, S, I, SC = r["totals"], r["campaigns"], r["age"], r["gender"], r["rate_ratios"], r["segments"], r["interest"], r["scenario"]
    Z = r["zero_spend"]
    main = C[str(r["main_campaign"])]
    prs = Presentation(); prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    s = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height); bg.fill.solid(); bg.fill.fore_color.rgb = NAVY; bg.line.fill.background()
    tf = s.shapes.add_textbox(Inches(0.8), Inches(2.4), Inches(11.5), Inches(2.5)).text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "Facebook ads: where the budget buys customers"
    p.font.size, p.font.bold, p.font.color.rgb = Pt(36), True, RGBColor(0xFF, 0xFF, 0xFF)
    p = tf.add_paragraph()
    p.text = f"{T['ads']:,.0f} ads, {T['impressions'] / 1e6:,.0f}M impressions, {T['purchases']:,.0f} purchases. Which audiences convert, which do not, and how to move the money."
    p.font.size, p.font.color.rgb = Pt(16), RGBColor(0xD6, 0xE2, 0xF0)

    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(s, "Summary: the biggest share of budget goes to the most expensive audience")
    bullets(s, [
        f"One campaign ({r['main_campaign']}) takes {pct(main['spend_share'])} of spend, so its audience choices decide the result.",
        f"Inside it, 45-49 year olds get {pct(A['45-49']['spend_share'])} of spend but bring {pct(A['45-49']['purchase_share'])} of purchases, at "
        f"{A['45-49']['cost_per_purchase']:.0f} per purchase against {A['30-34']['cost_per_purchase']:.0f} for 30-34 year olds.",
        f"Holding interest targeting fixed, 45-49 still buys {RR['45-49']['rate_ratio']:.2f}x as much per unit spent as 30-34, and women {RR['Female']['rate_ratio']:.2f}x as much as men.",
        "Click-through rate points the wrong way: the audiences that click most are the most expensive per purchase.",
        f"Moving {pct(0.2, 0)} of the two worst audiences' spend to the two cheapest adds {SC['penalty_1.5']['net_extra_purchases']:.0f} to "
        f"{SC['penalty_1.0']['net_extra_purchases']:.0f} purchases ({pct(SC['penalty_1.5']['uplift'])} to {pct(SC['penalty_1.0']['uplift'])}) at the same total spend.",
    ], Inches(0.5), Inches(1.8), Inches(12.3), Inches(5), size=16)
    footer(s, 2)

    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(s, "KPI snapshot by campaign", "Small campaigns look cheap, but at a fraction of the spend")
    rows = [("Campaign", "Ads", "Spend share", "CTR", "CPC", "Cost / purchase", "Approval rate")]
    for cid, c in C.items():
        rows.append((cid, f"{c['ads']:,.0f}", pct(c["spend_share"]), pct(c["ctr"], 3), f"{c['cpc']:.2f}", f"{c['cost_per_purchase']:.2f}", pct(c["approval_rate"])))
    rows.append(("All", f"{T['ads']:,.0f}", "100%", pct(T["ctr"], 3), f"{T['cpc']:.2f}", f"{T['cost_per_purchase']:.2f}", pct(T["approval_rate"])))
    tbl = s.shapes.add_table(len(rows), 7, Inches(0.5), Inches(1.8), Inches(12.3), Inches(2.6)).table
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            cell = tbl.cell(i, j); cell.text = v; para = cell.text_frame.paragraphs[0]
            para.font.size, para.font.bold = Pt(14), (i == 0 or i == len(rows) - 1)
            para.alignment = PP_ALIGN.CENTER
    bullets(s, [
        f"Campaigns 936 and 916 cost {C['936']['cost_per_purchase']:.1f} and {C['916']['cost_per_purchase']:.1f} per purchase, but together spent under {pct(C['936']['spend_share'] + C['916']['spend_share'], 0)} of the budget. Cheap at small scale does not mean cheap at large scale.",
        f"{pct(Z['936']['zero_spend_purchase_share'], 0)} of campaign 936's purchases sit on ads that spent nothing. Counting only ads that spent money, it costs {Z['936']['cpp_paid_ads_only']:.1f} per purchase.",
        f"About a third of enquiries become purchases in every campaign ({pct(T['approval_rate'])} overall), so the difference between audiences is in reaching buyers, not in closing them.",
    ], Inches(0.5), Inches(4.7), Inches(12.3), Inches(2.2))
    footer(s, 3)

    picture_slide(prs, "Budget goes to the oldest audience; purchases come from the youngest",
                  f"Campaign {r['main_campaign']}, by age band", "spend_vs_purchases_by_age.png", [
                      f"30-34: {pct(A['30-34']['spend_share'])} of spend, {pct(A['30-34']['purchase_share'])} of purchases.",
                      f"45-49: {pct(A['45-49']['spend_share'])} of spend, {pct(A['45-49']['purchase_share'])} of purchases.",
                      "Each step up in age costs more per purchase, and the oldest band receives the most money.",
                  ], 4)

    picture_slide(prs, f"A purchase from a 45-49 year old costs {A['45-49']['cost_per_purchase'] / A['30-34']['cost_per_purchase']:.1f}x one from a 30-34 year old",
                  "Cost per purchase with 95% bootstrap intervals (ads resampled within each group)", "cost_per_purchase.png", [
                      f"30-34: {A['30-34']['cost_per_purchase']:.1f} ({r['age_ci']['30-34'][0]:.1f} to {r['age_ci']['30-34'][1]:.1f}). 45-49: {A['45-49']['cost_per_purchase']:.1f} ({r['age_ci']['45-49'][0]:.1f} to {r['age_ci']['45-49'][1]:.1f}). The intervals do not overlap.",
                      f"Men {G['Male']['cost_per_purchase']:.1f}, women {G['Female']['cost_per_purchase']:.1f}, though women get {pct(G['Female']['spend_share'])} of spend.",
                      f"Is it just the interests each group was targeted with? A Poisson model with interest held fixed says no: purchases per unit spend are {RR['45-49']['rate_ratio']:.2f}x ({RR['45-49']['low']:.2f} to {RR['45-49']['high']:.2f}) for 45-49 vs 30-34.",
                  ], 5)

    picture_slide(prs, f"Best audience {S['best']} at {S['best_cpp']:.0f}; worst {S['worst']} at {S['worst_cpp']:.0f}",
                  "Cost per purchase, age x gender, main campaign", "segment_heatmap.png", [
                      f"The most expensive audience costs {S['worst_cpp'] / S['best_cpp']:.1f}x as much per purchase as the cheapest.",
                      "Cost rises with age for both genders and is higher for women in every age band.",
                      "These eight cells are the unit the budget calculator works with.",
                  ], 6, width=5.6)

    picture_slide(prs, "Click-through rate is the wrong target: more clicks, dearer purchases",
                  f"Interests in campaign {r['main_campaign']} with at least 10 purchases", "ctr_vs_cost_by_interest.png", [
                      f"Across the 8 age x gender audiences, CTR and cost per purchase move together (Spearman {S['ctr_vs_cpp_spearman']:+.2f}, p = {S['ctr_vs_cpp_p']:.3f}).",
                      f"Across {I['n_with_10plus_purchases']} interests the same direction holds, more weakly (Spearman {I['spearman_ctr_vs_cpp']:+.2f}, p = {I['p_value']:.2f}).",
                      "Older audiences click more and buy less. Optimising the campaign for clicks would push budget further toward them.",
                      "Action: optimise and report on cost per purchase.",
                  ], 7)

    picture_slide(prs, f"Same budget, {SC['penalty_1.5']['net_extra_purchases']:.0f} to {SC['penalty_1.0']['net_extra_purchases']:.0f} more purchases",
                  f"Move 20% of spend from {', '.join(SC['donors'])} to {', '.join(SC['receivers'])}", "budget_scenario.png", [
                      f"{SC['moved_spend']:,.0f} moved; the donors lose {SC['lost_purchases']:.0f} purchases at their current cost.",
                      f"If the receivers keep today's cost: +{SC['penalty_1.0']['net_extra_purchases']:.0f} net ({pct(SC['penalty_1.0']['uplift'])}), cost per purchase {main['cost_per_purchase']:.1f} to {SC['penalty_1.0']['new_cost_per_purchase']:.1f}.",
                      f"If they get 50% more expensive as spend grows: +{SC['penalty_1.5']['net_extra_purchases']:.0f} ({pct(SC['penalty_1.5']['uplift'])}).",
                      "The Excel workbook's Budget shift sheet recalculates this for any share and penalty.",
                  ], 8)

    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(s, "Recommendations")
    recs = [("1. Rebalance age targeting", "Shift budget from 40-49 toward 30-34 in steps of about 10%, checking cost per purchase after each step."),
            ("2. Optimise for purchases, not clicks", "Set the campaign objective and the reporting KPI to cost per purchase; CTR rewards the wrong audiences here."),
            ("3. Test the small campaigns at scale", f"Campaign 936 costs {Z['936']['cpp_paid_ads_only']:.1f} per purchase on ads that spent money, against {C[str(r['main_campaign'])]['cost_per_purchase']:.1f} for {r['main_campaign']}. Double its budget for a fixed period and measure."),
            ("4. Review interest targeting", f"Interest codes range from {I['cpp_min']:.0f} to {I['cpp_max']:.0f} per purchase; pause the most expensive ones inside each age band."),
            ("5. Run a holdout test", "Purchases include view-through attribution. A geographic or audience holdout would show how many purchases the ads actually cause.")]
    tbl = s.shapes.add_table(len(recs), 2, Inches(0.5), Inches(1.8), Inches(12.3), Inches(4.8)).table
    tbl.columns[0].width, tbl.columns[1].width = Inches(3.8), Inches(8.5)
    for i, (a, b) in enumerate(recs):
        tbl.cell(i, 0).text, tbl.cell(i, 1).text = a, b
        for j in (0, 1):
            para = tbl.cell(i, j).text_frame.paragraphs[0]; para.font.size, para.font.bold = Pt(14), (j == 0)
    footer(s, 9)

    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_title(s, "Appendix: data and definitions")
    d = r["data"]
    bullets(s, [
        f"Source: Kaggle 'Sales Conversion Optimization' Facebook ad export, {d['ads']:,} ads x {d['raw_columns']} fields, {d['ad_sets']} ad sets, {d['campaigns']} campaigns, {d['interests']} interest codes. Currency is not stated, so spend is shown in source units.",
        "Enquiry = Total_Conversion (people who enquired). Purchase = Approved_Conversion (people who bought). Cost per purchase = spend / purchases.",
        f"{d['enquiries_without_clicks']} ads have enquiries with zero clicks and {d['enquiries_above_clicks']} have more enquiries than clicks: Facebook credits people who saw an ad and converted later. Purchases are therefore divided by spend, not clicks.",
        "Segment analysis uses campaign 1178 only, so different campaigns' products and creatives do not mix into the age and gender comparison.",
        "Intervals: 5,000 bootstrap resamples of ads within each group. Rate ratios: Poisson regression of purchases on age, gender and interest with log(spend) as offset, robust standard errors.",
        "Budget scenario assumes cost per purchase stays at its historical level (penalty 1.0) or rises 50% (1.5) in the receiving audiences.",
    ], Inches(0.5), Inches(1.8), Inches(12.3), Inches(5), size=14)
    footer(s, 10)
    cp = prs.core_properties
    cp.author = cp.last_modified_by = "Jayanshu Badlani"
    cp.title, cp.comments, cp.revision = OUT.stem.replace("_", " "), "", 1
    prs.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
