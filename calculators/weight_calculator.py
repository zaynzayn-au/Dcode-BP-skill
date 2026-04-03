#!/usr/bin/env python3
"""权重计算器 -- 根据融资阶段和行业自动计算五维分析权重。

输出五个维度的权重（归一化到和 = 1.0），用于替代 LLM 的权重推理。

Usage:
    # 命令行
    python calculators/weight_calculator.py --stage series_a --industry saas
    python calculators/weight_calculator.py --stage angel --industry ai --compact

    # 模块导入
    from calculators.weight_calculator import calculate_weights
    result = calculate_weights("series_a", "saas")
"""

from __future__ import annotations

import argparse
import json
import sys

# ────────────────────────────────────────────────
# 维度 ID 与显示名称
# ────────────────────────────────────────────────

DIMENSION_IDS = [
    "team_founder_fit",
    "product_tech_validated",
    "market_timing_validated",
    "business_pmf_unit_econ",
    "financial_valuation_benchmarked",
]

DIMENSION_NAMES = {
    "team_founder_fit": "团队与Founder Fit",
    "product_tech_validated": "产品与技术",
    "market_timing_validated": "市场与时机",
    "business_pmf_unit_econ": "商业模式与PMF",
    "financial_valuation_benchmarked": "财务与估值",
}

# 维度简称（用于行业调整因子的 key）
_DIM_SHORT = {
    "team_founder_fit": "team",
    "product_tech_validated": "product",
    "market_timing_validated": "market",
    "business_pmf_unit_econ": "business",
    "financial_valuation_benchmarked": "financial",
}

# ────────────────────────────────────────────────
# 基础权重表（按阶段）
# ────────────────────────────────────────────────
# 顺序：team, product, market, business, financial

STAGE_BASE_WEIGHTS: dict[str, list[float]] = {
    "angel":    [0.40, 0.20, 0.25, 0.10, 0.05],
    "pre_a":    [0.25, 0.25, 0.20, 0.20, 0.10],
    "series_a": [0.25, 0.25, 0.20, 0.20, 0.10],
    "series_b": [0.15, 0.15, 0.15, 0.30, 0.25],
}

# 阶段别名映射
_STAGE_ALIASES: dict[str, str] = {
    "天使": "angel",
    "pre-a": "pre_a",
    "pre_seed": "angel",
    "a": "series_a",
    "b": "series_b",
    "series_c": "series_b",
    "c": "series_b",
    "pre_ipo": "series_b",
}

# ────────────────────────────────────────────────
# 行业调整因子（百分点偏移）
# ────────────────────────────────────────────────
# 格式: {short_key: 偏移百分点}，如 +0.10 = +10%

INDUSTRY_ADJUSTMENTS: dict[str, dict[str, float]] = {
    "ai": {
        "product":  +0.10,
        "team":     +0.05,
        "business": -0.10,
        "financial": -0.05,
    },
    "hardware": {
        "product": +0.10,
        "market":  -0.05,
        "financial": -0.05,
    },
    "biotech": {
        "product":  +0.15,
        "business": -0.10,
        "team":     -0.05,
    },
    "saas": {
        "product": +0.05,
        "market":  -0.05,
    },
    "fintech": {
        "business": +0.05,
        "market":   -0.05,
    },
}

# 行业别名
_INDUSTRY_ALIASES: dict[str, str] = {
    "消费": "consumer",
    "硬件": "hardware",
    "生物医药": "biotech",
    "金融科技": "fintech",
    "人工智能": "ai",
    "enterprise": "saas",
}


# ────────────────────────────────────────────────
# 核心计算
# ────────────────────────────────────────────────

def _normalize_stage(stage: str) -> str:
    """将阶段字符串统一到 STAGE_BASE_WEIGHTS 的 key。"""
    s = stage.strip().lower().replace(" ", "_").replace("-", "_")
    if s in STAGE_BASE_WEIGHTS:
        return s
    if s in _STAGE_ALIASES:
        return _STAGE_ALIASES[s]
    # 默认回退到 series_a（最常见的分析阶段）
    return "series_a"


def _normalize_industry(industry: str) -> str:
    """将行业字符串统一到 INDUSTRY_ADJUSTMENTS 的 key。"""
    ind = industry.strip().lower().replace(" ", "_").replace("-", "_")
    if ind in INDUSTRY_ADJUSTMENTS or ind in ("consumer", "other"):
        return ind
    if ind in _INDUSTRY_ALIASES:
        return _INDUSTRY_ALIASES[ind]
    return "other"


def _normalize_weights(weights: list[float]) -> list[float]:
    """确保权重非负并归一化到和 = 1.0。"""
    # 先把负值截断到 0.01（保留最小权重）
    clamped = [max(w, 0.01) for w in weights]
    total = sum(clamped)
    if total == 0:
        n = len(clamped)
        return [1.0 / n] * n
    return [w / total for w in clamped]


def calculate_weights(
    stage: str,
    industry: str,
) -> dict:
    """计算五个维度的权重。

    Args:
        stage: 融资阶段 (angel / pre_a / series_a / series_b)
        industry: 行业 (saas / consumer / hardware / biotech / ai / fintech / other)

    Returns:
        dict: 包含 weights (列表), weights_map (字典), 以及元信息
    """
    norm_stage = _normalize_stage(stage)
    norm_industry = _normalize_industry(industry)

    # 1. 获取基础权重
    base = list(STAGE_BASE_WEIGHTS[norm_stage])

    # 2. 应用行业调整因子
    adjustments = INDUSTRY_ADJUSTMENTS.get(norm_industry, {})
    adjusted = list(base)
    for i, dim_id in enumerate(DIMENSION_IDS):
        short = _DIM_SHORT[dim_id]
        if short in adjustments:
            adjusted[i] += adjustments[short]

    # 3. 归一化
    final = _normalize_weights(adjusted)

    # 4. 构建输出
    weights_detail = []
    for i, dim_id in enumerate(DIMENSION_IDS):
        weights_detail.append({
            "dimension_id": dim_id,
            "dimension_name": DIMENSION_NAMES[dim_id],
            "base_weight": round(base[i], 4),
            "adjustment": round(adjusted[i] - base[i], 4),
            "final_weight": round(final[i], 4),
        })

    weights_map = {
        dim_id: round(final[i], 4)
        for i, dim_id in enumerate(DIMENSION_IDS)
    }

    return {
        "stage": norm_stage,
        "industry": norm_industry,
        "weights": [round(w, 4) for w in final],
        "weights_map": weights_map,
        "weights_detail": weights_detail,
        "sum_check": round(sum(final), 4),
    }


# ────────────────────────────────────────────────
# CLI
# ────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="根据融资阶段和行业计算五维分析权重"
    )
    parser.add_argument(
        "--stage", required=True,
        help="融资阶段: angel / pre_a / series_a / series_b",
    )
    parser.add_argument(
        "--industry", required=True,
        help="行业: saas / consumer / hardware / biotech / ai / fintech / other",
    )
    parser.add_argument(
        "--compact", action="store_true",
        help="输出紧凑 JSON（默认 pretty-print）",
    )
    args = parser.parse_args()

    result = calculate_weights(args.stage, args.industry)

    indent = None if args.compact else 2
    json.dump(result, sys.stdout, ensure_ascii=False, indent=indent)
    if not args.compact:
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
