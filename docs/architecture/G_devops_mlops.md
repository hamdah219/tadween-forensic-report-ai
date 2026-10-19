# G. DevOps, MLOps, and lifecycle

Outline only. This section is worth 10 points.

Keep the software release path separate from the model, prompt, and template path.

## DevOps

- Git branch per feature, pull request, review, green CI, merge, tagged release.
- CI is GitLab CI on an internal server: Ruff, pytest, pytest-cov.
- Tests use fictional data and a separate database.
- Simulated `ollama` responses cover timeout and invalid output in CI.
- Build artifact is the Compose stack with pinned image versions.
- Dependency lock: the proposal allows `environment.yml` or `pyproject.toml`. The choice is open.
- Where the Git remote lives is open. The proposal names GitHub flow and GitLab CI.

## MLOps

Flow: prepare fictional cases → compare versions in `mlflow` → pass quality gates → expert review → owner approval → deploy → monitor → roll back.

- `mlflow` records parameters, metrics, fictional artifacts, and the accept or reject decision.
- Parameters: model, prompt, template, dataset, commit, temperature, seed, hardware, reason for the change.
- Metrics: factual support, omissions, critical errors, readability, generation time, memory.
- Two comparisons to specify: Mistral-7B-Instruct-v0.3 vs Qwen3-8B, and the baseline prompt vs the limitation-preserving prompt.
- Held-out cases are not used to tune the prompt.
- A behavior change is a new model, prompt, template, or `ollama` version. Each one goes through the same gates.
- Pandas and plotnine build evaluation charts that are saved in `mlflow`. They are not runtime services.

## Gates and rollback

| Gate | Blocks release when |
|---|---|
| Data | Invalid inputs would reach the model |
| Model | Factual support below 95%, or any critical error |
| Fairness and safety | Biased wording, or a prompt injection succeeds |
| System | P90 generation time above 120 seconds, or out of memory |
| Business | Reported to the owner. It informs the decision. It does not hide a failed quality gate. |

- The release manifest links application version, model checksum, prompt version, template version, dataset version, and the MLflow run.
- The approved manifest is the champion.
- Rollback restores the previous manifest. Case rows and audit rows stay.
- One rollback is demonstrated later. This section specifies the steps.
