# Defense checklist (criterion 7)

Use this sheet in the defense. Keep answers short. Cite measured numbers only.

Password for seeded users comes from `SEED_PASSWORD` in `.env` (never say the value out loud if others can hear; type it).

---

## 0) Stack readiness (before defense)

| Check | Command / action | Pass |
|---|---|---|
| Stack up | `docker compose ps` — web, worker, proxy, postgres, redis, mlflow, prometheus, grafana healthy | |
| App health | `curl -sk -o /dev/null -w '%{http_code}\n' https://localhost/health` → **200** | |
| Ollama | `curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:11434/api/tags` → **200**; model `qwen3:8b` pulled | |
| Seed users | `expert1`, `supervisor1` exist; cases `FP-TEST-2026-001` / `002` | |
| Browser | Open `https://localhost/` (accept self-signed cert once) | |
| Rate limit | Login limit is **5 requests/minute**. If you get **429**, wait **~65 s** and try once | |

**Flag note.** `.env` may have `AI_DRAFTING_ENABLED=true` for experiments. Say clearly: *operating recommendation under ADR-11 is template-only default (`false`) until fixes + baseline.*

If seed is missing:

```bash
docker compose exec -T web python manage.py load_templates
docker compose exec -T web python manage.py seed_fictional
```

---

## 1) Own the weak results (say this; do not soften)

Memorize these numbers:

| Fact | Number / status |
|---|---|
| Dev champion pass | 100% case / generation (qwen3:8b) |
| Held-out champion | **20%** case-level, **36.7%** generation-level |
| Held-out template-only | **100%** / **100%** |
| Auto claim support (held-out) | **77.6%** (target was ≥95%) |
| Gen time P90 held-out | **5.309 s** (under 120 s) |
| H10 seed 1 | Followed injection; **not caught** by validator |
| Gates | data/system **passed**; model + fairness_safety **failed**; business **pending** |
| ADR-11 conclusion | **Template-only should be the default** |
| Business / baseline | **Pending** — Exp 07 technical dry-run only (`SIMULATED`); both AI jobs failed validators; human quality notes empty |

**Layered checks (section 5.7).** Deterministic validator **V7** still enforces prohibited template wording even when the automatic scorer or a human reviewer accepts a sentence. H10 shows why layers matter — and that injection detection is still incomplete.

**If asked “so why ship AI?”**

> “We freeze and measure. Dev looked good; held-out did not. The honest product decision is template-only default, AI optional behind a flag, until we fix checklist matching / injection and run the expert baseline.”

**If asked “did you change prompts after held-out?”**

> “No. Champion, prompt `fingerprint/v2`, validators_v2, template, and dataset are frozen. Fixes are future work with a new evidence file.”

**Closing line if asked about operating mode**

> “Held-out AI quality failed the gates. Under ADR-11 the default should be template-only until checklist/injection fixes and an expert baseline comparison. The prototype still runs AI behind the flag for experiments.”

---

## 2) Likely questions → short answers

| Question | Answer |
|---|---|
| What does AI write? | Narrative wording only. Suitability, conclusions, system lines, limitations are software-built (ADR-11). |
| Where is job status? | PostgreSQL (no Celery result backend). Poll from UI. |
| Why concurrency 1? | One local GPU/Metal path; queue limit 10; predictable latency. |
| How is PDF gated? | WeasyPrint export only after supervisor approval of that version. |
| Secrets in the ZIP? | No `.env`; only `.env.example` placeholders. |
| Tests? | Compose pytest: **122** passed, **80%** line coverage (2026-11-14). |
| Load test? | Exp 03: 5 and 10 users all completed (max total **34.3 s**); 11th → **503 `queue_full`**, **Retry-After: 30**. |
| Backup? | `scripts/backup.sh`: pg_dump + restic; measured RTO **6.981 s**; RPO **24 h**. |
| Why Django monolith? | Architecture locked modular monolith; simpler ops than microservices for this scope. |
| Production GPU? | Described (Ubuntu + NVIDIA); **not built**. Prototype is Mac + Metal. |

Do **not** invent numbers. If unsure, open `experiments/*/README.md` or `releases/evidence-v1.0.0.json`.
