# SWOT_environmental-signals | teleology-engine

  An analytical module for **identifying and verifying signals within a teleological paradigm** (`O/T` inputs for a SWOT analysis of the `XYZ` organization/ecosystem).

## Package Architecture

- `quarterly_input_contract.json` — flexible quarterly input: `XYZ` organization context and active `driver_id` definitions.
- `ai_review_template.md` — AI review prompt template implementing Phase 1 (Search / Brainstorming with deferred identification) and Phase 2 (dual-perspective verification: Environment vs. Impact to the currently adopted `XYZ` strategy + pair interactions).
- `llm_signal_generator.py` — adapter connecting the quarterly contract and prompt template to any LLM (generates a domain-specific `signals_masterdata` object with strict schema and driver validation).
- `teleology_swot.py` — `DynamicMasterdata` and `TeleologicalSwotEngine`: validates two independent labels (`environment_label`, `strategy_label` for impact to the currently adopted `XYZ` strategy), validates score/weight ranges, preserves explicit pair interactions (`REINFORCES`, `CANCELS_OUT`, `TENSION`), builds the `graph_view` layer, and prints a formatted report (`format_print_report`).
- `examples/signals_masterdata.json` — offline reference example (15 signals `T01`–`T15` + 7 interactions) for testing without an API key.

## Running Offline (No API Key)

```bash
python teleology_swot.py
