
from math import ceil

import numpy as np
import pypdfium2 as pdfium
from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

from .core import FAULTS, MODELS

INK, MUTED = "#142E44", "#476075"
BLUE, TEAL, AMBER = "#235BA5", "#00796C", "#BD531D"
PALE, GRID = "#F0F5F8", "#D1DEE6"
COLORS = {"PCA": BLUE, "DPCA": TEAL}


def tint(color, intensity):
    """Interpolate from white for a consistent, zero-centred heatmap."""
    rgb = HexColor(color).rgb()
    return "#" + "".join(f"{round(255*(1-(1-c)*intensity)):02x}" for c in rgb)


class Figure:
    """A small top-left coordinate system for aligned labels, lines and cells."""
    def __init__(self, folder, name, title, subtitle):
        self.path = folder / name
        self.c = Canvas(str(self.path.with_suffix(".pdf")), pagesize=(960, 540), invariant=1)
        self.c.setTitle(title)
        self.box(0, 0, 960, 6, TEAL)
        self.text(32, 43, title, 25, INK, True)
        self.text(33, 70, subtitle, 14, MUTED)

    def text(self, x, y, value, size=14, color=INK, bold=False, align="left"):
        canvas = self.c
        canvas.setFillColor(HexColor(color))
        canvas.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        draw = {"left": canvas.drawString, "mid": canvas.drawCentredString,
                "right": canvas.drawRightString}
        draw[align](x, 540-y, str(value))

    def box(self, x, y, w, h, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, 540-y-h, w, h, stroke=0, fill=1)

    def line(self, points, color=GRID, width=1, dash=False):
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(width)
        self.c.setDash([4, 3] if dash else [])
        path = self.c.beginPath()
        for j, (x, y) in enumerate(points):
            (path.lineTo if j else path.moveTo)(float(x), float(540-y))
        self.c.drawPath(path)

    def finish(self, note):
        self.line([(32, 492), (928, 492)])
        self.text(32, 518, note, 13, MUTED)
        self.c.save()
        with pdfium.PdfDocument(str(self.path.with_suffix(".pdf"))) as doc:
            bitmap = doc[0].render(scale=10/3)
            bitmap.to_pil().save(self.path.with_suffix(".png"), dpi=(300, 300))


def comparison(folder, rows, params):
    """Pair exact rates with bars so small differences remain readable."""
    f = Figure(folder, "comparison", "Fault detection and time to first alarm",
               "Q above the 95th percentile   /   800 affected samples per fault   /   3 minutes per sample")
    for x, label in [(32, "Fault"), (114, "Detection rate (%)"), (613, "Delay (min)"),
                     (788, "Pre-fault FAR (%)")]:
        f.text(x, 109, label, 15, INK, True)
    for j, fault in enumerate(FAULTS):
        y = 139 + j * 56
        if j % 2 == 0:
            f.box(26, y-19, 908, 54, PALE)
        f.text(40, y+14, f"{fault:02}", 19, INK, True)
        for i, r in enumerate(row for row in rows if row["fault"] == fault):
            b, c = y + 21*i, COLORS[r["model"]]
            f.text(114, b, r["model"], 13, c, True)
            f.box(171, b-10, 315, 10, GRID)
            f.box(171, b-10, 3.15*r["fdr_pct"], 10, c)
            f.text(562, b, f'{r["fdr_pct"]:.3f}', 14, c, True, "right")
            f.text(654, b, r["delay_min"], 14, c, True, "mid")
            f.text(847, b, f'{r["pre_far_pct"]:.2f}', 14, c, True, "mid")
    a, b = [params[m]["normal_far_pct"] for m in MODELS]
    f.finish(f"Independent normal test (958 points)     PCA  {a:.2f}%     DPCA  {b:.2f}%       |       Pre-fault FAR uses 158 points per trajectory.")


