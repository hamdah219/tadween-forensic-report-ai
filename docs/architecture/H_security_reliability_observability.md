# H. Security, reliability, and observability

Outline only. This section is worth 5 points.

## Workload and recovery

- Normal load: 5 users. Stress target: 10 users. Stability target: 30 minutes.
- These are targets. They are not measurements yet.
- Bottleneck: one GPU and one `ollama` instance, behind a bounded queue.
- The queue limit is an open number. When the queue is full, inputs stay saved and the user can retry or draft by hand.
- Timeouts: generation timeout target 180 seconds. Application P95 target under 3 seconds with 5 users.
- Retries: say which calls retry, and which must not, so a retry cannot create a second job.
- Consistency: no lost findings, no duplicate final report, approval in one transaction.
- Backup and restore: what is backed up, where it sits, and the restore steps. The backup tool is an open decision.

## Security

- Login on `web`. Every request checks role, section, and case.
- A supervisor cannot approve their own report.
- CID can read an approved PDF only.
- Trust boundaries: browser, `proxy`, `web`, `worker`, `ollama`, `postgres`.
- `ollama` cannot read `postgres` and cannot set approval.
- Secrets: names, where they live, and the rule that they are never committed.
- TLS ends at `proxy`. The certificate source is an open decision.
- Encryption at rest is required by the proposal. The mechanism is an open decision.
- Input checks reject missing fields, unknown references, and oversized text.
- Prompt-injection text in notes is data, not instructions.
- Model output is untrusted plain text. WeasyPrint inserts it as text, not as markup.
- AI drafting can be turned off. Manual drafting still works.

## Observability

For each metric record: source component, threshold, and the action when the threshold is crossed.

- System, reviewed daily: availability, errors, P95 latency, queue length, CPU, RAM, GPU memory.
- AI quality, reviewed weekly: unsupported claims, omissions, altered findings, corrections.
- Data, reviewed monthly: missing fields, invalid fields, oversized inputs, shift in report type or language.
- Model, reviewed monthly: quality against the champion, bias check on fictional cases.
- Logs and metrics contain no report text.
- Approval bypass or an altered finding is investigated immediately.
- Falling quality leads to review and a possible rollback.
- Say how GPU memory is collected. The exporter is an open decision. Do not add a component until it is chosen.
