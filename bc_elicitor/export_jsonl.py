import json
import re
from pathlib import Path
from typing import Optional
from bc_elicitor.schema import read_cot

def clean_preamble(s: str) -> str:
    """Removes standard markdown header bold markers if present."""
    s = re.sub(r"^\*\*[^*]+\*\*\s*\n+", "", s, count=1)
    return s.strip()

def export_jsonl(
    cot_dir: str,
    output_path: str,
    alt_output_path: Optional[str] = None,
    prompts_dir: str = "prompts"
) -> None:
    """
    Exports 4-section CoT markdown files under cot_dir to LLaMA-Factory JSONL formats.
    """
    src_path = Path(cot_dir)
    out_main_path = Path(output_path)
    prompts_path = Path(prompts_dir)

    if not src_path.exists():
        raise FileNotFoundError(f"Source CoT directory does not exist: {cot_dir}")

    # Load prompt templates
    sys_prompt_file = prompts_path / "sft_system.md"
    user_template_file = prompts_path / "sft_user.md"

    if not sys_prompt_file.exists() or not user_template_file.exists():
        raise FileNotFoundError(f"Required prompt files not found in {prompts_dir}")

    system_prompt = sys_prompt_file.read_text(encoding="utf-8").strip()
    user_template = user_template_file.read_text(encoding="utf-8").strip()

    md_files = sorted(src_path.glob("*.md"))
    if not md_files:
        print(f"No markdown files found under {cot_dir}")
        return

    main_records = []
    alt_records = []

    for fp in md_files:
        try:
            doc = read_cot(str(fp))
        except ValueError as e:
            # Skip files that aren't compliant CoT docs (like outline files or summaries)
            print(f"Skipping non-CoT file {fp.name}: {e}")
            continue

        preamble_cleaned = clean_preamble(doc.preamble)
        summary_cleaned = doc.summary.strip()
        raw_cot_cleaned = doc.raw_cot.strip()

        if not preamble_cleaned or not summary_cleaned:
            print(f"Warning: Empty preamble or summary in {fp.name}. Skipping SFT mapping.")
            continue

        # Format user message
        user_msg = user_template.format(preamble=preamble_cleaned)

        # 1. Main JSONL record (target = cot_summary)
        main_records.append({
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_msg},
                {"role": "assistant", "content": summary_cleaned},
            ],
            "_meta": {
                "source_file": fp.name,
                "n_chars_user": len(user_msg),
                "n_chars_assistant": len(summary_cleaned),
            },
        })

        # 2. Alternate JSONL record (target = raw_cot, if raw_cot is present)
        if raw_cot_cleaned and alt_output_path:
            alt_records.append({
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_msg},
                    {"role": "assistant", "content": raw_cot_cleaned},
                ],
                "_meta": {
                    "source_file": fp.name,
                    "n_chars_user": len(user_msg),
                    "n_chars_assistant": len(raw_cot_cleaned),
                },
            })

    # Write main output
    out_main_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_main_path, "w", encoding="utf-8") as f:
        for r in main_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Successfully exported {len(main_records)} main records to {output_path}")

    # Write alternate output if requested
    if alt_output_path and alt_records:
        out_alt_path = Path(alt_output_path)
        out_alt_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_alt_path, "w", encoding="utf-8") as f:
            for r in alt_records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"Successfully exported {len(alt_records)} alternate records to {alt_output_path}")
