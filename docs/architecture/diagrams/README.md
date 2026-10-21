# Mandatory diagrams

Diagrams are Mermaid. Every arrow is labelled with its mechanism: REST/HTTPS, SQL, Redis queue, HTTP, or file.

The seven views below are required. They can share a figure only if every view is still obvious.

| # | Diagram | Section | What it must show |
|---|---|---|---|
| 1 | System context | `B_components.md` | Expert, supervisor, CID investigator, administrator, the workstation boundary, and the systems outside it. Scene work, lab instruments, and CID case systems stay outside. |
| 2 | Component | `B_components.md` | `proxy`, `web`, `worker`, `redis`, `postgres`, `ollama`, `mlflow`, `prometheus`, `grafana`. Technology, responsibility, and a labelled interface on every arrow. |
| 3 | Sequence | `C_interfaces.md` | One draft from sign-in to saved result, plus timeout and invalid-output failures. A late result must not overwrite a newer edit. |
| 4 | Data | `E_data.md` | Flows into `postgres`, Git, `mlflow`, and the PDF file location. Entities, keys, and which store holds operational rows versus fictional evaluation artifacts. |
| 5 | AI execution | `D_ai_architecture.md` | Validate → build prompt → HTTP call to `ollama` → check output → save draft or failure. Show the manual-drafting fallback. |
| 6 | Deployment | `F_deployment.md` | Prototype MacBook, native `ollama`, Compose services, three networks, published HTTPS port, internal ports, volumes, and startup order. The Ubuntu production target is described in the text. |
| 7 | DevOps and MLOps lifecycle | `G_devops_mlops.md` | Software path (branch, CI, release) separate from the model path (MLflow, gates, champion, monitor, rollback). |
