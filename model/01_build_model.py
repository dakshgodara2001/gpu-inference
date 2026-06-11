from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.comments import Comment
from openpyxl.chart import LineChart, Reference

# ---- styles ----
ARIAL = "Arial"
BLUE = "0000FF"      # inputs
BLACK = "000000"     # formulas
GREEN = "008000"     # cross-sheet links
WHITE = "FFFFFF"
HDR_FILL = PatternFill("solid", fgColor="1F3864")     # dark navy section header
SUB_FILL = PatternFill("solid", fgColor="D9E1F2")     # light blue sub-header
KEY_FILL = PatternFill("solid", fgColor="FFF2CC")     # soft yellow key outputs
thin = Side(style="thin", color="BFBFBF")
box = Border(left=thin, right=thin, top=thin, bottom=thin)

def inp(cell, val, fmt=None):
    cell.value = val; cell.font = Font(name=ARIAL, color=BLUE); 
    if fmt: cell.number_format = fmt
def calc(cell, val, fmt=None, color=BLACK, bold=False):
    cell.value = val; cell.font = Font(name=ARIAL, color=color, bold=bold)
    if fmt: cell.number_format = fmt
def lbl(cell, val, bold=False, italic=False, color=BLACK):
    cell.value = val; cell.font = Font(name=ARIAL, color=color, bold=bold, italic=italic)
def note(cell, val):
    cell.value = val; cell.font = Font(name=ARIAL, color="808080", italic=True, size=9)

CUR2 = '$#,##0.00;($#,##0.00);"-"'
CUR0 = '$#,##0;($#,##0);"-"'
PCT  = '0.0%;(0.0%);"-"'
YRS  = '0.00'

wb = Workbook()
ws = wb.active
ws.title = "Model"
ws.sheet_view.showGridLines = False

# widths
for col,w in {"A":2,"B":34,"C":16,"D":12,"E":34,"F":4}.items():
    ws.column_dimensions[col].width = w

# title
ws["B1"] = "GPU-as-a-Service — Unit Economics Model"
ws["B1"].font = Font(name=ARIAL, bold=True, size=14, color="1F3864")
note(ws["B2"], "Per-GPU annual economics. All figures USD (GPU pricing is USD-denominated globally). Blue = inputs you change; black = formulas.")

def section(row, text):
    c = ws.cell(row=row, column=2, value=text)
    c.font = Font(name=ARIAL, bold=True, color=WHITE)
    for col in range(2,6):
        ws.cell(row=row, column=col).fill = HDR_FILL
def sub(row, text):
    c = ws.cell(row=row, column=2, value=text)
    c.font = Font(name=ARIAL, bold=True, italic=True, color="1F3864")
    for col in range(2,6):
        ws.cell(row=row, column=col).fill = SUB_FILL

# ASSUMPTIONS
section(4, "ASSUMPTIONS")
sub(5, "Hardware")
lbl(ws["B6"], "GPU model"); ws["C6"]="NVIDIA H100 SXM"; ws["C6"].font=Font(name=ARIAL,color=BLUE)
lbl(ws["B7"], "GPU cost per unit"); inp(ws["C7"], 30000, CUR0); note(ws["E7"], "$ — street price, has fallen from 2023 peaks")
lbl(ws["B8"], "Supporting infra per GPU"); inp(ws["C8"], 15000, CUR0); note(ws["E8"], "$ — CPU / memory / NVMe / NVLink+network share")
lbl(ws["B9"], "Total hardware cost per GPU"); calc(ws["C9"], "=C7+C8", CUR0, bold=True)
lbl(ws["B10"], "Depreciation period"); inp(ws["C10"], 5); note(ws["E10"], "years — 4–6 typical; hyperscalers extend, neoclouds shorter")
ws["C10"].number_format = '0'

