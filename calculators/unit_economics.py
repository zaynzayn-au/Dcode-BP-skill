#!/usr/bin/env python3
"""单元经济学计算器 -- 根据财务数据计算关键指标并与行业基准对比。

计算 LTV/CAC、Payback Period、Runway、Magic Number、毛利率等，
并给出每个指标的健康度判断（健康/警告/危险）。

Usage:
    # 命令行
    python calculators/unit_economics.py --industry saas --stage series_a \\
        --ltv 36000 --cac 12000 --monthly_revenue 500000 --monthly_burn 800000 \\
        --gross_margin 0.75 --nrr 1.10 --arr 6000000 \\
        --new_arr_quarter 600000 --sales_marketing_spend_quarter 400000

    # 使用 JSON 输入
    python calculators/unit_economics.py --json '{"industry":"saas","stage":"series_a","ltv":36000,"cac":12000}'

    # 模块导入
    from calculators.unit_economics import calculate_unit_economics
    result = calculate_unit_economics(industry="saas", stage="series_a", ltv=36000, cac=12000)
"""

from __future__ import annotations

import argparse
import json
import sys

# ────────────────────────────────────────────────
# 行业基准数据
# ────────────────────────────────────────────────

INDUSTRY_BENCHMARKS: dict[str, dict] = {
    "saas": {
        "ltv_cac": {
            "healthy": 3.0,
            "warning": 2.0,
            "label": "LTV/CAC",
            "healthy_desc": ">3",
            "warning_desc": "2-3",
            "danger_desc": "<2",
        },
        "payback_months": {
            "healthy": 12,
            "warning": 18,
            "label": "Payback Period",
            "healthy_desc": "<12个月",
            "warning_desc": "12-18个月",
            "danger_desc": ">18个月",
        },
        "gross_margin": {
            "healthy": 0.70,
            "warning": 0.60,
            "label": "毛利率",
            "healthy_desc": ">70%",
            "warning_desc": "60%-70%",
            "danger_desc": "<60%",
        },
        "magic_number": {
            "healthy": 0.75,
            "warning": 0.50,
            "label": "Magic Number",
            "healthy_desc": ">0.75",
            "warning_desc": "0.5-0.75",
            "danger_desc": "<0.5",
        },
        "nrr": {
            "healthy": 1.10,
            "warning": 1.00,
            "label": "净收入留存率(NRR)",
            "healthy_desc": ">110%",
            "warning_desc": "100%-110%",
            "danger_desc": "<100%",
        },
    },
    "consumer": {
        "ltv_cac": {
            "healthy": 2.0,
            "warning": 1.5,
            "label": "LTV/CAC",
            "healthy_desc": ">2",
            "warning_desc": "1.5-2",
            "danger_desc": "<1.5",
        },
        "payback_months": {
            "healthy": 3,
            "warning": 6,
            "label": "Payback Period",
            "healthy_desc": "<3个月",
            "warning_desc": "3-6个月",
            "danger_desc": ">6个月",
        },
        "gross_margin": {
            "healthy": 0.40,
            "warning": 0.30,
            "label": "毛利率",
            "healthy_desc": ">40%",
            "warning_desc": "30%-40%",
            "danger_desc": "<30%",
        },
    },
    "hardware": {
        "ltv_cac": {
            "healthy": 2.0,
            "warning": 1.5,
            "label": "LTV/CAC",
            "healthy_desc": ">2",
            "warning_desc": "1.5-2",
            "danger_desc": "<1.5",
        },
        "payback_months": {
            "healthy": 6,
            "warning": 12,
            "label": "Payback Period",
            "healthy_desc": "<6个月",
            "warning_desc": "6-12个月",
            "danger_desc": ">12个月",
        },
        "gross_margin": {
            "healthy": 0.30,
            "warning": 0.20,
            "label": "毛利率",
            "healthy_desc": ">30%",
            "warning_desc": "20%-30%",
            "danger_desc": "<20%",
        },
    },
    "ai": {
        "ltv_cac": {
            "healthy": 3.0,
            "warning": 2.0,
            "label": "LTV/CAC",
            "healthy_desc": ">3",
            "warning_desc": "2-3",
            "danger_desc": "<2",
        },
        "payback_months": {
            "healthy": 12,
            "warning": 18,
            "label": "Payback Period",
            "healthy_desc": "<12个月",
            "warning_desc": "12-18个月",
            "danger_desc": ">18个月",
        },
        "gross_margin": {
            "healthy": 0.60,
            "warning": 0.50,
            "label": "毛利率",
            "healthy_desc": ">60%",
            "warning_desc": "50%-60%",
            "danger_desc": "<50%",
        },
    },
    "biotech": {
        "ltv_cac": {
            "healthy": 3.0,
            "warning": 2.0,
            "label": "LTV/CAC",
            "healthy_desc": ">3",
            "warning_desc": "2-3",
            "danger_desc": "<2",
        },
        "payback_months": {
            "healthy": 24,
            "warning": 36,
            "label": "Payback Period",
            "healthy_desc": "<24个月",
            "warning_desc": "24-36个月",
            "danger_desc": ">36个月",
        },
        "gross_margin": {
            "healthy": 0.70,
            "warning": 0.60,
            "label": "毛利率",
            "healthy_desc": ">70%",
            "warning_desc": "60%-70%",
            "danger_desc": "<60%",
        },
    },
    "fintech": {
        "ltv_cac": {
            "healthy": 3.0,
            "warning": 2.0,
            "label": "LTV/CAC",
            "healthy_desc": ">3",
            "warning_desc": "2-3",
            "danger_desc": "<2",
        },
        "payback_months": {
            "healthy": 6,
            "warning": 12,
            "label": "Payback Period",
            "healthy_desc": "<6个月",
            "warning_desc": "6-12个月",
            "danger_desc": ">12个月",
        },
        "gross_margin": {
            "healthy": 0.50,
            "warning": 0.40,
            "label": "毛利率",
            "healthy_desc": ">50%",
            "warning_desc": "40%-50%",
            "danger_desc": "<40%",
        },
    },
}

