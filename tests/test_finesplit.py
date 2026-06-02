import os
import tempfile
import json
from pathlib import Path
import pytest
from bc_elicitor.schema import read_cot, write_cot, CoTDoc
from bc_elicitor.finesplit import find_line_index_resilient, fine_split_apply

def test_find_line_index_resilient():
    lines = [
        "[说话者 0] (12.34s - 18.5s): 你看冰菓那段……",
        "[说话者 1] (19s - 25s): 确实是这样。",
        "[说话者 0] (26s - 32s): 这是一个很好的案例分析。"
    ]
    
    # Test exact match
    idx = find_line_index_resilient(lines, "[说话者 1] (19s - 25s): 确实是这样。")
    assert idx == 1
    
    # Test relaxed match (prefix/starts with)
    idx_relaxed = find_line_index_resilient(lines, "[说话者 0] (26s - 32s): 这是一个很好的案例")
    assert idx_relaxed == 2
    
    # Test normal punctuation and spaces strip
    idx_norm = find_line_index_resilient(lines, "你看冰菓那段")
    assert idx_norm == 0

def test_fine_split_apply():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        
        # 1. Create a mock parent CoT file
        parent_content = """# CoT_01_Parent
## 一、前情概要(contextual_preamble)
**故事/作品前情**
Parent preamble text.
---
## 二、原始对话段落(raw_cot)
[说话者 0] (10s - 20s): 第一段对话开始。
[说话者 0] (20s - 30s): 第一段对话结束。
[说话者 1] (30s - 40s): 第二段对话开始。
[说话者 1] (40s - 50s): 第二段对话结束。
---
## 三、核心摘要(cot_summary)
包含了两个核心观点。
---
## 四、元数据(metadata)
- 来源对谈: test_transcript.txt
- 行号范围: L1-L10(原始转写)
"""
        parent_file = tmp_path / "CoT_01_Parent.md"
        parent_file.write_text(parent_content, encoding="utf-8")
        
        # 2. Create the split decision JSON
        decision_data = {
            "CoT_01_Parent.md": {
                "decision": "SPLIT",
                "reason": "Contains two distinct dialog arguments.",
                "splits": [
                    {
                        "sub_id": "CoT_01_Parent_a",
                        "title": "Subtopic A",
                        "summary": "Summary of A",
                        "start_line_text": "[说话者 0] (10s - 20s): 第一段对话开始。",
                        "end_line_text": "[说话者 0] (20s - 30s): 第一段对话结束。"
                    },
                    {
                        "sub_id": "CoT_01_Parent_b",
                        "title": "Subtopic B",
                        "summary": "Summary of B",
                        "start_line_text": "[说话者 1] (30s - 40s): 第二段对话开始。",
                        "end_line_text": "[说话者 1] (40s - 50s): 第二段对话结束。"
                    }
                ]
            }
        }
        
        decision_file = tmp_path / "decisions.json"
        with open(decision_file, "w", encoding="utf-8") as f:
            json.dump(decision_data, f)
            
        # 3. Apply the split
        fine_split_apply(str(tmp_path), str(decision_file))
        
        # 4. Assert parent was moved to archive
        assert not parent_file.exists()
        assert (tmp_path / "_v1_pre_finesplit" / "CoT_01_Parent.md").exists()
        
        # 5. Assert child documents were created
        child_a_file = tmp_path / "CoT_01_a_Subtopic_A.md"
        child_b_file = tmp_path / "CoT_01_b_Subtopic_B.md"
        
        assert child_a_file.exists()
        assert child_b_file.exists()
        
        # 6. Verify contents of child A
        doc_a = read_cot(str(child_a_file))
        assert doc_a.id == "CoT_01_a_Subtopic_A"
        assert "[TODO: B]" in doc_a.preamble
        assert doc_a.summary == "Summary of A"
        assert "[说话者 0] (10s - 20s): 第一段对话开始。" in doc_a.raw_cot
        assert "[说话者 0] (20s - 30s): 第一段对话结束。" in doc_a.raw_cot
        assert "[说话者 1]" not in doc_a.raw_cot
        assert doc_a.metadata["raw_cot 行数"] == "2"
        assert "10.00s - 30.00s" in doc_a.metadata["时间范围"]
        
        # 7. Verify contents of child B
        doc_b = read_cot(str(child_b_file))
        assert doc_b.id == "CoT_01_b_Subtopic_B"
        assert "[说话者 1] (30s - 40s): 第二段对话开始。" in doc_b.raw_cot
        assert doc_b.metadata["raw_cot 行数"] == "2"
        assert "30.00s - 50.00s" in doc_b.metadata["时间范围"]