sub(12, "Operating")
lbl(ws["B13"], "GPU power draw"); inp(ws["C13"], 0.7, '0.000'); note(ws["E13"], "kW — H100 ~700W TDP")
lbl(ws["B14"], "PUE (datacenter overhead)"); inp(ws["C14"], 1.3, '0.00'); note(ws["E14"], "1.1 best-in-class → 1.6 older facilities")
lbl(ws["B15"], "Electricity rate"); inp(ws["C15"], 0.15, CUR2); note(ws["E15"], "$/kWh — typical commercial grid ~$0.10–0.20")
lbl(ws["B16"], "Other opex per GPU / year"); inp(ws["C16"], 1500, CUR0); note(ws["E16"], "$ — colo space, staff, bandwidth, software")
lbl(ws["B17"], "Utilization rate"); inp(ws["C17"], 0.80, PCT); note(ws["E17"], "% of hours actually billed — THE key lever")
ws["C17"].fill = KEY_FILL

sub(19, "Pricing & revenue mix")
lbl(ws["C19"], "Price ($/hr)", bold=True); lbl(ws["D19"], "Mix (%)", bold=True)
ws["C19"].alignment=Alignment(horizontal="center"); ws["D19"].alignment=Alignment(horizontal="center")
lbl(ws["B20"], "On-demand"); inp(ws["C20"], 2.99, CUR2); inp(ws["D20"], 0.35, PCT)
lbl(ws["B21"], "Reserved (committed)"); inp(ws["C21"], 2.20, CUR2); inp(ws["D21"], 0.50, PCT)
lbl(ws["B22"], "Spot / preemptible"); inp(ws["C22"], 1.50, CUR2); inp(ws["D22"], 0.15, PCT)
lbl(ws["B23"], "Blended price", bold=True); calc(ws["C23"], "=SUMPRODUCT(C20:C22,D20:D22)", CUR2, bold=True)
calc(ws["D23"], "=SUM(D20:D22)", PCT); note(ws["E23"], "mix should sum to 100%")

lbl(ws["B25"], "Cost of capital (WACC)"); inp(ws["C25"], 0.12, PCT); note(ws["E25"], "% — context for payback")
lbl(ws["B26"], "Hours per year"); inp(ws["C26"], 8760); ws["C26"].number_format='#,##0'; note(ws["E26"], "constant (365×24)")

# COST BUILD-UP
section(28, "COST BUILD-UP  (per GPU / year)")
lbl(ws["B29"], "Billable GPU-hours / year"); calc(ws["C29"], "=C26*C17", '#,##0')
lbl(ws["B30"], "Annual depreciation"); calc(ws["C30"], "=C9/C10", CUR0)
lbl(ws["B31"], "Annual power cost (provisioned)"); calc(ws["C31"], "=C13*C14*C26*C15", CUR0); note(ws["E31"], "powered all hours, not just billed — fixed cost")
lbl(ws["B32"], "Other opex"); calc(ws["C32"], "=C16", CUR0)
lbl(ws["B33"], "Total annual cost", bold=True); calc(ws["C33"], "=C30+C31+C32", CUR0, bold=True)
lbl(ws["B34"], "   of which cash opex (excl. deprec.)", italic=True); calc(ws["C34"], "=C31+C32", CUR0)
lbl(ws["B35"], "Fully-loaded cost per billable GPU-hr", bold=True); calc(ws["C35"], "=C33/C29", CUR2, bold=True)
ws["C35"].fill = KEY_FILL; note(ws["E35"], "= breakeven price/hr; selling below this loses money")

# REVENUE & RETURNS
section(37, "REVENUE & RETURNS  (per GPU / year)")
lbl(ws["B38"], "Blended price"); calc(ws["C38"], "=C23", CUR2)
lbl(ws["B39"], "Annual revenue"); calc(ws["C39"], "=C38*C29", CUR0)
lbl(ws["B40"], "Operating profit"); calc(ws["C40"], "=C39-C33", CUR0, bold=True)
lbl(ws["B41"], "Gross margin", bold=True); calc(ws["C41"], "=C40/C39", PCT, bold=True); ws["C41"].fill=KEY_FILL
lbl(ws["B42"], "Annual cash flow (rev − cash opex)"); calc(ws["C42"], "=C39-C34", CUR0)
lbl(ws["B43"], "Simple payback period"); calc(ws["C43"], "=IF(C42>0,C9/C42,\"never\")", YRS); note(ws["E43"], "years to recover hardware from cash flow")
lbl(ws["B44"], "Annual revenue per $ of hardware"); calc(ws["C44"], "=C39/C9", '0.00x'); note(ws["E44"], "capital efficiency")

