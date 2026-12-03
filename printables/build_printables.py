#!/usr/bin/env python3
"""Build the printable PipeData workshop charts as print-ready PDFs.

    .venv/bin/python printables/build_printables.py          # all three
    .venv/bin/python printables/build_printables.py poster   # one of them

Reads the same data/ YAML files the site generator reads, renders a Jinja2
template per chart and hands the HTML to WeasyPrint. Output lands in
printables/output/.

Charts:
  poster   pipe-schedule-wall-reference.pdf   24 x 36 in, Sch 40/80/160
  card     flange-bolt-pattern-card.pdf       6 x 4 in pocket card, 2 sides
  booklet  fitting-dimensions-booklet.pdf     12 pages, 5.5 x 8.5 in

Print notes:
  - Every graphic (logo, QR code, fitting figures) is vector, so the PDFs
    are resolution-independent; dpi=300 caps any raster image that is ever
    added at 300 DPI.
  - output_intent="srgb" embeds the sRGB2014 ICC profile as the PDF output
    intent (older WeasyPrint called this option srgb=True).
  - Fonts (Inter, JetBrains Mono; SIL OFL) are embedded from printables/fonts.
"""

import os
import re
import sys
from datetime import date

import jinja2
import segno
import yaml
from weasyprint import HTML

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(HERE, "output")
sys.path.insert(0, ROOT)
import diagrams as dg  # noqa: E402  (the site's own SVG figures)

SITE = "https://pipedata.org"
STEEL_W = 10.69          # lb/ft = 10.69 (OD - t) t, same constant as the site
MM = 25.4
LBFT_TO_KGM = 1.48816

COLORS = {
    "steel": "#2B4C7E", "steel_dark": "#1E3860", "steel_light": "#3E68A6",
    "orange": "#D35400", "orange_dark": "#A84300", "gray": "#5B6770",
    "text": "#1B2430", "muted": "#5B6770", "border": "#D3D9E2",
    "th_bg": "#E7EDF5", "row_alt": "#F4F6F9",
}

# Schedule colours on the poster: the site's steel blue and orange, plus a
# deep teal, all dark enough for white header text (contrast > 6:1).
SCHEDULE_COLORS = {"40": "#2B4C7E", "80": "#A84300", "160": "#1F6B66"}
CLASS_COLORS = {"150": "#2B4C7E", "300": "#A84300", "600": "#1F6B66"}

LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="12" fill="#2B4C7E"/>'
    '<rect x="4" y="20" width="56" height="24" rx="3" fill="#FFFFFF"/>'
    '<rect x="4" y="18" width="9" height="28" rx="2" fill="#D35400"/>'
    '<rect x="51" y="18" width="9" height="28" rx="2" fill="#D35400"/>'
    '<rect x="13" y="27" width="38" height="10" rx="2" fill="#2B4C7E"/>'
    "</svg>")

# The site styles its figures with .dg-* classes in style.css. WeasyPrint
# draws inline SVG with its own renderer, so the rules are put inside each
# SVG with the colour variables resolved.
DG_CSS = """
.dg-metal{fill:#DCE5F1;stroke:none}
.dg-solid{fill:#DCE5F1;stroke:#2B4C7E;stroke-width:2;stroke-linejoin:round}
.dg-pipe{fill:#EEF1F5;stroke:#5B6770;stroke-width:1.5}
.dg-outline{fill:none;stroke:#2B4C7E;stroke-width:2}
.dg-hatchline{stroke:#3E68A6;stroke-width:1;opacity:.55}
.dg-hole{fill:#fff;stroke:none}
.dg-edge{stroke:#2B4C7E;stroke-width:1.5;fill:none}
.dg-edge2{stroke:#2B4C7E;stroke-width:2.5}
.dg-weld{fill:#D35400;stroke:#A84300;stroke-width:1}
.dg-cl{stroke:#5B6770;stroke-width:1;stroke-dasharray:14 4 3 4;fill:none}
.dg-dim{stroke:#1B2430;stroke-width:1;fill:none}
.dg-ext{stroke:#1B2430;stroke-width:.7;opacity:.7;fill:none}
.dg-arrow{fill:#1B2430;stroke:none}
.dg-t{font-family:Inter;font-size:%(label_px)spx;font-weight:600;fill:#1B2430}
.dg-note{fill:#5B6770;font-weight:400}
.dg-head{font-weight:700;fill:#2B4C7E}
"""


def styled_svg(svg, label_px=19):
    """Embed the figure CSS. The site draws labels at 14px and places them
    for that size; much larger labels run past the figure edge and clip."""
    css = DG_CSS % {"label_px": label_px}
    if "<title" in svg:
        return svg.replace("<title", f"<style>{css}</style><title", 1)
    return re.sub(r"(<svg[^>]*>)", rf"\1<style>{css}</style>", svg, count=1)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

