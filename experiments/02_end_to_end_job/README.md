# Experiment 02 — end-to-end job

Skeleton only. The measured run is in `results/`.

`web` is published on `127.0.0.1:8000` for this experiment. The final design uses `proxy` instead.

The session cookie is not `Secure` here, because this port is plain HTTP. The final design sends the session over HTTPS only.

The input is `finding.txt`. Case FP-EXP02-001 and lift FP-E2-01 are fictional. This is not one of the 12 evaluation cases. The print is of no value for comparison. There is no conclusion.

`POST /api/v1/login` starts the session for the test user created by `create_test_user`. `GET /health` sets the CSRF cookie.

## Tests T1–T5

T1 calls `GET http://host.docker.internal:11434/api/version` from `worker`, then from `web`. `worker` should get a version. `web` should not.

T2 logs in, posts `finding.txt`, and polls every 2 s. The job should complete.

T3 repeats that POST with the same `Idempotency-Key`. The response should be the same job.

T4 recreates `worker` with `OLLAMA_TIMEOUT_S=1`, posts a job, then restores 180. The job should fail with `ollama_timeout`. The findings stay.

T5 stops native Ollama, posts a job, then starts Ollama again. The job should fail with `ollama_unavailable`.

Compare the new output with the files in `results/`.