ws["C9"].comment  = Comment("Total upfront capex per GPU. Drives depreciation and payback.", "Model")
ws["C17"].comment = Comment("The single biggest swing variable. See the Sensitivity tab for how margin moves with this.", "Model")

# ---------------- SENSITIVITY SHEET ----------------
ss = wb.create_sheet("Sensitivity")
ss.sheet_view.showGridLines = False
for col,w in {"A":2,"B":13,"C":15,"D":14,"E":16,"F":16,"G":13,"H":13}.items():
    ss.column_dimensions[col].width = w

ss["B1"]="Utilization Sensitivity"
ss["B1"].font=Font(name=ARIAL, bold=True, size=14, color="1F3864")
note(ss["B2"], "Annual cost is fixed (depreciation + provisioned power + opex), so as utilization falls, cost/hr rises and margin collapses. Find your breakeven utilization below.")

heads = ["Utilization","Billable hrs/yr","Cost / GPU-hr","Annual revenue","Operating profit","Gross margin","Payback (yrs)"]
for i,h in enumerate(heads):
    c = ss.cell(row=4, column=2+i, value=h)
    c.font=Font(name=ARIAL, bold=True, color=WHITE); c.fill=HDR_FILL
    c.alignment=Alignment(horizontal="center", wrap_text=True); c.border=box

utils = [0.40,0.45,0.50,0.55,0.60,0.65,0.70,0.75,0.80,0.85,0.90,0.95]
r0 = 5
for j,u in enumerate(utils):
    r = r0+j
    inp(ss.cell(row=r, column=2), u, PCT)                                  # B utilization
    calc(ss.cell(row=r, column=3), f"=B{r}*Model!$C$26", '#,##0')          # C billable hrs
    calc(ss.cell(row=r, column=4), f"=Model!$C$33/C{r}", CUR2, color=GREEN)# D cost/hr
    calc(ss.cell(row=r, column=5), f"=Model!$C$23*C{r}", CUR0, color=GREEN)# E revenue
    calc(ss.cell(row=r, column=6), f"=E{r}-Model!$C$33", CUR0, color=GREEN)# F profit
    calc(ss.cell(row=r, column=7), f"=F{r}/E{r}", PCT)                     # G margin
    calc(ss.cell(row=r, column=8), f"=IF((E{r}-Model!$C$34)>0,Model!$C$9/(E{r}-Model!$C$34),\"never\")", YRS, color=GREEN) # H payback
    for col in range(2,9):
        ss.cell(row=r, column=col).border=box

# highlight base-case row (utilization 0.80) softly
base_row = r0 + utils.index(0.80)
for col in range(2,9):
    cell = ss.cell(row=base_row, column=col)
    cell.fill = KEY_FILL
note(ss.cell(row=r0+len(utils)+1, column=2), "Highlighted row = base case (matches Model tab). Rows where Operating profit is negative are below breakeven.")

# chart: gross margin vs utilization
chart = LineChart()
chart.title = "Gross Margin vs Utilization"
chart.style = 2
chart.y_axis.title = "Gross margin %"
chart.x_axis.title = "Utilization"
chart.height = 8; chart.width = 16
data = Reference(ss, min_col=7, min_row=4, max_row=r0+len(utils)-1)
cats = Reference(ss, min_col=2, min_row=r0, max_row=r0+len(utils)-1)
chart.add_data(data, titles_from_data=True)
chart.set_categories(cats)
chart.legend = None
ss.add_chart(chart, "J4")

wb.save("/home/claude/gpu_unit_economics.xlsx")
print("saved")
