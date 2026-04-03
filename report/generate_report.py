#!/usr/bin/env python3
"""Standalone BP investment analysis PDF report generator.

Reads a JSON file (matching the Skill output schema) and produces
an investment-banking-style PDF report using Jinja2 + WeasyPrint.

Usage:
    python generate_report.py analysis.json output.pdf [--style ib|vc]

Dependencies:
    pip install jinja2 weasyprint markupsafe

System dependencies (WeasyPrint requires):
    macOS:  brew install pango
    Ubuntu: apt install libpango-1.0-0 libpangocairo-1.0-0
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from markupsafe import Markup

from charts import (
    radar_chart, weight_donut, segment_gauge, pmf_spectrum,
    competition_map, value_chain_chart,
)

TEMPLATE_DIR = Path(__file__).parent / "templates"

STYLES: dict[str, str] = {
    "ib": "report.css",
    "vc": "report_vc.css",
}

# ────────────────────────────────────────────────
# Display name mappings
# ────────────────────────────────────────────────

DIMENSION_ORDER = [
    "team_founder_fit",
    "product_tech_validated",
    "market_timing_validated",
    "business_pmf_unit_econ",
    "financial_valuation_benchmarked",
]

DIMENSION_DISPLAY_NAMES = {
    "team_founder_fit": "团队与Founder Fit",
    "product_tech_validated": "产品与技术验证",
    "market_timing_validated": "市场与时机验证",
    "business_pmf_unit_econ": "商业模式、PMF与单元经济学",
    "financial_valuation_benchmarked": "财务与融资对标",
}

INDUSTRY_DISPLAY_NAMES = {
    "saas": "SaaS",
    "consumer": "消费",
    "hardware": "硬件",
    "biotech": "生物科技",
    "ai": "AI / 人工智能",
    "fintech": "金融科技",
    "enterprise": "企业服务",
    "healthcare": "医疗健康",
    "education": "教育",
    "energy": "能源",
    "other": "其他",
}

STAGE_DISPLAY_NAMES = {
    "angel": "天使轮",
    "pre_seed": "Pre-Seed",
    "pre_a": "Pre-A轮",
    "series_a": "A轮",
    "series_b": "B轮",
    "series_c": "C轮",
    "pre_ipo": "Pre-IPO",
    "unknown": "未知",
}

DECISION_DISPLAY = {
    "deep_dd": "深入尽调 (Deep DD)",
    "meet_founder": "约见创始人 (Meet Founder)",
    "hold": "持续关注 (Hold)",
    "pass": "不建议跟进 (Pass)",
}

CONFIDENCE_DISPLAY = {"high": "高", "medium": "中", "low": "低"}

SEVERITY_DISPLAY = {"critical": "关键", "important": "重要", "general": "一般"}

PSEUDO_PMF_TYPE_DISPLAY = {
    "subsidy_driven": "补贴驱动增长",
    "single_channel": "单渠道依赖",
    "fake_retention": "虚假留存",
    "sales_push": "销售推动非产品推动",
    "price_masking": "高价格掩盖",
    "policy_dependent": "政策/补贴依赖",
}


# ────────────────────────────────────────────────
# CSS class helpers
# ────────────────────────────────────────────────

def segment_css(segment: str) -> str:
    return {
        "强": "segment-strong",
        "中强": "segment-mod-strong",
        "中": "segment-moderate",
        "中弱": "segment-mod-weak",
        "弱": "segment-weak",
    }.get(segment, "segment-moderate")


def decision_css(decision: str) -> str:
    return {
        "deep_dd": "decision-deep-dd",
        "meet_founder": "decision-meet-founder",
        "hold": "decision-hold",
        "pass": "decision-pass",
    }.get(decision, "decision-hold")


def confidence_css(conf: str) -> str:
    return {
        "high": "conf-high",
        "medium": "conf-medium",
        "low": "conf-low",
    }.get(conf, "conf-medium")


# ────────────────────────────────────────────────
# Markdown → HTML (lightweight)
# ────────────────────────────────────────────────

def _inline_format(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    return text


def markdown_to_html(text: str) -> Markup:
    if not text:
        return Markup("")

    lines = text.split("\n")
    html_parts: list[str] = []
    in_list = False

    for line in lines:
        stripped = line.strip()

        if not stripped:
            if in_list:
                html_parts.append("</ul>")
                in_list = False
            html_parts.append("")
            continue

        if stripped.startswith("#### "):
            if in_list:
                html_parts.append("</ul>")
                in_list = False
            html_parts.append(f"<h4>{_inline_format(stripped[5:])}</h4>")
            continue
        if stripped.startswith("### "):
            if in_list:
                html_parts.append("</ul>")
                in_list = False
            html_parts.append(f"<h3>{_inline_format(stripped[4:])}</h3>")
            continue
        if stripped.startswith("## "):
            if in_list:
                html_parts.append("</ul>")
                in_list = False
            html_parts.append(f"<h3>{_inline_format(stripped[3:])}</h3>")
            continue

        if stripped.startswith("- ") or stripped.startswith("* "):
            if not in_list:
                html_parts.append("<ul>")
                in_list = True
            html_parts.append(f"<li>{_inline_format(stripped[2:])}</li>")
            continue

        m = re.match(r"^\d+\.\s+(.+)$", stripped)
        if m:
            if not in_list:
                html_parts.append("<ul>")
                in_list = True
            html_parts.append(f"<li>{_inline_format(m.group(1))}</li>")
            continue

        if in_list:
            html_parts.append("</ul>")
            in_list = False
        html_parts.append(f"<p>{_inline_format(stripped)}</p>")

    if in_list:
        html_parts.append("</ul>")

    return Markup("\n".join(html_parts))


# ────────────────────────────────────────────────
# JSON → template context
# ────────────────────────────────────────────────

def _extract_domain(url: str) -> str:
    if not url:
        return ""
    try:
        host = urlparse(url).netloc
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return url[:30]


def _build_ext_row(item: dict) -> dict:
    title = item.get("title") or item.get("name") or item.get("summary", "")
    return {
        "title": title[:60],
        "summary": item.get("summary", ""),
        "url": item.get("url", ""),
        "source_domain": _extract_domain(item.get("url", "")),
        "engagement": item.get("engagement", ""),
    }


def prepare_context(data: dict) -> dict:
    """Transform the JSON input into the flat context dict expected by templates."""

    now = datetime.now()
    meta = data.get("metadata", {})
    score = data.get("score_card", {})

    # --- Dimensions ---
    raw_dims = data.get("dimensions", [])
    dimensions = []
    for dim in raw_dims:
        mid = dim.get("module_id", "")
        seg = dim.get("segment", "中")
        conf = dim.get("confidence", "medium")
        weight = dim.get("weight", 0)

        # v3.1: Build competitive landscape context (market dimension)
        comp_landscape = dim.get("competitive_landscape")
        comp_landscape_ctx = None
        if comp_landscape:
            comp_landscape_ctx = {
                "competitors": comp_landscape.get("competitors", []),
                "differentiation": comp_landscape.get("differentiation", ""),
                "big_tech_threat": comp_landscape.get("big_tech_threat", ""),
                "procurement_landscape": comp_landscape.get("procurement_landscape", ""),
                "market_map": comp_landscape.get("market_map"),
                "value_chain": comp_landscape.get("value_chain"),
            }

        # v3.1: Build growth path context (market dimension)
        growth_path = dim.get("growth_path")
        growth_path_ctx = None
        if growth_path:
            growth_path_ctx = {
                "short_term": growth_path.get("short_term", ""),
                "mid_term": growth_path.get("mid_term", ""),
                "long_term": growth_path.get("long_term", ""),
                "one_line_summary": growth_path.get("one_line_summary", ""),
            }

        # v3.1: Build pricing analysis context (business dimension)
        pricing = dim.get("pricing_analysis")
        pricing_ctx = None
        if pricing:
            pricing_ctx = {
                "product_pricing": pricing.get("product_pricing", ""),
                "industry_benchmark": pricing.get("industry_benchmark", ""),
                "revenue_ceiling": pricing.get("revenue_ceiling", ""),
            }

        # v3.1: Build valuation analysis context (financial dimension)
        valuation = dim.get("valuation_analysis")
        valuation_ctx = None
        if valuation:
            valuation_ctx = {
                "public_comps": valuation.get("public_comps", []),
                "private_comps": valuation.get("private_comps", []),
                "sensitivity_matrix": valuation.get("sensitivity_matrix", []),
                "conclusion": valuation.get("conclusion", ""),
            }

        dimensions.append({
            "module_id": mid,
            "name": dim.get("name") or DIMENSION_DISPLAY_NAMES.get(mid, mid),
            "segment": seg,
            "segment_css": segment_css(seg),
            "confidence": CONFIDENCE_DISPLAY.get(conf, conf),
            "confidence_css": confidence_css(conf),
            "confidence_reason": dim.get("confidence_reason", ""),
            "key_strengths": [
                s if isinstance(s, str) else {"point": s.get("point", ""), "evidence": s.get("evidence", "")}
                for s in dim.get("key_strengths", [])
            ],
            "key_risks": [
                r if isinstance(r, str) else {"point": r.get("point", ""), "evidence": r.get("evidence", "")}
                for r in dim.get("key_risks", [])
            ],
            "comparable_reference": dim.get("comparable_reference", ""),
            "missing_info": dim.get("missing_info", []),
            "content": dim.get("content", ""),
            "weight": weight,
            "weight_pct": f"{weight:.0%}" if isinstance(weight, (int, float)) and weight <= 1 else str(weight),
            "external_data_used": dim.get("external_data_used", False),
            "external_data_refs": dim.get("external_data_refs", []),
            "has_error": bool(dim.get("error")),
            "error": dim.get("error", ""),
            # v3.1 extended fields
            "competitive_landscape": comp_landscape_ctx,
            "growth_path": growth_path_ctx,
            "pricing_analysis": pricing_ctx,
            "valuation_analysis": valuation_ctx,
        })

    # --- Info card ---
    ic = data.get("info_card")
    info_card_ctx = {}
    has_info_card = ic is not None
    if ic:
        info_card_ctx = {
            "value_proposition": ic.get("value_proposition", ""),
            "plain_language_summary": ic.get("plain_language_summary", ""),
            "use_case_example": ic.get("use_case_example", ""),
            "bp_completeness": ic.get("bp_completeness", ""),
            "key_metrics": ic.get("key_metrics", []),
            "funding_history": ic.get("funding_history", []),
            "team_summary": ic.get("team_summary", ""),
            "highlights": [
                {
                    "tag": h.get("tag", ""),
                    "description": h.get("description", ""),
                    "bp_source": h.get("bp_source", ""),
                    "verification": h.get("verification", ""),
                }
                for h in ic.get("highlights", [])
            ],
            "concerns": [
                {
                    "tag": c.get("tag", ""),
                    "description": c.get("description", ""),
                    "bp_source": c.get("bp_source", ""),
                    "verification": c.get("verification", ""),
                }
                for c in ic.get("concerns", [])
            ],
            "missing_info": [
                {
                    "severity": m.get("severity", "general"),
                    "severity_label": SEVERITY_DISPLAY.get(m.get("severity", "general"), m.get("severity", "")),
                    "severity_css": f"severity-{m.get('severity', 'general')}",
                    "description": m.get("description", ""),
                    "verification": m.get("verification", ""),
                }
                for m in ic.get("missing_info", [])
            ],
            "industry_snapshot": ic.get("industry_snapshot", ""),
            "extra_observations": ic.get("extra_observations", []),
            "worth_deep_dive": ic.get("worth_deep_dive", True),
        }

    # --- PMF ---
    pmf_raw = data.get("pmf")
    pmf_ctx = {}
    has_pmf = pmf_raw is not None
    if pmf_raw:
        pmf_ctx = {
            "product_pmf": pmf_raw.get("product_pmf", ""),
            "product_pmf_signals": pmf_raw.get("product_pmf_signals", []),
            "business_pmf": pmf_raw.get("business_pmf", ""),
            "business_pmf_signals": pmf_raw.get("business_pmf_signals", []),
            "pseudo_risks": [
                {
                    "type_label": PSEUDO_PMF_TYPE_DISPLAY.get(r.get("risk_type", ""), r.get("risk_type", "")),
                    "description": r.get("description", ""),
                    "evidence": r.get("evidence", ""),
                    "risk_level": r.get("risk_level", ""),
                }
                for r in pmf_raw.get("pseudo_pmf_risks", [])
            ],
            "pseudo_risk_level": pmf_raw.get("pseudo_pmf_risk_level", ""),
            "consistency_flag": pmf_raw.get("consistency_flag", False),
            "consistency_gap": pmf_raw.get("consistency_gap", 0),
            "consistency_note": pmf_raw.get("consistency_note", ""),
            "benchmark": pmf_raw.get("benchmark", {}),
        }

    # --- External data ---
    ext = data.get("external_data")
    ext_ctx: dict = {}
    has_external = ext is not None
    if ext:
        comp_table = [_build_ext_row(r) for r in ext.get("competitor_funding", [])[:10]]
        team_table = [_build_ext_row(r) for r in ext.get("team_data", [])[:5]]
        tech_table = [_build_ext_row(r) for r in ext.get("tech_data", [])[:10]]

        all_sources = set()
        for row in comp_table + team_table + tech_table:
            d = row.get("source_domain", "")
            if d:
                all_sources.add(d)

        total = len(comp_table) + len(team_table) + len(tech_table)
        suf = ext.get("sufficiency", "insufficient")
        suf_labels = {"sufficient": "充足", "partial": "部分充足", "insufficient": "不足"}

        ext_ctx = {
            "external_data_sufficiency": suf,
            "external_data_sufficiency_label": suf_labels.get(suf, suf),
            "external_data_source_count": len(all_sources),
            "external_data_total_results": total,
            "competitor_funding_table": comp_table,
            "team_data_table": team_table,
            "tech_data_table": tech_table,
            "external_data_errors": ext.get("errors", []),
        }

    # --- Deal memo ---
    deal_memo = data.get("deal_memo", "")

    # --- Data availability checklist ---
    data_checklist_raw = data.get("data_checklist")
    data_checklist_ctx = None
    if data_checklist_raw:
        data_checklist_ctx = {
            "data_items": data_checklist_raw.get("data_items", []),
            "analysis_modules": data_checklist_raw.get("analysis_modules", []),
            "note": data_checklist_raw.get("note", ""),
        }

    # --- Score card ---
    overall_seg = score.get("overall_segment", "中")
    dec = score.get("decision", "hold")
    conf = score.get("confidence", "medium")

    # --- Charts ---
    pmf_levels = ["完全无PMF", "弱PMF假设", "初步PMF", "清晰PMF", "强PMF"]
    chart_ctx = {
        "radar_chart_svg": Markup(radar_chart(dimensions)),
        "weight_donut_svg": Markup(weight_donut(dimensions)),
        "segment_gauge_svg": Markup(segment_gauge(overall_seg)),
    }
    if has_pmf:
        chart_ctx["pmf_product_spectrum_svg"] = Markup(pmf_spectrum(pmf_ctx["product_pmf"], pmf_levels))
        chart_ctx["pmf_business_spectrum_svg"] = Markup(pmf_spectrum(pmf_ctx["business_pmf"], pmf_levels))
    else:
        chart_ctx["pmf_product_spectrum_svg"] = ""
        chart_ctx["pmf_business_spectrum_svg"] = ""

    # Competition map & value chain charts (market dimension)
    for dim in dimensions:
        if dim.get("module_id") == "market_timing_validated":
            comp_land = dim.get("competitive_landscape")
            if comp_land and isinstance(comp_land, dict):
                mm = comp_land.get("market_map")
                if mm:
                    chart_ctx["competition_map_svg"] = Markup(competition_map(mm))
                vc = comp_land.get("value_chain")
                if vc:
                    chart_ctx["value_chain_svg"] = Markup(value_chain_chart(vc))
            break
    chart_ctx.setdefault("competition_map_svg", "")
    chart_ctx.setdefault("value_chain_svg", "")

    return {
        # Report meta
        "watermark_text": data.get("watermark_text", "机密 | CONFIDENTIAL"),
        "generated_at": now.strftime("%Y年%m月%d日"),
        "generated_at_full": now.strftime("%Y-%m-%d %H:%M"),
        "framework_version": data.get("framework_version", "v3.0"),
        "analysis_duration": data.get("analysis_duration", ""),

        # Company / BP metadata
        "company_name": meta.get("company_name", "未命名项目"),
        "industry": INDUSTRY_DISPLAY_NAMES.get(meta.get("industry", "other"), meta.get("industry", "")),
        "industry_raw": meta.get("industry", "other"),
        "stage": STAGE_DISPLAY_NAMES.get(meta.get("stage", "unknown"), meta.get("stage", "")),
        "stage_raw": meta.get("stage", "unknown"),
        "funding_ask": meta.get("funding_ask", "未提及"),
        "bp_quality_score": meta.get("bp_quality_score", 3),
        "missing_critical_info": meta.get("missing_critical_info", []),

        # Score card
        "overall_segment": overall_seg,
        "overall_segment_css": segment_css(overall_seg),
        "decision": dec,
        "decision_label": DECISION_DISPLAY.get(dec, dec),
        "decision_css": decision_css(dec),
        "summary": score.get("summary", ""),
        "main_strengths": [
            s if isinstance(s, str) else {"point": s.get("point", ""), "evidence": s.get("evidence", "")}
            for s in score.get("main_strengths", [])
        ],
        "key_risks": [
            r if isinstance(r, str) else {"point": r.get("point", ""), "evidence": r.get("evidence", "")}
            for r in score.get("key_risks", [])
        ],
        "investment_suggestion": score.get("investment_suggestion", ""),
        "funding_benchmark": score.get("funding_benchmark", ""),
        "confidence": CONFIDENCE_DISPLAY.get(conf, conf),
        "confidence_css": confidence_css(conf),

        # Veto / warnings
        "veto_triggered": score.get("veto_triggered", False),
        "veto_alerts": score.get("veto_alerts", []),
        "yellow_warnings": score.get("yellow_warnings", []),

        # Internal scores
        "include_internal": data.get("include_internal", False),
        "internal_score": score.get("internal_score", 0),
        "internal_grade": score.get("internal_grade", ""),

        # Sections
        "has_info_card": has_info_card,
        "info_card": info_card_ctx,
        "data_checklist": data_checklist_ctx,
        "has_external_data": has_external,
        "has_pmf": has_pmf,
        "pmf": pmf_ctx,
        "has_deal_memo": bool(deal_memo),
        "deal_memo_content": deal_memo,

        # Dimensions
        "dimensions": dimensions,

        # External data
        **ext_ctx,

        # Charts
        **chart_ctx,
    }


# ────────────────────────────────────────────────
# Rendering engine
# ────────────────────────────────────────────────

def _render_html_from_data(data: dict, style: str = "ib", inline_css: bool = False) -> str:
    """Render a pre-loaded dict (matching the report JSON schema) to HTML string.

    This is the dict-based variant of :func:`_render_html` — useful when the
    JSON has already been assembled in-memory (e.g. from DB records in the web
    API) rather than read from a file.
    """
    from jinja2 import Environment, FileSystemLoader

    if style not in STYLES:
        raise ValueError(f"Unknown style '{style}'. Available: {list(STYLES.keys())}")

    context = prepare_context(data)

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["markdown_to_html"] = markdown_to_html
    env.filters["truncate"] = lambda s, length=255, end="...": (
        s[:length - len(end)] + end if len(s) > length else s
    ) if s else ""

    template = env.get_template("report.html")
    html_content = template.render(**context)

    css_file = STYLES[style]
    if inline_css:
        css_path = TEMPLATE_DIR / css_file
        if css_path.exists():
            css_text = css_path.read_text(encoding="utf-8")
            html_content = html_content.replace(
                '<link rel="stylesheet" href="report.css">',
                f"<style>\n{css_text}\n</style>",
            )
    else:
        html_content = html_content.replace(
            '<link rel="stylesheet" href="report.css">',
            f'<link rel="stylesheet" href="{css_file}">',
        )

    return html_content


def _render_html(json_path: str, style: str = "ib", inline_css: bool = False) -> str:
    """Render JSON analysis data to HTML string."""
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return _render_html_from_data(data, style=style, inline_css=inline_css)


# ────────────────────────────────────────────────
# PDF generation
# ────────────────────────────────────────────────

def generate_pdf(json_path: str, output_path: str, style: str = "ib") -> Path:
    """Generate a PDF report from a JSON analysis file."""
    from weasyprint import HTML

    html_content = _render_html(json_path, style, inline_css=False)

    out = Path(output_path)
    html_doc = HTML(string=html_content, base_url=str(TEMPLATE_DIR))
    html_doc.write_pdf(str(out))

    size_kb = out.stat().st_size / 1024
    print(f"PDF report generated: {out} ({size_kb:.1f} KB, style={style})")
    return out


def generate_html(json_path: str, output_path: str, style: str = "ib") -> Path:
    """Generate a standalone HTML report (fallback when WeasyPrint is unavailable)."""
    html_content = _render_html(json_path, style, inline_css=True)

    out = Path(output_path)
    out.write_text(html_content, encoding="utf-8")

    size_kb = out.stat().st_size / 1024
    print(f"HTML report generated: {out} ({size_kb:.1f} KB, style={style})")
    print("Tip: Open in browser and use Ctrl/Cmd+P to print as PDF.")
    return out


# ────────────────────────────────────────────────
# Dict-based generation (for web API use)
# ────────────────────────────────────────────────

def generate_pdf_bytes_from_data(data: dict, style: str = "ib") -> bytes:
    """Generate a PDF report from a pre-assembled dict and return raw bytes.

    This is the primary entry point for the web API export endpoint.
    Raises ``ImportError`` if WeasyPrint is not available.
    """
    from weasyprint import HTML

    html_content = _render_html_from_data(data, style=style, inline_css=False)
    html_doc = HTML(string=html_content, base_url=str(TEMPLATE_DIR))
    return html_doc.write_pdf()


def generate_html_string_from_data(data: dict, style: str = "ib") -> str:
    """Generate a standalone HTML report string from a pre-assembled dict.

    Used as a fallback when WeasyPrint is not installed.
    """
    return _render_html_from_data(data, style=style, inline_css=True)


# ────────────────────────────────────────────────
# CLI
# ────────────────────────────────────────────────

def _check_weasyprint() -> bool:
    """Check if WeasyPrint and its system dependencies are available."""
    try:
        from weasyprint import HTML  # noqa: F401
        return True
    except (ImportError, OSError):
        return False


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate investment-banking-style report from BP analysis JSON"
    )
    parser.add_argument("json_file", help="Path to the analysis JSON file")
    parser.add_argument("output", help="Output file path (.pdf or .html)")
    parser.add_argument(
        "--style",
        choices=list(STYLES.keys()),
        default="ib",
        help="Visual style: ib (investment banking) or vc (VC memo)",
    )
    parser.add_argument(
        "--html",
        action="store_true",
        help="Force HTML output (no WeasyPrint needed)",
    )

    args = parser.parse_args()

    try:
        output_path = args.output
        force_html = args.html or output_path.endswith(".html")

        if force_html:
            generate_html(args.json_file, output_path, style=args.style)
        elif _check_weasyprint():
            generate_pdf(args.json_file, output_path, style=args.style)
        else:
            # Fallback: WeasyPrint unavailable, generate HTML instead
            if output_path.endswith(".pdf"):
                output_path = output_path[:-4] + ".html"
            print("WeasyPrint not available. Falling back to HTML output.", file=sys.stderr)
            print("To enable PDF: brew install pango && pip install weasyprint", file=sys.stderr)
            print(file=sys.stderr)
            generate_html(args.json_file, output_path, style=args.style)

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error generating report: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
