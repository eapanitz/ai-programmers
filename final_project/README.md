# WoW Addon Development Assistant — AI Project Proposal

## 1. Problem Statement
Developing World of Warcraft (WoW) addons in Lua involves navigating a massive, fast-changing client API (`C_*` namespaces, frame/widget events, `.toc` manifest directives, and `SavedVariables` persistence) alongside strict taint/security rules in Blizzard's UI sandbox. General-purpose LLMs frequently hallucinate deprecated API functions, mix Retail and Classic APIs, or output unvalidated code snippets that fail silently in-game.

## 2. Proposed AI Solution
The **WoW Addon Development Assistant** is an AI-powered developer workflow tool that helps addon authors design, generate, debug, and refactor WoW addons safely and consistently. Rather than relying on a single ungrounded LLM prompt, it combines **Retrieval-Augmented Generation (RAG)**, **prompt chaining**, **Pydantic-validated structured outputs**, **human-in-the-loop (HITL)** checkpoints, and **LangSmith** observability and evaluations.

## 3. Target Users
- **Solo WoW addon authors** building custom UI/quality-of-life addons who want faster iteration without constantly cross-referencing scattered wiki pages.
- **Returning or cross-version developers** porting addons between Retail, Classic, and Anniversary/Season realms where API signatures differ.
- **Small addon teams / open-source maintainers** who want consistent coding conventions enforced across contributors via project rules (`.cursor/rules` / `AGENTS.md`).

## 4. Core Features
1. **Version-Aware API Retrieval (RAG):** Indexes official WoW API documentation, event references, and example addon patterns into a vector database (Pinecone), filtered by target game flavor (`Retail`, `Classic`, `Cata`).
2. **Chained Addon Generation:** Breaks a user request into focused steps:
   - *Step 1 — Intent & Scope Classification:* Determines whether the task is a new addon, event handler, slash command, or bug fix, and identifies target WoW version.
   - *Step 2 — Context Retrieval:* Queries the vector store for matching `C_*` APIs, events, and `.toc` conventions.
   - *Step 3 — Architecture & File Plan:* Outlines required `.toc` entries, Lua modules, and `SavedVariables` schema.
   - *Step 4 — Structured Code Generation:* Produces validated JSON containing reasoning, API references, and Lua/`.toc` code.
3. **Human-in-the-Loop (HITL) Checkpoints:** Pauses before writing files or applying destructive refactors so the developer can approve, reject, or adjust the proposed plan and generated code.
4. **Team / Project Rule Enforcement:** Uses version-controlled project rules (`.cursor/rules/*.mdc` / `AGENTS.md`) to enforce Lua naming conventions, global namespace hygiene, and error-handling patterns.

## 5. Technical Approach & Architecture

```text
User Request + Target WoW Version
        │
        ▼
[1. Intent & Version Classifier] ──► (Structured Output: Pydantic)
        │
        ▼
[2. RAG Retriever (Pinecone)] ◄── Embedded WoW API Docs & Addon Patterns
        │
        ▼
[3. Addon Plan Generator] ──► [HITL Checkpoint: Approve / Modify Plan]
        │
        ▼
[4. Lua & .toc Code Generator] ──► (Structured Output: Pydantic)
        │
        ▼
[HITL Checkpoint: Review & Apply Diff] ──► Local Addon Workspace
        │
        ▼
[LangSmith Tracing & Offline Evaluation Suite]
```

- **LLM Layer:** OpenAI-compatible chat completions (e.g., `deepseek-chat` or `gpt-4o-mini`) for classification, planning, and code generation.
- **Embeddings & Vector Store:** `gemini-embedding-001` (or `text-embedding-3-small`) with **Pinecone** serverless index storing chunked WoW API docs (`chunk_size=1000`, `chunk_overlap=200`) and metadata (`version`, `namespace`, `source_url`, `text`).
- **Validation Layer:** **Pydantic** models enforcing strict JSON output contracts so the tool never breaks on markdown-wrapped or malformed responses.

## 6. AI Capabilities: Sample Prompts & Expected Outputs

### Sample 1: Structured Intent Classification
**Prompt:**
```text
Classify the following WoW addon request into JSON matching this schema:
- game_version: "retail" | "classic" | "unknown"
- task_type: "new_addon" | "feature" | "bugfix" | "refactor"
- required_apis: list of likely WoW API namespaces or events
- clarifying_question: string or null if clear

Request: "Create a Retail addon that prints my current gold to chat whenever I open the auction house."
```

**Expected Output:**
```json
{
  "game_version": "retail",
  "task_type": "new_addon",
  "required_apis": [
    "AUCTION_HOUSE_SHOW",
    "GetMoney",
    "C_CurrencyInfo.GetCoinTextureString"
  ],
  "clarifying_question": null
}
```

