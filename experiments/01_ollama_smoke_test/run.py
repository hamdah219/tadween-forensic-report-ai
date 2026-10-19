"""Ollama smoke test for the two candidate models.

Calls the native Ollama REST API. Records only values the API and `ollama ps` return.
"""

from __future__ import annotations

import csv
import json
import subprocess
import time
from pathlib import Path

import requests

OLLAMA_URL = "http://localhost:11434/api/generate"
TIMEOUT_S = 180
MODELS = [
    {"name": "mistral:7b-instruct-v0.3-q4_K_M", "think": None},
    {"name": "qwen3:8b", "think": False},
]
OPTIONS = {
    "num_ctx": 8192,
    "num_predict": 1024,
    "temperature": 0.2,
}
FINDINGS_TOKEN_TARGET = 3800
FINDINGS_TOKEN_LOW = 3700
FINDINGS_TOKEN_HIGH = 3900

ROOT = Path(__file__).resolve().parent
RAW_DIR = ROOT / "results" / "raw"
SUMMARY_PATH = ROOT / "results" / "summary.csv"

SHORT_CASE = """\
Evidence item FP-SMK-01: one fingerprint lift from a glass bottle in Room 2 of the Training House.
Evidence item FP-SMK-02: one fingerprint lift from a door handle in Room 2 of the Training House.
Findings: Both lifts show broken, incomplete ridge detail. No comparison to any person was made.
Conclusion: insufficient detail for comparison.
Limitation: These lifts cannot identify or exclude any person.
"""

FINDING_SENTENCE = (
    "Fictional finding: lift FP-SMK-01 from the glass bottle and lift FP-SMK-02 "
    "from the door handle in Room 2 of the Training House show broken incomplete ridge detail. "
    "No person was compared. The conclusion is insufficient detail for comparison. "
    "The limitation is that neither lift can identify or exclude any person."
)

CSV_FIELDS = [
    "model",
    "run_type",
    "seed",
    "wall_clock_seconds",
    "total_duration_ns",
    "load_duration_ns",
    "prompt_eval_count",
    "eval_count",
    "eval_duration_ns",
    "tokens_per_second",
    "ps_size",
    "ps_processor",
    "error",
]


def build_prompt(findings: str) -> str:
    return (
        "Context: You draft a fingerprint examination report from verified findings. "
        "The draft is for expert review. It is not an approved report.\n\n"
        "Task: Turn the inputs into the report sections. Use only the inputs.\n\n"
        "Inputs:\n"
        f"{findings.strip()}\n\n"
        "Output format:\n"
        "Items Received\n"
        "Examination\n"
        "Results\n"
        "Conclusions\n"
        "Limitations\n\n"
        "Constraints: Keep the conclusion at the same strength as the input. "
        "Keep the limitation. Use the evidence item names exactly.\n\n"
        "Do not: Do not add facts. Do not strengthen conclusions.\n"
    )


def build_findings(repeats: int) -> str:
    parts = [f"Note {i}. {FINDING_SENTENCE}" for i in range(1, repeats + 1)]
    return "\n".join(parts)


def slug(name: str) -> str:
    return name.replace(":", "_").replace("/", "_")


def ollama_cmd(args: list[str]) -> str:
    completed = subprocess.run(args, check=False, capture_output=True, text=True)
    text = (completed.stdout or "") + (completed.stderr or "")
    return text.strip()


def stop_model(name: str) -> None:
    text = ollama_cmd(["ollama", "stop", name])
    print(f"ollama stop {name}: {text or 'ok'}")


def ollama_ps() -> str:
    return ollama_cmd(["ollama", "ps"])


def parse_ps(ps_text: str, model: str) -> tuple[str, str]:
    lines = [line for line in ps_text.splitlines() if line.strip()]
    if len(lines) < 2:
        return "", ""
    header = lines[0]
    columns = ["NAME", "ID", "SIZE", "PROCESSOR", "CONTEXT", "RUNNER", "UNTIL"]
    starts = []
    for column in columns:
        index = header.find(column)
        if index >= 0:
            starts.append((index, column))
    starts.sort()
    for line in lines[1:]:
        if model not in line:
            continue
        values = {}
        for index, (pos, column) in enumerate(starts):
            end = starts[index + 1][0] if index + 1 < len(starts) else len(line)
            values[column] = line[pos:end].strip()
        return values.get("SIZE", ""), values.get("PROCESSOR", "")
    return "", ""


def generate(model: str, prompt: str, seed: int, think: bool | None, num_predict: int) -> dict:
    payload: dict = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "30m",
        "options": {
            "num_ctx": OPTIONS["num_ctx"],
            "num_predict": num_predict,
            "temperature": OPTIONS["temperature"],
            "seed": seed,
        },
    }
    if think is not None:
        payload["think"] = think
    started = time.perf_counter()
    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=TIMEOUT_S)
    except requests.RequestException as exc:
        wall = time.perf_counter() - started
        return {
            "ok": False,
            "wall_clock_seconds": round(wall, 3),
            "error": str(exc),
            "body": {"error": str(exc)},
        }
    wall = time.perf_counter() - started
    try:
        body = response.json()
    except ValueError:
        body = {"error": response.text}
    if response.status_code != 200 or "error" in body and "eval_count" not in body:
        error = body.get("error", f"HTTP {response.status_code}")
        return {
            "ok": False,
            "wall_clock_seconds": round(wall, 3),
            "error": str(error),
            "body": body,
            "status_code": response.status_code,
        }
    return {
        "ok": True,
        "wall_clock_seconds": round(wall, 3),
        "error": "",
        "body": body,
        "status_code": response.status_code,
    }


