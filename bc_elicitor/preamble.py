import os
import re
from pathlib import Path
from typing import Optional, List
from bc_elicitor.schema import read_cot, write_cot, parse_transcript, CoTDoc
from bc_elicitor.llm import call_llm

def parse_line_bounds(range_str: str) -> tuple[int, int]:
    """Parses line numbers from metadata line range like 'L120-L150(原始转写)'."""
    m = re.findall(r"L(\d+)", range_str)
    if len(m) >= 2:
        return int(m[0]), int(m[1])
    elif len(m) == 1:
        return int(m[0]), int(m[0])
    return -1, -1

def generate_preambles(
    cot_dir: str,
    transcript_path: str,
    provider: str,
    model: Optional[str] = None,
    prompts_dir: str = "prompts",
    force: bool = False
) -> None:
    """
    Scans cot_dir for documents with [TODO: B] or incomplete preambles.
    Calls LLM with transcript context to generate professional preambles.
    """
    src_path = Path(cot_dir)
    transcript_file = Path(transcript_path)
    prompts_path = Path(prompts_dir)
    
    if not src_path.exists():
        raise FileNotFoundError(f"CoT directory not found: {cot_dir}")
    if not transcript_file.exists():
        raise FileNotFoundError(f"Transcript file not found: {transcript_path}")
        
    # Read system prompt template
    sys_prompt_file = prompts_path / "preamble_rewrite.md"
    if not sys_prompt_file.exists():
        raise FileNotFoundError(f"Required prompt file not found: {sys_prompt_file}")
    system_prompt = sys_prompt_file.read_text(encoding="utf-8").strip()
    
    # Parse transcript utterances
    utterances = parse_transcript(transcript_path)
    
    md_files = sorted(src_path.glob("*.md"))
    md_files = [f for f in md_files if not f.name.startswith("_")]
    
    updated_count = 0
    
    for fp in md_files:
        try:
            doc = read_cot(str(fp))
        except ValueError as e:
            # Skip outline/summary files that don't have standard structure
            continue
            
        has_placeholder = "[TODO:" in doc.preamble or "TODO" in doc.preamble or not doc.preamble.strip()
        if not has_placeholder and not force:
            print(f"Skipping {fp.name}: Preamble already filled.")
            continue
            
        print(f"Generating preamble for {fp.name}...")
        
        # Determine context window in transcript
        start_line, end_line = parse_line_bounds(doc.metadata.get("行号范围", ""))
        
        if start_line != -1 and end_line != -1:
            # Extract from 300 lines before start_line to 50 lines after end_line for context
            ctx_start = max(1, start_line - 300)
            ctx_end = end_line + 50
            context_utterances = [u for u in utterances if ctx_start <= u.line_no <= ctx_end]
        else:
            # Fallback to entire transcript if line numbers are missing
            context_utterances = utterances
            
        # Format context lines
        context_lines = []
        for u in context_utterances:
            context_lines.append(f"L{u.line_no} [说话者 {u.speaker}]: {u.text}")
        context_text = "\n".join(context_lines)
        
        user_message = (
            f"以下是原始对话相关的上下文转写（以提供充分的作品设定与推演逻辑）：\n"
            f"```\n{context_text}\n```\n\n"
            f"当前 CoT 原始对话段落：\n"
            f"```\n{doc.raw_cot}\n```\n\n"
            f"当前 CoT 核心摘要：\n"
            f"{doc.summary}\n"
        )
        
        try:
            llm_response = call_llm(
                provider=provider,
                model=model,
                system=system_prompt,
                user=user_message,
                temperature=0.2
            )
            
            # Clean braces from output as prompt asks for content inside '{' and '}'
            cleaned = llm_response.strip()
            if cleaned.startswith("{"):
                cleaned = cleaned[1:]
            if cleaned.endswith("}"):
                cleaned = cleaned[:-1]
            cleaned = cleaned.strip()
            
            # Update and save
            doc.preamble = cleaned
            write_cot(doc, str(fp))
            updated_count += 1
            print(f"  Successfully wrote preamble for {fp.name}")
            
        except Exception as e:
            print(f"Error generating preamble for {fp.name}: {e}")
            
    print(f"Preamble generation complete. Updated {updated_count} files.")
