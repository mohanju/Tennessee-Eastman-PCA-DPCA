"""Rebuild the four single-column graphics used in the written report."""
import csv
import json
from math import log2
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

BLUE, ORANGE, INK, GRID = "#16598D", "#B44A16", "#1B3040", "#D2DDE2"


def draw_report_figures(run):
    """Read only exported statistics from a completed analysis directory."""
    run = Path(run)
    target = run / "figures"

    def rows(file):
        with (run / file).open(encoding="utf-8", newline="") as stream:
            return list(csv.DictReader(stream))

    def start(name, title):
        chart = Canvas(str(target / (name + ".pdf")), pagesize=(252, 139), invariant=1)
        chart.setTitle(title)
        chart.path_name = name
        return chart

    def label(x, y, text, color=INK, align="left", bold=False):
        chart.setFillColor(HexColor(color))
        chart.setFont("Helvetica-Bold" if bold else "Helvetica", 8)
        method = {"left": chart.drawString, "right": chart.drawRightString,
                  "center": chart.drawCentredString}[align]
        method(x, y, str(text))

    def line(x, y, xx, yy, color=GRID, width=0.55):
        chart.setStrokeColor(HexColor(color))
        chart.setLineWidth(width)
        chart.line(x, y, xx, yy)

    def series(points, color, square=False):
        for a, b in zip(points, points[1:]):
            line(*a, *b, color, 1.2)
        chart.setFillColor(HexColor(color))
        for x, y in points:
            if square:
                chart.rect(x-1.8, y-1.8, 3.6, 3.6, stroke=0, fill=1)
            else:
                chart.circle(x, y, 1.8, stroke=0, fill=1)

    def finish():
        chart.save()
        stem = target / chart.path_name
        with pdfium.PdfDocument(str(stem.with_suffix(".pdf"))) as doc:
            doc[0].render(scale=5).to_pil().save(stem.with_suffix(".png"))

    chart = start("report_autocorrelation", "Normal fitting interval")
    data = rows("eda.csv")
    label(3, 127, "Channels with |autocorrelation| > 0.5", bold=True)
    for n in range(1, 11):
        count = sum(abs(float(r[f"acf_{n}"])) > 0.5 for r in data)
        x = 17 + 24*(n-1)
        y = 25 + 2.7*count
        chart.setFillColor(HexColor(BLUE if n <= 2 else "#7196AA"))
        chart.rect(x-7, 25, 14, y-25, stroke=0, fill=1)
        label(x, y+3, count, align="center")
        label(x, 14, n, align="center")
    line(3, 25, 249, 25)
    label(126, 2, "Lag in samples (3 minutes each)", align="center")
    finish()

    chart = start("report_onset", "Fault 11 around onset")
    models = json.loads((run / "protocol.json").read_text())["models"]
    label(2, 127, "Q / limit (log scale)", bold=True)
    label(132, 127, "PCA (circles)", BLUE, bold=True)
    label(191, 127, "DPCA (squares)", ORANGE, bold=True)
    # Log positions preserve the unit threshold and make both series visible.
    def xval(t):
        return 26 + (t+18)*4.55

    def yval(v):
        return 69 + 15*log2(v)

    for v in [0.25, 0.5, 1, 2, 4, 8]:
        y = yval(v)
        label(21, y-3, v, align="right")
        line(26, y, 246, y, INK if v == 1 else GRID)
    for t in range(-18, 31, 6):
        label(xval(t), 14, t, align="center")
    chart.setDash(2, 2)
    line(xval(0), 27, xval(0), 117, INK)
    chart.setDash()
    label(136, 2, "Minutes from fault onset", align="center")
    for model, color in [("PCA", BLUE), ("DPCA", ORANGE)]:
        points = []
        for row in rows("fault_11_scores.csv"):
            time = int(row["minutes_from_onset"])
            if -18 <= time <= 30:
                ratio = float(row[model+"_Q"]) / models[model]["q_limit"]
                points.append((xval(time), yval(ratio)))
        series(points, color, model == "DPCA")
    finish()

    chart = start("report_contributions", "Fault 04 PCA residual contributions")
    events = json.loads((run / "alarm_events.json").read_text())
    window = next(e["first_alarm_window"] for e in events
                  if e["fault"] == 4 and e["model"] == "PCA")
    label(2, 126, "Share of residual energy in samples 162-164", bold=True)
    for i, item in enumerate(window["top_variables"]):
        y = 103 - 22*i
        share = item["q_share_pct"]
        label(2, y, item["variable"])
        chart.setFillColor(HexColor(BLUE if i < 2 else "#7196AA"))
        chart.rect(55, y-1, share*4, 9, stroke=0, fill=1)
        label(248, y, f"{share:.2f}%", align="right")
    finish()

    chart = start("report_thresholds", "Fault 11 threshold sensitivity")
    label(2, 127, "Fault 11 detection rate (%)", bold=True)
    label(137, 127, "PCA (circles)", BLUE, bold=True)
    label(191, 127, "DPCA (squares)", ORANGE, bold=True)
    for v in range(50, 101, 10):
        y = 26+(v-50)*1.73
        label(19, y-3, v, align="right")
        line(25, y, 246, y)
    for t in range(0, 13, 2):
        label(26+18*t, 14, t, align="center")
    label(136, 2, "Independent normal false alarm rate (%)", align="center")
    for model, color in [("PCA", BLUE), ("DPCA", ORANGE)]:
        points = []
        for row in rows("threshold.csv"):
            if row["model"] == model and row["fault"] == "11":
                x = 26+18*float(row["normal_far_pct"])
                y = 26+1.73*(float(row["fdr_pct"])-50)
                points.append((x, y))
                label(x, y+5, f"{100*float(row['quantile']):g}", color, "center")
        series(points, color, model == "DPCA")
    finish()
