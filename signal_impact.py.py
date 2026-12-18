from dataclasses import dataclass, field
from typing import List, Dict, Literal, Any, Optional
from pathlib import Path
import json

EnvLabel = Literal["ENV_OPPORTUNITY", "ENV_THREAT", "ENV_NEUTRAL"]
StratLabel = Literal["STRAT_OPPORTUNITY", "STRAT_THREAT", "STRAT_NEUTRAL"]
InteractionType = Literal["REINFORCES", "CANCELS_OUT", "TENSION"]
DivergenceMode = Literal["SEPARATE_SECTION", "DUPLICATE", "BY_STRATEGY"]


@dataclass
class Driver:
    id: str
    type: str
    question: str
    focus_areas: List[str]


@dataclass
class RawBrainstormSignal:
    id: str
    driver_id: str
    statement: str
    mechanism: str = ""
    horizon: str = "MEDIUM_TERM"
    evidence_indicators: List[str] = field(default_factory=list)


@dataclass
class TeleologicalAssessment:
    signal_id: str
    environment_score: float
    strategy_impact_score: float
    strategy_impact_weight: float
    environment_rationale: str = ""
    strategy_rationale: str = ""

    def __post_init__(self) -> None:
        if not -1.0 <= self.environment_score <= 1.0:
            raise ValueError(
                f"Signal '{self.signal_id}': environment_score {self.environment_score} outside [-1.0, 1.0]."
            )
        if not -1.0 <= self.strategy_impact_score <= 1.0:
            raise ValueError(
                f"Signal '{self.signal_id}': strategy_impact_score {self.strategy_impact_score} outside [-1.0, 1.0]."
            )
        if not 0.0 <= self.strategy_impact_weight <= 1.0:
            raise ValueError(
                f"Signal '{self.signal_id}': strategy_impact_weight {self.strategy_impact_weight} outside [0.0, 1.0]."
            )


@dataclass
class SignalInteraction:
    signal_a_id: str
    signal_b_id: str
    interaction_type: InteractionType
    reasoning: str


class DynamicMasterdata:
    """
    Dynamic masterdata object for any XYZ ecosystem.
    Loads the signal pool, pair interactions, and system-level teleology,
    filtering signals against the contract's active drivers.
    """

    def __init__(
        self,
        contract_data: Dict[str, Any],
        masterdata_signals: List[Dict[str, Any]],
        masterdata_interactions: Optional[List[Dict[str, Any]]] = None,
        system_teleology: Optional[Dict[str, Any]] = None,
    ):
        self.period: str = contract_data["period"]
        self.organization_id: str = contract_data["organization_id"]
        self.intake_context: Dict[str, Any] = contract_data["intake_context"]
        self.drivers: List[Driver] = [Driver(**d) for d in contract_data["drivers"]]
        self.allowed_interactions: List[str] = contract_data.get(
            "allowed_interactions", ["REINFORCES", "CANCELS_OUT", "TENSION"]
        )
        self._active_driver_ids = {d.id for d in self.drivers}
        self._raw_pool = masterdata_signals
        self._interactions_pool = masterdata_interactions or []
        self.system_teleology: Dict[str, Any] = system_teleology or {
            "overall_telos": "Not defined — teleology must be evaluated across the full system of signals.",
            "dominant_dynamics": [],
            "systemic_tensions": [],
        }
        self.filtered_out_count: int = sum(
            1 for s in self._raw_pool if s.get("driver_id") not in self._active_driver_ids
        )

    @classmethod
    def from_files(cls, contract_path: str | Path, masterdata_path: str | Path) -> "DynamicMasterdata":
        contract_data = json.loads(Path(contract_path).read_text(encoding="utf-8"))
        md_data = json.loads(Path(masterdata_path).read_text(encoding="utf-8"))
        return cls(
            contract_data=contract_data,
            masterdata_signals=md_data.get("signals", []),
            masterdata_interactions=md_data.get("interactions", []),
            system_teleology=md_data.get("system_teleology"),
        )

    def pull_signals(self) -> List[RawBrainstormSignal]:
        return [
            RawBrainstormSignal(
                id=s["id"],
                driver_id=s["driver_id"],
                statement=s["statement"],
                mechanism=s.get("mechanism", ""),
                horizon=s.get("horizon", "MEDIUM_TERM"),
                evidence_indicators=s.get("evidence_indicators", []),
            )
            for s in self._raw_pool
            if s.get("driver_id") in self._active_driver_ids
        ]

    def pull_assessments(self, active_ids: set[str]) -> List[TeleologicalAssessment]:
        assessments = []
        found_ids = set()
        for s in self._raw_pool:
            if s["id"] not in active_ids:
                continue
            if "environment_assessment" not in s or "strategy_impact_assessment" not in s:
                raise ValueError(
                    f"Signal '{s['id']}' is missing 'environment_assessment' or 'strategy_impact_assessment'."
                )
            env = s["environment_assessment"]
            strat = s["strategy_impact_assessment"]
            assessments.append(
                TeleologicalAssessment(
                    signal_id=s["id"],
                    environment_score=float(env["score"]),
                    strategy_impact_score=float(strat["score"]),
                    strategy_impact_weight=float(strat["weight"]),
                    environment_rationale=env.get("rationale", ""),
                    strategy_rationale=strat.get("rationale", ""),
                )
            )
            found_ids.add(s["id"])

        missing = active_ids - found_ids
        if missing:
            raise ValueError(f"Missing assessments for active signals: {sorted(missing)}")
        return assessments

    def pull_interactions(self, active_ids: set[str]) -> List[SignalInteraction]:
        return [
            SignalInteraction(
                signal_a_id=i["signal_a_id"],
                signal_b_id=i["signal_b_id"],
                interaction_type=i["interaction_type"],
                reasoning=i["reasoning"],
            )
            for i in self._interactions_pool
            if i["signal_a_id"] in active_ids
            and i["signal_b_id"] in active_ids
            and i["interaction_type"] in self.allowed_interactions
        ]


