# Experiment 02 — end-to-end job

Skeleton only. The measured run is in `results/`.

`web` is published on `127.0.0.1:8000` for this experiment. The final design uses `proxy` instead.

The session cookie is not `Secure` here, because this port is plain HTTP. The final design sends the session over HTTPS only.

The input is `finding.txt`. Case FP-EXP02-001 and lift FP-E2-01 are fictional. This is not one of the 12 evaluation cases. The print is of no value for comparison. There is no conclusion.

`POST /api/v1/login` starts the session for the test user created by `create_test_user`. `GET /health` sets the CSRF cookie.

## Tests T1–T5

Run these commands from this directory, after `docker compose up` and `create_test_user`. The original run sent every API request from inside the `web` container. `web` is published on `127.0.0.1:8000` only for this experiment. The final design uses `proxy`.

The login password is `TEST_PASSWORD` from `.env`. It is already in the `web` container. If an `Idempotency-Key` below is already stored, use a new UUID.

### T1 Network check

`worker` reaches `http://host.docker.internal:11434/api/version`. `web` is on the `backend` network only, so it cannot.

```bash
docker compose exec -T worker python - > results/t1_worker.txt << 'PY'
import urllib.request
try:
    with urllib.request.urlopen("http://host.docker.internal:11434/api/version", timeout=10) as resp:
        print("status", resp.status)
        print(resp.read().decode())
except Exception as exc:
    print(type(exc).__name__)
    print(exc)
PY
docker compose exec -T web python - > results/t1_web.txt << 'PY'
import urllib.request
try:
    with urllib.request.urlopen("http://host.docker.internal:11434/api/version", timeout=10) as resp:
        print("status", resp.status)
        print(resp.read().decode())
except Exception as exc:
    print(type(exc).__name__)
    print(exc)
PY
curl -sv --max-time 5 http://127.0.0.1:8000/health > results/t1_host_port.txt 2>&1 || true
docker inspect 02_end_to_end_job-web-1 --format '{{json .NetworkSettings.Ports}} {{json .HostConfig.PortBindings}}' > results/t1_port_bindings.txt
```

Expected: `results/t1_worker.txt` shows status 200 and `{"version":"0.40.6"}`. `results/t1_web.txt` shows `URLError` and errno -3, temporary failure in name resolution.

Results: `results/t1_worker.txt`, `results/t1_web.txt`, `results/t1_host_port.txt`, and `results/t1_port_bindings.txt`. The saved host curl was connection refused. This compose file now publishes `127.0.0.1:8000`.

### T2 Happy path

Log in as the test user, POST `finding.txt`, and poll every 2 s until the job is completed.

### T3 Idempotency

Repeat that POST with the same `Idempotency-Key`. The response is the same `job_id` and HTTP 200.

T2 and T3 are one script. It wrote `results/t2_t3.txt`.

```bash
docker compose exec -T web python - > results/t2_t3.txt << 'PY'
import json
import os
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

jar = CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
base = "http://127.0.0.1:8000"
key = "22222222-2222-4222-8222-222222222222"

def call(method, path, payload=None, extra=None):
    headers = {}
    if extra:
        headers.update(extra)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    for cookie in jar:
        if cookie.name == "csrftoken":
            headers["X-CSRFToken"] = cookie.value
            headers["Referer"] = base + "/"
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with opener.open(request, timeout=30) as response:
            body = response.read().decode()
            code = response.status
    except urllib.error.HTTPError as exc:
        body = exc.read().decode()
        code = exc.code
    elapsed = time.perf_counter() - started
    print(f"{method} {path} HTTP {code} client_s {elapsed:.6f}")
    print(body)
    return code, body, elapsed

with open("/app/finding.txt", encoding="utf-8") as handle:
    findings = handle.read()
print("FINDINGS_START")
print(findings)
print("FINDINGS_END")

call("GET", "/health")
call("POST", "/api/v1/login", {"username": "examiner", "password": os.environ["TEST_PASSWORD"]})

post_started = time.perf_counter()
code, body, _ = call(
    "POST",
    "/api/v1/generation-jobs",
    {"findings_text": findings},
    {"Idempotency-Key": key},
)
job = json.loads(body)
job_id = job["job_id"]
print("POST_TO_BODY_S", f"{time.perf_counter() - post_started:.6f}")

while True:
    time.sleep(2)
    code, body, _ = call("GET", f"/api/v1/generation-jobs/{job_id}")
    status = json.loads(body)["status"]
    if status in {"completed", "failed", "superseded"}:
        print("POST_TO_TERMINAL_S", f"{time.perf_counter() - post_started:.6f}")
        print("TERMINAL_STATUS", status)
        break

print("T3_REPEAT")
call(
    "POST",
    "/api/v1/generation-jobs",
    {"findings_text": findings},
    {"Idempotency-Key": key},
)
PY
docker compose exec -T postgres psql -U experiment -d app -c "SELECT id, status, error_code, model, seed, prompt_eval_count, eval_count, total_duration_ms, findings_text, draft_text FROM generation_job;" > results/t2_postgres.txt
```

Expected: T2 is POST HTTP 202, then polls of `processing`, then `completed`. T3 is POST HTTP 200 with the same `job_id`. The saved job is `c0dded33-7e7a-4d3e-bd17-5b81fe39d302`.

Results: `results/t2_t3.txt` and `results/t2_postgres.txt`.

### T4 Timeout

Restart `worker` with `OLLAMA_TIMEOUT_S=1`. The job fails with `ollama_timeout`. Then restore 180.

