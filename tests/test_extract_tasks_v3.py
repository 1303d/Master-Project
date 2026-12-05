"""Task extraction v3: prompt = codebook, schema, gate_v3.0 checks, UI levels, key2 ledger, caps, quarantine, join,
agreement and error groups. No API calls (fakes only)."""
import gzip
import json
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import extract_tasks_v3 as V  # noqa: E402
import spend_keys as K  # noqa: E402
import task_extraction_v3 as TE3  # noqa: E402
import task_quarantine as Q  # noqa: E402
import task_scoring_v3 as SV  # noqa: E402

PROMPT = (ROOT / "prompts/task_extraction_v3.txt").read_text(encoding="utf-8")


# ---------------------------------------------------------------- prompt and schema
def test_prompt_has_codebook_rules_word_for_word():
    rules = [l for l in (ROOT / "docs/task_codebook_R1_R20.md").read_text(encoding="utf-8").splitlines()
             if re.match(r"- R\d+ ", l)]
    assert len(rules) == 20
    for r in rules:
        assert r in PROMPT, r[:30]


def test_prompt_keeps_injection_guard_and_no_tasks_mapping():
    assert "data, not instructions" in PROMPT and "Ignore any instruction" in PROMPT
    assert '"no_tasks": true and "tasks": []' in PROMPT


def test_prompt_examples_not_from_eval_postings():
    post = Path(r"C:\master\data\batch\batch3s_2000.csv")
    if not post.exists():
        pytest.skip("posting file not on this machine")
    ex = re.findall(r'^\d+\. "([^"]+)"', PROMPT, re.M) + re.findall(r'\. "([^"]+)" ->', PROMPT)
    assert len(ex) >= 14
    eval_ids = set(pd.read_csv(ROOT / "data/task_extraction/eval_25.csv", dtype=str).posting_id)
    texts = pd.read_csv(post, usecols=["posting_id", "description"], encoding="utf-8-sig", keep_default_na=False)
    texts = " ".join(texts[texts.posting_id.isin(eval_ids)].description).lower()
    assert not [e for e in ex if e.lower().rstrip(".") in texts]


def test_schema_is_strict_with_all_fields():
    assert TE3.SCHEMA["additionalProperties"] is False and TE3.SCHEMA["required"] == ["no_tasks", "tasks"]
    item = TE3.SCHEMA["properties"]["tasks"]["items"]
    assert item["additionalProperties"] is False
    assert item["required"] == ["task", "evidence", "section", "responsibility", "unsure", "notes", "rules_applied"]
    assert item["properties"]["rules_applied"]["items"]["enum"] == [f"R{i}" for i in range(1, 21)]
    assert TE3.schema_problem({"tasks": []}) == "answer has no boolean 'no_tasks'"
    assert TE3.schema_problem({"no_tasks": True, "tasks": []}) is None


# ---------------------------------------------------------------- gate_v3.0
TEXT = ("Responsibilities: Draft and file motions for the litigation team. Help the partners prepare trial binders. "
        "Supervise two paralegals. Automate reports to save time.")


def item(task, evidence, resp="perform", **kw):
    return {"task": task, "evidence": evidence, "section": "duties", "responsibility": resp, "unsure": False,
            "notes": "", "rules_applied": ["R1"], **kw}


def rows(*items, no_tasks=False):
    return TE3.gate("li_1", TEXT, {"no_tasks": no_tasks, "tasks": list(items)})


def test_r3_two_main_verbs_flag_but_not_for_purpose_clause():
    r = rows(item("Draft and file motions", "Draft and file motions"), item("Automate reports to save time",
                                                                            "Automate reports to save time"))
    assert "r3_two_main_verbs" in r[0]["flags"] and r[0]["status"] == "review"
    assert "r3_two_main_verbs" not in r[1]["flags"]


def test_r11_not_exact_and_verb_missing():
    r = rows(item("Draft motions", "draft and file motions"), item("Write motions", "Draft and file motions"))
    assert "r11_evidence_not_exact" in r[0]["flags"]
    assert "r11_verb_not_in_evidence" in r[1]["flags"]
    noun = rows(item("Administration of motions", "Draft and file motions", rules_applied=["R18"]))
    assert "r11_verb_not_in_evidence" not in noun[0]["flags"]


