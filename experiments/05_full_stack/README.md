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

```bash
for i in $(seq 1 8); do
  curl -sk -o /dev/null -w "attempt_$i=%{http_code}\n" \
    -X POST https://localhost/login/ \
    -d 'username=x&password=y' \
    -H 'Content-Type: application/x-www-form-urlencoded'
done
```

### T5 — stop Ollama, alert, banner, restart

```bash
osascript -e 'quit app "Ollama"' || true
# poll Prometheus ollama_up{job="worker"} and Grafana rule "Ollama down"
# open findings page and confirm unavailable / template-only banner
open -a Ollama
```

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
| T4 | Attempts 1–5 returned **403** (CSRF); attempt 6+ returned **429** | `results/t4_rate_limit.txt` |
| T5 | `ollama_up` → 0 in **0.2 s** after measurement start (already down; worker checks every 30 s). Alert **firing** at **70.7 s**. Findings banner shown. Alert resolved **31.1 s** after `open -a Ollama` | `results/t5_summary.json`, `grafana_alert_firing.png` |
| T6 | Run `exp05_smoke` (`8422f155…`) finished and visible in the MLflow UI | `results/t6_run_id.txt`, `mlflow_run.png` |

## Observations

- `proxy` must re-resolve `web` via Docker DNS (`resolver 127.0.0.11`). A fixed upstream IP goes stale when `web` is recreated.
- Prometheus scrapes need `web` in `ALLOWED_HOSTS` (Host header `web:8000`).
- Worker metrics use a dedicated Prometheus registry so `ollama_up` does not appear on `web` `/metrics`.
- Grafana alert rule uses `ollama_up{job="worker"}` with `for: 1m`.
- Headless Chrome often fails to paint Grafana timeseries canvases; panel titles and values were confirmed in the DOM (`results/grafana_dashboard_text.txt`). The firing alert list screenshot is clear.

## Limitations

- T5 `ollama_up`→0 timing was taken after Ollama was already stopped, so it does not measure the full 0–30 s checker delay from a live `pkill`.
- Grafana Assistant onboarding modals can cover the UI until dismissed.
- MLflow image has no `curl`; healthcheck uses Python `urllib`.

## Design implications

- Section F images and binds work on the prototype Mac with native Ollama.
- The `ollama_up` alert and findings banner close the observability loop without `web` calling Ollama.
- Login `limit_req` at 5 r/m with `burst=4` matches “429 after five attempts in a minute”.
