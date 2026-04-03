# Dcode BP Analysis Skill

<p align="center">
  <strong>
    <a href="#english">English</a> | <a href="#中文">中文</a>
  </strong>
</p>

---

<a id="english"></a>

## English

### What is this?

A **Claude Code Skill** for analyzing startup business plans (BP) from a first-principles VC perspective. It executes a structured four-phase investment analysis pipeline and generates a professional PDF report.

Built by an investment team that has reviewed 10,000+ BPs across multiple economic cycles.

### Features

- **Four-Phase Analysis Pipeline**
  - Phase 0: Structured data extraction & classification
  - Phase 1: 2-minute info card for quick screening
  - Phase 2: Five-dimension deep analysis (Team, Product, Market, Business Model, Financials)
  - Synthesis: Weighted scoring with veto rules & investment decision

- **Deterministic Calculators** (pure Python, no dependencies)
  - `weight_calculator.py` — Stage & industry adaptive dimension weights
  - `unit_economics.py` — LTV/CAC, payback period, magic number vs. benchmarks
  - `valuation_calculator.py` — Sensitivity matrix with PS/PE multiples
  - `score_aggregator.py` — Five dimensions → overall rating + investment decision

- **PDF Report Engine**
  - Investment-banking style PDF output
  - 6 SVG charts (radar, PMF spectrum, gauge, competition map, value chain, weight donut)
  - 10 modular HTML template components

- **Knowledge Base**
  - Founder-Market Fit model (5 sub-dimensions)
  - PMF spectrum (5 levels) + pseudo-PMF detection (6 types)
  - Industry benchmarks (SaaS, Consumer, Hardware, AI, Fintech)
  - Stage-adaptive scoring weights + veto rules

### Installation

Double-click the `.skill` file, or in Claude Code:

```
/install-skill Dcode-BP-skill.skill
```

### Usage

Send a BP (PDF or text) to Claude and the skill triggers automatically. Or invoke manually:

```
/analyze [attach your BP file]
```

### Output

1. **Markdown Report** — Info card + five-dimension analysis + scoring table + investment recommendation
2. **JSON Data File** — Structured analysis result (`/tmp/bp_analysis_{company}.json`)
3. **PDF Report** — Professional investment-banking style report

### Prerequisites for PDF Generation

```bash
pip install jinja2 weasyprint markupsafe
# macOS also needs:
brew install pango
```

### Directory Structure

```
Dcode-BP-skill/
├── SKILL.md                    # Main skill instructions
├── calculators/                # Deterministic calculators (stdlib only)
│   ├── weight_calculator.py
│   ├── unit_economics.py
│   ├── valuation_calculator.py
│   └── score_aggregator.py
├── references/                 # Analysis knowledge base
│   ├── founder-fit-model.md
│   ├── pmf-framework.md
│   ├── industry-benchmarks.md
│   └── scoring-weights.md
└── report/                     # PDF report engine
    ├── generate_report.py
    ├── charts.py
    ├── schema.json
    └── templates/
        ├── report.html
        ├── report.css
        └── components/         # 10 modular templates
```

### Investment Decision Framework

| Decision | Condition | Meaning |
|----------|-----------|---------|
| **Deep DD** | Overall Strong/Mod-Strong + High confidence | Worth full due diligence |
| **Meet Founder** | Overall Mod-Strong + Medium confidence | Worth a founder meeting |
| **Hold** | Overall Moderate | Monitor, wait for more signals |
| **Pass** | Overall Mod-Weak/Weak, or veto triggered | Do not invest |

### License

MIT

---

<a id="中文"></a>

## 中文

### 这是什么？

一个 **Claude Code Skill**，用于从一级市场 VC 视角分析创业公司商业计划书（BP）。执行结构化的四阶段投资分析流程，生成专业的投行风格 PDF 报告。

基于累计审阅 10,000+ 份 BP、经历多个完整经济周期的投资团队经验构建。