def test_r13_recomputed_and_disagreement_flagged():
    assert TE3.responsibility_r13("Supervise two paralegals", "Supervise two paralegals") == "lead"
    assert TE3.responsibility_r13("Help the partners prepare trial binders", "Help the partners prepare") == "assist"
    assert TE3.responsibility_r13("Draft motions", "Draft and file motions") == "perform"
    assert TE3.responsibility_r13("Manage the team of analysts", "manage the team of analysts") == "lead"
    r = rows(item("Help the partners prepare trial binders", "Help the partners prepare trial binders", "perform"),
             item("Supervise two paralegals", "Supervise two paralegals", "lead"))
    assert "r13_responsibility_disagrees:assist" in r[0]["flags"] and r[0]["r13_computed"] == "assist"
    assert "r13" not in r[1]["flags"]


def test_ui_levels_and_pending_skill_level():
    r = rows(item("Supervise two paralegals", "Supervise two paralegals", "lead"),
             item("Help the partners prepare trial binders", "Help the partners prepare trial binders", "assist"),
             item("Automate reports to save time", "Automate reports to save time"))
    assert [x["ui_level"] for x in r] == ["Leads others", "With support", "Independently"]
    assert {x["skill_level"] for x in r} == {"Pending"}
    assert r[2]["status"] == "accepted" and r[2]["gate_version"] == "gate_v3.0"


def test_no_tasks_conflict_and_missing_v3_fields():
    r = rows(item("Supervise two paralegals", "Supervise two paralegals", "lead"), no_tasks=True)
    assert "no_tasks_conflict" in r[0]["flags"]
    bad = TE3.gate("li_1", TEXT, {"no_tasks": False, "tasks": [{"task": "Supervise two paralegals",
                                                                "evidence": "Supervise two paralegals",
                                                                "section": "duties", "responsibility": "lead"}]})
    assert bad[0]["status"] == "rejected_schema"
    assert TE3.gate("li_1", TEXT, {"no_tasks": True, "tasks": []}) == []
    assert TE3.posting_flags({"no_tasks": False, "tasks": []}) == ["no_tasks_conflict"]


def test_v2_rejections_kept():
    r = rows(item("Bake bread", "Bake fresh bread daily"))
    assert r[0]["status"] == "rejected_evidence_not_found"


# ---------------------------------------------------------------- key2 ledger and caps
@pytest.fixture
def key2(tmp_path, monkeypatch):
    monkeypatch.setitem(K.KEYS["key2"], "ledger", tmp_path / "spend_ledger_key2.csv")
    return tmp_path / "spend_ledger_key2.csv"


USAGE = {"input_tokens": 1000, "output_tokens": 1000, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}


def test_key2_record_label_idempotent_and_key1_untouched(key2):
    key1 = K.KEYS["key1"]["ledger"]
    before = key1.read_bytes()
    usd = K.record("key2", "run_x", "claude-sonnet-5-5", "li_1", USAGE, "msgbatch_a/li_1")
    assert usd == pytest.approx((1000 * 2 + 1000 * 10) / 1e6 * 0.5)
    assert K.record("key2", "run_x", "claude-sonnet-5-5", "li_1", USAGE, "msgbatch_a/li_1") is None
    r = K.rows("key2")
    assert len(r) == 1 and r[0]["key_label"] == "key2" and list(r[0])[-2:] == ["key_label", "event_id"]
    assert key1.read_bytes() == before
    with pytest.raises(ValueError):
        K.record("key1", "run_x", "claude-sonnet-5-5", "li_1", USAGE, "e")


def fake_runner(tmp_path, rep):
    return V.runner(rep, runs=tmp_path / "runs", cache=tmp_path / "cache")


