import os
import re
from pathlib import Path
from typing import Optional, List, Dict, Any
from bc_elicitor.schema import parse_transcript, CoTDoc, write_cot, Utterance
from bc_elicitor.llm import call_llm

def parse_time_str(t_str: str) -> float:
    """
    Converts a time string like '12:34', '01:23:45', '120s' or '120.5' to float seconds.
    """
    t_str = t_str.strip().lower()
    if t_str.endswith("s"):
        t_str = t_str[:-1]
    
    # Check if format is H:M:S or M:S
    parts = t_str.split(":")
    if len(parts) == 3:
        try:
            return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
        except ValueError:
            pass
    elif len(parts) == 2:
        try:
            return float(parts[0]) * 60 + float(parts[1])
        except ValueError:
            pass
    
    try:
        return float(t_str)
    except ValueError:
        return 0.0

def fmt_time(seconds: float) -> str:
    """Formats float seconds to M:S or H:M:S format."""
    m, sec = divmod(int(round(seconds)), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}:{m:02d}:{sec:02d}"
    return f"{m:02d}:{sec:02d}"

def parse_outline_markdown(outline_text: str) -> List[Dict[str, Any]]:
    """
    Parses LLM markdown list into structured topic dicts.
    Expected format:
    - **[start_time - end_time] (Lstart_line - Lend_line)**: **[Title]** — [Summary]
    """
    topics = []
    # Robust regex matching various bullet styles, time formats, and bold elements
    # Example: - **[00:00 - 05:30] (L1 - L120)**: **🔥 Title** — Detailed summary
    pattern = re.compile(
        r"^\s*[-*+]\s*\*\*\[?(.*?)\s*-\s*(.*?)\]?\s*\(L(\d+)\s*-\s*L(\d+)\)\*\*:\s*\*\*\[?(.*?)\]?\*\*\s*(?:—|-|:)\s*(.*)$",
        re.UNICODE
    )
    
    # Fallback pattern if L is missing or format varies slightly
    fallback_pattern = re.compile(
        r"^\s*[-*+]\s*\*\*\[?(.*?)\s*-\s*(.*?)\]?\*\*:\s*\*\*\[?(.*?)\]?\*\*\s*(?:—|-|:)\s*(.*)$",
        re.UNICODE
    )

    for line in outline_text.splitlines():
        line = line.strip()
        if not line:
            continue
        
        m = pattern.match(line)
        if m:
            topics.append({
                "start_time_str": m.group(1).strip(),
                "end_time_str": m.group(2).strip(),
                "start_line": int(m.group(3)),
                "end_line": int(m.group(4)),
                "title": m.group(5).strip(),
                "summary": m.group(6).strip()
            })
        else:
            m_fb = fallback_pattern.match(line)
            if m_fb:
                topics.append({
                    "start_time_str": m_fb.group(1).strip(),
                    "end_time_str": m_fb.group(2).strip(),
                    "start_line": None,
                    "end_line": None,
                    "title": m_fb.group(3).strip(),
                    "summary": m_fb.group(4).strip()
                })
    return topics

