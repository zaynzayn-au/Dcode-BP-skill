#!/usr/bin/env python3
"""估值计算器 -- 生成估值敏感性矩阵和行业对标分析。

根据当前/预测收入、行业和融资信息，输出估值范围矩阵、隐含 PS 倍数、
稀释比例等确定性计算结果。

Usage:
    # 命令行
    python calculators/valuation_calculator.py \\
        --current_revenue 5000000 --next_year_revenue 12000000 \\
        --industry saas --funding_ask 20000000 --post_money_valuation 100000000

    # JSON 输入
    python calculators/valuation_calculator.py --json '{"current_revenue":5000000,"industry":"saas"}'

    # 模块导入
    from calculators.valuation_calculator import calculate_valuation
    result = calculate_valuation(current_revenue=5000000, industry="saas")
"""

from __future__ import annotations

import argparse
import json
import sys

# ────────────────────────────────────────────────
# 行业 PS 倍数参考区间
# ────────────────────────────────────────────────

INDUSTRY_PS_RANGES: dict[str, dict] = {
    "saas": {
        "label": "SaaS",
        "metric": "ARR",
        "conservative": 10,
        "moderate": 20,
        "optimistic": 30,
        "note": "10-30x ARR，高增长可达 40x+",
    },
    "consumer": {
        "label": "消费",
        "metric": "Revenue",
        "conservative": 2,
        "moderate": 3.5,
        "optimistic": 5,
        "note": "2-5x Revenue，品牌溢价可更高",
    },
    "ai": {
        "label": "AI",
        "metric": "Revenue",
        "conservative": 15,
        "moderate": 25,
        "optimistic": 40,
        "note": "15-40x Revenue，技术壁垒高可达 50x+",
    },
    "hardware": {
        "label": "硬件",
        "metric": "Revenue",
        "conservative": 3,
        "moderate": 5,
        "optimistic": 8,
        "note": "3-8x Revenue，毛利率是关键变量",
    },
    "biotech": {
        "label": "生物医药",
        "metric": "Pipeline",
        "conservative": 5,
        "moderate": 15,
        "optimistic": 30,
        "note": "根据管线阶段估值差异极大，临床II期后显著提升",
    },
    "fintech": {
        "label": "金融科技",
        "metric": "Revenue",
        "conservative": 5,
        "moderate": 10,
        "optimistic": 15,
        "note": "5-15x Revenue，合规牌照是溢价因素",
    },
}

# 行业别名
_INDUSTRY_ALIASES: dict[str, str] = {
    "消费": "consumer", "硬件": "hardware", "生物医药": "biotech",
    "金融科技": "fintech", "人工智能": "ai", "enterprise": "saas",
}


def _norm_industry(industry: str) -> str:
    ind = industry.strip().lower().replace(" ", "_").replace("-", "_")
    return _INDUSTRY_ALIASES.get(ind, ind)


def _fmt_cny(value: float) -> str:
    """格式化为人民币/美元可读字符串。"""
    if abs(value) >= 1e8:
        return f"{value / 1e8:.2f} 亿"
    elif abs(value) >= 1e4:
        return f"{value / 1e4:.1f} 万"
    else:
        return f"{value:,.0f}"


# ────────────────────────────────────────────────
# 核心计算
# ────────────────────────────────────────────────

