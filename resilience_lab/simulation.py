"""A deterministic, in-memory incident exercise with no external effects."""

from dataclasses import asdict, dataclass
from typing import Any
import unicodedata


@dataclass(frozen=True)
class Observation:
    service: str
    restart_count: int
    cpu_percent: int
    memory_percent: int


@dataclass(frozen=True)
class Diagnosis:
    hypothesis: str
    evidence: tuple[str, ...]
    recommended_action: str


SCENARIOS = {
    "healthy": Observation("checkout", 0, 30, 45),
    "process-restarts": Observation("checkout", 3, 30, 45),
    "high-cpu": Observation("checkout", 0, 95, 45),
    "high-memory": Observation("checkout", 0, 30, 96),
}


def diagnose(observation: Observation) -> Diagnosis:
    """Summarize a sample using transparent rules, without taking action."""
    if observation.memory_percent >= 90:
        return Diagnosis("high memory usage", ("memory at or above 90%",), "investigate memory usage")
    if observation.restart_count > 0:
        return Diagnosis("process restart detected", ("restart count is greater than zero",), "inspect restart cause")
    if observation.cpu_percent >= 90:
        return Diagnosis("high CPU usage", ("CPU at or above 90%",), "investigate CPU usage")
    return Diagnosis("no anomaly detected", (), "continue monitoring")


def run_scenario(name: str) -> dict[str, Any]:
    """Return an incident report from a named synthetic observation."""
    observation = SCENARIOS[name]
    return build_report(observation, name)


def observation_from_dict(data: object) -> Observation:
    """Validate untrusted JSON before constructing an observation."""
    if not isinstance(data, dict):
        raise ValueError("observation must be a JSON object")
    fields = {"service", "restart_count", "cpu_percent", "memory_percent"}
    if set(data) != fields:
        raise ValueError("expected exactly: service, restart_count, cpu_percent, memory_percent")
    service = data["service"]
    if not isinstance(service, str) or not service.strip() or len(service) > 100:
        raise ValueError("service must be a non-empty string of at most 100 characters")
    for field in ("restart_count", "cpu_percent", "memory_percent"):
        value = data[field]
        if type(value) is not int or value < 0:
            raise ValueError(f"{field} must be a non-negative integer")
        if field != "restart_count" and value > 100:
            raise ValueError(f"{field} must not exceed 100")
    return Observation(service, data["restart_count"], data["cpu_percent"], data["memory_percent"])


def build_report(observation: Observation, scenario: str | None = None) -> dict[str, Any]:
    """Produce an advisory report; no action is taken."""
    return {
        "mode": "simulation",
        "scenario": scenario,
        "observation": asdict(observation),
        "diagnosis": asdict(diagnose(observation)),
        "actions_executed": [],
    }


_CONTROL_CATEGORIES = {"Cc", "Cf", "Zl", "Zp"}


def _escape_text(value: str) -> str:
    """Escape control, format, and line-separator characters for single-line text output."""
    return "".join(
        ch.encode("unicode_escape").decode("ascii")
        if ch == "\\" or unicodedata.category(ch) in _CONTROL_CATEGORIES
        else ch
        for ch in value
    )


def format_report(report: dict[str, Any]) -> str:
    """Render an incident report as a deterministic, human-readable summary."""
    observation = report["observation"]
    diagnosis = report["diagnosis"]
    scenario = report["scenario"] if report["scenario"] is not None else "none"
    service = _escape_text(observation["service"])
    evidence = "; ".join(diagnosis["evidence"]) if diagnosis["evidence"] else "none"
    actions = ", ".join(report["actions_executed"]) if report["actions_executed"] else "none"
    return "\n".join([
        f"Mode: {report['mode']}",
        f"Scenario: {scenario}",
        f"Service: {service}",
        (
            f"Observation: restarts={observation['restart_count']}, "
            f"cpu={observation['cpu_percent']}%, "
            f"memory={observation['memory_percent']}%"
        ),
        f"Hypothesis: {diagnosis['hypothesis']}",
        f"Evidence: {evidence}",
        f"Recommendation (advisory): {diagnosis['recommended_action']}",
        f"Actions executed: {actions}",
    ])
