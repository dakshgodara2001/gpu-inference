from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
wb = load_workbook("gpu_unit_economics.xlsx")
ARIAL="Arial"; BLUE="0000FF"; BLACK="000000"; WHITE="FFFFFF"
HDR=PatternFill("solid",fgColor="1F3864"); KEY=PatternFill("solid",fgColor="FFF2CC")
CLIFFILL=PatternFill("solid",fgColor="FCE4E4")
thin=Side(style="thin",color="BFBFBF"); box=Border(left=thin,right=thin,top=thin,bottom=thin)
CUR2='$#,##0.00;($#,##0.00);"-"'; PCT='0.0%;(0.0%);"-"'

if "Benchmark" in wb.sheetnames: del wb["Benchmark"]
bs = wb.create_sheet("Benchmark", 1)
bs.sheet_view.showGridLines=False
for c,w in {"A":2,"B":15,"C":15,"D":15,"E":14,"F":13,"G":12}.items():
    bs.column_dimensions[c].width=w

def L(cell,v,**kw): bs[cell]=v; bs[cell].font=Font(name=ARIAL,**kw)
def note(cell,v): bs[cell]=v; bs[cell].font=Font(name=ARIAL,color="808080",italic=True,size=9)

L("B2","Measured Benchmark — H100 + Qwen2.5-7B (vLLM)",bold=True,size=13,color="1F3864")
note("B3","Real numbers from a single rented H100. This is the empirical proof of the 'utilization' lever in the Model tab: cost/token is set by batch fullness, not hardware.")

L("B5","Pod rate ($/hr)"); bs["C5"]=3.20; bs["C5"].font=Font(name=ARIAL,color=BLUE); bs["C5"].number_format=CUR2; bs["C5"].fill=KEY
note("E5","blue = inputs / measured;  black = formulas")

heads=["Concurrency","Output tok/s","Cost / 1M tok","Util vs peak","TTFT (ms)","TPOT (ms)"]
for i,h in enumerate(heads):
    c=bs.cell(row=7,column=2+i,value=h)
    c.font=Font(name=ARIAL,bold=True,color=WHITE); c.fill=HDR
    c.alignment=Alignment(horizontal="center",wrap_text=True); c.border=box

data=[(1,151.03,51.19,6.27),(8,1117.03,58.14,6.47),(32,3071.70,143.44,7.87),
      (64,5405.04,164.20,10.13),(128,2439.32,1276.40,41.65)]
r0=8
for j,(cc,tk,ttft,tpot) in enumerate(data):
    r=r0+j
    bs.cell(row=r,column=2,value=cc).font=Font(name=ARIAL,color=BLUE)
    c=bs.cell(row=r,column=3,value=tk); c.font=Font(name=ARIAL,color=BLUE); c.number_format='#,##0'
    c=bs.cell(row=r,column=4,value=f"=$C$5*1000000/(3600*C{r})"); c.font=Font(name=ARIAL,color=BLACK); c.number_format=CUR2
    c=bs.cell(row=r,column=5,value=f"=C{r}/MAX($C${r0}:$C${r0+4})"); c.font=Font(name=ARIAL,color=BLACK); c.number_format=PCT
    c=bs.cell(row=r,column=6,value=ttft); c.font=Font(name=ARIAL,color=BLUE); c.number_format='#,##0'
    c=bs.cell(row=r,column=7,value=tpot); c.font=Font(name=ARIAL,color=BLUE); c.number_format='0.0'
    for col in range(2,8): bs.cell(row=r,column=col).border=box
# highlight peak (64 -> row 11) and cliff (128 -> row 12)
for col in range(2,8): bs.cell(row=r0+3,column=col).fill=KEY
for col in range(2,8): bs.cell(row=r0+4,column=col).fill=CLIFFILL
note(f"B{r0+5}","Peak (64) = lowest cost + healthy latency. Cliff (128) = throughput collapses, latency 8x. Operate ~48-64/card.")

# bridge callout
rr=r0+7
L(f"B{rr}","How this connects to the Model tab",bold=True,color="1F3864")
bridge=[
 "• Measured cost/1M swings 37x ($5.89 -> $0.16) on ONE card — driven only by utilization (batch fullness).",
 "• Sustainable peak throughput ~5,405 tok/s = the realistic capacity per H100 at usable latency.",
 "• Use $0.16/1M as the cost floor; a provider's blended PRICE must sit above it after the utilization haircut.",
 "• The Model's 'Utilization rate' input is the same lever measured here — keep cards near peak or margin evaporates.",
]
for i,t in enumerate(bridge):
    bs.cell(row=rr+1+i,column=2,value=t).font=Font(name=ARIAL,size=10)

wb.save("gpu_unit_economics.xlsx")
print("benchmark sheet added")
