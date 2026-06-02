# BC Protocol Methodology: Dual-Expert Conversational Alignment

The **BC Protocol** is an SFT/DPO dataset engineering paradigm designed to capture and compile high-standard conversational alignment data from verbal expert interactions.

---

## 1. Core Paradigm: The Dual Roles

The protocol establishes two primary roles in a highly collaborative conversational setting:

1. **Speaker 1 (The Verifier / B)**: 
   - A highly skilled prompter and critical thinker.
   - Responsible for challenging assumptions, pointing out contradictions, and asking deep meta-cognitive questions.
   - Pushes the conversation from generic narrative to deep causal reasoning.
2. **Speaker 2 (The Expert / C)**:
   - A subject matter expert (e.g., creative writing, system architecture, clinical diagnostic).
   - Possesses rich, sub-conscious tacit knowledge (know-how).
   - Responds to challenges by formulating structured reasoning paths, analogies, and qualitative criteria.

---

## 2. "One-Opinion-One-CoT" Principle

To produce optimal SFT (Supervised Fine-Tuning) data for LLMs, the dataset must avoid "cognitive bloat." The BC Protocol enforces the **"One-Opinion-One-CoT"** standard:

- **Atomic Logical Claims**: Every single training example must contain exactly **one** primary reasoning path leading to a single major claim or judgment.
- **Independent Contextual Preambles**: A CoT is a self-contained unit. It must contain its own background context so the LLM can resolve references without needing the entire multi-hour dialog transcript.
- **Verbatim Authenticity**: The conversational segment (`raw_cot`) must keep original oral attributes, disfluencies, and interactions. This teaches the model the *dynamics* of how expert intuition is elicited.

---

## 3. The 3-Step Dialectical Elicitation Cycle

```mermaid
sequenceDiagram
    participant B as Speaker 1 (Verifier)
    participant C as Speaker 2 (Expert)
    
    B->>C: Challenge / Question ("Why does X lead to Y?")
    C->>C: Internal Metacognition (Self-Correction & Refinement)
    C->>B: Formulate Causal Framework & Analogy ("Actually, it is because of Z...")
    B->>C: Boundary Probe ("What is the counter-example?")
```

1. **Probe & Self-Correction**: The expert often begins with a vague statement. The verifier probes, forcing the expert to pause, correct their own phrasing, and converge on an exact concept definition.
2. **Framework Synthesis**: In response to criticism, the expert builds an impromptu analogy or multi-level criteria system to explain the reasoning logic.
3. **Causal Anchoring**: The dialog is anchored in actual historical or social realities (e.g., historical background, platform constraints, human psychology) rather than arbitrary personal preferences.
