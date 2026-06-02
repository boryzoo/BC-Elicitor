import os
import re
import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from bc_elicitor.schema import read_cot, write_cot, CoTDoc
from bc_elicitor.llm import call_llm

def clean_json_response(text: str) -> str:
    """Strips markdown code fence wrappers from a JSON response string."""
    text = text.strip()
    # Match ```json ... ``` or ``` ... ```
    m = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
    if m:
        return m.group(1).strip()
    return text

def fine_split_scan(
    cot_dir: str,
    output_report_path: str,
    provider: str,
    model: Optional[str] = None,
    prompts_dir: str = "prompts"
) -> str:
    """
    Scans coarse CoT documents in cot_dir to identify potential SFT split decisions.
    Generates a Markdown decision list and a structured JSON file for validation.
    """
    src_path = Path(cot_dir)
    report_file = Path(output_report_path)
    prompts_path = Path(prompts_dir)

    if not src_path.exists():
        raise FileNotFoundError(f"Source CoT directory does not exist: {cot_dir}")

    # Load system prompt template
    sys_prompt_file = prompts_path / "finesplit_decision.md"
    if not sys_prompt_file.exists():
        raise FileNotFoundError(f"Required prompt file not found: {sys_prompt_file}")
    system_prompt = sys_prompt_file.read_text(encoding="utf-8").strip()

    md_files = sorted(src_path.glob("*.md"))
    # Filter out outline summaries or report files (files starting with '_')
    md_files = [f for f in md_files if not f.name.startswith("_")]

    if not md_files:
        print(f"No valid markdown CoT files found in {cot_dir}")
        return ""

    decision_list = {}
    report_lines = [
        "# 精拆扫描决策清单 (Fine-Split Scan Decision List)\n",
        f"> **扫描批次目录**: {cot_dir}",
        "> **方法论原则**: 一观点一 CoT / 子条对话 ≥ 20-30 行",
        "---",
        "## 逐条决策详情\n"
    ]

    for fp in md_files:
        try:
            doc = read_cot(str(fp))
        except ValueError as e:
            print(f"Skipping non-CoT file {fp.name}: {e}")
            continue

        print(f"Analyzing {fp.name} for splitting decisions...")
        
        user_message = (
            f"--- 文件名: {fp.name} ---\n"
            f"前情概要:\n{doc.preamble}\n\n"
            f"核心摘要:\n{doc.summary}\n\n"
            f"原始对话段落:\n{doc.raw_cot}\n"
        )

        try:
            llm_response = call_llm(
                provider=provider,
                model=model,
                system=system_prompt,
                user=user_message,
                temperature=0.1
            )
            cleaned_json = clean_json_response(llm_response)
            result = json.loads(cleaned_json)
        except Exception as e:
            print(f"Error parsing LLM response for {fp.name}: {e}. Fallback to KEEP.")
            result = {
                "decision": "KEEP",
                "reason": f"LLM analysis failed: {str(e)}",
                "splits": []
            }

        decision_list[fp.name] = result

        report_lines.append(f"### 📄 {fp.name}")
        report_lines.append(f"- **最终判定**: `{'SPLIT 🔴' if result.get('decision') == 'SPLIT' else 'KEEP 🟢'}`")
        report_lines.append(f"- **判定理由**: {result.get('reason')}")
        
        if result.get("decision") == "SPLIT" and result.get("splits"):
            report_lines.append("- **拆分计划**:")
            for s in result["splits"]:
                report_lines.append(f"  - **子 ID**: `{s.get('sub_id')}` | **标题**: {s.get('title')}")
                report_lines.append(f"    - *摘要*: {s.get('summary')}")
                report_lines.append(f"    - *开始行*: `{s.get('start_line_text')}`")
                report_lines.append(f"    - *结束行*: `{s.get('end_line_text')}`")
        report_lines.append("")

    # Write MD report
    report_file.parent.mkdir(parents=True, exist_ok=True)
    report_file.write_text("\n".join(report_lines), encoding="utf-8")
    
    # Write JSON counterpart for automated execution
    json_path = report_file.with_suffix(".json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(decision_list, f, ensure_ascii=False, indent=2)

    print(f"Successfully generated fine-split scan reports:")
    print(f"  Markdown Report: {report_file}")
    print(f"  JSON Decision List: {json_path}")

    return str(report_file)

def find_line_index_resilient(lines: List[str], target: str) -> int:
    """
    Finds the index of target in lines using exact match, and falls back to relaxed matching if needed.
    """
    target_clean = target.strip()
    if not target_clean:
        return -1
        
    # Phase 1: Exact match
    for idx, l in enumerate(lines):
        if l.strip() == target_clean:
            return idx
            
    # Phase 2: Starts with/Contains match
    for idx, l in enumerate(lines):
        if l.strip().startswith(target_clean) or target_clean in l.strip():
            return idx
            
    # Phase 3: Normalize whitespace and punctuation match
    def norm(s):
        return re.sub(r"\s+", "", s).replace("，", "").replace("。", "").replace("？", "").replace("！", "")
        
    target_norm = norm(target_clean)
    for idx, l in enumerate(lines):
        if target_norm in norm(l):
            return idx

    return -1

def fine_split_apply(cot_dir: str, decision_json_path: str) -> None:
    """
    Applies the SFT split decisions parsed from decision_json_path to documents in cot_dir.
    Moves parent files that were split to an archive subfolder.
    """
    src_path = Path(cot_dir)
    json_file = Path(decision_json_path)
    
    if not json_file.exists():
        raise FileNotFoundError(f"Decision JSON not found: {decision_json_path}")
        
    with open(json_file, "r", encoding="utf-8") as f:
        decisions = json.load(f)
        
    archive_dir = src_path / "_v1_pre_finesplit"
    
    split_count = 0
    created_count = 0
    
    for filename, decision_spec in decisions.items():
        fp = src_path / filename
        if not fp.exists():
            print(f"Warning: File {filename} in decision list does not exist. Skipping.")
            continue
            
        if decision_spec.get("decision") != "SPLIT" or not decision_spec.get("splits"):
            # KEEP or empty splits: leave original file alone
            continue
            
        print(f"Applying splits to {filename}...")
        
        # Read parent document
        doc = read_cot(str(fp))
        
        # Extract individual lines of the raw_cot text
        parent_lines = doc.raw_cot.splitlines()
        
        # Move original parent file to archive dir
        archive_dir.mkdir(parents=True, exist_ok=True)
        archive_file = archive_dir / filename
        fp.replace(archive_file)
        
        split_count += 1
        
        for idx, s in enumerate(decision_spec["splits"]):
            s_text = s.get("start_line_text", "")
            e_text = s.get("end_line_text", "")
            
            s_idx = find_line_index_resilient(parent_lines, s_text)
            e_idx = find_line_index_resilient(parent_lines, e_text)
            
            # Bounds correction
            if s_idx == -1:
                s_idx = 0
            if e_idx == -1:
                e_idx = len(parent_lines) - 1
            if s_idx > e_idx:
                s_idx, e_idx = e_idx, s_idx
                
            sub_lines = parent_lines[s_idx:e_idx+1]
            sub_raw_cot = "\n".join(sub_lines)
            
            # Determine sub-topic file name and id
            suffix = f"_{chr(97 + idx)}" # _a, _b, _c ...
            sub_doc_id = f"{doc.id}{suffix}"
            
            clean_title = re.sub(r'[\\/*?:"<>|🔥]', "", s.get("title", "")).strip().replace(" ", "_")
            if not clean_title:
                clean_title = f"split_{idx}"
                
            # Keep original file prefix (e.g. CoT_01)
            original_prefix = filename.split("_", 2)[:2] # ['CoT', '01']
            prefix_str = "_".join(original_prefix) if len(original_prefix) >= 2 else "CoT_split"
            
            sub_filename = f"{prefix_str}{suffix}_{clean_title}.md"
            sub_filepath = src_path / sub_filename
            
            # Create sub metadata
            sub_meta = doc.metadata.copy()
            sub_meta["raw_cot 行数"] = str(len(sub_lines))
            
            # Try to extract time bounds from extracted lines if they contain timestamp
            # Line format: [说话者 0] (12.34s - 18.5s): ...
            time_pat = re.compile(r"\((\d+(?:\.\d+)?)s\s*-\s*(\d+(?:\.\d+)?)s\)")
            times = []
            for sl in sub_lines:
                m_t = time_pat.search(sl)
                if m_t:
                    times.append(float(m_t.group(1)))
                    times.append(float(m_t.group(2)))
            
            if times:
                min_t = min(times)
                max_t = max(times)
                # Formatter functions
                def loc_fmt_time(seconds: float) -> str:
                    m, sec = divmod(int(round(seconds)), 60)
                    h, m = divmod(m, 60)
                    if h:
                        return f"{h}:{m:02d}:{sec:02d}"
                    return f"{m:02d}:{sec:02d}"
                sub_meta["时间范围"] = f"{min_t:.2f}s - {max_t:.2f}s (≈ {loc_fmt_time(min_t)} – {loc_fmt_time(max_t)})"
                
            # Extract line range bounds
            line_no_pat = re.compile(r"L(\d+)")
            # Parent line metadata could be parsed if we matched it, or we calculate from parent bounds
            # For simplicity, we just keep the parent L bounds or append split range
            parent_range = doc.metadata.get("行号范围", "")
            m_r = re.findall(r"L(\d+)", parent_range)
            if len(m_r) >= 2:
                p_start = int(m_r[0])
                actual_s_line = p_start + s_idx
                actual_e_line = p_start + e_idx
                sub_meta["行号范围"] = f"L{actual_s_line}-L{actual_e_line}(原始转写)"
            
            sub_doc = CoTDoc(
                id=sub_doc_id,
                preamble=(
                    "**故事/作品前情**\n[TODO: B]\n\n"
                    "**CoT 链前情**\n[TODO: B]"
                ),
                raw_cot=sub_raw_cot,
                summary=s.get("summary", "").strip(),
                metadata=sub_meta
            )
            
            write_cot(sub_doc, str(sub_filepath))
            created_count += 1
            print(f"  Created split child: {sub_filename}")
            
    print(f"Successfully processed splits:")
    print(f"  Split {split_count} parent files and archived them under _v1_pre_finesplit.")
    print(f"  Created {created_count} split child files.")
