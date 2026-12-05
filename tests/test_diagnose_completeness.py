"""Completeness diagnosis: counted sentences = task_completeness count; cause rule; sample stratified + seeded."""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
import diagnose_completeness as D  # noqa: E402
import task_completeness as TC  # noqa: E402

TEXTS = ["SUMMARYThe analyst supports the finance team. KEY RESPONSIBILITIESPrepares monthly reports."
         "Reconciles bank accounts.Reviews invoices for accuracy.QUALIFICATIONSBachelor degree in accounting required.",
         "We are a company.\n- Prepare tax returns for clients\n- Bachelor degree in accounting\nReview client files weekly.",
         "You will:Build models for marketing teams.Deploy models to production.Essential Requirements:Python needed."]


def test_counted_sentences_match_counter_and_spans():
    for t in TEXTS:
        s = D.counted_sentences(t)
        assert len(s) == TC.duty_sentences(t)["n"]
        assert all(t[x["start"]:x["end"]].strip() == x["sentence"] for x in s)


def lab(codes):
    return pd.DataFrame({"duty": ["b" if c == "b" else "a" for c in codes],
                         "covered": ["" if c == "b" else c for c in codes]})


def test_cause_rule():
    assert D.cause(lab("yyyybbbb"))["cause"] == "counter_overcount"
    assert D.cause(lab("bbbb"))["cause"] == "counter_overcount"          # no real duties: all overcount
    assert D.cause(lab("nnnnnnnyy"))["cause"] == "model_skipped"
    assert D.cause(lab("ynnnbb"))["cause"] == "mixed"
    assert D.cause(lab("yyyyn"))["cause"] == "counter_overcount"         # exactly 20% uncovered


def test_sample_seeded_and_proportional():
    sd = pd.DataFrame({"posting_id": [f"li_{i}" for i in range(101)], "status": ["needs_review"] * 101})
    sectors = {f"li_{i}": ("A" if i < 34 else "B" if i < 68 else "C") for i in range(101)}
    a, b = D.sample(sd, sectors), D.sample(sd, sectors)
    assert a == b and len(a) == 20 and len(set(a)) == 20
    assert sorted(pd.Series([sectors[i] for i in a]).value_counts().tolist()) == [6, 7, 7]