def sensitivity(folder, study, rows):
    """Show every fault, including weak detections. Delay uses minutes."""
    title, description = {
        "lag": ("How does lag order affect detection?", "Lag 0 is PCA. Each step adds 3 minutes of history. All models start at sample 6."),
        "threshold": ("How does the Q limit affect detection?", "The percentile is estimated on normal calibration data. A single exceedance triggers an alarm."),
        "persistence": ("How long should an alarm persist?", "k consecutive exceedances confirm an alarm at the last sample. Each Q limit stays at the 95th percentile.")
    }[study]
    f = Figure(folder, study, title, description)
    groups = {}
    for r in rows:
        key = (r["model"], r["lag"], r["quantile"], r["consecutive"])
        groups.setdefault(key, []).append(r)
    f.text(34, 112, "Setting", 15, INK, True)
    f.text(188, 109, "Normal", 13, AMBER, True, "mid")
    f.text(188, 131, "FAR (%)", 13, AMBER, True, "mid")
    for left, label in [(239, "Detection rate (%)"), (596, "Confirmation delay (min)")]:
        f.text(left+162, 109, label, 15, INK, True, "mid")
        for i, fault in enumerate(FAULTS):
            f.text(left+i*55+27, 131, f"F{fault:02}", 12, MUTED, True, "mid")
    height = 336 / len(groups)
    for j, ((model, lag, p, k), group) in enumerate(groups.items()):
        y = 141 + j*height
        setting = {"lag": f"lag {lag}", "threshold": f"{100*p:g}%", "persistence": f"k = {k}"}[study]
        f.text(34, y+height/2+5, model, 14, COLORS[model], True)
        f.text(90, y+height/2+5, setting, 14)
        far = group[0]["normal_far_pct"]
        f.box(154, y, 68, height-2, tint(AMBER, min(0.48, far/28)))
        f.text(188, y+height/2+5, f"{far:.2f}", 14, INK, True, "mid")
        for i, r in enumerate(group):
            rate, delay = r["fdr_pct"], r["delay_min"]
            f.box(239+i*55, y, 53, height-2, tint(TEAL, rate/100))
            f.text(265+i*55, y+height/2+5, f"{rate:.1f}", 13,
                   "#FFFFFF" if rate >= 65 else INK, True, "mid")
            f.box(596+i*55, y, 53, height-2, PALE)
            f.text(622+i*55, y+height/2+5, "miss" if delay is None else delay, 14,
                   AMBER if delay is None or delay >= 100 else INK, True, "mid")
    f.finish("F01 to F15 identify the six selected faults. Darker green indicates higher coverage. Delays of 100 minutes or more appear in orange.")


def exploration(folder, stats, corr):
    """Use a common diverging colour scale for two kinds of dependence."""
    f = Figure(folder, "eda", "Dependence in normal operation",
               "350 training samples   /   41 measurements and 11 manipulated variables   /   No calibration or test data")
    f.text(40, 111, "Pairwise Pearson correlation", 16, INK, True)
    f.text(472, 111, "Autocorrelation by lag", 16, INK, True)
    step = 6.05
    for i, row in enumerate(corr):
        for j, val in enumerate(row):
            f.box(84+j*step, 147+i*step, step+0.1, step+0.1, tint(TEAL if val >= 0 else AMBER, abs(val)))
    for i in (0, 9, 19, 29, 40, 51):
        f.text(84+(i+0.5)*step, 141, i+1, 11, MUTED, align="mid")
        f.text(75, 154+i*step, i+1, 11, MUTED, align="right")
    for i in range(10):
        f.text(603+i*33, 141, i+1, 12, MUTED, align="mid")
    order = sorted(stats, key=lambda r: -abs(r["acf_1"]))[:8]
    for j, r in enumerate(order):
        f.text(472, 170+j*36, r["variable"], 14, INK, True)
        for i in range(10):
            val = r[f"acf_{i+1}"]
            f.box(587+33*i, 147+36*j, 32, 35, tint(TEAL if val >= 0 else AMBER, abs(val)))
            f.text(603+33*i, 169+36*j, f"{val:.2f}", 10,
                   "#FFFFFF" if abs(val) >= .65 else INK, align="mid")
    f.text(472, 460, "Eight largest absolute lag-1 values. One lag equals 3 minutes.", 13, MUTED)
    for i in range(101):
        f.box(640+i*2, 506, 2.1, 12, tint(AMBER if i < 50 else TEAL, abs(i-50)/50))
    f.text(630, 517, "-1", 12, INK, align="right")
    f.text(851, 517, "+1", 12)
    f.finish("Columns 1-41 are XMEAS. Columns 42-52 are XMV. White indicates zero correlation.")


