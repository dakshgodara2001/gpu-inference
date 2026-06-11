from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
wb = load_workbook("gpu_unit_economics.xlsx")
bs = wb["Benchmark"]
ARIAL="Arial"; BLUE="0000FF"; BLACK="000000"; WHITE="FFFFFF"
HDR=PatternFill("solid",fgColor="1F3864"); KEY=PatternFill("solid",fgColor="FFF2CC")
thin=Side(style="thin",color="BFBFBF"); box=Border(left=thin,right=thin,top=thin,bottom=thin)
CUR2='$#,##0.00;($#,##0.00);"-"'

# find a clear starting row below existing content
start = 24
bs.cell(row=start,column=2,value="Real agent workload — Hermes fan-out (measured)").font=Font(name=ARIAL,bold=True,color="1F3864")
bs.cell(row=start+1,column=2,value="Same H100, real research agent. Shared market-context prefix lets prefix caching amortize prefill across tickers.").font=Font(name=ARIAL,italic=True,color="808080",size=9)

heads=["Workload","Concurrency","Output tok/s","Cost / 1M tok","Note"]
hr=start+3
for i,h in enumerate(heads):
    c=bs.cell(row=hr,column=2+i,value=h)
    c.font=Font(name=ARIAL,bold=True,color=WHITE); c.fill=HDR
    c.alignment=Alignment(horizontal="center",wrap_text=True); c.border=box

rows=[("Synthetic peak",64,5405,"random prompts, no shared prefix"),
      ("Agent - 40 names",64,4162,"card never saturates"),
      ("Agent - 240 names",128,6647,"prefix-cache bonus -> cost floor")]
for j,(wl,cc,tk,nt) in enumerate(rows):
    r=hr+1+j
    bs.cell(row=r,column=2,value=wl).font=Font(name=ARIAL,color=BLACK)
    bs.cell(row=r,column=3,value=cc).font=Font(name=ARIAL,color=BLUE)
    c=bs.cell(row=r,column=4,value=tk); c.font=Font(name=ARIAL,color=BLUE); c.number_format='#,##0'
    c=bs.cell(row=r,column=5,value=f"=$C$5*1000000/(3600*D{r})"); c.font=Font(name=ARIAL,color=BLACK); c.number_format=CUR2
    bs.cell(row=r,column=6,value=nt).font=Font(name=ARIAL,color=BLACK,size=10)
    for col in range(2,7): bs.cell(row=r,column=col).border=box
# highlight the real floor row
for col in range(2,7): bs.cell(row=hr+3,column=col).fill=KEY

fr=hr+5
bs.cell(row=fr,column=2,value="Empirical cost floor = $0.13 / 1M tokens (240-name agent run). This is the GPU-rental cost only;").font=Font(name=ARIAL,size=10)
bs.cell(row=fr+1,column=2,value="the Model tab layers depreciation + power + opex on top. A provider's blended PRICE must clear that fully-loaded number.").font=Font(name=ARIAL,size=10)

wb.save("gpu_unit_economics.xlsx")
print("model updated")
