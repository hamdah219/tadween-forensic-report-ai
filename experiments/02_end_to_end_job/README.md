# Experiment 02 — end-to-end job

Skeleton only. It has not been run.

`web` is published on `127.0.0.1:8000` for this experiment. The final design uses `proxy` instead.

The session cookie is not `Secure` here, because this port is plain HTTP. The final design sends the session over HTTPS only.

The input is `finding.txt`. Case FP-EXP02-001 and lift FP-E2-01 are fictional. This is not one of the 12 evaluation cases. The print is of no value for comparison. There is no conclusion.

`POST /api/v1/login` starts the session for the test user created by `create_test_user`. `GET /health` sets the CSRF cookie.
