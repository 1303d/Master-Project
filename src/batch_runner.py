"""Resumable Anthropic Message Batches runner (new; scripts/llm_batch.py and claude_batch_eval.py are unchanged).

Guarantees (each covered by tests/test_batch_runner.py with a fake client):
- An INTENT record is written to batches.json before batches.create(); the batch id is written right after. If the
  process dies in between, the next run finds an intent without a batch id and refuses to submit those requests
  again until a person checks the Console and runs with resolve_intent="abandon" (or records the id).
- Requests that are cached, in a submitted-but-uncollected batch, or in an open intent are never submitted again.
- Every non-succeeded result (errored / expired / canceled) and every unusable answer (not end_turn, no JSON,
  failed check) is appended to failures.jsonl with its batch id, type, stop reason and raw text. Errored / expired
  / canceled requests may be resubmitted; unusable answers only with retry_invalid=True (they were paid for).
- Only usable answers are cached. Cache key = sha256(model | prompt sha | settings json | text): the same formula as
  src/extract_skills.cache_key, so the key changes whenever model, prompt, settings or input text change.
- A lock file stops two processes from using the same run folder at once.
- batches.json keeps the fields claude_batch_eval.py reads (batch_id, posting_ids, status, projected_usd), so its
  "pending (submitted, not collected)" cost check also counts these batches.

The client is injected (anthropic.Anthropic() in live use, a fake in tests); usage recording and the budget check
are injected too, so tests never touch the spend ledger.
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def cache_key(model: str, prompt_sha: str, settings: dict, text: str) -> str:
    return hashlib.sha256(f"{model}|{prompt_sha}|{json.dumps(settings, sort_keys=True)}|{text}".encode()).hexdigest()


def _write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)  # atomic: a crash never leaves a half-written state file


class RunLocked(Exception):
    pass


class OpenIntent(Exception):
    pass


class BatchRunner:
    def __init__(self, run_dir, cache_dir, model, system, schema, settings, max_tokens=16000, effort="medium",
                 check=lambda ans, custom_id: None):
        """check(answer, custom_id) -> None if usable, else a short reason (answer is cached only if usable)."""
        self.run_dir, self.cache_dir = Path(run_dir), Path(cache_dir)
        self.model, self.system, self.schema, self.settings = model, system, schema, settings
        self.max_tokens, self.effort, self.check = max_tokens, effort, check
        self.prompt_sha = hashlib.sha256(system.encode()).hexdigest()
        self.state_f, self.fail_f, self.lock_f = (self.run_dir / "batches.json", self.run_dir / "failures.jsonl",
                                                  self.run_dir / ".lock")

    # ------------------------------------------------------------ state
    def state(self) -> list[dict]:
        return json.loads(self.state_f.read_text(encoding="utf-8")) if self.state_f.exists() else []

    def _save(self, st):
        self.run_dir.mkdir(parents=True, exist_ok=True)
        _write_json(self.state_f, st)

    def key(self, text: str) -> str:
        return cache_key(self.model, self.prompt_sha, self.settings, text)

    def cached(self, text: str):
        f = self.cache_dir / f"{self.key(text)}.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None

    def failures(self) -> list[dict]:
        if not self.fail_f.exists():
            return []
        return [json.loads(l) for l in self.fail_f.read_text(encoding="utf-8").splitlines() if l.strip()]

    def params(self, text: str) -> dict:
        return {"model": self.model, "max_tokens": self.max_tokens,
                "system": [{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
                "messages": [{"role": "user", "content": text}],
                "output_config": {"effort": self.effort, "format": {"type": "json_schema", "schema": self.schema}}}

    # ------------------------------------------------------------ planning
    def plan(self, requests: dict[str, str], retry_invalid=False) -> dict:
        """Split {custom_id: text} into cached / in_flight / blocked_intent / held_invalid / todo."""
        st = self.state()
        in_flight = {c for b in st if b["status"] == "submitted" for c in b["posting_ids"]}
        intent = {c for b in st if b["status"] == "intent" for c in b["posting_ids"]}
        invalid = {f["custom_id"] for f in self.failures() if f["kind"] == "invalid_answer"}
        out = {"cached": [], "in_flight": [], "blocked_intent": [], "held_invalid": [], "todo": []}
        for c, text in requests.items():
            if self.cached(text) is not None:
                out["cached"].append(c)
            elif c in in_flight:
                out["in_flight"].append(c)
            elif c in intent:
                out["blocked_intent"].append(c)
            elif c in invalid and not retry_invalid:
                out["held_invalid"].append(c)
            else:
                out["todo"].append(c)
        return out

    # ------------------------------------------------------------ locking
    def lock(self, force=False):
        self.run_dir.mkdir(parents=True, exist_ok=True)
        if force and self.lock_f.exists():
            self.lock_f.unlink()
        try:
            fd = os.open(self.lock_f, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise RunLocked(f"{self.lock_f} exists: another run is active (or crashed; remove it after checking)")
        os.write(fd, f"{os.getpid()} {now()}".encode())
        os.close(fd)

    def unlock(self):
        if self.lock_f.exists():
            self.lock_f.unlink()

    # ------------------------------------------------------------ submit / collect
    def resolve_intents(self, how: str | None):
        """how='abandon': mark open intents abandoned (only after checking the Console that no batch was created)."""
        st = self.state()
        open_ = [b for b in st if b["status"] == "intent"]
        if open_ and how != "abandon":
            raise OpenIntent(f"{len(open_)} submission(s) may or may not have reached the API (intent without batch id, "
                             f"e.g. {open_[0]['intent_id']}). Check the Console; if no batch exists, rerun with "
                             f"--abandon-intent. Not resubmitting.")
        for b in open_:
            b["status"], b["abandoned_at"] = "abandoned", now()
        if open_:
            self._save(st)

    def submit(self, client, requests: dict[str, str], todo: list[str], projected_usd: float) -> str | None:
        if not todo:
            return None
        st = self.state()
        intent = {"intent_id": uuid.uuid4().hex[:12], "batch_id": None, "status": "intent", "created_at": now(),
                  "posting_ids": list(todo), "projected_usd": round(projected_usd, 4), "model": self.model,
                  "prompt_sha256": self.prompt_sha, "keys": {c: self.key(requests[c]) for c in todo}}
        st.append(intent)
        self._save(st)                                        # 1. intent on disk BEFORE the API call
        b = client.messages.batches.create(requests=[{"custom_id": c, "params": self.params(requests[c])}
                                                     for c in todo])
        st = self.state()
        for x in st:
            if x.get("intent_id") == intent["intent_id"]:
                x.update(batch_id=b.id, status="submitted", submitted_at=now())
        self._save(st)                                        # 2. batch id on disk right after
        return b.id

    def collect(self, client, requests: dict[str, str], record_usage=lambda custom_id, usage: None) -> dict:
        """Collect every ended, uncollected batch. Returns counts. Not-yet-ended batches are left as submitted."""
        st = self.state()
        counts = {"collected_batches": 0, "cached": 0, "failed": 0, "invalid": 0, "still_running": 0}
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        for b in st:
            if b["status"] != "submitted":
                continue
            if client.messages.batches.retrieve(b["batch_id"]).processing_status != "ended":
                counts["still_running"] += 1
                continue
            failed = []
            for r in client.messages.batches.results(b["batch_id"]):
                c = r.custom_id
                if r.result.type != "succeeded":
                    self._fail(c, b["batch_id"], "not_succeeded", r.result.type, None,
                               str(getattr(r.result, "error", ""))[:2000])
                    failed.append(c)
                    counts["failed"] += 1
                    continue
                m = r.result.message
                record_usage(c, m.usage)                      # billed even when the answer is unusable
                raw = next((x.text for x in m.content if getattr(x, "type", "") == "text"), "")
                reason = None
                if m.stop_reason != "end_turn":
                    reason = f"stop_reason={m.stop_reason}"
                else:
                    try:
                        ans = json.loads(raw)
                        reason = self.check(ans, c)
                    except json.JSONDecodeError as e:
                        reason = f"json: {e}"
                text = requests.get(c)
                if reason is None and text is not None and b["keys"].get(c) != self.key(text):
                    reason = "input text changed since submission"
                if reason:
                    self._fail(c, b["batch_id"], "invalid_answer", "succeeded", m.stop_reason, raw, reason)
                    failed.append(c)
                    counts["invalid"] += 1
                    continue
                _write_json(self.cache_dir / f"{b['keys'][c]}.json",
                            {"batch_id": b["batch_id"], "custom_id": c, "model": self.model,
                             "prompt_sha256": self.prompt_sha, "settings": self.settings,
                             "usage": _usage_dict(m.usage), "output": ans, "collected_at": now()})
                counts["cached"] += 1
            b.update(status="collected", collected_at=now(), failed=failed)
            counts["collected_batches"] += 1
            self._save(st)
        return counts

    def _fail(self, custom_id, batch_id, kind, result_type, stop_reason, raw, reason=""):
        self.run_dir.mkdir(parents=True, exist_ok=True)
        with self.fail_f.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"custom_id": custom_id, "batch_id": batch_id, "kind": kind,
                                "result_type": result_type, "stop_reason": stop_reason, "reason": reason,
                                "raw": raw, "recorded_at": now()}, ensure_ascii=False) + "\n")


def _usage_dict(u) -> dict:
    g = lambda k: (u.get(k) if isinstance(u, dict) else getattr(u, k, 0)) or 0
    return {k: g(k) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens",
                              "cache_read_input_tokens")}
