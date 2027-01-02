# Resilience Lab

![Resilience Lab logo](assets/resilience-lab-logo.png)

A local-first open-source lab for exploring service failures and practicing evidence-based incident investigation. It turns synthetic observations into explainable reports without touching infrastructure.

> **Early-stage project:** the CLI analyzes individual observations and recorded exercises, and evaluates its rules on labeled cases. Kubernetes fault injection, real telemetry, AI diagnosis, dashboards and remediation are **not implemented**. This is an educational project, not a production incident-response tool.

## Problem and objectives

Distributed systems produce overlapping signals, making incidents hard to investigate and compare. Resilience Lab aims to make failure exercises reproducible, diagnoses explainable, and contributions approachable. Its long-term goal is to evaluate deterministic and AI-assisted approaches using labeled evidence, while keeping disruptive actions explicitly isolated and controlled.

## Quick start

Requires Python 3.10 or newer. The CLI and tests use only the Python standard library; no cluster, cloud account, API key, or package installation is required.

```sh
git clone https://github.com/yash12991/resilience-lab.git
cd resilience-lab
python3 -m resilience_lab.cli --scenario high-cpu
python3 -m resilience_lab.cli --file examples/high-cpu.json
python3 -m resilience_lab.cli --exercise examples/recovery-exercise.json
python3 -m unittest discover -s tests -v
```

Built-in scenarios: `healthy`, `process-restarts`, `high-cpu`, and `high-memory`. The file input accepts one JSON object with exactly these fields:

```json
{
  "service": "checkout",
  "restart_count": 0,
  "cpu_percent": 95,
  "memory_percent": 40
}
```

`service` must be a non-empty string of at most 100 characters. Counts are non-negative integers; percentages are integers between 0 and 100. The output is JSON. For the example above, the diagnosis includes:

```json
{
  "hypothesis": "high CPU usage",
  "evidence": ["CPU at or above 90%"],
  "recommended_action": "investigate CPU usage"
}
```

The report also includes the input observation, `mode`, `scenario` and an empty `actions_executed` list. A file-based report uses a null scenario. Recommendations are advisory only; no actions are executed. Rules prioritize memory, then restarts, then CPU. These thresholds are illustrative, not validated root-cause analysis.

Pass `--format text` with `--scenario` or `--file` for a concise, deterministic human-readable report instead of the default JSON output:

```sh
python3 -m resilience_lab.cli --scenario high-cpu --format text
```

```text
Mode: simulation
Scenario: high-cpu
Service: checkout
Observation: restarts=0, cpu=95%, memory=45%
Hypothesis: high CPU usage
Evidence: CPU at or above 90%
Recommendation (advisory): investigate CPU usage
Actions executed: none
```

### Compare synthetic observations

Run these from the repository root. Each incident changes just one signal from the healthy baseline, so you can see what changes `diagnosis.hypothesis`:

```sh
python3 -m resilience_lab.cli --file examples/healthy.json
python3 -m resilience_lab.cli --file examples/process-restarts.json
python3 -m resilience_lab.cli --file examples/high-memory.json
```

| File | What to look for | Expected hypothesis |
| --- | --- | --- |
| `healthy.json` | No restarts, CPU at 30% and memory at 40% | `no anomaly detected` |
| `process-restarts.json` | A single restart with unchanged CPU and memory | `process restart detected` |
| `high-memory.json` | Memory exactly at the 90% threshold, with no restarts | `high memory usage` |

### Recorded exercises

The exercise command analyzes an ordered sequence of synthetic observations for one service. See [the example](examples/recovery-exercise.json): it starts healthy, observes high CPU, and ends healthy. Each sample needs an ISO 8601 timestamp with a timezone and a valid observation; timestamps must be strictly increasing. An exercise accepts 1 to 1,000 samples.

The report provides a diagnosis for each sample and one outcome: `no_anomaly` when no sample triggers a rule, `unresolved` when the last sample triggers one, or `recovered` when a prior sample triggered a rule and the last does not. These outcomes describe only the submitted samples. They do not prove sustained recovery, identify the cause, or imply that remediation occurred.

### Evaluate the diagnosis rules

Run the [eight synthetic cases](examples/evaluation.json) offline to check threshold values and which rule wins when signals overlap.

```sh
python3 -m resilience_lab.cli --evaluate examples/evaluation.json
```

```json
{"total": 8, "correct": 8, "incorrect": 0, "mismatches": []}
```

Supply a JSON array. Each case needs a unique, non-empty string `id`, an `observation` in the format above and an `expected_hypothesis` of `no anomaly detected`, `high CPU usage`, `process restart detected` or `high memory usage`. Only the hypothesis is compared. Each mismatch includes the case ID and both hypotheses.

An empty array returns zero counts. An invalid case stops the run with its one-based position and no partial score. The counts measure agreement on the supplied fixture only. They cannot establish real-world accuracy or recovery performance.

## How it works

```text
Built-in scenario, observation, recorded exercise or labeled cases
             |
       Validate input
             |
 Diagnose each observation
             |
  Summarize outcome or compare hypotheses
             |
        JSON report
```

**Tech stack:** Python 3.10+, Python standard library and GitHub Actions. Planned integrations will be proposed and reviewed separately.

## Contribute

Pick a task from the [open issues](https://github.com/yash12991/resilience-lab/issues), read [CONTRIBUTING.md](CONTRIBUTING.md), and follow the [code of conduct](CODE_OF_CONDUCT.md). The [roadmap](docs/ROADMAP.md) distinguishes future ideas from what works today.

If you find Resilience Lab useful, consider starring the repository to help others discover it.

## Safety

The current CLI processes provided observations locally and does not connect to infrastructure. Use synthetic or appropriately sanitized data; do not commit private incident records or secrets. Future integrations must default to simulation and require explicit authorization, isolated targets, least-privilege access and stop controls before disruptive operations. See [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE).
