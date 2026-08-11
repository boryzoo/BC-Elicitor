# BC-Elicitor (双专家对谈思维链提取工具箱)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)

[**English Documentation**](README.md)

**BC-Elicitor** 是一款专为大模型 SFT（监督微调）和 DPO（直接偏好优化）数据集工程设计的 Python 开源包。它基于 **BC 范式（双专家对谈对齐方法论）**，旨在从高智商专家的口语对谈语音/文本中，提炼出高清晰度、自包含的 **思维链（CoT）** 训练样本。

---

## 🔬 研究与真实使用

BC-Elicitor 是 **BC Protocol** 的开源工程实现；该方法通过结构化双专家对谈，采集并整理可用于模型后训练的专家推理。

- **论文：** [BC Protocol: Structured Dual-Expert Dialogue for Eliciting High-Quality Chain-of-Thought Post-Training Data](https://arxiv.org/abs/2605.25549)
- **数据集：** [CQA: Creative Quality Alignment](https://huggingface.co/datasets/BreadStudio/cqa-creative-writing-expert-cot-preview) —— 基于真实专家对谈整理的公开预览；截至 2026 年 8 月 10 日，Hugging Face 显示过去一个月下载量超过 350 次。

---

## 🌟 核心功能

1. **工业级语音转文字 (STT)**：集成 ModelScope FunASR（搭载 `paraformer-zh`、`fsmn-vad`、`ct-punc` 和 `cam++` 声纹聚类），支持 macOS Apple Silicon（`mps`）硬件加速，并具备自动平稳降级至 `cpu` 运行的保护机制。
2. **基于时间窗口的话题粗拆 (Coarse Split)**：将漫长的转写对话按逻辑时间窗口进行聚合，通过大语言模型自动提取初步的話题大纲，并直接生成与行号、时间戳精密绑定的 CoT 骨架文件。
3. **LLM 辅助的认知边界精拆 (Fine Split)**：遵循“一观点一 CoT”的核心原则，利用 LLM 对粗拆摘要进行深度扫描，精准识别多论点混合块，自动执行原子级文件切分、对话片段提取、元数据重算与父级文档归档。
4. **上下文关联的前情概要生成 (Preamble)**：根据 CoT 所在的行号区间，提取转写全文中向上 300 行的会话上下文，调用 LLM 依据严密规避元数据泄漏的编写准则，重写并补齐第三人称、百科词条风范的“前情概要”，保证每个训练样本的完美自包含。
5. **LLaMA-Factory 训练格式导出 (Export)**：一键将所有经过精修的 CoT Markdown 文档转化为符合 LLaMA-Factory 标准的 system/user/assistant 消息 JSONL 格式，并支持主数据集（以摘要为目标）与备用数据集（以原始对话为目标）的双路导出。

---

## 🛠️ 管线流向图

```mermaid
graph TD
    A[原始音频文件] -->|stt transcribe| B[带时间戳的转写文本 .txt]
    B -->|coarse-split| C[CoT 骨架 Markdown 集合]
    C -->|finesplit scan| D[精拆决策清单决策]
    D -->|finesplit apply| E[原子级子 CoT Markdown 集合]
    E -->|preamble generation| F[自包含 CoT Markdown 集合]
    F -->|export-jsonl| G[LLaMA-Factory SFT JSONL 数据集]
```

---

## 🚀 安装指南

在您的 Python 虚拟环境中执行本地可编辑安装：

```bash
# 进入项目根目录并执行安装
cd BC-E
pip install -e .
```

*注：若需在 macOS Apple Silicon 上启用 STT 语音转文字加速，请确保您的虚拟环境中安装了支持 MPS 硬件加速的 PyTorch。*

---

## 💻 命令行子指令说明 (CLI)

安装成功后，系统将注册统一的 `bc-elicitor` 命令行工具。以下是完整的核心工作流指令：

### 1. 语音转文字转写
```bash
bc-elicitor transcribe input_audio.wav output_transcript.txt --device auto
```

### 2. 话题粗拆生成骨架
```bash
bc-elicitor coarse-split output_transcript.txt ./cot_workspace --provider openai --window 600
```

### 3. 思维链边界精拆 (扫描与应用)
```bash
# 步骤 A: 扫描工作区，生成决策报告与 JSON 清单
bc-elicitor finesplit scan ./cot_workspace ./decisions.md --provider openai

# 步骤 B: 物理执行精拆，将混合块切分为独立子文件，归档原文件
bc-elicitor finesplit apply ./cot_workspace ./decisions.json
```

### 4. 补齐前情概要
```bash
bc-elicitor preamble ./cot_workspace output_transcript.txt --provider openai
```

### 5. 导出 SFT 数据集
```bash
bc-elicitor export-jsonl ./cot_workspace ./sft_dataset.jsonl --alt ./raw_cot_dataset.jsonl
```

---

## 📝 文档标准结构

提炼出的每一条 CoT 均保持严密的 4 段式 Markdown 规范：
- `## 一、前情概要(contextual_preamble)`：百科全书式第三人称客观叙述的作品/情节/概念背景。
- `## 二、原始对话段落(raw_cot)`：原汁原味的专家与对谈者交锋口语切片。
- `## 三、核心摘要(cot_summary)`：AI 凝练、专家审核的高精尖审美推理与判断路径。
- `## 四、元数据(metadata)`：追踪用的各种标签、行号、时间段与优先级（不参与微调训练）。

---

## 📄 开源许可证

本项目采用 MIT 开源许可证。详见 `LICENSE`。
