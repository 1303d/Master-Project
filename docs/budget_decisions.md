# Budget and pending decisions (tracked copy; no posting text)

Local detailed record: `data/eval/BUDGET_CHANGES.md` (gitignored). Ledger: `data/eval/spend_ledger.csv` (tracked).

## Enforced stop — UNCHANGED
`scripts/spend_tracker.py` `BUDGET = 25.0` (cumulative). CLAUDE.md: "Eval spend stop: $25 cumulative" for the
professor-approved Anthropic key; going past it needs an explicit "continue" (code comment names Dhanush).
Ledger on 2026-11-30: **$21.197822** cumulative, **$0.00** pending reservations.

## 2026-11-30 — $50 additional allowance authorized, NOT APPLIED (baseline unresolved)
- Owner (Lochan Enugula): additional allowance **$50**, *replacing* an earlier **$10** allowance (not on top);
  baseline = ledger balance at the original additional-budget authorization; later charges + pending reservations count.
- Not applied: the earlier $10 Anthropic allowance and its date are not recorded in the project. The only "$10
  allowance" in the docs (`docs/HANDOFF.md`) is the **Mistral** provider quota, a different provider and ledger.
- Candidate baselines (none chosen): $21.0147 (2026-11-18) → stop $71.01; $21.0528 (2026-11-29) → $71.05;
  $21.1978 (2026-11-30) → $71.20; $25.00 → $75.00.
- To apply: the owner states the authorization date / ledger balance; the $25 stop holder agrees; change `BUDGET` once
  and record the old and new values here.

## Task-to-skill pilot — NOT RUN
Run cap **$1.40** (`--max-usd`), proposed `max_tokens` 8,000, candidate cap 30 (`task_skill_match_v3`). Worst case
$1.306, estimated ≈ $0.64. Fits under the current $25 stop (headroom $3.80).

## Pending decision — "Work" lexical trigger
The v3 generic stop list applies to **concept** skills only. The taxonomy types the skill "Work" as a **tool**, so it
still triggers as a name match on tasks starting "Work on …". Options: extend the explicit stop list to tool-typed
skills, or keep it. Undecided; not changed.