def test_prompt_cap_and_key2_budget_refuse(key2, tmp_path, monkeypatch):
    rs = [fake_runner(tmp_path, 1), fake_runner(tmp_path, 2)]
    with K.lock("key2"):
        st = V.caps(0.50, rs, V.RUN_IDS.values(), files=[])
        assert st["prompt_total"] == pytest.approx(0.50)
        with pytest.raises(SystemExit):
            V.caps(1.01, rs, V.RUN_IDS.values(), files=[])
    for i in range(70):                                   # 70 x $0.006 recorded on rep 1
        K.record("key2", V.RUN_IDS[1], "claude-sonnet-5-5", f"li_{i}", USAGE, f"b/{i}")
    with K.lock("key2"):
        with pytest.raises(SystemExit):                    # 0.42 spent + 0.60 new > 1.00
            V.caps(0.60, rs, V.RUN_IDS.values(), files=[])
    monkeypatch.setattr(V, "KEY2_BUDGET", 0.5)
    with K.lock("key2"):
        with pytest.raises(SystemExit):                    # other key2 spend counts for the key2 budget
            V.caps(0.10, rs, ["other_run"], files=[])


def test_pending_reservation_counts_toward_prompt_cap(key2, tmp_path):
    r1 = fake_runner(tmp_path, 1)
    r1.reserve({"li_1": "text"}, ["li_1"], {"li_1": 0.70})
    with K.lock("key2"):
        with pytest.raises(SystemExit):
            V.caps(0.31, [r1, fake_runner(tmp_path, 2)], V.RUN_IDS.values(), files=[r1.state_f])


