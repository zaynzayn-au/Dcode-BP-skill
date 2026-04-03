#!/usr/bin/env python3
"""综合评分聚合器 -- 根据五维评级和权重计算综合评分与投资建议。

实现一票否决、黄色预警、加权评分和投资决策映射的确定性逻辑。

Usage:
    # 命令行（JSON 输入）
    python calculators/score_aggregator.py --json '{
        "stage": "series_a",
        "industry": "saas",
        "dimensions": {
            "team_founder_fit": {"segment": "中强", "confidence": "high"},
            "product_tech_validated": {"segment": "强", "confidence": "high"},
            "market_timing_validated": {"segment": "中强", "confidence": "medium"},
            "business_pmf_unit_econ": {"segment": "中", "confidence": "medium"},
            "financial_valuation_benchmarked": {"segment": "中", "confidence": "low"}
        }
    }'

    # 模块导入
    from calculators.score_aggregator import aggregate_scores
    result = aggregate_scores(
        dimensions={
            "team_founder_fit": {"segment": "中强", "confidence": "high"},
            ...
        },
        stage="series_a",
        industry="saas",
    )
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# 导入权重计算器
# 支持两种导入方式：模块导入和直接运行
try:
    from calculators.weight_calculator import calculate_weights, DIMENSION_IDS, DIMENSION_NAMES
except ImportError:
    # 直接运行时的 fallback
    _this_dir = Path(__file__).resolve().parent
    sys.path.insert(0, str(_this_dir.parent))
    from calculators.weight_calculator import calculate_weights, DIMENSION_IDS, DIMENSION_NAMES

# ────────────────────────────────────────────────
# 评级 → 数值映射
# ────────────────────────────────────────────────

SEGMENT_TO_SCORE: dict[str, float] = {
    "强": 5.0,
    "中强": 4.0,
    "中": 3.0,
    "中弱": 2.0,
    "弱": 1.0,
}

SCORE_TO_SEGMENT: list[tuple[float, str]] = [
    (4.5, "强"),
    (3.5, "中强"),
    (2.5, "中"),
    (1.5, "中弱"),
    (0.0, "弱"),
]

CONFIDENCE_LEVELS = {"high": 3, "medium": 2, "low": 1}


# ────────────────────────────────────────────────
# 核心计算
# ────────────────────────────────────────────────

def _score_to_segment(score: float) -> str:
    """将数值分数映射到分段评级。"""
    for threshold, label in SCORE_TO_SEGMENT:
        if score >= threshold:
            return label
    return "弱"


def _decide_investment(
    overall_segment: str,
    overall_confidence: str,
    veto_triggered: bool,
) -> tuple[str, str]:
    """根据综合评级和置信度输出投资建议。

    Returns:
        (decision_code, decision_label) 元组
    """
    if veto_triggered or overall_segment in ("弱", "中弱"):
        return "pass", "不建议跟进 (Pass)"

    if overall_segment in ("强", "中强") and overall_confidence == "high":
        return "deep_dd", "深入尽调 (Deep DD)"

    if overall_segment == "中强" and overall_confidence == "medium":
        return "meet_founder", "约见创始人 (Meet Founder)"

    if overall_segment == "中强" and overall_confidence == "low":
        return "meet_founder", "约见创始人 (Meet Founder)"

    if overall_segment == "中":
        return "hold", "持续关注 (Hold)"

    # 其他回退
    return "hold", "持续关注 (Hold)"


def aggregate_scores(
    dimensions: dict[str, dict],
    stage: str = "series_a",
    industry: str = "other",
) -> dict:
    """根据五维评级 + 权重计算综合评分和投资建议。

    Args:
        dimensions: 字典，key 为 dimension_id，value 为
            {"segment": "强/中强/中/中弱/弱", "confidence": "high/medium/low"}
        stage: 融资阶段
        industry: 行业

    Returns:
        dict: 综合评分、投资建议、一票否决、黄色预警等
    """
    # 1. 获取权重
    weights_result = calculate_weights(stage, industry)
    weights_map = weights_result["weights_map"]

    # 2. 解析各维度评级
    dim_details: list[dict] = []
    veto_triggered = False
    veto_dimensions: list[str] = []
    yellow_warnings: list[str] = []
    confidence_scores: list[int] = []

    for dim_id in DIMENSION_IDS:
        dim_data = dimensions.get(dim_id, {})
        segment = dim_data.get("segment", "中")
        confidence = dim_data.get("confidence", "medium")

        score = SEGMENT_TO_SCORE.get(segment, 3.0)
        weight = weights_map.get(dim_id, 0.2)
        conf_score = CONFIDENCE_LEVELS.get(confidence, 2)
        confidence_scores.append(conf_score)

        # 一票否决检查
        if segment == "弱":
            veto_triggered = True
            veto_dimensions.append(DIMENSION_NAMES.get(dim_id, dim_id))

        # 黄色预警检查
        if segment == "中弱" and confidence == "low":
            yellow_warnings.append(
                f"{DIMENSION_NAMES.get(dim_id, dim_id)}: 评级为\"中弱\"且置信度为\"低\"，需重点关注"
            )

        dim_details.append({
            "dimension_id": dim_id,
            "dimension_name": DIMENSION_NAMES.get(dim_id, dim_id),
            "segment": segment,
            "score": score,
            "weight": round(weight, 4),
            "weighted_score": round(score * weight, 4),
            "confidence": confidence,
            "confidence_score": conf_score,
        })

    # 3. 计算加权综合分
    weighted_sum = sum(d["weighted_score"] for d in dim_details)
    weighted_sum = round(weighted_sum, 4)

    # 4. 映射综合评级
    raw_segment = _score_to_segment(weighted_sum)

    # 5. 一票否决: 综合上限为"中弱"
    if veto_triggered:
        if SEGMENT_TO_SCORE.get(raw_segment, 3) > SEGMENT_TO_SCORE["中弱"]:
            overall_segment = "中弱"
            veto_capped = True
        else:
            overall_segment = raw_segment
            veto_capped = True
    else:
        overall_segment = raw_segment
        veto_capped = False

    # 6. 计算综合置信度
    avg_confidence = sum(confidence_scores) / len(confidence_scores) if confidence_scores else 2
    if avg_confidence >= 2.5:
        overall_confidence = "high"
    elif avg_confidence >= 1.5:
        overall_confidence = "medium"
    else:
        overall_confidence = "low"

    # 7. 投资建议
    decision_code, decision_label = _decide_investment(
        overall_segment, overall_confidence, veto_triggered
    )

    return {
        "stage": weights_result["stage"],
        "industry": weights_result["industry"],
        "dimensions": dim_details,
        "weighted_score": weighted_sum,
        "raw_segment": raw_segment,
        "overall_segment": overall_segment,
        "overall_confidence": overall_confidence,
        "veto_triggered": veto_triggered,
        "veto_capped": veto_capped,
        "veto_dimensions": veto_dimensions,
        "yellow_warnings": yellow_warnings,
        "decision": decision_code,
        "decision_label": decision_label,
        "weights_used": weights_map,
        "score_mapping": {
            "强": ">=4.5",
            "中强": ">=3.5",
            "中": ">=2.5",
            "中弱": ">=1.5",
            "弱": "<1.5",
        },
    }


# ────────────────────────────────────────────────
# CLI
# ────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="根据五维评级和权重计算综合评分与投资建议"
    )
    parser.add_argument(
        "--json", dest="json_input", required=True,
        help="JSON 格式的输入，包含 dimensions, stage, industry",
    )
    parser.add_argument("--compact", action="store_true", help="输出紧凑 JSON")
    args = parser.parse_args()

    params = json.loads(args.json_input)

    dimensions = params.get("dimensions", {})
    stage = params.get("stage", "series_a")
    industry = params.get("industry", "other")

    result = aggregate_scores(dimensions, stage, industry)

    indent = None if args.compact else 2
    json.dump(result, sys.stdout, ensure_ascii=False, indent=indent)
    if not args.compact:
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