### 核心能力

- **四阶段分析流程**
  - Phase 0：结构化信息提取与分类
  - Phase 1：2 分钟信息压缩卡（快速筛选）
  - Phase 2：五维深度分析（团队、产品、市场、商业模式、财务）
  - 综合评分：加权评分 + 一票否决 + 投资决策

- **确定性计算器**（纯 Python 标准库，无需安装依赖）
  - `weight_calculator.py` — 阶段 x 行业自适应维度权重
  - `unit_economics.py` — LTV/CAC、回本周期、Magic Number 对标行业基准
  - `valuation_calculator.py` — 估值敏感性矩阵（PS/PE 倍数）
  - `score_aggregator.py` — 五维评级 → 综合评分 + 投资建议

- **PDF 报告引擎**
  - 投行风格 PDF 输出
  - 6 种 SVG 图表（雷达图、PMF 光谱、仪表盘、竞争格局图、产业链图、权重环形图）
  - 10 个模块化 HTML 模板组件

- **分析知识库**
  - Founder-Market Fit 模型（5 个子维度）
  - PMF 光谱（5 级）+ 伪 PMF 识别（6 种类型）
  - 行业基准数据（SaaS、消费、硬件、AI、金融科技）
  - 阶段自适应评分权重 + 一票否决规则

### 安装

双击 `.skill` 文件，或在 Claude Code 中：

```
/install-skill Dcode-BP-skill.skill
```

### 使用方法

发送 BP（PDF 或文字）给 Claude，skill 会自动触发。也可以手动调用：

```
/analyze [附上你的 BP 文件]
```

### 输出内容

1. **Markdown 报告** — 信息压缩卡 + 五维深度分析 + 评分表 + 投资建议
2. **JSON 数据文件** — 结构化分析结果（`/tmp/bp_analysis_{公司名}.json`）
3. **PDF 报告** — 专业投行风格报告

### PDF 生成前置依赖

```bash
pip install jinja2 weasyprint markupsafe
# macOS 还需要：
brew install pango
```

### 目录结构

```
Dcode-BP-skill/
├── SKILL.md                    # 主指令文件
├── calculators/                # 确定性计算器（纯标准库）
│   ├── weight_calculator.py    # 阶段×行业自适应权重
│   ├── unit_economics.py       # 单元经济学计算
│   ├── valuation_calculator.py # 估值敏感性矩阵
│   └── score_aggregator.py     # 综合评分聚合
├── references/                 # 分析知识库
│   ├── founder-fit-model.md    # Founder Fit 五维子模型
│   ├── pmf-framework.md        # PMF 光谱 + 伪PMF识别
│   ├── industry-benchmarks.md  # 行业基准数据
│   └── scoring-weights.md      # 权重表 + 否决规则
└── report/                     # PDF 报告引擎
    ├── generate_report.py      # JSON → PDF
    ├── charts.py               # 6 种 SVG 图表
    ├── schema.json             # JSON Schema
    └── templates/              # HTML 模板
```

### 投资决策框架

| 决策 | 条件 | 含义 |
|------|------|------|
| **Deep DD** | 综合强/中强 + 高置信度 | 值得深入尽调 |
| **Meet Founder** | 综合中强 + 中置信度 | 值得约见创始人 |
| **Hold** | 综合中 | 持续关注，等待更多信号 |
| **Pass** | 综合中弱/弱，或触发一票否决 | 不推荐投资 |

### 五维评估体系

| 维度 | 天使轮权重 | A 轮权重 | B 轮+权重 |
|------|-----------|---------|----------|
| 团队与 Founder Fit | 40% | 25% | 15% |
| 产品与技术 | 20% | 25% | 15% |
| 市场与时机 | 25% | 20% | 15% |
| 商业模式与 PMF | 10% | 20% | 30% |
| 财务与估值 | 5% | 10% | 25% |

### 许可证

MIT
