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

## Source files

Each Mermaid block in Sections B–G is saved here. The file text matches the block in the section.

| File | Section | Diagram |
|---|---|---|
| `01_system_context.mmd` | B | System context |
| `02_components.mmd` | B | Components and containers |
| `03_sequence.mmd` | C | Sequence |
| `04_ai_responsibility.mmd` | D | AI responsibility map |
| `05_ai_execution.mmd` | D | AI execution |
| `06_logical_data_model.mmd` | E | Logical data model |
| `07_data_flow.mmd` | E | Data flow |
| `08_deployment.mmd` | F | Deployment |
| `09_devops_mlops_lifecycle.mmd` | G | DevOps and MLOps lifecycle |

Files 04 and 05 are the AI view. Files 06 and 07 are the data view.