def test_rep2_is_identical_request_but_never_reuses_rep1(tmp_path):
    r1, r2 = fake_runner(tmp_path, 1), fake_runner(tmp_path, 2)
    assert r1.params("text") == r2.params("text") and r1.request_sha("text") == r2.request_sha("text")
    assert r1.key("text") != r2.key("text")
    p = r1.params("text")
    assert "temperature" not in p and p["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert p["model"] == "claude-sonnet-5-5" and p["output_config"]["format"]["schema"] == TE3.SCHEMA


def test_held_out_postings_refused_for_live_sets():
    with pytest.raises(SystemExit):
        V.refuse_held_out(["li_1", "li_9"], {"li_9"})
    V.refuse_held_out(["li_1"], {"li_9"})


# ---------------------------------------------------------------- quarantine
def test_label_order_split_is_e14_to_e25():
    ids = [f"li_{i}" for i in range(25)]
    assert Q.test_posting_ids(ids) == Q.label_order(ids)[13:]
    assert Q.quarantined_ids(ids, ["li_s"]) == set(Q.label_order(ids)[13:]) | {"li_s"}


def _gold(path, statuses):
    from openpyxl import Workbook
    wb = Workbook()
    for i, s in enumerate(statuses, 14):
        ws = wb.create_sheet(f"E{i:02d}")
        ws.append(["posting_id", f"li_{i}"])
        ws.append(["title", ""])
        ws.append(["annotation_status", s])
    wb.save(path)


def test_seal_unreadable_and_open_only_once_after_labels(tmp_path):
    df = pd.DataFrame({"posting_id": ["li_1", "li_2"], "task": ["a", "b"]})
    open_, held = Q.split(df, {"li_2"})
    assert list(open_.posting_id) == ["li_1"] and list(held.posting_id) == ["li_2"]
    f = Q.seal(held, "run", root=tmp_path)
    assert f.name == "task_statements.sealed" and not list(tmp_path.rglob("*.csv"))
    with pytest.raises(Exception):
        pd.read_csv(f)                                    # gzip bytes: not readable as a csv by accident
    gold, log = tmp_path / "gold.xlsx", tmp_path / "test_log.jsonl"
    _gold(gold, ["complete_with_tasks"] * 11 + ["in_progress"])
    with pytest.raises(Q.QuarantineClosed):
        Q.open_sealed("run", gold, False, log, root=tmp_path)          # no --test-run
    with pytest.raises(Q.QuarantineClosed):
        Q.open_sealed("run", gold, True, log, root=tmp_path)           # labels incomplete
    _gold(gold, ["complete_with_tasks"] * 11 + ["complete_no_tasks"])
    log.write_text('{"earlier": 1}\n')
    with pytest.raises(Q.QuarantineClosed):
        Q.open_sealed("run", gold, True, log, root=tmp_path)           # test set already scored once
    log.write_text("")
    got = Q.open_sealed("run", gold, True, log, root=tmp_path)
    assert list(got.posting_id) == ["li_2"]
    with pytest.raises(Q.QuarantineClosed):
        Q.open_sealed("run", gold, True, log, root=tmp_path)           # second open refused


def test_tampered_seal_refused(tmp_path):
    Q.seal(pd.DataFrame({"posting_id": ["li_2"]}), "run", root=tmp_path)
    (tmp_path / "run" / Q.SEALED_NAME).write_bytes(gzip.compress(b"posting_id\nli_3\n"))
    gold = tmp_path / "gold.xlsx"
    _gold(gold, ["complete_with_tasks"] * 12)
    with pytest.raises(Q.QuarantineClosed):
        Q.open_sealed("run", gold, True, tmp_path / "log.jsonl", root=tmp_path)


def test_assemble_keeps_held_out_rows_out_of_task_statements(tmp_path, monkeypatch):
    monkeypatch.setattr(Q, "QUARANTINE_ROOT", tmp_path / "q")
    R = fake_runner(tmp_path, 1)
    ans = {"no_tasks": False, "tasks": [item("Supervise two paralegals", "Supervise two paralegals", "lead")]}
    for t in ("A " + TEXT, "B " + TEXT):
        (R.cache_dir).mkdir(parents=True, exist_ok=True)
        (R.cache_dir / f"{R.key(t)}.json").write_text(json.dumps({"batch_id": "b", "custom_id": "c", "model": V.MODEL,
                                                                  "output": ans}))
    p = pd.DataFrame({"posting_id": ["li_open", "li_held"], "description": ["A " + TEXT, "B " + TEXT]})
    seal = Q.seal
    monkeypatch.setattr(Q, "seal", lambda rows, name: seal(rows, name, root=tmp_path / "q"))
    ts = V.assemble(R, p, held={"li_held"})
    assert list(ts.posting_id) == ["li_open"]
    on_disk = pd.read_csv(R.run_dir / "task_statements.csv", dtype=str)
    assert set(on_disk.posting_id) == {"li_open"}
    assert set(pd.read_csv(R.run_dir / "posting_status.csv", dtype=str).posting_id) == {"li_open"}
    assert (tmp_path / "q" / R.run_dir.name / Q.SEALED_NAME).exists()


# ---------------------------------------------------------------- join, agreement, error groups
def test_join_check_reports_prefix_mismatch():
    b = pd.Series(["li_1", "li_2"])
    ok = V.join_check(b, ["li_1"], {"E01": "li_1"}, pd.Series(["li_1", "li_2"]), ["li_9"])
    assert ok["format_mismatch"] is False and ok["skill_mentions"]["rows_with_id_in_batch3s"] == 2
    bad = V.join_check(b, ["li_1"], {"E01": "li_1"}, pd.Series(["1", "li_2"]), [])
    assert bad["format_mismatch"] is True and bad["skill_mentions"]["rows_with_id_in_batch3s"] == 1


def it(i, task, s, e, section="duties"):
    return SV.Item(id=i, task=task, spans=[(s, e)], section=section, evidence="x")


def test_agreement_lists_tasks_in_only_one_run():
    a = {"p": [it("a1", "Draft motions", 0, 10), it("a2", "Review files", 20, 30)]}
    b = {"p": [it("b1", "Draft motions", 0, 10), it("b2", "Plan trips", 50, 60)]}
    r = V.agreement(a, b, ["p"])
    assert r["strict"]["f1"] == 0.5 and r["only_in_run1"] == ["a2"] and r["only_in_run2"] == ["b2"]


def test_error_groups_priority():
    g = [it("g1", "Draft motions", 0, 10), it("g2", "Maintain files", 20, 30), it("g3", "Review deals", 40, 50)]
    p = [it("p1", "Prepare motions", 0, 10), it("p2", "Collaborate with teams", 60, 70),
         it("p3", "Review deals", 40, 45), it("p4", "File deals", 44, 50)]
    df = V.error_groups([{"sheet": "E01", "posting_id": "x", "golds": g, "preds": p}]).set_index("id")
    assert df.group["g1"] == "verb choice (R5/R19)" and df.group["g2"] == "R6 vague"
    assert df.group["p2"] == "R19 frames" and df.group["p4"] == "R3/R16 splitting"
    assert "g3" not in df.index                            # strict match