class TeleologicalSwotEngine:
    """
    Evaluates signals as interacting components of a system.
    Teleology (telos) is treated as a system-level property emerging from pair interactions,
    not as an isolated attribute of any single signal.
    """

    def __init__(self, masterdata: DynamicMasterdata, threshold: float = 0.2):
        self.md = masterdata
        self.threshold = threshold

    def _to_env_label(self, value: float) -> EnvLabel:
        if value > self.threshold:
            return "ENV_OPPORTUNITY"
        if value < -self.threshold:
            return "ENV_THREAT"
        return "ENV_NEUTRAL"

    def _to_strat_label(self, value: float) -> StratLabel:
        if value > self.threshold:
            return "STRAT_OPPORTUNITY"
        if value < -self.threshold:
            return "STRAT_THREAT"
        return "STRAT_NEUTRAL"

    def generate_trends(self) -> Dict[str, Any]:
        signals = self.md.pull_signals()
        active_ids = {s.id for s in signals}
        assessments = self.md.pull_assessments(active_ids)
        interactions = self.md.pull_interactions(active_ids)

        by_driver: Dict[str, List[Dict[str, Any]]] = {d.id: [] for d in self.md.drivers}
        for s in signals:
            by_driver[s.driver_id].append({
                "id": s.id,
                "statement": s.statement,
                "mechanism": s.mechanism,
                "horizon": s.horizon,
                "evidence_indicators": s.evidence_indicators,
            })

        signal_map = {s.id: s for s in signals}
        evaluated = []
        for a in assessments:
            sig = signal_map[a.signal_id]
            evaluated.append({
                "id": sig.id,
                "driver_id": sig.driver_id,
                "statement": sig.statement,
                "environment_label": self._to_env_label(a.environment_score),
                "environment_score": a.environment_score,
                "environment_rationale": a.environment_rationale,
                "strategy_label": self._to_strat_label(a.strategy_impact_score),
                "strategy_impact_score": a.strategy_impact_score,
                "strategy_impact_weight": a.strategy_impact_weight,
                "strategy_rationale": a.strategy_rationale,
            })

        return {
            "module": "teleological_trend_generation",
            "period": self.md.period,
            "organization_id": self.md.organization_id,
            "intake_context": self.md.intake_context,
            "active_drivers": [d.id for d in self.md.drivers],
            "filtered_out_signals_count": self.md.filtered_out_count,
            "system_teleology": self.md.system_teleology,
            "phase_1_brainstorming": {
                "total_signals": len(signals),
                "signals_by_driver": by_driver,
            },
            "phase_2_verification": {
                "evaluated_signals": evaluated,
                "signal_interactions": [
                    {
                        "pair": [i.signal_a_id, i.signal_b_id],
                        "type": i.interaction_type,
                        "reasoning": i.reasoning,
                    }
                    for i in interactions
                ],
            },
            "graph_view": {
                "note": "Presentation layer only — visualizes the interacting system without modifying scores or labels.",
                "edges": [
                    {"from": i.signal_a_id, "to": i.signal_b_id, "label": i.interaction_type}
                    for i in interactions
                ],
            },
        }

    def format_print_report(
        self,
        result: Dict[str, Any],
        divergence_mode: DivergenceMode = "SEPARATE_SECTION",
    ) -> str:
        """Formats a readable console report leading with system-level teleology."""
        opportunities: List[Dict[str, Any]] = []
        threats: List[Dict[str, Any]] = []
        divergences: List[Dict[str, Any]] = []
        neutrals: List[Dict[str, Any]] = []

        for s in result["phase_2_verification"]["evaluated_signals"]:
            env_l = s["environment_label"]
            strat_l = s["strategy_label"]

            if env_l == "ENV_OPPORTUNITY" and strat_l == "STRAT_OPPORTUNITY":
                opportunities.append(s)
            elif env_l == "ENV_THREAT" and strat_l == "STRAT_THREAT":
                threats.append(s)
            elif env_l == "ENV_NEUTRAL" or strat_l == "STRAT_NEUTRAL":
                neutrals.append(s)
            else:
                if divergence_mode == "SEPARATE_SECTION":
                    divergences.append(s)
                elif divergence_mode == "DUPLICATE":
                    if env_l == "ENV_OPPORTUNITY" or strat_l == "STRAT_OPPORTUNITY":
                        opportunities.append(s)
                    if env_l == "ENV_THREAT" or strat_l == "STRAT_THREAT":
                        threats.append(s)
                elif divergence_mode == "BY_STRATEGY":
                    if strat_l == "STRAT_OPPORTUNITY":
                        opportunities.append(s)
                    else:
                        threats.append(s)

        def _fmt_lines(items: List[Dict[str, Any]]) -> List[str]:
            if not items:
                return ["  (none)"]
            return [
                f"  - [{x['id']} | {x['driver_id']}] {x['statement']}\n"
                f"      Environment: {x['environment_label']} ({x['environment_score']:+.2f}) — {x['environment_rationale']}\n"
                f"      Strategy Impact: {x['strategy_label']} ({x['strategy_impact_score']:+.2f}, weight: {x['strategy_impact_weight']:.2f}) — {x['strategy_rationale']}"
                for x in items
            ]

        sys_tel = result.get("system_teleology", {})
        opp_header = (
            f"[ALIGNED OPPORTUNITIES — {len(opportunities)}]"
            if divergence_mode == "SEPARATE_SECTION"
            else f"[OPPORTUNITIES ({divergence_mode}) — {len(opportunities)}]"
        )
        thr_header = (
            f"[ALIGNED THREATS — {len(threats)}]"
            if divergence_mode == "SEPARATE_SECTION"
            else f"[THREATS ({divergence_mode}) — {len(threats)}]"
        )

        lines = [
            f"=== SWOT REPORT (SYSTEM TELEOLOGY) | {result['organization_id']} | {result['period']} ===",
            f"Active drivers: {', '.join(result['active_drivers'])}",
            f"Total signals (Phase 1): {result['phase_1_brainstorming']['total_signals']} (filtered out: {result['filtered_out_signals_count']})",
            "",
            "[SYSTEM-LEVEL TELEOLOGY]",
            f"  Overall telos: {sys_tel.get('overall_telos', '')}",
        ]

        if sys_tel.get("dominant_dynamics"):
            lines.append("  Dominant dynamics:")
            for d in sys_tel["dominant_dynamics"]:
                lines.append(f"    * {d}")

        if sys_tel.get("systemic_tensions"):
            lines.append("  Systemic tensions:")
            for t in sys_tel["systemic_tensions"]:
                lines.append(f"    * {t}")

        lines += [
            "",
            opp_header,
            *_fmt_lines(opportunities),
            "",
            thr_header,
            *_fmt_lines(threats),
        ]

        if divergence_mode == "SEPARATE_SECTION":
            lines += [
                "",
                f"[DIVERGENCES FOR REVIEW — {len(divergences)}]",
                *_fmt_lines(divergences),
            ]

        lines += [
            "",
            f"[NEUTRAL — {len(neutrals)}]",
            *_fmt_lines(neutrals),
            "",
            f"[PAIR INTERACTIONS — {len(result['phase_2_verification']['signal_interactions'])}]",
        ]

        for inter in result["phase_2_verification"]["signal_interactions"]:
            a_id, b_id = inter["pair"]
            lines.append(f"  - {a_id} <-> {b_id} [{inter['type']}]: {inter['reasoning']}")

        return "\n".join(lines)


if __name__ == "__main__":
    masterdata = DynamicMasterdata.from_files(
        contract_path="quarterly_input_contract.json",
        masterdata_path="examples/signals_masterdata.json",
    )
    engine = TeleologicalSwotEngine(masterdata=masterdata)
    result = engine.generate_trends()
    print(engine.format_print_report(result, divergence_mode="SEPARATE_SECTION"))