FRAC = {"1/8": "⅛", "1/4": "¼", "3/8": "⅜", "1/2": "½", "5/8": "⅝",
        "3/4": "¾", "7/8": "⅞"}


def nice_nps(nps):
    """'1 1/4' -> '1¼', '3/8' -> '⅜'."""
    parts = str(nps).split()
    return "".join(FRAC.get(p, p) for p in parts)


def nice_fracs(text):
    """'at NPS 1/2 and 3/4' -> 'at NPS ½ and ¾' inside running text."""
    if not text:
        return text
    return re.sub(r"\b(\d)/(\d)\b", lambda m: FRAC.get(m.group(0), m.group(0)), text)


def nps_value(nps):
    total = 0.0
    for p in str(nps).split():
        if "/" in p:
            a, b = p.split("/")
            total += int(a) / int(b)
        else:
            total += float(p)
    return total


def f3(v):
    return f"{v:.3f}"


def f2(v):
    return f"{v:.2f}"


def qr_data_uri(path, campaign):
    url = (f"{SITE}{path}?utm_source=print&utm_medium=qr"
           f"&utm_campaign={campaign}")
    qr = segno.make(url, error="m")
    return qr.svg_data_uri(dark=COLORS["text"], light="#FFFFFF", border=0,
                           scale=10), f"pipedata.org{path}"


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return yaml.safe_load(f)


def render(template, context, outfile, title, subject):
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(os.path.join(HERE, "templates")),
        autoescape=jinja2.select_autoescape(["html"]),
        trim_blocks=True, lstrip_blocks=True)
    env.filters["nps"] = nice_nps
    env.filters["mm"] = lambda v: "" if v is None else f"{float(v) * MM:.1f}"
    html = env.get_template(template).render(
        logo=LOGO_SVG, today=date.today().isoformat(),
        year=date.today().year, title=title, subject=subject, **context)
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, outfile)
    HTML(string=html, base_url=HERE).write_pdf(
        out, output_intent="srgb", dpi=300, pdf_identifier=True)
    kb = os.path.getsize(out) / 1024
    print(f"  {outfile:42s} {kb:8.0f} KB")
    return out


# --------------------------------------------------------------------------
# 1. pipe schedule wall reference poster
# --------------------------------------------------------------------------

POSTER_SCHEDULES = ["40", "80", "160"]


def build_poster():
    pipes = load("pipe_sizes.yaml")["sizes"]
    rows = []
    for s in pipes:
        if s.get("trade_size") or nps_value(s["nps"]) > 24:
            continue
        od = s["od"]
        cells = []
        for k in POSTER_SCHEDULES:
            t = s["walls"].get(int(k))
            if t is None:
                cells.append(None)
                continue
            idia = od - 2 * t
            w = STEEL_W * (od - t) * t
            cells.append({
                "wall": f3(t), "wall_mm": f"{t * MM:.2f}",
                "id": f3(idia), "id_mm": f"{idia * MM:.1f}",
                "wt": f2(w), "wt_kg": f"{w * LBFT_TO_KGM:.2f}",
            })
        rows.append({
            "nps": s["nps"], "dn": s["dn"], "od": f3(od),
            "od_mm": f"{od * MM:.1f}", "cells": cells,
            "note_160": nps_value(s["nps"]) < 0.5,
        })
    qr, qr_label = qr_data_uri("/reference/schedule-chart/",
                               "schedule-poster")
    figure = styled_svg(dg.pipe_section_labelled())
    return render("poster.html", {
        "rows": rows, "schedules": POSTER_SCHEDULES,
        "sched_colors": SCHEDULE_COLORS, "qr": qr, "qr_label": qr_label,
        "figure": figure,
    }, "pipe-schedule-wall-reference.pdf",
        "Pipe Schedule Wall Reference",
        "ASME B36.10 Schedule 40, 80 and 160: OD, wall, ID and weight")


# --------------------------------------------------------------------------
# 2. flange bolt pattern pocket card
# --------------------------------------------------------------------------

CARD_CLASSES = ["150", "300", "600"]


def build_card():
    b165 = load("flanges_b165.yaml")["classes"]
    by_cls = {c: {r["nps"]: r for r in b165[c]["rows"]} for c in CARD_CLASSES}
    sizes = [r["nps"] for r in b165["150"]["rows"]]
    rows = []
    for nps in sizes:
        cells = []
        for c in CARD_CLASSES:
            r = by_cls[c].get(nps)
            cells.append(None if r is None else {
                "bc": f2(r["bc"]), "n": r["bolts"], "bolt": nice_nps(r["bolt"])})
        rows.append({"nps": nps, "cells": cells})
    split = sizes.index("5")
    qr, qr_label = qr_data_uri("/reference/flange-bolt-chart/", "bolt-card")
    return render("card.html", {
        "sides": [("NPS ½ – 4", rows[:split]), ("NPS 5 – 24", rows[split:])],
        "classes": CARD_CLASSES, "class_colors": CLASS_COLORS,
        "qr": qr, "qr_label": qr_label,
    }, "flange-bolt-pattern-card.pdf",
        "Flange Bolt Pattern Card",
        "ASME B16.5 Class 150, 300 and 600 bolt circles, counts and sizes")


