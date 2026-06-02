import json
import os
import shutil
import tempfile
from pathlib import Path
import pytest
from bc_elicitor.export_jsonl import export_jsonl

def test_export_jsonl():
    # Setup temporary directory for workspace
    temp_dir = tempfile.mkdtemp()
    
    try:
        cot_dir = os.path.join(temp_dir, "cots")
        prompts_dir = os.path.join(temp_dir, "prompts")
        os.makedirs(cot_dir)
        os.makedirs(prompts_dir)

        # Write sample prompts
        sys_prompt = "You are a professional writing expert."
        user_template = "Context: {preamble}\nAnalyze this."
        
        with open(os.path.join(prompts_dir, "sft_system.md"), "w", encoding="utf-8") as f:
            f.write(sys_prompt)
        with open(os.path.join(prompts_dir, "sft_user.md"), "w", encoding="utf-8") as f:
            f.write(user_template)

        # Write sample CoT file
        cot_content = """# CoT_007
## 一、前情概要(contextual_preamble)
**故事/作品前情**
The heist happened in Tokyo.
---
## 二、原始对话段落(raw_cot)
Speaker 1: Raw discussion details.
---
## 三、核心摘要(cot_summary)
Masterfully analysed case study.
"""
        with open(os.path.join(cot_dir, "CoT_007.md"), "w", encoding="utf-8") as f:
            f.write(cot_content)

        output_jsonl = os.path.join(temp_dir, "train.jsonl")
        alt_jsonl = os.path.join(temp_dir, "train_alt.jsonl")

        # Run conversion
        export_jsonl(
            cot_dir=cot_dir,
            output_path=output_jsonl,
            alt_output_path=alt_jsonl,
            prompts_dir=prompts_dir
        )

        # 1. Verify main JSONL
        assert os.path.exists(output_jsonl)
        with open(output_jsonl, "r", encoding="utf-8") as f:
            lines = f.readlines()
        assert len(lines) == 1
        record = json.loads(lines[0])
        
        assert record["messages"][0]["role"] == "system"
        assert record["messages"][0]["content"] == sys_prompt
        assert record["messages"][1]["role"] == "user"
        assert "The heist happened in Tokyo." in record["messages"][1]["content"]
        assert record["messages"][2]["role"] == "assistant"
        assert record["messages"][2]["content"] == "Masterfully analysed case study."

        # 2. Verify alt JSONL
        assert os.path.exists(alt_jsonl)
        with open(alt_jsonl, "r", encoding="utf-8") as f:
            alt_lines = f.readlines()
        assert len(alt_lines) == 1
        alt_record = json.loads(alt_lines[0])
        assert alt_record["messages"][2]["content"] == "Speaker 1: Raw discussion details."

    finally:
        # Cleanup
        shutil.rmtree(temp_dir)
