import re
from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class Utterance:
    speaker: int        # 0 or 1
    start_sec: float
    end_sec: float
    text: str
    line_no: int        # 1-based index in the raw transcript file

@dataclass
class CoTDoc:
    id: str                  # Prefix of the filename, e.g. "CoT_007"
    preamble: str            # Section 1 content
    raw_cot: str             # Section 2 content
    summary: str             # Section 3 content
    metadata: dict = field(default_factory=dict) # Section 4 key-value pairs

# Regex to parse transcript lines like: [说话者 0] (12.34s - 18.5s): 你看冰菓那段……
TRANSCRIPT_LINE_PAT = re.compile(
    r"^\[说话者\s+(\d+)\]\s*\((\d+(?:\.\d+)?)s\s*-\s*(\d+(?:\.\d+)?)s\):\s*(.*)$"
)

# Header matching patterns for CoT markdown sections
SEC_PATTERNS = {
    "preamble": re.compile(r"^##\s*[一1][、,.\s]?\s*(前情概要|contextual_preamble)", re.MULTILINE),
    "raw_cot": re.compile(r"^##\s*[二2][、,.\s]?\s*(原始对话段落|raw_cot)", re.MULTILINE),
    "summary": re.compile(r"^##\s*[三3][、,.\s]?\s*(核心摘要|CoT\s*内容总结|cot_summary|摘要)", re.MULTILINE),
    "metadata": re.compile(r"^##\s*[四4][、,.\s]?\s*(元数据|metadata)", re.MULTILINE),
}

def parse_transcript(path: str) -> list[Utterance]:
    """
    Parses the raw transcript file line by line.
    Expected format: [说话者 0] (12s - 18s): text
    """
    utterances = []
    filepath = Path(path)
    if not filepath.exists():
        raise FileNotFoundError(f"Transcript file not found: {path}")

    with open(filepath, "r", encoding="utf-8") as f:
        for idx, line in enumerate(f, 1):
            line_str = line.strip()
            if not line_str:
                continue
            m = TRANSCRIPT_LINE_PAT.match(line_str)
            if m:
                speaker = int(m.group(1))
                start_sec = float(m.group(2))
                end_sec = float(m.group(3))
                text = m.group(4).strip()
                utterances.append(Utterance(
                    speaker=speaker,
                    start_sec=start_sec,
                    end_sec=end_sec,
                    text=text,
                    line_no=idx
                ))
    return utterances

def read_cot(path: str) -> CoTDoc:
    """
    Reads a 4-section CoT markdown document and parses it into a CoTDoc dataclass.
    """
    filepath = Path(path)
    if not filepath.exists():
        raise FileNotFoundError(f"CoT file not found: {path}")

    text = filepath.read_text(encoding="utf-8")
    doc_id = filepath.stem

    # Locate match offsets
    positions = {}
    for sec_key, pat in SEC_PATTERNS.items():
        m = pat.search(text)
        if m:
            positions[sec_key] = m.start()

    # If the file lacks core sections, raise ValueError
    if "preamble" not in positions or "summary" not in positions:
        raise ValueError(f"Required sections (preamble or summary) not found in {path}")

    # Determine order of existing sections
    sorted_positions = sorted(positions.items(), key=lambda kv: kv[1])
    sections = {}

    for idx, (sec_key, start_offset) in enumerate(sorted_positions):
        end_offset = sorted_positions[idx + 1][1] if idx + 1 < len(sorted_positions) else len(text)
        chunk = text[start_offset:end_offset]
        
        # Remove the H2 title header line
        chunk = re.sub(r"^##.*?\n", "", chunk, count=1).strip()
        # Remove trailing markdown divider if present (e.g. \n---)
        chunk = re.sub(r"\n+---\s*$", "", chunk).strip()
        sections[sec_key] = chunk

    # Parse metadata key-value pairs if present
    metadata = {}
    metadata_raw = sections.get("metadata", "")
    if metadata_raw:
        for line in metadata_raw.splitlines():
            line = line.strip()
            if not line:
                continue
            # Remove list markers if present like "- Key: Value" or "* Key: Value"
            line_cleaned = re.sub(r"^[-*+]\s*", "", line)
            parts = line_cleaned.split(":", 1)
            if len(parts) == 2:
                metadata[parts[0].strip()] = parts[1].strip()

    return CoTDoc(
        id=doc_id,
        preamble=sections.get("preamble", ""),
        raw_cot=sections.get("raw_cot", ""),
        summary=sections.get("summary", ""),
        metadata=metadata
    )

def write_cot(doc: CoTDoc, path: str) -> None:
    """
    Writes a CoTDoc object back into a standard 4-section markdown document.
    """
    lines = []
    
    # 1. Preamble Section
    lines.append(f"# {doc.id}\n")
    lines.append("## 一、前情概要(contextual_preamble)\n")
    lines.append(doc.preamble.strip() + "\n")
    lines.append("---")
    
    # 2. Raw CoT Section
    lines.append("## 二、原始对话段落(raw_cot)\n")
    lines.append(doc.raw_cot.strip() + "\n")
    lines.append("---")
    
    # 3. Summary Section
    lines.append("## 三、核心摘要(cot_summary,AI 生成 - 待 B 审核)\n")
    lines.append(doc.summary.strip() + "\n")
    
    # 4. Metadata Section (only write if present)
    if doc.metadata:
        lines.append("---")
        lines.append("## 四、元数据(metadata)\n")
        for k, v in doc.metadata.items():
            lines.append(f"- {k}: {v}")
        lines.append("")

    # Write atomic changes safely
    filepath = Path(path)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    
    temp_path = filepath.with_suffix(".tmp")
    temp_path.write_text("\n".join(lines), encoding="utf-8")
    
    # Atomic swap
    if temp_path.exists():
        temp_path.replace(filepath)