def calculate_valuation(
    current_revenue: float | None = None,
    next_year_revenue: float | None = None,
    industry: str = "other",
    funding_ask: float | None = None,
    post_money_valuation: float | None = None,
    pre_money_valuation: float | None = None,
) -> dict:
    """生成估值敏感性矩阵和对标分析。

    Args:
        current_revenue: 当前年收入
        next_year_revenue: 下一年预测收入（可选）
        industry: 行业
        funding_ask: 融资金额（可选）
        post_money_valuation: 投后估值（可选）
        pre_money_valuation: 投前估值（可选，如不提供则从 post_money - funding_ask 计算）

    Returns:
        dict: 包含敏感性矩阵、隐含倍数、稀释比例等
    """
    norm_ind = _norm_industry(industry)
    ps_range = INDUSTRY_PS_RANGES.get(norm_ind, INDUSTRY_PS_RANGES.get("saas", {}))

    result: dict = {
        "industry": norm_ind,
        "industry_ps_reference": ps_range,
    }

    # 收入行
    revenue_scenarios: list[dict] = []
    if current_revenue is not None and current_revenue > 0:
        revenue_scenarios.append({
            "label": "当前年收入",
            "value": current_revenue,
            "display": _fmt_cny(current_revenue),
        })
    if next_year_revenue is not None and next_year_revenue > 0:
        revenue_scenarios.append({
            "label": "下一年预测收入",
            "value": next_year_revenue,
            "display": _fmt_cny(next_year_revenue),
        })

    # 如果有当前收入但没有下一年，自动生成一个 2x 增长假设
    if current_revenue and not next_year_revenue:
        est_next = current_revenue * 2
        revenue_scenarios.append({
            "label": "下一年预测收入 (假设2x增长)",
            "value": est_next,
            "display": _fmt_cny(est_next),
        })

    # PS 倍数列
    multiples = [
        {"label": "保守", "suffix": "x", "value": ps_range.get("conservative", 5)},
        {"label": "中性", "suffix": "x", "value": ps_range.get("moderate", 10)},
        {"label": "乐观", "suffix": "x", "value": ps_range.get("optimistic", 20)},
    ]

    # 生成敏感性矩阵
    sensitivity_matrix: list[dict] = []
    for rev_scenario in revenue_scenarios:
        row = {
            "revenue_label": rev_scenario["label"],
            "revenue_value": rev_scenario["value"],
            "revenue_display": rev_scenario["display"],
            "valuations": [],
        }
        for mult in multiples:
            val = rev_scenario["value"] * mult["value"]
            row["valuations"].append({
                "multiple_label": f"{mult['label']} ({mult['value']}{mult['suffix']})",
                "multiple_value": mult["value"],
                "valuation": val,
                "valuation_display": _fmt_cny(val),
            })
        sensitivity_matrix.append(row)

    result["sensitivity_matrix"] = sensitivity_matrix
    result["multiples_used"] = [
        {"label": m["label"], "value": m["value"]} for m in multiples
    ]

    # 隐含 PS 倍数（如果有投后估值）
    implied_analysis: dict = {}
    if post_money_valuation is not None and post_money_valuation > 0:
        implied_analysis["post_money_valuation"] = post_money_valuation
        implied_analysis["post_money_display"] = _fmt_cny(post_money_valuation)

        if current_revenue and current_revenue > 0:
            implied_ps = post_money_valuation / current_revenue
            implied_analysis["implied_ps_current"] = round(implied_ps, 2)
            implied_analysis["implied_ps_current_display"] = f"{implied_ps:.1f}x"

            # 与行业对标
            cons = ps_range.get("conservative", 5)
            opt = ps_range.get("optimistic", 20)
            if implied_ps < cons:
                implied_analysis["vs_industry"] = "低于行业保守水平"
                implied_analysis["vs_industry_status"] = "undervalued"
            elif implied_ps <= opt:
                implied_analysis["vs_industry"] = "在行业合理区间内"
                implied_analysis["vs_industry_status"] = "fair"
            else:
                implied_analysis["vs_industry"] = "高于行业乐观水平"
                implied_analysis["vs_industry_status"] = "overvalued"
                premium_pct = (implied_ps - opt) / opt * 100
                implied_analysis["premium_over_optimistic"] = f"{premium_pct:.0f}%"

        if next_year_revenue and next_year_revenue > 0:
            fwd_ps = post_money_valuation / next_year_revenue
            implied_analysis["implied_ps_forward"] = round(fwd_ps, 2)
            implied_analysis["implied_ps_forward_display"] = f"{fwd_ps:.1f}x"

    result["implied_analysis"] = implied_analysis

    # 稀释分析
    dilution_analysis: dict = {}
    if funding_ask is not None and funding_ask > 0:
        dilution_analysis["funding_ask"] = funding_ask
        dilution_analysis["funding_ask_display"] = _fmt_cny(funding_ask)

        if post_money_valuation and post_money_valuation > 0:
            dilution = funding_ask / post_money_valuation
            dilution_analysis["dilution_pct"] = round(dilution * 100, 2)
            dilution_analysis["dilution_display"] = f"{dilution:.1%}"

            pre_money = post_money_valuation - funding_ask
            dilution_analysis["pre_money_valuation"] = pre_money
            dilution_analysis["pre_money_display"] = _fmt_cny(pre_money)

            # 稀释健康度判断
            if dilution <= 0.15:
                dilution_analysis["dilution_assessment"] = "稀释比例合理 (<=15%)"
                dilution_analysis["dilution_status"] = "healthy"
            elif dilution <= 0.25:
                dilution_analysis["dilution_assessment"] = "稀释比例偏高但可接受 (15%-25%)"
                dilution_analysis["dilution_status"] = "warning"
            else:
                dilution_analysis["dilution_assessment"] = "稀释比例过高 (>25%)"
                dilution_analysis["dilution_status"] = "danger"

        elif pre_money_valuation and pre_money_valuation > 0:
            post_calc = pre_money_valuation + funding_ask
            dilution = funding_ask / post_calc
            dilution_analysis["dilution_pct"] = round(dilution * 100, 2)
            dilution_analysis["dilution_display"] = f"{dilution:.1%}"
            dilution_analysis["post_money_valuation_calc"] = post_calc
            dilution_analysis["post_money_display_calc"] = _fmt_cny(post_calc)
            dilution_analysis["pre_money_valuation"] = pre_money_valuation
            dilution_analysis["pre_money_display"] = _fmt_cny(pre_money_valuation)

    result["dilution_analysis"] = dilution_analysis

    # 增长隐含分析（当前 -> 下一年需要几倍增长来合理化估值）
    growth_analysis: dict = {}
    if (current_revenue and current_revenue > 0
            and post_money_valuation and post_money_valuation > 0):
        mod_ps = ps_range.get("moderate", 10)
        # 要用中性倍数合理化当前估值，需要的收入 = post_money / moderate_ps
        required_revenue = post_money_valuation / mod_ps
        implied_growth_needed = required_revenue / current_revenue
        growth_analysis["required_revenue_for_fair_value"] = required_revenue
        growth_analysis["required_revenue_display"] = _fmt_cny(required_revenue)
        growth_analysis["implied_growth_multiple"] = round(implied_growth_needed, 2)
        growth_analysis["note"] = (
            f"以中性 {mod_ps}x 倍数计算，当前估值隐含收入需达到 "
            f"{_fmt_cny(required_revenue)}（当前的 {implied_growth_needed:.1f} 倍）"
        )

    result["growth_analysis"] = growth_analysis

    return result


