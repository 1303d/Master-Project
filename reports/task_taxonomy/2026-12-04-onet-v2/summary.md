# O*NET mapping v2: variants, IWA-first (2026-12-04)

Run: `python scripts/task_taxonomy_onet_v2.py` (offline; local models; no API). Same 148 E01-E13 gold tasks as the thin
slice (`../2026-12-03-slice/`, kept unchanged). Numbers come from `variants.csv` and `metrics.json` unless another file
is named. Variants, measures and the selection rule were fixed in `src/task_taxonomy/onet_variants.py` before the run;
nothing was tuned on review data (no human verdicts exist yet).

## Canonical form fixes (`canonical_v2.csv`)
- "e.g." / "i.e." now end the object; an empty object is taken from the evidence after the frame phrase.
- Status: 140 `ok`, 8 `from_evidence`, 0 `frame_only`. 10 keys changed; distinct keys 146 → 148
  (e.g. `work|` → `work|vendor and users in planning`, `configur|… services e.g` → `configur|… services`).
- The mapping itself uses the task text, so these fixes change dedup keys only, not the O*NET scores.

## Variants
| | method | model |
|---|---|---|
| V1 | top-1 DWA, its IWA (thin slice, without the margin rule) | bge-small |
| V2 | IWA-first: IWA score = max over its DWAs; best DWA inside the top IWA | bge-small |
| V3 | V2 + occupation prior (only DWAs linked to the role group's O*NET occupations) | bge-small |
| V4 | V2 on the ensemble (mean of bge-small and MiniLM DWA scores) | bge-small + MiniLM |
| V5 | V3 + V4 | bge-small + MiniLM |
| V6 | V2 | bge-base-en-v1.5 @ a5beb1e3 (downloaded 2026-12-04) |

Prior: no role group fell back to all DWAs. Allowed DWAs per role group: 16 (data scientist) to 47
(systems / network admin) of 2,087 (`metrics.json` → `prior`).

## Results (`variants.csv`)
| variant | coverage (IWA = DWA) | IWA stability | DWA stability | occupation consistency | median score | IWA margin median | distinct IWAs |
|---|---|---|---|---|---|---|---|
| V1 | 1.000 | 0.372 | 0.304 | 0.318 | 0.798 | 0.0075 (DWA) | 69 |
| V2 | 1.000 | 0.372 | 0.304 | 0.318 | 0.798 | 0.0094 | 69 |
| V3 | 1.000 | 0.541 | 0.500 | 1.000 | 0.769 | 0.0132 | 49 |
| V4 | 0.932 | 0.514 (0.730 / 0.514) | 0.459 | 0.377 | 0.701 | 0.0123 | 70 |
| **V5** | 0.791 | **0.655** (0.831 / 0.655) | 0.635 | 1.000 | 0.663 | 0.0226 | 50 |
| V6 | 1.000 | 0.372 | 0.318 | 0.331 | 0.766 | 0.0133 | 73 |

- Coverage = score >= 0.60 (no margin rule). IWA and DWA coverage are always equal: the DWA is the best inside the
  top IWA, so it has the same score.
- Stability = share of tasks keeping the same IWA (DWA) when bge-small is swapped for MiniLM (V6: bge-base → MiniLM).
  For the ensembles, each model is dropped in turn (drop bge / drop MiniLM); the lower value counts.
- Margin quartiles (min, Q1, median, Q3, max) for every variant are in `variants.csv`.

## Selection
Rule: the highest IWA-level stability among variants with occupation consistency >= V1 (0.318); tie = the simpler
variant (order V1, V2, V6, V3, V4, V5). V2, V3, V4, V5, V6 qualify. **Chosen: V5** (IWA stability 0.655).
DWA level for V5: stability 0.635, coverage 0.791.

## Caveats (flagged; the rule was applied as fixed)
1. **V2 = V1 by construction.** With IWA score = max over its DWAs, the top IWA always holds the top DWA, so V2
   picks the same DWA as V1 for every task (test `test_iwa_first_with_max_aggregation_equals_v1_top`). IWA-first
   only changes something together with a prior or an ensemble.
2. **The occupation prior makes consistency 1.0 by definition** (V3, V5), so the consistency filter cannot reject
   them. It also shrinks the choice to 16-47 DWAs, which makes agreement easier; part of V3/V5's higher stability
   comes from the smaller pool, not from better understanding. `config/role_onet_map.csv` maps each role group to only
   1-2 occupations (e.g. contracts → 13-1041.00 Compliance Officers), so legitimate DWAs of other occupations are
   excluded.
3. **The ensemble lowers scores** (MiniLM cosines are lower), so the 0.60 floor removes tasks: V4 coverage 0.932,
   V5 0.791 (31 tasks below the floor). The floor was set for bge-small alone.
4. **Model size is not the issue:** V6 (bge-base) has the same IWA stability as V1/V2 (0.372) and similar consistency
   (0.331).
5. Stability here means agreement between two embedding models, not correctness. The review sheet is the
   correctness check.

## "review contracts" (E06:B10, role group contracts)
- V1: "Approve expenditures." (IWA: Authorize business activities or transactions) — wrong.
- V5: "Verify accuracy of records." (IWA: Evaluate the quality or accuracy of data) — still not right.
  V5 top-3 IWAs: Evaluate the quality or accuracy of data | Examine financial activities, operations, or systems |
  Consult legal materials or public records. The third is the closest. The contracts role group maps only to
  Compliance Officers, so legal-review DWAs of other occupations are not allowed (caveat 2).

## 10 examples, V1 vs V5 (`examples.csv`; E06:B10 + 9 seeded random tasks)
| task | canonical | V1 DWA | V5 DWA (IWA) |
|---|---|---|---|
| E06:B10 | review\|contracts | Approve expenditures. | Verify accuracy of records. (Evaluate the quality or accuracy of data.) |
| E02:B8 | work\|director of infrastructure | Coordinate project activities with other personnel or departments. | Supervise information technology personnel. (Supervise personnel activities.) |
| E07:B11 | provid\|general legal | Direct administrative or support services. | Represent the interests of clients in legal proceedings. (Present information in legal proceedings.) |
| E10:B13 | resolv\|user's technical issues | Provide technical support for software maintenance or use. | same DWA |
| E03:B26 | train\|search models and architectures | Train personnel on proper operational procedures. | Train others in computer interface or software use. (Train others to use equipment or products.) |
| E04:B17 | develop\|actionable recommendations | Recommend changes to improve computer or information systems. | Analyze market or customer related data. (Analyze market or industry conditions.) |
| E10:B21 | escalat\|complex problems | Collaborate with others to resolve information technology issues. | same DWA |
| E12:B8 | build\|machine-learning models | Build models, patterns, or templates. | Develop scientific or mathematical models. |
| E01:B36 | liais\|project stakeholders on ongoing basis | Discuss business strategies, practices, or policies with managers. | Coordinate resource procurement activities. |
| E07:B16 | maintain\|contractual agreements and corporate governance documents | Maintain records of sales or other business transactions. | Prepare documentation for contracts, transactions, or regulatory compliance. |

My reading (not a verdict; the review decides): V5 is better for E07:B11, E12:B8, E07:B16; worse for E02:B8 and E01:B36;
"train search models" is wrong in both (O*NET "train" = teaching people).

## Review workbook
`onet_review_v2.xlsx` (gitignored; copied to `C:\Users\dhanu\Downloads\`): the same 40 task IDs as `onet_review.xlsx`
(checked: `review_same_ids_as_v1` = true), with V5's top-3 IWAs (+ scores), the DWA inside IWA #1, and empty
"human verdict", "better_choice" and "reason" columns. No contact-like cells.
