# Experiment 05 — full Compose stack with one alert firing

Question: does the Section F stack start healthy through `proxy`, scrape metrics, rate-limit login, fire the `ollama_up` Grafana alert when Ollama stops, and accept one host MLflow run?

## Setup

Prerequisites: Docker Desktop, Terraform networks/volumes applied, filled `.env`, self-signed certs, native Ollama on the Mac.

```bash
# from repository root
./scripts/generate_dev_certs.sh
terraform -chdir=infra/terraform apply
docker compose up -d
```

Grafana: `http://127.0.0.1:3000` (admin / `GRAFANA_ADMIN_PASSWORD`).  
MLflow: `http://127.0.0.1:5000`.  
App via proxy: `https://localhost/` (self-signed).

## Commands (T1–T6)

Raw outputs are under `results/`.

### T1 — all services healthy

```bash
docker compose down
time docker compose up -d
docker compose ps
```

### T2 — proxy HTTPS health, HTTP redirect, metrics blocked

```bash
curl -sk -o /dev/null -w '%{http_code}\n' https://localhost/health
curl -s -o /dev/null -w '%{http_code}\n' http://localhost/health
curl -sk -o /dev/null -w '%{http_code}\n' https://localhost/metrics
```

### T3 — Prometheus targets

```bash
docker compose exec -T prometheus wget -qO- http://127.0.0.1:9090/api/v1/targets
```

### T4 — login rate limit

Primary run: valid CSRF token and a wrong password (login form with an error, then 429).

```bash
# GET /login/ once for csrfmiddlewaretoken and session cookie, wait ~65 s for the
# rate-limit window, then POST eight times with username=expert1 and a wrong password.
```

Evidence: `results/t4_rate_limit.txt`, `results/t4_attempt1_body_snippet.html`.

Note (earlier run without CSRF): POSTs without a token returned 403 for attempts 1–5, then 429. Saved as `results/t4_rate_limit_csrf_only_note.txt`.

### T5 — stop Ollama, alert, banner, restart

```bash
osascript -e 'quit app "Ollama"' || true
# poll Prometheus ollama_up{job="worker"} and Grafana rule "Ollama down"
# open findings page and confirm unavailable / template-only banner
open -a Ollama
```

Detection chain (worst case → measured):

1. `worker` checks Ollama every **30 s** and sets `ollama_up`.
2. Grafana rule `Ollama down` requires `ollama_up = 0` for **60 s** (`for: 1m`).
3. The alert group evaluates every **30 s**.

Worst case ≈ 30 + 60 + 30 = **120 s**. Measured time to firing: **70.7 s**.

The recorded `0.2 s` until `ollama_up = 0` is **not meaningful: ollama was already down at the first sample**.

### T6 — one MLflow run from the host

```bash
cd evaluator
uv run --python 3.12 python - <<'PY'
import mlflow
mlflow.set_tracking_uri("http://127.0.0.1:5000")
mlflow.set_experiment("experiment_05_full_stack")
with mlflow.start_run(run_name="exp05_smoke"):
    mlflow.log_param("source", "host")
    mlflow.log_metric("smoke_value", 1.0)
PY
```

Open `http://127.0.0.1:5000` and confirm the run.

## Measured results

| Test | Result | Evidence |
|---|---|---|
| T1 | All eight services healthy in **34 s** after `docker compose up -d` | `results/t1_healthy.txt` |
| T2 | HTTPS `/health` **200**; HTTP **301** to HTTPS; `/metrics` **404** | `results/t2_*.txt` |
| T3 | Prometheus jobs `web` and `worker` both **up** | `results/t3_targets.txt` |
| T4 | With valid CSRF + wrong password: attempts 1–5 → **200** login form with “Invalid username or password.”; attempt 6+ → **429**. Earlier CSRF-missing run: 403 then 429 (`t4_rate_limit_csrf_only_note.txt`) | `results/t4_rate_limit.txt` |
| T5 | Alert **firing** at **70.7 s** (within worst-case 120 s: 30 s checker + 60 s rule + 30 s Grafana eval). `ollama_up`→0 at 0.2 s is not meaningful (already down). Banner shown. Alert resolved **31.1 s** after restart | `results/t5_summary.json`, `grafana_alert_firing.png` |
| T6 | Run `exp05_smoke` (`8422f155…`) finished and visible in the MLflow UI | `results/t6_run_id.txt`, `mlflow_run.png` |

## Observations

- `proxy` must re-resolve `web` via Docker DNS (`resolver 127.0.0.11`). A fixed upstream IP goes stale when `web` is recreated.
- Prometheus scrapes need `web` in `ALLOWED_HOSTS` (Host header `web:8000`).
- Worker metrics use a dedicated Prometheus registry so `ollama_up` does not appear on `web` `/metrics`.
- Grafana alert rule uses `ollama_up{job="worker"}` with `for: 1m` and group interval 30 s.
- Headless Chrome often fails to paint Grafana timeseries canvases; panel titles and values were confirmed in the DOM (`results/grafana_dashboard_text.txt`). The firing alert list screenshot is clear.

## Limitations

- T5 did not measure checker delay from a live stop: `ollama_up` was already 0 at the first sample.
- Grafana Assistant onboarding modals can cover the UI until dismissed.
- MLflow image has no `curl`; healthcheck uses Python `urllib`.

## Design implications

- Section F images and binds work on the prototype Mac with native Ollama.
- The `ollama_up` alert and findings banner close the observability loop without `web` calling Ollama.
- Login `limit_req` at 5 r/m with `burst=4` matches “429 after five attempts in a minute” when CSRF is valid.