# ────────────────────────────────────────────────
# CLI
# ────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="生成估值敏感性矩阵和行业对标分析"
    )
    parser.add_argument("--current_revenue", type=float, default=None, help="当前年收入")
    parser.add_argument("--next_year_revenue", type=float, default=None, help="下一年预测收入")
    parser.add_argument("--industry", default="saas", help="行业")
    parser.add_argument("--funding_ask", type=float, default=None, help="融资金额")
    parser.add_argument("--post_money_valuation", type=float, default=None, help="投后估值")
    parser.add_argument("--pre_money_valuation", type=float, default=None, help="投前估值")
    parser.add_argument(
        "--json", dest="json_input", default=None,
        help="JSON 格式的输入参数（覆盖其他命令行参数）",
    )
    parser.add_argument("--compact", action="store_true", help="输出紧凑 JSON")
    args = parser.parse_args()

    if args.json_input:
        params = json.loads(args.json_input)
    else:
        params = {
            "current_revenue": args.current_revenue,
            "next_year_revenue": args.next_year_revenue,
            "industry": args.industry,
            "funding_ask": args.funding_ask,
            "post_money_valuation": args.post_money_valuation,
            "pre_money_valuation": args.pre_money_valuation,
        }
        params = {k: v for k, v in params.items() if v is not None}

    result = calculate_valuation(**params)

    indent = None if args.compact else 2
    json.dump(result, sys.stdout, ensure_ascii=False, indent=indent)
    if not args.compact:
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
