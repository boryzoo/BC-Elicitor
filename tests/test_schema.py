import os
import tempfile
import pytest
from bc_elicitor.schema import parse_transcript, read_cot, write_cot, CoTDoc, Utterance

def test_parse_transcript():
    # Create a temporary transcript file
    raw_text = """
    [说话者 0] (12.34s - 18.5s): 你看冰菓那段……
    [说话者 1] (19s - 25s): 确实是这样。
    """
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(raw_text)
        temp_path = f.name

    try:
        utterances = parse_transcript(temp_path)
        assert len(utterances) == 2
        
        # Test utterance 1
        assert utterances[0].speaker == 0
        assert utterances[0].start_sec == 12.34
        assert utterances[0].end_sec == 18.5
        assert utterances[0].text == "你看冰菓那段……"
        
        # Test utterance 2
        assert utterances[1].speaker == 1
        assert utterances[1].start_sec == 19.0
        assert utterances[1].end_sec == 25.0
        assert utterances[1].text == "确实是这样。"
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

def test_read_write_cot():
    cot_content = """# CoT_007
## 一、前情概要(contextual_preamble)
三亿元劫案是日本至今未破的著名悬案。
---
## 二、原始对话段落(raw_cot)
[说话者 0] (12s - 18s): 你看那段……
---
## 三、核心摘要(cot_summary)
C 完整讲述日本三亿元劫案。
---
## 四、元数据(metadata)
- ID: CoT_007
- Source: 0508_日本悬疑
"""
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(cot_content)
        temp_path = f.name

    try:
        # Read CoT
        doc = read_cot(temp_path)
        assert doc.id == os.path.splitext(os.path.basename(temp_path))[0]
        assert "三亿元劫案" in doc.preamble
        assert "你看那段" in doc.raw_cot
        assert "C 完整讲述" in doc.summary
        assert doc.metadata["ID"] == "CoT_007"
        assert doc.metadata["Source"] == "0508_日本悬疑"

        # Modify and Write CoT
        doc.id = "CoT_007_Modified"
        doc.summary = "C 重新讲述三亿元大案。"
        doc.metadata["Status"] = "Completed"
        
        write_cot(doc, temp_path)
        
        # Re-read and check changes
        doc_mod = read_cot(temp_path)
        assert doc_mod.summary == "C 重新讲述三亿元大案。"
        assert doc_mod.metadata["Status"] == "Completed"
        
        # Verify the custom ID was written to the file
        from pathlib import Path
        assert "# CoT_007_Modified" in Path(temp_path).read_text(encoding="utf-8")
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