```bash
docker compose -f docker-compose.yml -f results/worker-timeout-override.yml up -d --no-deps --force-recreate worker
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
  status=$(docker inspect 02_end_to_end_job-worker-1 --format '{{.State.Health.Status}}')
  echo "health $status"
  if [ "$status" = "healthy" ]; then break; fi
  sleep 5
done
docker compose exec -T worker printenv OLLAMA_TIMEOUT_S
docker compose exec -T web python - > results/t4.txt << 'PY'
import json
import os
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

jar = CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
base = "http://127.0.0.1:8000"
key = "33333333-3333-4333-8333-333333333333"

def call(method, path, payload=None, extra=None):
    headers = {}
    if extra:
        headers.update(extra)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    for cookie in jar:
        if cookie.name == "csrftoken":
            headers["X-CSRFToken"] = cookie.value
            headers["Referer"] = base + "/"
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with opener.open(request, timeout=30) as response:
            body = response.read().decode()
            code = response.status
    except urllib.error.HTTPError as exc:
        body = exc.read().decode()
        code = exc.code
    elapsed = time.perf_counter() - started
    print(f"{method} {path} HTTP {code} client_s {elapsed:.6f}")
    print(body)
    return code, body

with open("/app/finding.txt", encoding="utf-8") as handle:
    findings = handle.read()

call("GET", "/health")
call("POST", "/api/v1/login", {"username": "examiner", "password": os.environ["TEST_PASSWORD"]})
post_started = time.perf_counter()
_, body = call(
    "POST",
    "/api/v1/generation-jobs",
    {"findings_text": findings},
    {"Idempotency-Key": key},
)
job_id = json.loads(body)["job_id"]
while True:
    time.sleep(2)
    _, body = call("GET", f"/api/v1/generation-jobs/{job_id}")
    status = json.loads(body)["status"]
    if status in {"completed", "failed", "superseded"}:
        print("POST_TO_TERMINAL_S", f"{time.perf_counter() - post_started:.6f}")
        print("TERMINAL_STATUS", status)
        break
PY
docker compose exec -T postgres psql -U experiment -d app -c "SELECT id, status, error_code, findings_text FROM generation_job WHERE idempotency_key = '33333333-3333-4333-8333-333333333333';" > results/t4_postgres.txt
docker compose logs --timestamps worker --since 2m > results/t4_worker.log
docker compose up -d --no-deps --force-recreate worker
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
  health=$(docker inspect 02_end_to_end_job-worker-1 --format '{{.State.Health.Status}}')
  echo "health $health"
  if [ "$health" = "healthy" ]; then break; fi
  sleep 5
done
docker compose exec -T worker printenv OLLAMA_TIMEOUT_S
```

Expected: the job status is `failed` and `error_code` is `ollama_timeout`. The findings text is unchanged. `printenv` after the restore prints `180`.

Results: `results/t4.txt`, `results/t4_postgres.txt`, `results/t4_worker.log`, and `results/worker-timeout-override.yml`.

### T5 Ollama down

Stop Ollama. The job fails with `ollama_unavailable` after one retry. Start Ollama again.

The saved run first tried `osascript -e 'quit app "Ollama"'`. That returned User canceled (-128), and the port stayed open. The processes were then killed. Use `pkill` instead.

```bash
pkill ollama
curl -sv --max-time 3 http://127.0.0.1:11434/api/version > results/t5_ollama_after_stop.txt 2>&1 || true
docker compose exec -T web python - > results/t5.txt << 'PY'
import json
import os
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

jar = CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
base = "http://127.0.0.1:8000"
key = "44444444-4444-4444-8444-444444444444"

def call(method, path, payload=None, extra=None):
    headers = {}
    if extra:
        headers.update(extra)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    for cookie in jar:
        if cookie.name == "csrftoken":
            headers["X-CSRFToken"] = cookie.value
            headers["Referer"] = base + "/"
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with opener.open(request, timeout=30) as response:
            body = response.read().decode()
            code = response.status
    except urllib.error.HTTPError as exc:
        body = exc.read().decode()
        code = exc.code
    elapsed = time.perf_counter() - started
    print(f"{method} {path} HTTP {code} client_s {elapsed:.6f}")
    print(body)
    return body

with open("/app/finding.txt", encoding="utf-8") as handle:
    findings = handle.read()

call("GET", "/health")
call("POST", "/api/v1/login", {"username": "examiner", "password": os.environ["TEST_PASSWORD"]})
post_started = time.perf_counter()
body = call(
    "POST",
    "/api/v1/generation-jobs",
    {"findings_text": findings},
    {"Idempotency-Key": key},
)
job_id = json.loads(body)["job_id"]
while True:
    time.sleep(2)
    body = call("GET", f"/api/v1/generation-jobs/{job_id}")
    status = json.loads(body)["status"]
    if status in {"completed", "failed", "superseded"}:
        print("POST_TO_TERMINAL_S", f"{time.perf_counter() - post_started:.6f}")
        print("TERMINAL_STATUS", status)
        break
PY
docker compose exec -T postgres psql -U experiment -d app -c "SELECT id, status, error_code, created_at, finished_at, EXTRACT(EPOCH FROM (finished_at - created_at)) AS db_seconds, findings_text FROM generation_job WHERE idempotency_key = '44444444-4444-4444-8444-444444444444';" > results/t5_postgres.txt
docker compose logs --timestamps worker --since 3m > results/t5_worker.log
open -a Ollama
```

Expected: polls are `processing`, then `failed` with `error_code` `ollama_unavailable`. The saved row time is 5.040427 s, which covers the one retry. `open -a Ollama` brings the version endpoint back.

Results: `results/t5.txt`, `results/t5_postgres.txt`, `results/t5_worker.log`, `results/t5_quit_attempt.txt`, `results/t5_ollama_after_quit.txt`, and `results/t5_ollama_after_stop.txt`.
