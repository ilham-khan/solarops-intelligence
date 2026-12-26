"""Optional chart regeneration; requires matplotlib (not needed for the pipeline)."""
import csv
import json
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import date

root = Path(__file__).resolve().parents[1]
metrics = json.loads((root / "reports/evaluation.json").read_text())
daily = defaultdict(lambda: {"actual":0., "expected":0., "alert":False})
with (root / "reports/test_predictions.csv").open() as f:
    for row in csv.DictReader(f):
        group = daily[date.fromisoformat(row["date"])]
        group["actual"] += float(row["actual_kwh"])
        group["expected"] += float(row["expected_kwh"])
        group["alert"] |= row["alert"] == "1"

fig, (ax, bx) = plt.subplots(1, 2, figsize=(13, 4.8), gridspec_kw={"width_ratios":[2.25,1]})
fig.patch.set_facecolor("#f3f7f8")
for axis in (ax,bx):
    axis.set_facecolor("white")
    axis.spines[["top","right","left"]].set_visible(False)
    axis.spines["bottom"].set_color("#c9d8dd")
    axis.tick_params(length=0, colors="#617582", labelsize=10)
    axis.grid(axis="y",color="#dae5e8",linewidth=.8)
    axis.set_axisbelow(True)

dates = sorted(daily)
actual = [daily[d]["actual"] for d in dates]
expected = [daily[d]["expected"] for d in dates]
alert_dates = [d for d in dates if daily[d]["alert"]]
ax.fill_between(dates, actual, color="#12866a",alpha=.075)
ax.plot(dates,expected,"--",color="#829ab6",label="Expected output",linewidth=1.7)
ax.plot(dates,actual,color="#12866a",label="Actual output",linewidth=1.8)
ax.scatter(alert_dates,[daily[d]["actual"] for d in alert_dates],s=29,c="#d99047",label="Alert day",edgecolor="white",zorder=5)
ax.set_title("Daily generation · all fictional sites",loc="left",fontsize=13,fontweight="bold",color="#193541",pad=12)
ax.set_ylabel("Energy (kWh)",color="#617582")
ax.xaxis.set_major_locator(mdates.WeekdayLocator(interval=2))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
ax.set_ylim(bottom=0)
ax.legend(frameon=False,fontsize=9,loc="upper left",ncol=3)
base = metrics["evaluation"]["baseline"]["mae_kwh"]
ridge = metrics["evaluation"]["ridge"]["mae_kwh"]
bars = bx.bar(["Fixed-ratio\nbaseline","Ridge\nregression"],[base,ridge],color=["#829ab6","#12866a"],width=.56)
bx.bar_label(bars,labels=[f"{base:.2f}",f"{ridge:.2f}"],padding=8,color="#193541",fontweight="bold",fontsize=12)
bx.set_title("Mean absolute error",loc="left",fontsize=13,fontweight="bold",color="#193541",pad=12)
bx.set_ylabel("MAE (kWh) · lower is better",color="#617582")
bx.set_ylim(0,base*1.25)
fig.suptitle("SolarOps Intelligence | Synthetic holdout evaluation",x=.055,y=.98,ha="left",fontsize=18,fontweight="bold",color="#193541")
fig.text(.055,.025,"Data: 220 holdout site-days, 207 normal rows for error comparison. Results are simulated, not live production performance.",fontsize=10,color="#617582")
fig.tight_layout(rect=(.035,.065,.99,.89))
fig.savefig(root/"docs/assets/holdout_evaluation.png",dpi=170,facecolor=fig.get_facecolor(),bbox_inches="tight")