# 阶段对应的理想 Runway（月）
STAGE_RUNWAY_BENCHMARKS: dict[str, dict[str, int]] = {
    "angel":    {"healthy": 18, "warning": 12},
    "pre_a":    {"healthy": 18, "warning": 12},
    "series_a": {"healthy": 18, "warning": 12},
    "series_b": {"healthy": 12, "warning": 9},
}

# ────────────────────────────────────────────────
# 行业 / 阶段标准化
# ────────────────────────────────────────────────

_INDUSTRY_ALIASES: dict[str, str] = {
    "消费": "consumer", "硬件": "hardware", "生物医药": "biotech",
    "金融科技": "fintech", "人工智能": "ai", "enterprise": "saas",
}

_STAGE_ALIASES: dict[str, str] = {
    "天使": "angel", "pre-a": "pre_a", "pre_seed": "angel",
    "a": "series_a", "b": "series_b", "series_c": "series_b",
    "c": "series_b", "pre_ipo": "series_b",
}


def _norm_industry(industry: str) -> str:
    ind = industry.strip().lower().replace(" ", "_").replace("-", "_")
    return _INDUSTRY_ALIASES.get(ind, ind)


def _norm_stage(stage: str) -> str:
    s = stage.strip().lower().replace(" ", "_").replace("-", "_")
    if s in STAGE_RUNWAY_BENCHMARKS:
        return s
    return _STAGE_ALIASES.get(s, "series_a")


# ────────────────────────────────────────────────
# 健康度判断
# ────────────────────────────────────────────────

def _assess_higher_is_better(value: float, healthy_thresh: float, warning_thresh: float) -> str:
    """值越大越好的指标（如 LTV/CAC, 毛利率, Magic Number, NRR）。"""
    if value >= healthy_thresh:
        return "healthy"
    elif value >= warning_thresh:
        return "warning"
    else:
        return "danger"


def _assess_lower_is_better(value: float, healthy_thresh: float, warning_thresh: float) -> str:
    """值越小越好的指标（如 Payback Period）。"""
    if value <= healthy_thresh:
        return "healthy"
    elif value <= warning_thresh:
        return "warning"
    else:
        return "danger"


_STATUS_LABELS = {
    "healthy": "健康",
    "warning": "警告",
    "danger": "危险",
}


# ────────────────────────────────────────────────
# 核心计算
# ────────────────────────────────────────────────