def tokens_per_second(body: dict) -> str:
    eval_count = body.get("eval_count")
    eval_duration = body.get("eval_duration")
    if not eval_count or not eval_duration:
        return ""
    return f"{eval_count / (eval_duration / 1_000_000_000):.4f}"


def row_from_result(model: str, run_type: str, seed: int, result: dict, ps_text: str) -> dict:
    body = result["body"]
    size, processor = parse_ps(ps_text, model)
    if not result["ok"]:
        return {
            "model": model,
            "run_type": run_type,
            "seed": seed,
            "wall_clock_seconds": result["wall_clock_seconds"],
            "total_duration_ns": "",
            "load_duration_ns": "",
            "prompt_eval_count": "",
            "eval_count": "",
            "eval_duration_ns": "",
            "tokens_per_second": "",
            "ps_size": size,
            "ps_processor": processor,
            "error": result["error"],
        }
    return {
        "model": model,
        "run_type": run_type,
        "seed": seed,
        "wall_clock_seconds": result["wall_clock_seconds"],
        "total_duration_ns": body.get("total_duration", ""),
        "load_duration_ns": body.get("load_duration", ""),
        "prompt_eval_count": body.get("prompt_eval_count", ""),
        "eval_count": body.get("eval_count", ""),
        "eval_duration_ns": body.get("eval_duration", ""),
        "tokens_per_second": tokens_per_second(body),
        "ps_size": size,
        "ps_processor": processor,
        "error": "",
    }


def save_raw(model: str, run_type: str, seed: int, result: dict) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / f"{slug(model)}_{run_type}_seed{seed}.json"
    payload = {
        "model": model,
        "run_type": run_type,
        "seed": seed,
        "wall_clock_seconds": result["wall_clock_seconds"],
        "error": result["error"],
        "response": result["body"],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"saved {path.name}")


def findings_token_count(model: str, text: str, think: bool | None) -> int:
    result = generate(model, text, seed=1, think=think, num_predict=1)
    save_raw(model, "findings_token_check", 1, result)
    if not result["ok"]:
        raise RuntimeError(result["error"])
    count = result["body"].get("prompt_eval_count")
    if count is None:
        raise RuntimeError("prompt_eval_count missing from token check")
    return int(count)


def size_findings(model: str, think: bool | None) -> str:
    repeats = 50
    text = build_findings(repeats)
    for _ in range(6):
        count = findings_token_count(model, text, think)
        print(f"findings token check repeats={repeats} prompt_eval_count={count}")
        if FINDINGS_TOKEN_LOW <= count <= FINDINGS_TOKEN_HIGH:
            return text
        if count == 0:
            raise RuntimeError("token check returned 0")
        repeats = max(1, round(repeats * FINDINGS_TOKEN_TARGET / count))
        text = build_findings(repeats)
    print(
        f"findings token check stopped at prompt_eval_count outside "
        f"{FINDINGS_TOKEN_LOW}-{FINDINGS_TOKEN_HIGH}"
    )
    return text


def run_recorded(
    rows: list[dict],
    model: str,
    think: bool | None,
    run_type: str,
    seed: int,
    prompt: str,
) -> dict:
    result = generate(model, prompt, seed, think, OPTIONS["num_predict"])
    ps_text = ollama_ps()
    print(ps_text)
    save_raw(model, run_type, seed, result)
    rows.append(row_from_result(model, run_type, seed, result, ps_text))
    (ROOT / "results" / f"ollama_ps_{slug(model)}_{run_type}_seed{seed}.txt").write_text(
        ps_text + "\n",
        encoding="utf-8",
    )
    return result


def write_summary(rows: list[dict]) -> None:
    SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
    with SUMMARY_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"saved {SUMMARY_PATH}")


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    short_prompt = build_prompt(SHORT_CASE)
    rows: list[dict] = []
    long_findings = ""

    try:
        run_models(rows, short_prompt, long_findings)
    finally:
        if rows:
            write_summary(rows)


def run_models(rows: list[dict], short_prompt: str, long_findings: str) -> None:
    for spec in MODELS:
        model = spec["name"]
        think = spec["think"]
        for other in MODELS:
            stop_model(other["name"])
        print(f"=== cold {model} seed 1 ===")
        run_recorded(rows, model, think, "cold", 1, short_prompt)
        for seed in (1, 2, 3):
            print(f"=== warm {model} seed {seed} ===")
            run_recorded(rows, model, think, "warm", seed, short_prompt)
        if not long_findings:
            print(f"=== size findings with {model} ===")
            long_findings = size_findings(model, think)
            (ROOT / "results" / "long_findings.txt").write_text(long_findings, encoding="utf-8")
        else:
            count = findings_token_count(model, long_findings, think)
            print(f"findings token check {model} prompt_eval_count={count}")
        long_prompt = build_prompt(long_findings)
        print(f"=== long {model} seed 1 ===")
        run_recorded(rows, model, think, "long", 1, long_prompt)
        write_summary(rows)


if __name__ == "__main__":
    main()
