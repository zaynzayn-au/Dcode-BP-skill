"""BP投资分析 - 确定性计算器模块

提供四个独立的计算器，用于替代 LLM 推理中的确定性计算：
- weight_calculator: 根据融资阶段和行业计算五维权重
- unit_economics: 计算单元经济学指标并对标行业基准
- valuation_calculator: 生成估值敏感性矩阵
- score_aggregator: 聚合五维评级为综合评分和投资建议
"""

from calculators.weight_calculator import calculate_weights
from calculators.unit_economics import calculate_unit_economics
from calculators.valuation_calculator import calculate_valuation
from calculators.score_aggregator import aggregate_scores

__all__ = [
    "calculate_weights",
    "calculate_unit_economics",
    "calculate_valuation",
    "aggregate_scores",
]