def calculate_unit_economics(
    industry: str = "other",
    stage: str = "series_a",
    ltv: float | None = None,
    cac: float | None = None,
    monthly_revenue: float | None = None,
    monthly_burn: float | None = None,
    cash_on_hand: float | None = None,
    gross_margin: float | None = None,
    nrr: float | None = None,
    arr: float | None = None,
    new_arr_quarter: float | None = None,
    sales_marketing_spend_quarter: float | None = None,
) -> dict:
    """计算单元经济学指标并与行业基准对比。

    所有财务输入均为可选。仅计算有足够输入数据的指标。

    Returns:
        dict: 包含 metrics (列表) 和 summary 信息
    """
    norm_ind = _norm_industry(industry)
    norm_stg = _norm_stage(stage)

    benchmarks = INDUSTRY_BENCHMARKS.get(norm_ind, INDUSTRY_BENCHMARKS.get("saas", {}))
    runway_bench = STAGE_RUNWAY_BENCHMARKS.get(norm_stg, {"healthy": 18, "warning": 12})

    metrics: list[dict] = []
    warnings: list[str] = []

    # 1. LTV/CAC
    if ltv is not None and cac is not None and cac > 0:
        ltv_cac = ltv / cac
        bench = benchmarks.get("ltv_cac")
        status = "unknown"
        if bench:
            status = _assess_higher_is_better(ltv_cac, bench["healthy"], bench["warning"])
        metrics.append({
            "name": "LTV/CAC",
            "value": round(ltv_cac, 2),
            "display": f"{ltv_cac:.2f}x",
            "status": status,
            "status_label": _STATUS_LABELS.get(status, status),
            "benchmark": bench.get("healthy_desc", "") if bench else "",
            "note": "",
        })
        if ltv_cac < 1.0:
            warnings.append("LTV/CAC < 1: 每获取一个客户都在亏钱，商业模式不可持续")

    # 2. Payback Period
    if cac is not None and cac > 0 and monthly_revenue is not None and monthly_revenue > 0:
        # 简化版: Payback = CAC / 月均收入贡献
        # 如果有毛利率，用毛利计算
        if gross_margin is not None and gross_margin > 0:
            monthly_contribution = monthly_revenue * gross_margin
        else:
            monthly_contribution = monthly_revenue
        # 假设 monthly_revenue 是总收入，需要客户数来算每客户贡献
        # 这里用 LTV 反推: 如果有 LTV 和 一个假设的客户月数
        # 更直接: payback = CAC / (LTV / 平均客户寿命月数)
        # 简化: 如果有 LTV, payback = CAC / (LTV / 36) 假设3年
        if ltv is not None and ltv > 0:
            monthly_ltv_contribution = ltv / 36.0  # 假设36月客户生命周期
            if gross_margin is not None:
                monthly_ltv_contribution *= gross_margin
            payback = cac / monthly_ltv_contribution if monthly_ltv_contribution > 0 else None
        else:
            payback = None

        if payback is not None and payback > 0:
            bench = benchmarks.get("payback_months")
            status = "unknown"
            if bench:
                status = _assess_lower_is_better(payback, bench["healthy"], bench["warning"])
            metrics.append({
                "name": "Payback Period",
                "value": round(payback, 1),
                "display": f"{payback:.1f} 个月",
                "status": status,
                "status_label": _STATUS_LABELS.get(status, status),
                "benchmark": bench.get("healthy_desc", "") if bench else "",
                "note": "基于36月客户生命周期假设",
            })
    elif ltv is not None and cac is not None and cac > 0 and ltv > 0:
        # 没有 monthly_revenue 但有 LTV, 用简化公式
        # Payback (月) = CAC / (LTV / 36)
        monthly_ltv_rev = ltv / 36.0
        if gross_margin is not None and gross_margin > 0:
            monthly_ltv_rev *= gross_margin
        if monthly_ltv_rev > 0:
            payback = cac / monthly_ltv_rev
            bench = benchmarks.get("payback_months")
            status = "unknown"
            if bench:
                status = _assess_lower_is_better(payback, bench["healthy"], bench["warning"])
            metrics.append({
                "name": "Payback Period",
                "value": round(payback, 1),
                "display": f"{payback:.1f} 个月",
                "status": status,
                "status_label": _STATUS_LABELS.get(status, status),
                "benchmark": bench.get("healthy_desc", "") if bench else "",
                "note": "基于36月客户生命周期假设",
            })

    # 3. Runway
    if monthly_burn is not None and monthly_burn > 0:
        net_burn = monthly_burn
        if monthly_revenue is not None:
            net_burn = monthly_burn - monthly_revenue
        if net_burn > 0 and cash_on_hand is not None and cash_on_hand > 0:
            runway = cash_on_hand / net_burn
            status = _assess_higher_is_better(
                runway, runway_bench["healthy"], runway_bench["warning"]
            )
            metrics.append({
                "name": "Runway",
                "value": round(runway, 1),
                "display": f"{runway:.1f} 个月",
                "status": status,
                "status_label": _STATUS_LABELS.get(status, status),
                "benchmark": f">{runway_bench['healthy']}个月为佳",
                "note": f"月净烧钱: {net_burn:,.0f}",
            })
            if runway < 6:
                warnings.append(f"Runway 仅 {runway:.1f} 个月，融资紧迫")
        elif net_burn <= 0:
            # 公司已经盈利或收支平衡
            metrics.append({
                "name": "Runway",
                "value": -1,
                "display": "正现金流（无限）",
                "status": "healthy",
                "status_label": "健康",
                "benchmark": f">{runway_bench['healthy']}个月为佳",
                "note": "月净烧钱为负（已盈利）",
            })

    # 4. Burn Multiple (净烧钱 / 净新增 ARR)
    if (monthly_burn is not None and monthly_revenue is not None
            and new_arr_quarter is not None and new_arr_quarter > 0):
        quarterly_net_burn = (monthly_burn - monthly_revenue) * 3
        if quarterly_net_burn > 0:
            burn_multiple = quarterly_net_burn / new_arr_quarter
            if burn_multiple < 1.5:
                bm_status = "healthy"
            elif burn_multiple < 3.0:
                bm_status = "warning"
            else:
                bm_status = "danger"
            metrics.append({
                "name": "Burn Multiple",
                "value": round(burn_multiple, 2),
                "display": f"{burn_multiple:.2f}x",
                "status": bm_status,
                "status_label": _STATUS_LABELS.get(bm_status, bm_status),
                "benchmark": "<1.5x 为佳",
                "note": "季度净烧钱 / 季度净新增ARR",
            })

    # 5. Magic Number (SaaS)
    if new_arr_quarter is not None and sales_marketing_spend_quarter is not None:
        if sales_marketing_spend_quarter > 0:
            magic = new_arr_quarter / sales_marketing_spend_quarter
            bench = benchmarks.get("magic_number")
            status = "unknown"
            if bench:
                status = _assess_higher_is_better(magic, bench["healthy"], bench["warning"])
            metrics.append({
                "name": "Magic Number",
                "value": round(magic, 2),
                "display": f"{magic:.2f}",
                "status": status,
                "status_label": _STATUS_LABELS.get(status, status),
                "benchmark": bench.get("healthy_desc", ">0.75") if bench else ">0.75",
                "note": "本季度新增ARR / 上季度销售+市场费用",
            })

    # 6. 毛利率
    if gross_margin is not None:
        bench = benchmarks.get("gross_margin")
        status = "unknown"
        if bench:
            status = _assess_higher_is_better(gross_margin, bench["healthy"], bench["warning"])
        metrics.append({
            "name": "毛利率",
            "value": round(gross_margin, 4),
            "display": f"{gross_margin:.1%}",
            "status": status,
            "status_label": _STATUS_LABELS.get(status, status),
            "benchmark": bench.get("healthy_desc", "") if bench else "",
            "note": "",
        })

    # 7. NRR (SaaS)
    if nrr is not None:
        bench = benchmarks.get("nrr")
        status = "unknown"
        if bench:
            status = _assess_higher_is_better(nrr, bench["healthy"], bench["warning"])
        metrics.append({
            "name": "净收入留存率(NRR)",
            "value": round(nrr, 4),
            "display": f"{nrr:.1%}" if nrr <= 2 else f"{nrr:.1f}%",
            "status": status,
            "status_label": _STATUS_LABELS.get(status, status),
            "benchmark": bench.get("healthy_desc", ">110%") if bench else ">110%",
            "note": "",
        })
        if nrr < 0.80:
            warnings.append("NRR < 80%: 客户大量流失，产品粘性严重不足")

    # 8. ARR 年化增速（如果有 ARR 和季度新增）
    if arr is not None and arr > 0 and new_arr_quarter is not None:
        annualized_new = new_arr_quarter * 4
        arr_growth = annualized_new / arr
        if arr_growth > 1.0:
            ag_status = "healthy"
        elif arr_growth > 0.5:
            ag_status = "warning"
        else:
            ag_status = "danger"
        metrics.append({
            "name": "ARR隐含年增速",
            "value": round(arr_growth, 4),
            "display": f"{arr_growth:.1%}",
            "status": ag_status,
            "status_label": _STATUS_LABELS.get(ag_status, ag_status),
            "benchmark": ">100% (早期)",
            "note": f"基于 ARR={arr:,.0f}, 季度新增={new_arr_quarter:,.0f}",
        })

    # 汇总
    healthy_count = sum(1 for m in metrics if m["status"] == "healthy")
    warning_count = sum(1 for m in metrics if m["status"] == "warning")
    danger_count = sum(1 for m in metrics if m["status"] == "danger")

    if danger_count > 0:
        overall = "danger"
    elif warning_count > healthy_count:
        overall = "warning"
    elif len(metrics) == 0:
        overall = "insufficient_data"
    else:
        overall = "healthy"

    return {
        "industry": norm_ind,
        "stage": norm_stg,
        "metrics": metrics,
        "metrics_count": len(metrics),
        "summary": {
            "overall_health": overall,
            "overall_health_label": {
                "healthy": "整体健康",
                "warning": "需要关注",
                "danger": "存在风险",
                "insufficient_data": "数据不足",
            }.get(overall, overall),
            "healthy_count": healthy_count,
            "warning_count": warning_count,
            "danger_count": danger_count,
        },
        "warnings": warnings,
    }


