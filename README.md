# BC-Elicitor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)

[**简体中文说明文档**](README.zh-CN.md)

**BC-Elicitor** is a highly engineered, production-ready Python package for SFT (Supervised Fine-Tuning) and DPO (Direct Preference Optimization) dataset engineering. It is designed to extract high-quality, self-contained **Chain-of-Thought (CoT)** training examples from expert speech dialogues based on the **BC Protocol** methodology.

---

## 🔬 Research & Real-world Usage

BC-Elicitor is the open-source engineering implementation of the **BC Protocol**, a structured dual-expert methodology for eliciting and organizing expert reasoning into post-training data.

- **Paper:** [BC Protocol: Structured Dual-Expert Dialogue for Eliciting High-Quality Chain-of-Thought Post-Training Data](https://arxiv.org/abs/2605.25549)
- **Dataset:** [CQA: Creative Quality Alignment](https://huggingface.co/datasets/BreadStudio/cqa-creative-writing-expert-cot-preview) — a public preview built from real expert dialogues; Hugging Face reported 350+ downloads in the past month as of August 10, 2026.

---

## 🌟 Key Features

1. **Robust Audio Transcription (STT)**: Wraps ModelScope's FunASR (`paraformer-zh`, `fsmn-vad`, `ct-punc`, `cam++` diarization) with native macOS Apple Silicon (`device="mps"`) hardware acceleration and auto-降级 (fallback) support.
2. **Coarse Splitting (Outline Generation)**: Groups raw utterances into logical time windows, using the LLM to generate initial CoT skeleton files mapped to line numbers and timestamps.
3. **Fine Cognitive Splitting (Cognitive Segments)**: Employs LLM to scan summaries for multi-dimensional logical arguments, establishing atomic, "one-opinion-one-CoT" boundaries, splitting raw conversations, updating metadata, and archiving parents.
4. **Context-Aware Preamble Generation**: Leverages LLM with a 300-line conversational context window to generate third-person, non-leaking, encyclopedic contextual preambles, making each CoT sample fully self-contained for training.
5. **LLaMA-Factory SFT Exporter**: Compiles verified CoT markdown files into standardized LLaMA-Factory SFT JSONL messages, outputting both main datasets (summary targets) and alternative datasets (raw chat targets).

---

## 🛠️ Architecture Overview

```mermaid
graph TD
    A[Raw Audio File] -->|stt transcribe| B[Timestamped Transcript .txt]
    B -->|coarse-split| C[CoT Skeleton Markdown Files]
    C -->|finesplit scan| D[Fine-Split Decision List]
    D -->|finesplit apply| E[Atomic Child CoT Markdown Files]
    E -->|preamble generation| F[Self-Contained CoT Markdown Files]
    F -->|export-jsonl| G[LLaMA-Factory SFT JSONL Dataset]
```

---

## 🚀 Installation

Install in editable mode inside your Python virtual environment:

```bash
# Clone the repository and install dependencies
cd BC-E
pip install -e .
```

*Note: For macOS Apple Silicon acceleration of the STT submodule, ensure PyTorch with MPS support is installed in your environment.*

---

## 💻 Command Line Interface (CLI)

BC-Elicitor registers a unified CLI command `bc-elicitor` with built-in subcommands:

### 1. Transcribe Audio
```bash
bc-elicitor transcribe input_audio.wav output_transcript.txt --device auto
```

### 2. Coarse Segment Skeleton Files
```bash
bc-elicitor coarse-split output_transcript.txt ./cot_workspace --provider openai --window 600
```

### 3. Fine-Splitting Scanner (Review & Apply)
```bash
# Step A: Scan workspace for multi-opinion blocks
bc-elicitor finesplit scan ./cot_workspace ./decisions.md --provider openai

# Step B: Apply approved split decisions
bc-elicitor finesplit apply ./cot_workspace ./decisions.json
```

### 4. Context Preamble Generator
```bash
bc-elicitor preamble ./cot_workspace output_transcript.txt --provider openai
```

### 5. Export SFT Dataset
```bash
bc-elicitor export-jsonl ./cot_workspace ./sft_dataset.jsonl --alt ./raw_cot_dataset.jsonl
```

---

## 📝 Document Formatting

Each CoT markdown file maintains a clean, 4-section architecture:
- `## 一、前情概要(contextual_preamble)`: Encyclopedic third-person narrative of the story background.
- `## 二、原始对话段落(raw_cot)`: Verbatim verbatim transcript slice.
- `## 三、核心摘要(cot_summary)`: Expert's high-level logical reasoning path.
- `## 四、元数据(metadata)`: Tracking tags, line numbers, and timestamps (not included in training).

---

## 📄 License

MIT License. See `LICENSE` for details.