### Sample 2: Grounded Code Generation (Post-RAG)
**Prompt:**
```text
Using ONLY the retrieved WoW Retail API documentation below, generate a minimal addon.
Return JSON with keys: "thought", "toc_content", "lua_content", "apis_used".

Retrieved Docs:
- Event AUCTION_HOUSE_SHOW fires when the auction house UI is opened.
- GetMoney() returns copper amount as an integer.
- C_CurrencyInfo.GetCoinTextureString(money) formats copper into gold/silver/copper icons.
- Interface version for current Retail should be set in the .toc file.

Request: Print current gold to chat when opening the auction house.
```

**Expected Output:**
```json
{
  "thought": "Register AUCTION_HOUSE_SHOW on a minimal Frame, read copper with GetMoney(), format it using C_CurrencyInfo.GetCoinTextureString, and print to the default chat frame.",
  "toc_content": "## Interface: 110002\n## Title: AHGoldPrinter\n## Notes: Prints current gold when opening the Auction House\n## Version: 1.0.0\n\nAHGoldPrinter.lua",
  "lua_content": "local frame = CreateFrame(\"Frame\")\nframe:RegisterEvent(\"AUCTION_HOUSE_SHOW\")\nframe:SetScript(\"OnEvent\", function(self, event)\n    if event == \"AUCTION_HOUSE_SHOW\" then\n        local money = GetMoney()\n        print(\"Current Gold: \" .. C_CurrencyInfo.GetCoinTextureString(money))\n    end\nend)",
  "apis_used": ["CreateFrame", "AUCTION_HOUSE_SHOW", "GetMoney", "C_CurrencyInfo.GetCoinTextureString"]
}
```

## 7. Evaluation Strategy
To ensure prompt updates, chunking tweaks, or model swaps actually improve quality, the project uses an automated **LangSmith** evaluation pipeline:
- **Golden Dataset (`wow_addon_eval_v1`):** 20–30 curated test cases covering Retail vs. Classic API differences, event registration, `SavedVariables` persistence, and edge cases (e.g., protected/tainted functions).
- **Code-Based Evaluators:**
  - *Schema Validity:* Verifies valid JSON parsing into Pydantic models (`1.0` or `0.0`).
  - *API Grounding Check:* Confirms every symbol in `apis_used` exists in the retrieved RAG context or known allowlist (catching hallucinated APIs).
  - *Lua Syntax Check:* Runs `luac -p` (or a Lua parser) on generated `lua_content` to guarantee zero syntax errors.
- **LLM-as-a-Judge Evaluator:** Scores adherence to project rules (e.g., avoiding global variable leaks, proper `local` scoping).

## 8. Observability Plan
> **Note:** Observability and tracing apply to the **AI developer assistant's Python/LLM pipeline** during addon generation—not to the generated WoW `.lua` addons themselves, which run offline inside Blizzard's sandboxed client with no external network access.

- **End-to-End Tracing (LangSmith):** Every chained run in the assistant records nested spans for intent classification, Pinecone vector retrieval (including similarity scores and retrieved chunk IDs), planning, and final code generation.
- **Key Metrics Tracked:**
  - Retrieval relevance scores (flagging queries where top-k cosine similarity drops below `0.65`).
  - Per-step latency and token usage (identifying which chain step dominates cost/wait time).
  - HITL acceptance vs. rejection rate (tracking how often developers accept, edit, or reject generated plans/code).
- **Feedback Loop:** Rejected HITL outputs and low-scoring traces are saved as new regression examples in the LangSmith dataset.

## 9. Risks, Limitations & Mitigations
| Risk / Limitation | Impact | Mitigation |
|---|---|---|
| **Stale WoW API Documentation** | Blizzard patches deprecate or rename `C_*` APIs every expansion/patch, causing broken code. | Tag Pinecone vectors with patch/expansion metadata and schedule periodic re-indexing from updated API dumps. |
| **Hallucinated APIs or Taint Violations** | Calling protected combat/UI functions causes `ADDON_ACTION_BLOCKED` errors in-game. | Ground generation with RAG, validate API names against a known symbol list, and require HITL review before applying code. |
| **Multi-Step Latency & Token Cost** | A 4-step chain takes longer and uses more input tokens than a single prompt. | Use smaller/faster models for Step 1 (classification) and reserve larger models only for Step 4 (code generation). |
| **No Live In-Game Execution in CLI** | Syntax checks (`luac`) cannot catch runtime WoW client behavior or UI layout bugs. | Clearly state this limitation in the workflow and pair generated code with an in-game `/reload` testing checklist. |