# ────────────────────────────────────────────────
# CLI
# ────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="计算单元经济学指标并与行业基准对比"
    )
    parser.add_argument("--industry", default="saas", help="行业")
    parser.add_argument("--stage", default="series_a", help="融资阶段")
    parser.add_argument("--ltv", type=float, default=None, help="客户生命周期价值")
    parser.add_argument("--cac", type=float, default=None, help="客户获取成本")
    parser.add_argument("--monthly_revenue", type=float, default=None, help="月收入")
    parser.add_argument("--monthly_burn", type=float, default=None, help="月支出")
    parser.add_argument("--cash_on_hand", type=float, default=None, help="账上现金")
    parser.add_argument("--gross_margin", type=float, default=None, help="毛利率 (0-1)")
    parser.add_argument("--nrr", type=float, default=None, help="净收入留存率 (如 1.10 = 110%)")
    parser.add_argument("--arr", type=float, default=None, help="年度经常性收入")
    parser.add_argument("--new_arr_quarter", type=float, default=None, help="本季度新增ARR")
    parser.add_argument(
        "--sales_marketing_spend_quarter", type=float, default=None,
        help="本季度销售+市场费用",
    )
    parser.add_argument(
        "--json", dest="json_input", default=None,
        help="JSON 格式的输入参数（覆盖其他命令行参数）",
    )
    parser.add_argument("--compact", action="store_true", help="输出紧凑 JSON")
    args = parser.parse_args()

    # 如果提供了 JSON 输入，解析并覆盖
    if args.json_input:
        params = json.loads(args.json_input)
    else:
        params = {
            "industry": args.industry,
            "stage": args.stage,
            "ltv": args.ltv,
            "cac": args.cac,
            "monthly_revenue": args.monthly_revenue,
            "monthly_burn": args.monthly_burn,
            "cash_on_hand": args.cash_on_hand,
            "gross_margin": args.gross_margin,
            "nrr": args.nrr,
            "arr": args.arr,
            "new_arr_quarter": args.new_arr_quarter,
            "sales_marketing_spend_quarter": args.sales_marketing_spend_quarter,
        }
        # 过滤 None 值
        params = {k: v for k, v in params.items() if v is not None}

    result = calculate_unit_economics(**params)

    indent = None if args.compact else 2
    json.dump(result, sys.stdout, ensure_ascii=False, indent=indent)
    if not args.compact:
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