def run_coarse_split(
    transcript_path: str,
    output_dir: str,
    provider: str,
    model: Optional[str] = None,
    time_window_seconds: int = 600,
    prompts_dir: str = "prompts"
) -> str:
    """
    Splits transcript into topics, generating 4-section CoT skeleton files.
    """
    transcript_file = Path(transcript_path)
    output_path = Path(output_dir)
    prompts_path = Path(prompts_dir)
    
    if not transcript_file.exists():
        raise FileNotFoundError(f"Transcript file not found: {transcript_path}")
        
    utterances = parse_transcript(transcript_path)
    if not utterances:
        raise ValueError(f"No utterances parsed from: {transcript_path}")
        
    # Read system prompt template
    sys_prompt_file = prompts_path / "coarse_outline.md"
    if not sys_prompt_file.exists():
        raise FileNotFoundError(f"Required prompt file not found: {sys_prompt_file}")
    system_prompt = sys_prompt_file.read_text(encoding="utf-8").strip()

    # Segment utterances into blocks by time window
    blocks = []
    current_block = []
    block_start_sec = utterances[0].start_sec
    
    for u in utterances:
        if u.start_sec - block_start_sec >= time_window_seconds and current_block:
            blocks.append(current_block)
            current_block = [u]
            block_start_sec = u.start_sec
        else:
            current_block.append(u)
    if current_block:
        blocks.append(current_block)

    print(f"Segmented transcript into {len(blocks)} chunks for outline generation.")
    
    all_topics = []
    
    # Process each block with LLM
    for idx, block in enumerate(blocks, 1):
        block_text_lines = []
        for u in block:
            # Reconstruct the line format expected by the parser, prefixing line number
            block_text_lines.append(
                f"L{u.line_no} [说话者 {u.speaker}] ({u.start_sec:.2f}s - {u.end_sec:.2f}s): {u.text}"
            )
        block_text = "\n".join(block_text_lines)
        
        user_message = (
            f"以下是对话转写文本的第 {idx} 部分（共 {len(blocks)} 部分），请为此段生成话题大纲：\n\n"
            f"{block_text}"
        )
        
        print(f"Calling LLM for chunk {idx}/{len(blocks)}...")
        llm_response = call_llm(
            provider=provider,
            model=model,
            system=system_prompt,
            user=user_message,
            temperature=0.2
        )
        
        chunk_topics = parse_outline_markdown(llm_response)
        print(f"Found {len(chunk_topics)} topics in chunk {idx}.")
        
        # If line numbers are missing in fallback matching, approximate them from block
        for t in chunk_topics:
            if t["start_line"] is None:
                # Estimate based on start time
                t_start = parse_time_str(t["start_time_str"])
                closest_start = min(block, key=lambda x: abs(x.start_sec - t_start))
                t["start_line"] = closest_start.line_no
            if t["end_line"] is None:
                # Estimate based on end time
                t_end = parse_time_str(t["end_time_str"])
                closest_end = min(block, key=lambda x: abs(x.end_sec - t_end))
                t["end_line"] = closest_end.line_no
                
        all_topics.extend(chunk_topics)
        
    print(f"Total topics identified: {len(all_topics)}")
    
    # Write skeleton files
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Generate index outline summary file
    outline_lines = [
        f"# {transcript_file.stem} — Coarse Split Outline Summary\n",
        f"> **Source Transcript**: {transcript_file.name}",
        f"> **Total Topics**: {len(all_topics)}\n",
        "## Topics List\n"
    ]
    
    created_files = []
    for idx, t in enumerate(all_topics, 1):
        cot_id = f"{idx:02d}"
        clean_title = re.sub(r'[\\/*?:"<>|🔥]', "", t["title"]).strip().replace(" ", "_")
        if not clean_title:
            clean_title = f"Topic_{cot_id}"
            
        filename = f"CoT_{cot_id}_{clean_title}.md"
        filepath = output_path / filename
        
        # Extract the raw lines matching this topic
        s_line = t["start_line"]
        e_line = t["end_line"]
        
        topic_utterances = [u for u in utterances if s_line <= u.line_no <= e_line]
        if not topic_utterances:
            # Fallback to time range if no matching lines
            t_start = parse_time_str(t["start_time_str"])
            t_end = parse_time_str(t["end_time_str"])
            topic_utterances = [u for u in utterances if t_start <= u.start_sec <= t_end]
            
        # Reconstruct transcript block
        raw_lines = []
        for tu in topic_utterances:
            raw_lines.append(f"[说话者 {tu.speaker}] ({tu.start_sec:.2f}s - {tu.end_sec:.2f}s): {tu.text}")
        
        raw_cot_text = "\n".join(raw_lines)
        
        # Determine actual time/line bounds
        actual_start_sec = topic_utterances[0].start_sec if topic_utterances else parse_time_str(t["start_time_str"])
        actual_end_sec = topic_utterances[-1].end_sec if topic_utterances else parse_time_str(t["end_time_str"])
        actual_s_line = topic_utterances[0].line_no if topic_utterances else s_line
        actual_e_line = topic_utterances[-1].line_no if topic_utterances else e_line
        
        # Determine priority star rating
        priority = "⭐⭐⭐" if "🔥" in t["title"] else "⭐⭐"
        
        # Create CoTDoc
        doc = CoTDoc(
            id=f"{transcript_file.stem}_CoT_{cot_id}",
            preamble=(
                "**故事/作品前情**\n[TODO: B]\n\n"
                "**CoT 链前情**\n[TODO: B]"
            ),
            raw_cot=raw_cot_text,
            summary=t["summary"],
            metadata={
                "来源对谈": transcript_file.name,
                "时间范围": f"{actual_start_sec:.2f}s - {actual_end_sec:.2f}s (≈ {fmt_time(actual_start_sec)} – {fmt_time(actual_end_sec)})",
                "行号范围": f"L{actual_s_line}-L{actual_e_line}(原始转写)",
                "raw_cot 行数": str(len(topic_utterances)),
                "判断层级": "macro",
                "优先级": priority,
                "说话者映射": "说话者 0 = Speaker 1, 说话者 1 = Speaker 2"
            }
        )
        
        write_cot(doc, str(filepath))
        created_files.append(str(filepath))
        
        # Append to summary outline
        outline_lines.append(
            f"- **[{fmt_time(actual_start_sec)} - {fmt_time(actual_end_sec)}] (L{actual_s_line} - L{actual_e_line})**: "
            f"**{t['title']}** — {t['summary']} ([{filename}](file://{filepath.absolute()}))"
        )
        
    summary_file = output_path / f"_{transcript_file.stem}_outline_summary.md"
    summary_file.write_text("\n".join(outline_lines), encoding="utf-8")
    
    print(f"Successfully generated {len(created_files)} skeleton files in {output_dir}.")
    print(f"Summary outline generated at: {summary_file}")
    
    return str(summary_file)
