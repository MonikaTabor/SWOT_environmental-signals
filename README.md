# SWOT_environmental-signals | teleology-engine
An analytical module for **identifying and verifying signals within a teleological, system-level paradigm** (`O/T` inputs for a SWOT analysis of the `XYZ` organization/ecosystem).

## Core Premise: System-Level Teleology

In this paradigm, **teleology (*telos*) is a property of the system of interacting signals, not of an isolated signal**.
Individual signals are evaluated as partial inputs within the ecosystem; their strategic meaning only emerges through their mutual interactions (`REINFORCES`, `CANCELS_OUT`, `TENSION`) and the overarching trajectory of the system.

## Package Architecture

- `quarterly_input_contract.json` — flexible quarterly input: `XYZ` organization context and `driver_id` tags for schema compatibility.
- `ai_review_template.md` — AI review prompt template implementing the **4-step System-Level Teleology Execution Protocol (v2.0)**: Ecosystem Field Scan (no driver silos) → Interaction Network → System-Level Teleology Synthesis (`system_teleology`) → Contextual Assessment.
- `llm_signal_generator.py` — adapter connecting the quarterly contract and prompt template to any LLM. Validates structure, driver membership, interaction references, and the required `system_teleology` block.
- `teleology_swot.py` — `DynamicMasterdata` and `TeleologicalSwotEngine`: validates two independent labels (`environment_label`, `strategy_label` for impact to the currently adopted `XYZ` strategy), validates score/weight ranges, preserves explicit pair interactions (`REINFORCES`, `CANCELS_OUT`, `TENSION`), evaluates `system_teleology`, builds the `graph_view` layer, and prints a formatted report (`format_print_report`).
- `examples/signals_masterdata.json` — offline reference example (15 signals `T01`–`T15`, 7 pair interactions, and a `system_teleology` summary) for testing without an API key.

## Running Offline (No API Key)

```bash
python teleology_swot.py
```

## Running the Prompt Preview (No API Key)

```bash
python llm_signal_generator.py
```

## Connecting a Real LLM (Optional)

In `llm_signal_generator.py`, replace `stub_llm` with a `(prompt: str) -> str` callable invoking your chosen API (e.g., Gemini, OpenAI, Anthropic, or a local model) and pass it to `run_end_to_end(...)`.
