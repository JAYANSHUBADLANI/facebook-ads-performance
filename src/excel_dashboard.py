"""Excel workbook: KPI dashboard, breakdown sheets with formula-driven KPIs, and a
budget-shift calculator whose inputs (share of spend moved, cost penalty) can be edited."""
from pathlib import Path

import duckdb
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
PARQUET = ROOT / "data" / "processed" / "ads.parquet"
OUT = ROOT / "reports" / "FB_Ads_Performance_Dashboard.xlsx"
MAIN = 1178
NAVY, LIGHT, WHITE, INPUT = "1F3B5C", "EAF0F7", "FFFFFF", "FFF2CC"
HEAD_FONT, HEAD_FILL = Font(bold=True, color=WHITE), PatternFill("solid", fgColor=NAVY)
THIN = Side(style="thin", color="C9D3DF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

COUNTS = """SELECT {dim}, COUNT(*) AS ads, SUM(impressions), SUM(clicks), ROUND(SUM(spend), 2), SUM(enquiries), SUM(purchases)
FROM {table} GROUP BY {grp} ORDER BY {order}"""
BASE = ["Ads", "Impressions", "Clicks", "Spend", "Enquiries", "Purchases"]
DERIVED = [("CTR", "=D{r}/C{r}", "0.000%"), ("CPC", "=IF(D{r}=0,\"\",E{r}/D{r})", "0.00"),
           ("CPM", "=E{r}/C{r}*1000", "0.000"), ("Cost / enquiry", "=IF(F{r}=0,\"\",E{r}/F{r})", "0.00"),
           ("Cost / purchase", "=IF(G{r}=0,\"\",E{r}/G{r})", "0.00"), ("Approval rate", "=IF(F{r}=0,\"\",G{r}/F{r})", "0.0%"),
           ("Share of spend", "=E{r}/SUM(E${first}:E${last})", "0.0%"), ("Share of purchases", "=G{r}/SUM(G${first}:G${last})", "0.0%")]


def header(ws, row, cols, start=1):
    for j, c in enumerate(cols, start):
        cell = ws.cell(row=row, column=j, value=c)
        cell.font, cell.fill, cell.border = HEAD_FONT, HEAD_FILL, BOX
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 30


def sheet(wb, con, title, dims, labels, table, note, order=None):
    ws = wb.create_sheet(title)
    ws["A1"], ws["A2"] = title, note
    ws["A1"].font, ws["A2"].font = Font(bold=True, size=14, color=NAVY), Font(italic=True, color="666666")
    rows = con.execute(COUNTS.format(dim=", ".join(dims), table=table, grp=", ".join(dims), order=order or ", ".join(dims))).fetchall()
    k = len(dims)
    # collapse multi-dimension keys into one label column so formulas keep fixed letters
    cols = [" / ".join(labels)] + BASE + [d[0] for d in DERIVED]
    header(ws, 4, cols)
    first, last = 5, 4 + len(rows)
    for i, row in enumerate(rows):
        r = first + i
        ws.cell(row=r, column=1, value=" / ".join(str(x) for x in row[:k])).border = BOX
        for j, v in enumerate(row[k:], 2):
            c = ws.cell(row=r, column=j, value=v); c.border = BOX
            c.number_format = "#,##0.00" if j == 5 else "#,##0"
        for m, (_, f, fmt) in enumerate(DERIVED):
            c = ws.cell(row=r, column=8 + m, value=f.format(r=r, first=first, last=last)); c.number_format, c.border = fmt, BOX
        if i % 2:
            for j in range(1, len(cols) + 1):
                ws.cell(row=r, column=j).fill = PatternFill("solid", fgColor=LIGHT)
    tot = last + 1
    ws.cell(row=tot, column=1, value="Total").font = Font(bold=True)
    for j in range(2, 8):
        L = get_column_letter(j)
        c = ws.cell(row=tot, column=j, value=f"=SUM({L}{first}:{L}{last})"); c.font, c.border = Font(bold=True), BOX
        c.number_format = "#,##0.00" if j == 5 else "#,##0"
    for m, (_, f, fmt) in enumerate(DERIVED[:6]):
        c = ws.cell(row=tot, column=8 + m, value=f.format(r=tot, first=first, last=last)); c.number_format, c.font, c.border = fmt, Font(bold=True), BOX
    cpp = get_column_letter(8 + 4)
    ws.conditional_formatting.add(f"{cpp}{first}:{cpp}{last}", ColorScaleRule(start_type="min", start_color="63BE7B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="F8696B"))
    ws.column_dimensions["A"].width = 22
    for j in range(2, len(cols) + 1):
        ws.column_dimensions[get_column_letter(j)].width = 12.5
    ws.freeze_panes, ws.auto_filter.ref = "B5", f"A4:{get_column_letter(len(cols))}{last}"
    return ws, first, last


def scenario_sheet(wb, seg_ws, s_first, s_last):
    ws = wb.create_sheet("Budget shift")
    ws["A1"] = "Budget shift calculator (main campaign)"; ws["A1"].font = Font(bold=True, size=14, color=NAVY)
    ws["A2"] = ("Move a share of spend out of the two most expensive audiences into the two cheapest, keeping total spend fixed. "
                "Yellow cells are inputs.")
    ws["A2"].font = Font(italic=True, color="666666")
    ws["A4"], ws["B4"] = "Share of donor spend moved", 0.20
    ws["A5"], ws["B5"] = "Cost penalty on receivers (1.0 = today's cost, 1.5 = 50% worse)", 1.0
    for c in ("B4", "B5"):
        ws[c].fill, ws[c].border, ws[c].font = PatternFill("solid", fgColor=INPUT), BOX, Font(bold=True)
    ws["B4"].number_format, ws["B5"].number_format = "0%", "0.00"
    dv = DataValidation(type="decimal", operator="between", formula1="0", formula2="1"); ws.add_data_validation(dv); dv.add("B4")
    ref = f"Segments!$A${s_first}:$A${s_last}"
    cpp = lambda cell: f"INDEX(Segments!$L${s_first}:$L${s_last},MATCH({cell},{ref},0))"
    spend = lambda cell: f"INDEX(Segments!$E${s_first}:$E${s_last},MATCH({cell},{ref},0))"
    header(ws, 7, ["Audience", "Role", "Current spend", "Cost / purchase", "Spend change", "Purchase change"])
    rng = f"Segments!$L${s_first}:$L${s_last}"
    rows = [("=INDEX(" + ref.replace("$A$", "$A$") + f",MATCH(SMALL({rng},1),{rng},0))", "Receiver"),
            ("=INDEX(" + ref + f",MATCH(SMALL({rng},2),{rng},0))", "Receiver"),
            ("=INDEX(" + ref + f",MATCH(LARGE({rng},2),{rng},0))", "Donor"),
            ("=INDEX(" + ref + f",MATCH(LARGE({rng},1),{rng},0))", "Donor")]
    for i, (aud, role) in enumerate(rows):
        r = 8 + i
        ws.cell(row=r, column=1, value=aud); ws.cell(row=r, column=2, value=role)
        ws.cell(row=r, column=3, value=f"={spend(f'A{r}')}").number_format = "#,##0.00"
        ws.cell(row=r, column=4, value=f"={cpp(f'A{r}')}").number_format = "0.00"
        if role == "Donor":
            ws.cell(row=r, column=5, value=f"=-$B$4*C{r}")
            ws.cell(row=r, column=6, value=f"=E{r}/D{r}")
        else:
            ws.cell(row=r, column=5, value=f"=$B$4*($C$10+$C$11)*C{r}/($C$8+$C$9)")
            ws.cell(row=r, column=6, value=f"=E{r}/(D{r}*$B$5)")
        ws.cell(row=r, column=5).number_format, ws.cell(row=r, column=6).number_format = "#,##0.00", "+#,##0.0;-#,##0.0"
        for j in range(1, 7):
            ws.cell(row=r, column=j).border = BOX
    ws["A13"], ws["F13"] = "Net extra purchases at the same total spend", "=SUM(F8:F11)"
    ws["A14"], ws["F14"] = "Current campaign purchases", f"=Segments!G{s_last + 1}"
    ws["A15"], ws["F15"] = "Uplift", "=F13/F14"
    ws["A16"], ws["F16"] = "New cost per purchase", f"=Segments!E{s_last + 1}/(F14+F13)"
    ws["F13"].number_format, ws["F14"].number_format, ws["F15"].number_format, ws["F16"].number_format = "+#,##0.0", "#,##0", "+0.0%", "0.00"
    for c in ("A13", "A15", "F13", "F15"):
        ws[c].font = Font(bold=True)
    ws["A18"] = ("Assumes each audience keeps its historical cost per purchase at the new budget (penalty 1.0). Real audiences get "
                 "more expensive as spend grows, so test the shift in steps and use the penalty to see a cautious case.")
    ws["A18"].font = Font(italic=True, color="666666")
    ws.column_dimensions["A"].width = 58
    for c in "BCDEF":
        ws.column_dimensions[c].width = 16


def build() -> Path:
    con = duckdb.connect()
    con.execute(f"CREATE VIEW ads AS SELECT * FROM '{PARQUET}'")
    con.execute(f"CREATE VIEW main_campaign AS SELECT * FROM ads WHERE campaign_id = {MAIN}")
    wb = Workbook(); dash = wb.active; dash.title = "Dashboard"
    camp, c1, cl = sheet(wb, con, "Campaigns", ["campaign_id"], ["Campaign"], "ads", "All 1,143 ads, by campaign.", order="SUM(spend) DESC")
    age, a1, al = sheet(wb, con, "Age", ["age_band"], ["Age band"], "main_campaign", f"Campaign {MAIN} (95% of spend).")
    sheet(wb, con, "Gender", ["gender"], ["Gender"], "main_campaign", f"Campaign {MAIN} (95% of spend).")
    seg, s1, sl = sheet(wb, con, "Segments", ["age_band", "gender"], ["Age band", "Gender"], "main_campaign",
                        f"Campaign {MAIN}, age x gender. Cost per purchase is colour-scaled green (cheap) to red (expensive).")
    sheet(wb, con, "Interests", ["interest_id"], ["Interest ID"], "main_campaign", f"Campaign {MAIN}, Facebook interest codes (names not given in the source).", order="SUM(spend) DESC")
    scenario_sheet(wb, seg, s1, sl)

    dash["A1"] = "Facebook Ads: Campaign Performance Dashboard"; dash["A1"].font = Font(bold=True, size=16, color=NAVY)
    dash["A2"] = "1,143 ads across 3 campaigns. Spend in the source's currency units. Tiles are formulas over the Campaigns sheet."
    dash["A2"].font = Font(italic=True, color="666666")
    t = cl + 1
    tiles = [("Spend", f"=Campaigns!E{t}", "#,##0"), ("Impressions", f"=Campaigns!C{t}", "#,##0"),
             ("Clicks", f"=Campaigns!D{t}", "#,##0"), ("CTR", f"=Campaigns!D{t}/Campaigns!C{t}", "0.000%"),
             ("Enquiries", f"=Campaigns!F{t}", "#,##0"), ("Purchases", f"=Campaigns!G{t}", "#,##0"),
             ("Cost / purchase", f"=Campaigns!E{t}/Campaigns!G{t}", "0.00"), ("Extra purchases from budget shift", "='Budget shift'!F13", "+#,##0")]
    for i, (name, f, fmt) in enumerate(tiles):
        col, row = 1 + (i % 4) * 2, 4 + (i // 4) * 3
        a = dash.cell(row=row, column=col, value=name); a.font, a.fill = Font(bold=True, color=WHITE, size=9), HEAD_FILL
        b = dash.cell(row=row + 1, column=col, value=f); b.font, b.number_format, b.fill = Font(bold=True, size=16, color=NAVY), fmt, PatternFill("solid", fgColor=LIGHT)
        dash.merge_cells(start_row=row, start_column=col, end_row=row, end_column=col + 1)
        dash.merge_cells(start_row=row + 1, start_column=col, end_row=row + 1, end_column=col + 1)
    for j in range(1, 9):
        dash.column_dimensions[get_column_letter(j)].width = 14
    ch = BarChart(); ch.title = "Share of spend vs share of purchases by age"; ch.style = 10
    ch.add_data(Reference(age, min_col=14, min_row=4, max_row=al), titles_from_data=True)
    ch.add_data(Reference(age, min_col=15, min_row=4, max_row=al), titles_from_data=True)
    ch.set_categories(Reference(age, min_col=1, min_row=a1, max_row=al)); ch.y_axis.numFmt = "0%"; ch.height, ch.width = 7.5, 15
    dash.add_chart(ch, "A11")
    c2 = BarChart(); c2.type = "bar"; c2.title = "Cost per purchase by audience"; c2.style = 10
    c2.add_data(Reference(seg, min_col=12, min_row=4, max_row=sl), titles_from_data=True)
    c2.set_categories(Reference(seg, min_col=1, min_row=s1, max_row=sl)); c2.legend = None; c2.height, c2.width = 7.5, 15
    dash.add_chart(c2, "J11")

    d = wb.create_sheet("Definitions")
    rows = [("KPI", "Definition"), ("CTR", "Clicks / impressions."), ("CPC", "Spend / clicks."), ("CPM", "Spend per 1,000 impressions."),
            ("Enquiry", "Total_Conversion in the source: people who enquired about the product after seeing the ad."),
            ("Purchase", "Approved_Conversion in the source: people who bought after enquiring. The KPI the budget is judged on."),
            ("Cost / purchase", "Spend / purchases."), ("Approval rate", "Purchases / enquiries."),
            ("Attribution note", "Facebook credits conversions to ads that were seen as well as clicked: 204 ads have enquiries with zero clicks. Purchases are therefore divided by spend, never by clicks."),
            ("Source", "Kaggle 'Sales Conversion Optimization' (KAG_conversion_data.csv), an anonymised company's Facebook ad export.")]
    for i, (a, b) in enumerate(rows, 1):
        d.cell(row=i, column=1, value=a); d.cell(row=i, column=2, value=b)
    header(d, 1, ["KPI", "Definition"]); d.column_dimensions["A"].width, d.column_dimensions["B"].width = 20, 120
    wb.properties.creator = wb.properties.lastModifiedBy = "Jayanshu Badlani"
    wb.properties.title = OUT.stem.replace("_", " ")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
