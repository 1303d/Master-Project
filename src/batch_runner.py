"""Resumable Anthropic Message Batches runner (new; scripts/llm_batch.py and claude_batch_eval.py are unchanged).

Guarantees (each covered by tests/test_batch_runner.py with a fake client):
- An INTENT record is written to batches.json before batches.create(); the batch id is written right after. If the
  process dies in between (or create raises: outcome uncertain), the next run finds an intent without a batch id
  and refuses to submit those requests again until a person checks the Console and either records the id
  (adopt_batch) or abandons the intent. The intent is also the durable budget reservation (reserved_usd per
  request, see pending_usd): it is never released silently.
- batches.create() is called with SDK retries OFF (client.with_options(max_retries=0)): a timed-out create is never
  silently repeated, which could make a second, untracked batch.
- Requests that are cached, in a submitted-but-uncollected batch, or in an open intent are never submitted again.
- Identical complete requests are sent once. Request identity = cache key = sha256(model | prompt sha | settings json
  | text), and the settings must carry the schema sha256, max_tokens and effort (checked in __init__), so the key
  covers text, prompt, model, schema and settings. Other postings with the same request are filled from the cache.
- Every non-succeeded result (errored / expired / canceled) and every unusable answer (not end_turn, no JSON,
  failed check) is appended to failures.jsonl with its batch id, type, stop reason and raw text. Errored / expired
  / canceled requests may be resubmitted; unusable answers only with retry_invalid=True (they were paid for).
- Re-collecting a batch (e.g. after a crash half way through) is idempotent: usage is recorded with a durable event
  id "<batch_id>/<custom_id>" (the recorder must skip ids it already has) and failures carry the same event id and
  are written once. Each line is one write + fsync.
- Only usable answers are cached. Cache key formula is the same as src/extract_skills.cache_key.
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


def schema_sha256(schema: dict) -> str:
    return hashlib.sha256(json.dumps(schema, sort_keys=True).encode()).hexdigest()


def usage_event_id(batch_id: str, custom_id: str) -> str:
    return f"{batch_id}/{custom_id}"


def _write_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)  # atomic: a crash never leaves a half-written state file


class RunLocked(Exception):
    pass


class OpenIntent(Exception):
    pass


class BatchMismatch(Exception):
    pass


class BatchRunner:
    def __init__(self, run_dir, cache_dir, model, system, schema, settings, max_tokens=16000, effort="medium",
                 check=lambda ans, custom_id: None):
        """check(answer, custom_id) -> None if usable, else a short reason (answer is cached only if usable)."""
        problems = [k for k, want in (("schema_sha256", schema_sha256(schema)), ("max_tokens", max_tokens),
                                      ("effort", effort)) if settings.get(k) != want]
        if problems:
            raise ValueError(f"settings must state {problems} matching the request, so the cache key covers them")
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

    def request_sha(self, text: str) -> str:
        """Hash of the exact request body (params) sent for this text."""
        return hashlib.sha256(json.dumps(self.params(text), sort_keys=True).encode()).hexdigest()

    def cached(self, text: str):
        f = self.cache_dir / f"{self.key(text)}.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None

    def failures(self) -> list[dict]:
        if not self.fail_f.exists():
            return []
        raw = self.fail_f.read_bytes()
        if raw and not raw.endswith(b"\n"):
            raise RuntimeError(f"{self.fail_f} does not end with a newline (interrupted write?): check it by hand")
        return [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]

    def params(self, text: str) -> dict:
        return {"model": self.model, "max_tokens": self.max_tokens,
                "system": [{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
                "messages": [{"role": "user", "content": text}],
                "output_config": {"effort": self.effort, "format": {"type": "json_schema", "schema": self.schema}}}

    # ------------------------------------------------------------ planning
    def plan(self, requests: dict[str, str], retry_invalid=False) -> dict:
        """Split {custom_id: text} into cached / in_flight / blocked_intent / held_invalid / todo / same_request.

        Postings with an identical request share one entry: only the first is put in `todo`; the others go to
        `same_request` and are filled from the cache once it is collected. Matching is by request key, so a
        posting whose identical request is already in flight is in_flight too."""
        st = self.state()
        keys_of = lambda status: ({k for b in st if b["status"] == status for k in b.get("keys", {}).values()},
                                  {c for b in st if b["status"] == status and not b.get("keys")
                                   for c in b["posting_ids"]})
        fly_k, fly_c = keys_of("submitted")
        int_k, int_c = keys_of("intent")
        fails = [f for f in self.failures() if f["kind"] == "invalid_answer"]
        inv_k = {f["key"] for f in fails if f.get("key")}
        inv_c = {f["custom_id"] for f in fails if not f.get("key")}
        out = {"cached": [], "in_flight": [], "blocked_intent": [], "held_invalid": [], "todo": [],
               "same_request": []}
        first = {}
        for c, text in requests.items():
            k = self.key(text)
            if self.cached(text) is not None:
                out["cached"].append(c)
            elif k in fly_k or c in fly_c:
                out["in_flight"].append(c)
            elif k in int_k or c in int_c:
                out["blocked_intent"].append(c)
            elif (k in inv_k or c in inv_c) and not retry_invalid:
                out["held_invalid"].append(c)
            elif k in first:
                out["same_request"].append(c)
            else:
                first[k] = c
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

    # ------------------------------------------------------------ submit / adopt / collect
    def resolve_intents(self, how: str | None):
        """how='abandon': mark open intents abandoned (only after checking the Console that no batch was created)."""
        st = self.state()
        open_ = [b for b in st if b["status"] == "intent"]
        if open_ and how != "abandon":
            raise OpenIntent(f"{len(open_)} submission(s) may or may not have reached the API (intent without batch id, "
                             f"e.g. {open_[0]['intent_id']}). Check the Console: if the batch exists, record it with "
                             f"`adopt-batch BATCH_ID --intent-id ID`; if none exists, rerun with --abandon-intent. "
                             f"Not resubmitting.")
        for b in open_:
            b["status"], b["abandoned_at"] = "abandoned", now()
        if open_:
            self._save(st)

    def adopt_batch(self, intent_id: str, batch_id: str):
        """Record a batch id found in the Console for an open intent (no API call). collect() later checks that the
        batch's results belong to this intent before anything is cached or recorded."""
        st = self.state()
        if any(b.get("batch_id") == batch_id for b in st):
            raise ValueError(f"{batch_id} is already recorded in {self.state_f}")
        hit = [b for b in st if b.get("intent_id") == intent_id]
        if not hit:
            raise ValueError(f"no intent {intent_id} in {self.state_f}")
        if hit[0]["status"] != "intent":
            raise ValueError(f"intent {intent_id} has status {hit[0]['status']}, not 'intent': nothing to adopt")
        if not batch_id.startswith("msgbatch_"):
            raise ValueError(f"{batch_id!r} does not look like a Message Batches id (msgbatch_...)")
        hit[0].update(batch_id=batch_id, status="submitted", adopted_at=now(), adopted=True)
        self._save(st)

    def reserve(self, requests: dict[str, str], todo: list[str], reserved_usd: dict[str, float]) -> dict:
        """Write the INTENT (= durable budget reservation, one worst-case amount per request) before any API call.
        The caller holds spend_tracker.spend_lock() around its budget check and this call, so two processes cannot
        both pass the check. The reservation stays counted until the batch is collected or a person abandons it."""
        st = self.state()
        intent = {"intent_id": uuid.uuid4().hex[:12], "batch_id": None, "status": "intent", "created_at": now(),
                  "posting_ids": list(todo), "projected_usd": round(sum(reserved_usd[c] for c in todo), 6),
                  "reserved_usd": {c: round(reserved_usd[c], 6) for c in todo}, "model": self.model,
                  "prompt_sha256": self.prompt_sha, "keys": {c: self.key(requests[c]) for c in todo},
                  "request_sha256": {c: self.request_sha(requests[c]) for c in todo}}
        st.append(intent)
        self._save(st)
        return intent

    def send(self, client, intent: dict, requests: dict[str, str]) -> str:
        """Create the batch for a reserved intent (SDK retries off) and record its id. If create raises, the outcome
        is uncertain (the API may have accepted it): the intent and its reservation stay, with the error noted;
        only adopt_batch or an explicit abandon releases it."""
        no_retry = client.with_options(max_retries=0)         # a retried create could make a second batch
        try:
            b = no_retry.messages.batches.create(requests=[{"custom_id": c, "params": self.params(requests[c])}
                                                           for c in intent["posting_ids"]])
        except BaseException as e:
            st = self.state()
            for x in st:
                if x.get("intent_id") == intent["intent_id"]:
                    x["create_error"] = f"{type(e).__name__}: {str(e)[:300]}"
                    x["create_error_at"] = now()
            self._save(st)
            raise
        st = self.state()
        for x in st:
            if x.get("intent_id") == intent["intent_id"]:
                x.update(batch_id=b.id, status="submitted", submitted_at=now())
        self._save(st)                                        # batch id on disk right after
        return b.id

    def submit(self, client, requests: dict[str, str], todo: list[str], projected_usd: float) -> str | None:
        """reserve + send (projected_usd split evenly). Live task runs use reserve/send under the spend lock."""
        if not todo:
            return None
        intent = self.reserve(requests, todo, {c: projected_usd / len(todo) for c in todo})
        return self.send(client, intent, requests)

    def collect(self, client, requests: dict[str, str],
                record_usage=lambda custom_id, usage, event_id: None) -> dict:
        """Collect every ended, uncollected batch. Returns counts. Not-yet-ended batches are left as submitted.
        Safe to repeat after a crash: usage and failures are keyed by event id and written once."""
        st = self.state()
        counts = {"collected_batches": 0, "cached": 0, "failed": 0, "invalid": 0, "still_running": 0}
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        for b in st:
            if b["status"] != "submitted":
                continue
            if client.messages.batches.retrieve(b["batch_id"]).processing_status != "ended":
                counts["still_running"] += 1
                continue
            results = list(client.messages.batches.results(b["batch_id"]))
            stray = sorted({r.custom_id for r in results} - set(b["posting_ids"]))
            if stray:                                         # e.g. a wrongly adopted batch id: touch nothing
                raise BatchMismatch(f"batch {b['batch_id']} has results for {stray[:5]} that are not in its intent "
                                    f"{b.get('intent_id')}: nothing recorded or cached")
            failed = []
            for r in results:
                c = r.custom_id
                eid = usage_event_id(b["batch_id"], c)
                if r.result.type != "succeeded":
                    self._fail(c, b, eid, "not_succeeded", r.result.type, None,
                               str(getattr(r.result, "error", ""))[:2000])
                    failed.append(c)
                    counts["failed"] += 1
                    continue
                m = r.result.message
                record_usage(c, m.usage, eid)                 # billed even when the answer is unusable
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
                if reason is None and text is not None and not self._same_request(b, c, text):
                    reason = "input text changed since submission"
                if reason:
                    self._fail(c, b, eid, "invalid_answer", "succeeded", m.stop_reason, raw, reason)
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

    def _same_request(self, b, c, text) -> bool:
        if b["keys"].get(c) != self.key(text):
            return False
        rs = b.get("request_sha256", {}).get(c)
        return rs is None or rs == self.request_sha(text)     # older intents have no request hash

    def _fail(self, custom_id, b, event_id, kind, result_type, stop_reason, raw, reason=""):
        if any(f.get("event_id") == event_id for f in self.failures()):
            return                                            # already written by an interrupted earlier collect
        self.run_dir.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"event_id": event_id, "custom_id": custom_id, "batch_id": b["batch_id"],
                           "key": b.get("keys", {}).get(custom_id), "kind": kind, "result_type": result_type,
                           "stop_reason": stop_reason, "reason": reason, "raw": raw, "recorded_at": now()},
                          ensure_ascii=False) + "\n"
        fd = os.open(self.fail_f, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
        try:
            os.write(fd, line.encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)


def batch_of_event(event_id: str) -> str:
    return event_id.split("/", 1)[0]


def pending_usd(state: list[dict], recorded_events: set) -> float:
    """Reserved cost still outstanding in one batches.json.

    intent / submitted entries count; collected and abandoned do not (their real cost is in the ledger, or there
    was none). Per request: a reservation is released as soon as that request's usage event is in the ledger, so a
    half-collected batch is never counted twice (ledger actual + reservation). Older entries without per-request
    reservations count their whole projected_usd until collected."""
    tot = 0.0
    for b in state:
        if b.get("status") not in ("intent", "submitted"):
            continue
        per = b.get("reserved_usd")
        if per is None:
            tot += b.get("projected_usd", 0) or 0
            continue
        bid = b.get("batch_id")
        tot += sum(v for c, v in per.items() if not (bid and usage_event_id(bid, c) in recorded_events))
    return tot


def _usage_dict(u) -> dict:
    g = lambda k: (u.get(k) if isinstance(u, dict) else getattr(u, k, 0)) or 0
    return {k: g(k) for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens",
                              "cache_read_input_tokens")}