def case(folder, fault, series, params, events):
    """Overlay normalized T² and Q on a log axis. Only Q drives the alarm."""
    f = Figure(folder, f"fault_{fault:02}", f"Fault {fault:02}   /   {FAULTS[fault]}",
               "Minutes from onset   /   Shading marks the fault interval   /   Dashed line = limit   /   Orange marker = first Q alarm")
    times = series["minutes_from_onset"]
    x = 82 + 474*(times-times[0])/(times[-1]-times[0])
    traces = {}
    for label in MODELS:
        for stat in ("T2", "Q"):
            ratio = series[label+"_"+stat] / params[label][stat.lower()+"_limit"]
            traces[label, stat] = np.log10(np.maximum(ratio, 1e-12))
    low = min(-1, int(np.floor(min(a.min() for a in traces.values()))))
    high = max(1, ceil(max(a.max() for a in traces.values())))
    for i, label in enumerate(MODELS):
        top = 122 + 203*i
        color = COLORS[label]
        event = next(e["first_alarm_window"] for e in events if e["fault"] == fault and e["model"] == label)
        index = event["start"] - int(series["sample"][0])
        f.text(32, top-15, f"{label}     /     First alarm at {times[index]} min", 15, color, True)
        f.text(373, top-15, "T² / limit", 13, MUTED, True)
        f.text(472, top-15, "Q / limit", 13, color, True)
        f.text(591, top-15, f'Q contributions   /   Samples {event["start"]}-{event["end"]}', 14, INK, True)

        def y(v):
            return top + 135*(high-v)/(high-low)

        onset = x[np.searchsorted(times, 0)]
        f.box(onset, top, x[-1]-onset, 135, PALE)
        for exponent in range(low, high+1):
            f.line([(x[0], y(exponent)), (x[-1], y(exponent))], GRID, .6)
            f.text(75, y(exponent)+4, f"{10.0**exponent:g}", 11, MUTED, align="right")
        for m in (-450, 0, 600, 1200, 1800, 2370):
            f.text(np.interp(m, times, x), top+153, m, 11, MUTED, align="mid")
        f.line([(onset, top), (onset, top+135)], AMBER, .8)
        for stat, c, width in (("T2", "#758795", .6), ("Q", color, .95)):
            f.line(zip(x, y(traces[label, stat])), c, width)
        f.line([(x[0], y(0)), (x[-1], y(0))], INK, 1, True)
        f.box(x[index]-3, y(traces[label, "Q"][index])-3, 6, 6, AMBER)
        for j, item in enumerate(event["top_variables"]):
            baseline = top+18+j*27
            value = item["q_share_pct"]
            f.text(591, baseline, item["variable"], 13)
            f.box(690, baseline-10, 167, 10, PALE)
            f.box(690, baseline-10, value*1.67, 10, color)
            f.text(926, baseline, f"{value:.2f}%", 13, color, True, "right")
    f.finish("Logarithmic vertical scale. Only Q triggers alarms. Contributions pool residual energy over the first three samples starting at the alarm.")


def render(out, eda, corr, params, rows, events, tables, streams):
    """Write each figure in both formats inside a newly created folder."""
    folder = out / "figures"
    folder.mkdir()
    comparison(folder, rows, params)
    exploration(folder, eda, corr)
    for study, table in tables.items():
        sensitivity(folder, study, table)
    for fault, series in streams.items():
        case(folder, fault, series, params, events)

    from .report_figures import draw_report_figures
    draw_report_figures(out)