# --------------------------------------------------------------------------
# 3. fitting dimensions booklet
# --------------------------------------------------------------------------

BOOKLET_LABEL_PX = 15     # site size is 14px; 19px clipped two labels

BOOKLET_SCHEDULES = [("STD", "STD"), ("40", 40), ("XS", "XS"), ("80", 80),
                     ("160", 160), ("XXS", "XXS")]


def build_booklet():
    fittings = {f["slug"]: f for f in load("fittings_b169.yaml")["fittings"]}
    pipes = {s["nps"]: s for s in load("pipe_sizes.yaml")["sizes"]
             if not s.get("trade_size")}
    sizes = list(fittings["90-degree-elbow"]["rows"].keys())   # 1/2 .. 24

    def col(slug, nps):
        v = fittings[slug]["rows"].get(nps)
        return None if v is None else f2(v)

    def fit(slug, **extra):
        f = fittings[slug]
        return dict(name=f["name"], label=f["dim_label"],
                    formula=nice_fracs(f.get("formula")), blurb=f["blurb"].strip(),
                    extra=(f.get("extra") or "").strip(),
                    svg=styled_svg(dg.fitting(slug), BOOKLET_LABEL_PX),
                    rows=[(n, col(slug, n)) for n in sizes], **extra)

    # master table, one row per size
    master = []
    for n in sizes:
        master.append({
            "nps": n, "od": f3(pipes[n]["od"]),
            "lr90": col("90-degree-elbow", n),
            "sr90": col("90-degree-elbow-short-radius", n),
            "e45": col("45-degree-elbow", n),
            "ret": col("180-degree-return-bend", n),
            "tee": col("straight-tee", n),
            "red": col("concentric-reducer", n),
            "cap": col("cap", n),
        })

    # wall by schedule, and which cap length applies at that wall
    cap = fittings["cap"]
    walls, caps = [], []
    for n in sizes:
        w = pipes[n]["walls"]
        wrow, crow = [], []
        for label, key in BOOKLET_SCHEDULES:
            t = w.get(key)
            if t is None:
                wrow.append(None)
                crow.append(None)
                continue
            idia = pipes[n]["od"] - 2 * t
            wrow.append({"t": f3(t), "id": f3(idia)})
            # B16.9 tabulates the limiting wall to two decimals (it is the XS
            # wall rounded, e.g. 0.43 for 0.432 at NPS 6), so compare the
            # schedule wall at the same precision.
            heavy = round(t, 2) > cap["limit_wall"][n]
            e = cap["rows_heavy"][n] if heavy else cap["rows"][n]
            crow.append({"e": f2(e), "heavy": heavy})
        walls.append({"nps": n, "od": f3(pipes[n]["od"]), "cells": wrow})
        caps.append({"nps": n, "limit": f2(cap["limit_wall"][n]),
                     "cells": crow})

    elbow_pages = [
        fit("90-degree-elbow"), fit("90-degree-elbow-short-radius"),
        fit("45-degree-elbow"), fit("180-degree-return-bend"),
    ]
    qr_home, qr_home_label = qr_data_uri("/fittings/", "fitting-booklet")
    return render("booklet.html", {
        "elbows": elbow_pages,
        "tee": fit("straight-tee"), "cross": fit("straight-cross"),
        "conc": fit("concentric-reducer"), "ecc": fit("eccentric-reducer"),
        "cap": fit("cap"), "caps": caps,
        "heavy": cap["rows_heavy"],
        "master": master, "walls": walls,
        "sched_labels": [s[0] for s in BOOKLET_SCHEDULES],
        "qr": qr_home, "qr_label": qr_home_label,
    }, "fitting-dimensions-booklet.pdf",
        "Buttweld Fitting Dimensions",
        "ASME B16.9 elbows, tees, crosses, reducers and caps, NPS 1/2 to 24")


BUILDERS = {"poster": build_poster, "card": build_card,
            "booklet": build_booklet}


def main(argv):
    names = argv or list(BUILDERS)
    unknown = [n for n in names if n not in BUILDERS]
    if unknown:
        sys.exit(f"unknown chart(s): {', '.join(unknown)}; "
                 f"choose from {', '.join(BUILDERS)}")
    print(f"Building {len(names)} printable(s) → {OUT}")
    for n in names:
        BUILDERS[n]()


if __name__ == "__main__":
    main(sys.argv[1:])
