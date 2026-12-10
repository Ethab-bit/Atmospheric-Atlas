"""PDF report generation (ReportLab + Matplotlib). Text is generated from retrieved numbers by
fixed templates; no language model is used, so no statement can exceed what the data shows."""
from __future__ import annotations

import io
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import letter  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import inch  # noqa: E402
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,  # noqa: E402
                                TableStyle)

from app.config import get_settings  # noqa: E402

NAVY = "#0b1526"
ACCENT = "#5b8def"
MONTHS = ["J", "F", "M", "A", "M", "J", "J", "A", "S", "O", "N", "D"]


def _fig_to_img(fig, w=6.5, h=2.6):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return Image(buf, width=w * inch, height=h * inch)


def _style_ax(ax, title, ylabel):
    ax.set_title(title, fontsize=9, loc="left", color="#1d2533")
    ax.set_ylabel(ylabel, fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(axis="y", color="#e3e7ee", linewidth=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def u(units: str) -> str:
    return {"degF": "°F", "degC": "°C"}.get(units, units)


def fmt(v, nd=1):
    return "n/a" if v is None else f"{v:,.{nd}f}"


def executive_summary(s: dict) -> list[str]:
    p, t, d = s["annual_precipitation"], s["annual_temperature"], s["drought"]
    pu, tu = u(p["units"]), u(t["units"])
    lines = []
    pd_ = p["distribution"]
    if pd_.get("n"):
        lines.append(f"Across {pd_['n']} complete years ({s['period']['start']} to {s['period']['end']}), area-average annual "
                     f"precipitation for {s['region']['name']} averaged {fmt(pd_['mean'])} {pu} "
                     f"(10th-90th percentile {fmt(pd_['p10'])} to {fmt(pd_['p90'])} {pu}; coefficient of variation "
                     f"{fmt((pd_.get('cv') or 0) * 100, 0)}%).")
    if p.get("trend"):
        tr = p["trend"]
        sig = "statistically distinguishable from zero at p<0.05" if tr["p_value"] < 0.05 else "not statistically significant (p>=0.05)"
        lines.append(f"The linear trend in annual precipitation is {fmt(tr['slope_per_decade'], 2)} {pu} per decade, {sig}.")
    td = t["distribution"]
    if td.get("n"):
        lines.append(f"Mean annual temperature averaged {fmt(td['mean'])} {tu}.")
        if t.get("trend"):
            tr = t["trend"]
            lines.append(f"The temperature trend is {fmt(tr['slope_per_decade'], 2)} {tu} per decade (p={fmt(tr['p_value'], 3)}).")
    sea = s["seasonal_precipitation"]["seasons"]
    shares = {k: v["share"] for k, v in sea.items() if v.get("share") is not None}
    if shares:
        ranked = sorted(shares, key=shares.get, reverse=True)
        top, second = ranked[0], ranked[1]
        if shares[top] - shares[second] < 0.02:
            lines.append(f"Precipitation is spread across seasons: {top} and {second} each contribute about "
                         f"{fmt(shares[top] * 100, 0)}% of the mean annual total, with no clearly dominant season.")
        else:
            lines.append(f"The wettest season on average is {top}, contributing {fmt(shares[top] * 100, 0)}% of the mean annual total.")
    if d.get("n_months"):
        lines.append(f"PDSI indicated severe or worse drought (PDSI <= -3) in {fmt(d['fraction_severe_or_worse'] * 100, 0)}% of months "
                     f"and moderate or worse (<= -2) in {fmt(d['fraction_moderate_or_worse'] * 100, 0)}%.")
    lines.append("These statements describe historical observations only. They are not an assessment of weather-modification "
                 "potential or effectiveness, which requires a documented, independently reviewed methodology.")
    return lines


def build_region_report(summary: dict, normals: dict | None) -> bytes:
    st = get_settings()
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], textColor=colors.HexColor(NAVY), fontSize=18)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=colors.HexColor(NAVY), fontSize=12, spaceBefore=10)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12)
    small = ParagraphStyle("s", parent=body, fontSize=7.5, leading=9.5, textColor=colors.HexColor("#4a5568"))
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                            topMargin=0.7 * inch, bottomMargin=0.7 * inch,
                            title=f"{st.brand_name} report: {summary['region']['name']}")
    gen = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    E = []
    E.append(Paragraph(f"{st.brand_name}", small))
    E.append(Paragraph(f"Historical Atmospheric Assessment: {summary['region']['name']}", h1))
    E.append(Paragraph(f"Period {summary['period']['start']} to {summary['period']['end']} · Units: {summary['unit_system']} · Generated {gen}", small))
    E.append(Spacer(1, 8))
    E.append(Paragraph("Executive summary", h2))
    for line in executive_summary(summary):
        E.append(Paragraph("• " + line, body))

    E.append(Paragraph("Geographic overview", h2))
    r = summary["region"]
    E.append(Paragraph(f"{r['name']} ({r['kind']}, code {r['code']}), area {fmt(r.get('area_km2'), 0)} km² "
                       f"(US Census cartographic boundary).", body))

    # Annual precipitation
    p = summary["annual_precipitation"]
    yrs = [x for x in p["by_year"] if x["complete"]]
    if yrs:
        fig, ax = plt.subplots(figsize=(7, 2.6))
        ax.bar([x["year"] for x in yrs], [x["value"] for x in yrs], color=ACCENT, width=0.8)
        if p["distribution"].get("mean"):
            ax.axhline(p["distribution"]["mean"], color="#1d2533", linewidth=0.8, linestyle="--", label="Period mean")
            ax.legend(fontsize=7, frameon=False)
        _style_ax(ax, "Annual precipitation (complete calendar years)", p["units"])
        E.append(Paragraph("Historical precipitation", h2))
        E.append(_fig_to_img(fig))
        d = p["distribution"]
        tbl = [["n years", "Mean", "Std", "P10", "P25", "Median", "P75", "P90", "Min", "Max"],
               [d.get("n"), *[fmt(d.get(k)) for k in ("mean", "std", "p10", "p25", "p50", "p75", "p90", "min", "max")]]]
        t = Table(tbl, hAlign="LEFT")
        t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 7.5), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f8")),
                               ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd2dd"))]))
        E.append(t)
        E.append(Paragraph(f"Units: {p['units']}. Source: {p['provenance']['source_name']}.", small))

    # Monthly climatology + seasonal
    clim = summary["monthly_precipitation_climatology"]["months"]
    fig, ax = plt.subplots(figsize=(7, 2.4))
    ax.bar(range(12), [m.get("mean") or 0 for m in clim], color=ACCENT)
    ax.errorbar(range(12), [m.get("p50") or 0 for m in clim],
                yerr=[[max((m.get("p50") or 0) - (m.get("p25") or 0), 0) for m in clim],
                      [max((m.get("p75") or 0) - (m.get("p50") or 0), 0) for m in clim]],
                fmt="o", color="#1d2533", markersize=2.5, linewidth=0.8, label="Median and IQR")
    ax.set_xticks(range(12), MONTHS)
    ax.legend(fontsize=7, frameon=False)
    _style_ax(ax, "Monthly precipitation: mean (bars), median and interquartile range", p["units"])
    E.append(Paragraph("Seasonal patterns", h2))
    E.append(_fig_to_img(fig, h=2.4))
    sea = summary["seasonal_precipitation"]["seasons"]
    E.append(Table([["Season", "Mean total", "Share of annual", "n seasons"]] +
                   [[k, fmt(v["mean_total"]), fmt((v["share"] or 0) * 100, 0) + "%", v["n_seasons"]] for k, v in sea.items()],
                   hAlign="LEFT", style=[("FONTSIZE", (0, 0), (-1, -1), 7.5), ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd2dd")),
                                         ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f8"))]))
    E.append(Paragraph(summary["seasonal_precipitation"]["method"], small))

    # Temperature
    t = summary["annual_temperature"]
    yrs = [x for x in t["by_year"] if x["complete"]]
    if yrs:
        fig, ax = plt.subplots(figsize=(7, 2.3))
        ax.plot([x["year"] for x in yrs], [x["value"] for x in yrs], color="#d9822b", linewidth=1.2, marker="o", markersize=2)
        _style_ax(ax, "Annual mean temperature", t["units"])
        E.append(Paragraph("Temperature", h2))
        E.append(_fig_to_img(fig, h=2.3))

    # Drought
    d = summary["drought"]
    if d.get("n_months"):
        E.append(Paragraph("Drought history (Palmer Drought Severity Index)", h2))
        E.append(Paragraph(f"Share of months by PDSI class over {d['n_months']} months: " +
                           ", ".join(f"{k.replace('_', ' ')} {fmt(v * 100, 0)}%" for k, v in d["classes"].items()) + ".", body))
        eps = sorted(d["severe_episodes"], key=lambda e: -e["months"])[:5]
        if eps:
            E.append(Paragraph("Longest severe-or-worse episodes: " + "; ".join(f"from {e['start']} for {e['months']} months" for e in eps) + ".", body))
        E.append(Paragraph(d["method"], small))

    if normals:
        E.append(Paragraph("1991-2020 normals (PRISM, 4 km)", h2))
        E.append(Paragraph(f"Area-averaged annual precipitation normal {fmt(normals['annual_ppt']['value'])} {normals['units']['ppt']} "
                           f"(grid-cell range {fmt(normals['annual_ppt']['min'])} to {fmt(normals['annual_ppt']['max'])}); mean temperature "
                           f"normal {fmt(normals['annual_tmean']['value'])} {normals['units']['tmean']}; {normals['annual_ppt']['n_cells']} grid cells. "
                           "The within-region range shows how strongly terrain controls precipitation; an area average hides this.", body))

    E.append(PageBreak())
    E.append(Paragraph("Data coverage", h2))
    cov = summary["coverage"]
    E.append(Paragraph("; ".join(f"{k}: {v['available_months']}/{v['expected_months']} months available" for k, v in cov.items()) + ".", body))
    E.append(Paragraph("Data limitations", h2))
    lims = []
    for prov in (p["provenance"], d.get("provenance"), normals["provenance"] if normals else None):
        if prov:
            lims += [x for x in prov["limitations"] if x not in lims]
    for x in lims:
        E.append(Paragraph("• " + x, body))
    E.append(Paragraph("Source references", h2))
    seen = set()
    for prov in (p["provenance"], summary["annual_temperature"]["provenance"], d.get("provenance"), normals["provenance"] if normals else None):
        if not prov or prov["url"] in seen:
            continue
        seen.add(prov["url"])
        E.append(Paragraph(f"<b>{prov['source_name']}</b> ({prov['data_type']}). {prov['citation']}", body))
        E.append(Paragraph(f"Retrieved {prov['retrieved_at']} from {prov['url']}. Version: {prov['dataset_version']}. "
                           f"Processing: {'; '.join(prov['processing'])}", small))
    doc.build(E)
    return buf.getvalue()
