# SFT Dataset Processing SOP Pipeline

This document defines the Standard Operating Procedure (SOP) for processing raw expert speech audio files into standard LLaMA-Factory SFT datasets.

---

## The 5-Phase Workflow

```
[Phase 1: Audio STT] ➔ [Phase 2: Coarse split] ➔ [Phase 3: Fine Split] ➔ [Phase 4: Preamble] ➔ [Phase 5: Export]
```

### 🟩 Phase 1: Audio Transcription (STT)
1. **Goal**: Convert expert speech audio files (.mp3, .wav, .m4a) to speaker-separated text files with micro-timestamps.
2. **Action**: Run `bc-elicitor transcribe`.
3. **Verification**: Confirm the output `.txt` format adheres to:
   ```
   [说话者 0] (12.34s - 18.50s): 你看那段……
   ```

### 🟩 Phase 2: Coarse Split (Topic Segments)
1. **Goal**: Divide a long multi-hour transcript into initial topic-based skeleton Markdown files.
2. **Action**: Run `bc-elicitor coarse-split` (uses a time window of 10 minutes to group dialog blocks and summarize them).
3. **Verification**: Check the target directory to ensure CoT documents `CoT_XX_*.md` and the master index `_outline_summary.md` are generated.

### 🟩 Phase 3: Fine Cognitive Split (Opinion Boundaries)
1. **Goal**: Enforce the "One-Opinion-One-CoT" rule. Split CoT skeletons containing multiple arguments.
2. **Action**:
   - **Step A (Scan)**: Run `bc-elicitor finesplit scan` to analyze files and produce a markdown report (`decisions.md`) and a structured decision JSON (`decisions.json`).
   - **Step B (Review)**: The developer/annotator reviews `decisions.md` to confirm the splitting points.
   - **Step C (Apply)**: Run `bc-elicitor finesplit apply` to execute the splits. Parent files are safely archived to `_v1_pre_finesplit/` and new atomic child files are generated.

### 🟩 Phase 4: Context-Aware Preamble Generation
1. **Goal**: Fill the `[TODO: B]` placeholder in `## 一、前情概要` to make each segment completely self-contained.
2. **Action**: Run `bc-elicitor preamble`. The script extracts 300 lines of conversation leading up to the segment to give the LLM full background context.
3. **Verification**: Open several `.md` files and ensure `## 一、前情概要` contains a rich, objective, third-person background description without conversation leaks.

### 🟩 Phase 5: SFT Dataset Exportation
1. **Goal**: Compile Markdown files into standard JSONL format.
2. **Action**: Run `bc-elicitor export-jsonl`.
3. **Output Files**:
   - **Main Dataset** (`sft_dataset.jsonl`): Trains the LLM to output the reasoning summaries.
   - **Alternate Dataset** (`raw_cot_dataset.jsonl`): Trains the LLM to mimic the expert's oral dialogue styles.
