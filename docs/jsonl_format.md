# LLaMA-Factory SFT JSONL Dataset Schema

The SFT dataset exported by BC-Elicitor follows the standardized LLaMA-Factory conversational (messages) format.

---

## 1. Field Specification

Each line in the JSONL file is a single JSON object with two top-level keys:

1. `messages`: An array of role-content message dictionaries mapping the system prompt, user prompt, and assistant response.
2. `_meta`: Developer/research metadata mapping tracking parameters for model evaluation, training ordering, and lineage analysis.

### Standard JSON Object Structure

```json
{
  "messages": [
    {
      "role": "system",
      "content": "SYSTEM_PROMPT_CONTENT"
    },
    {
      "role": "user",
      "content": "USER_PROMPT_CONTENT"
    },
    {
      "role": "assistant",
      "content": "ASSISTANT_RESPONSE_CONTENT"
    }
  ],
  "_meta": {
    "source_file": "Source CoT Markdown filename",
    "n_chars_user": 123,
    "n_chars_assistant": 456
  }
}
```

---

## 2. Export Types

BC-Elicitor supports dual-path dataset generation:

### A. Main SFT Dataset (Target: `cot_summary`)
- **System Prompt**: Set from `prompts/sft_system.md` (e.g. Literary analysis expert persona).
- **User Prompt**: Generated using the template from `prompts/sft_user.md`, format-injecting the self-contained contextual preamble.
- **Assistant Response**: Set to the `cot_summary` (Section 3 of our CoT Markdown document).
- **Training Goal**: Teaches the LLM how to perform high-standard reasoning summaries when given the contextual preamble.

### B. Alternate SFT Dataset (Target: `raw_cot`)
- **System Prompt**: Set from `prompts/sft_system.md`.
- **User Prompt**: Generated from `prompts/sft_user.md` with preamble.
- **Assistant Response**: Set to the `raw_cot` verbatim dialogue transcript (Section 2).
- **Training Goal**: Teaches the LLM to mimic the actual oral colloquial dialogue styles and metacognitive exchanges of experts.
