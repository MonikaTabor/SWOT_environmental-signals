from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Optional
import json

from teleology_swot import DynamicMasterdata, TeleologicalSwotEngine


@dataclass
class LLMSignalGenerator:
    """
    Adapter connecting quarterly_input_contract.json + ai_review_template.md
    to the TeleologicalSwotEngine.

    llm_callable: a (prompt: str) -> str function returning valid JSON
                  (e.g., a wrapper around a chosen model API or local model).
    """

    template_path: Path
    llm_callable: Callable[[str], str]

    def build_prompt(self, contract_data: Dict[str, Any]) -> str:
        """Injects a specific XYZ ecosystem contract into the AI review template."""
        template = self.template_path.read_text(encoding="utf-8")
        contract_json = json.dumps(contract_data, indent=2, ensure_ascii=False)
        active_driver_ids = [d["id"] for d in contract_data.get("drivers", [])]
        allowed_interactions = contract_data.get(
            "allowed_interactions", ["REINFORCES", "CANCELS_OUT", "TENSION"]
        )

        prompt = template.replace("{{quarterly_input_contract_json}}", contract_json)
        prompt += (
            "\n\n---\n"
            "CONSTRAINTS:\n"
            f"- Every signal's `driver_id` MUST be one of: {active_driver_ids}\n"
            f"- Every interaction's `interaction_type` MUST be one of: {allowed_interactions}\n"
            "- Every `signal_a_id` and `signal_b_id` in `interactions` MUST exist in `signals`.\n"
            "- Scores MUST be in [-1.0, 1.0]; weights MUST be in [0.0, 1.0].\n"
            "- `system_teleology` MUST describe the emergent purpose (telos) of the WHOLE system of signals, not individual signals in isolation.\n\n"
            "REQUIRED OUTPUT FORMAT: Return only a raw JSON object "
            "(no markdown ```json fences) matching this schema:\n"
            "{\n"
            '  "schema_version": "2.0",\n'
            '  "system_teleology": {\n'
            '    "overall_telos": "...",\n'
            '    "dominant_dynamics": ["..."],\n'
            '    "systemic_tensions": ["..."]\n'
            '  },\n'
            '  "signals": [\n'
            "    {\n"
            '      "id": "T01",\n'
            '      "driver_id": "<id from contract.drivers>",\n'
            '      "statement": "...",\n'
            '      "mechanism": "...",\n'
            '      "horizon": "SHORT_TERM | MEDIUM_TERM | LONG_TERM",\n'
            '      "evidence_indicators": ["..."],\n'
            '      "environment_assessment": {"score": 0.0, "rationale": "..."},\n'
            '      "strategy_impact_assessment": {"score": 0.0, "weight": 0.5, "rationale": "..."}\n'
            "    }\n"
            "  ],\n"
            '  "interactions": [\n'
            "    {\n"
            '      "signal_a_id": "T01",\n'
            '      "signal_b_id": "T02",\n'
            '      "interaction_type": "REINFORCES | CANCELS_OUT | TENSION",\n'
            '      "reasoning": "..."\n'
            "    }\n"
            "  ]\n"
            "}\n"
        )
        return prompt

    @staticmethod
    def _extract_json(raw_text: str) -> Dict[str, Any]:
        """Strips optional ```json ... ``` fences and parses the LLM response."""
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines[-1].strip().startswith("```"):
                lines = lines[1:-1]
            else:
                lines = lines[1:]
            cleaned = "\n".join(lines).strip()
        return json.loads(cleaned)

    @staticmethod
    def _validate_masterdata(masterdata_dict: Dict[str, Any], contract_data: Dict[str, Any]) -> None:
        """Validates structure, non-empty signals, driver membership, interaction references, and system_teleology."""
        signals = masterdata_dict.get("signals")
        if not isinstance(signals, list) or len(signals) == 0:
            raise ValueError("LLM response must contain a non-empty 'signals' list.")

        sys_tel = masterdata_dict.get("system_teleology")
        if not isinstance(sys_tel, dict) or not sys_tel.get("overall_telos"):
            raise ValueError(
                "LLM response must include 'system_teleology' with a non-empty 'overall_telos' describing the whole system."
            )

        active_driver_ids = {d["id"] for d in contract_data.get("drivers", [])}
        signal_ids = set()
        for s in signals:
            sid = s.get("id")
            did = s.get("driver_id")
            if not sid:
                raise ValueError("Each signal must include a non-empty 'id'.")
            if did not in active_driver_ids:
                raise ValueError(
                    f"Signal '{sid}' references unknown driver_id '{did}'. "
                    f"Allowed: {sorted(active_driver_ids)}."
                )
            signal_ids.add(sid)

        allowed_interactions = set(
            contract_data.get("allowed_interactions", ["REINFORCES", "CANCELS_OUT", "TENSION"])
        )
        for inter in masterdata_dict.get("interactions", []):
            a_id = inter.get("signal_a_id")
            b_id = inter.get("signal_b_id")
            itype = inter.get("interaction_type")
            if a_id not in signal_ids or b_id not in signal_ids:
                raise ValueError(
                    f"Interaction ({a_id}, {b_id}) references a signal ID not present in 'signals'."
                )
            if itype not in allowed_interactions:
                raise ValueError(
                    f"Interaction ({a_id}, {b_id}) uses disallowed type '{itype}'. "
                    f"Allowed: {sorted(allowed_interactions)}."
                )

    def generate_masterdata(
        self,
        contract_data: Dict[str, Any],
        save_to: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Runs the System-Level Teleology protocol via the LLM, validates the result, and returns a signals_masterdata dict."""
        prompt = self.build_prompt(contract_data)
        raw_response = self.llm_callable(prompt)
        masterdata_dict = self._extract_json(raw_response)

        self._validate_masterdata(masterdata_dict, contract_data)

        if save_to is not None:
            save_to.write_text(
                json.dumps(masterdata_dict, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        return masterdata_dict


def run_end_to_end(
    contract_path: str | Path,
    template_path: str | Path,
    llm_callable: Callable[[str], str],
    output_masterdata_path: Optional[str | Path] = None,
    divergence_mode: str = "SEPARATE_SECTION",
) -> str:
    """Full pipeline: contract -> LLM (system-level signal generation) -> validation -> print."""
    contract_data = json.loads(Path(contract_path).read_text(encoding="utf-8"))
    generator = LLMSignalGenerator(
        template_path=Path(template_path),
        llm_callable=llm_callable,
    )
    generated_md = generator.generate_masterdata(
        contract_data=contract_data,
        save_to=Path(output_masterdata_path) if output_masterdata_path else None,
    )

    md = DynamicMasterdata(
        contract_data=contract_data,
        masterdata_signals=generated_md.get("signals", []),
        masterdata_interactions=generated_md.get("interactions", []),
        system_teleology=generated_md.get("system_teleology", {}),
    )
    engine = TeleologicalSwotEngine(masterdata=md)
    result = engine.generate_trends()
    return engine.format_print_report(result, divergence_mode=divergence_mode)


if __name__ == "__main__":
    def stub_llm(prompt: str) -> str:
        raise RuntimeError(
            "Replace stub_llm with a real LLM API callable "
            f"to generate signals (prompt length: {len(prompt)} characters)."
        )

    contract = Path("quarterly_input_contract.json")
    template = Path("ai_review_template.md")

    gen = LLMSignalGenerator(template_path=template, llm_callable=stub_llm)
    preview_prompt = gen.build_prompt(json.loads(contract.read_text(encoding="utf-8")))
    print("=== PROMPT PREVIEW (first 600 chars) ===")
    print(preview_prompt[:600] + "\n...")