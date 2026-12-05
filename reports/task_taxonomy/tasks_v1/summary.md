# Full task taxonomy v1 (2026-12-05)

Source of every number: `metrics.json` in this folder (written by `scripts/task_taxonomy_full_v1.py`).
Input: usable rows of the full v3.1 run under row policy v1.1; E14-E25 sealed and not read. Free, local, no API.

## Inputs
- Open postings 1988; needs_review 101; with no usable task 118.
- Task rows 24756: usable 22337, blocked 2419.

## Step 4: canonical + dedup
- Unique tasks 16777 (distinct canonical keys 18692).
- Exact duplicate rows 3645; near merges (same verb, object cosine >= 0.9) 2498 pairs, 2905 keys in merged groups.
- Unique tasks seen in 2+ postings: 2198.
- frame_only: 18 rows (13 unique tasks).
- Distinct verbs 713. Top 10: provid 1199, maintain 1004, develop 939, assist 715, manag 712, implement 677, support 546, design 491, work 451, perform 439.

## Step 5: O*NET mapping (frozen V8)
- 16777 unique tasks; 18235 task x role-group rows (912 tasks in 2+ role groups).
- Top-1 IWA score quantiles (0/10/25/50/75/90/100%): 0.4207 / 0.5763 / 0.6157 / 0.6586 / 0.7018 / 0.7423 / 1.0269.
- Distinct top-1: IWAs 255, DWAs 1035, GWAs 41.

| GWA | share of unique tasks |
|---|---|
| 4.A.3.b.6 Documenting/Recording Information | 0.1447 |
| 4.A.3.b.1 Working with Computers | 0.0982 |
| 4.A.3.b.2 Drafting, Laying Out, and Specifying Technical Devices, Parts, and Equipment | 0.0826 |
| 4.A.2.a.4 Analyzing Data or Information | 0.082 |
| 4.A.2.b.2 Thinking Creatively | 0.0759 |
| 4.A.4.a.2 Communicating with Supervisors, Peers, or Subordinates | 0.0636 |
| 4.A.4.b.6 Providing Consultation and Advice to Others | 0.0629 |
| 4.A.4.b.4 Guiding, Directing, and Motivating Subordinates | 0.0495 |
| 4.A.1.a.1 Getting Information | 0.0428 |
| 4.A.2.b.4 Developing Objectives and Strategies | 0.0344 |

## Emerging candidates (exploratory, not in the product)
- Bottom 10% of top-1 scores (score <= 0.5763): 1684 unique tasks.
- HDBSCAN: 68 clusters, noise 325 (0.193).
- Cluster examples (task text) are in `data/processed/tasks_v1/emerging_candidates.csv` (gitignored).

| cluster | size | mentions | top verbs | example group IDs |
|---|---|---|---|---|
| 0 | 12 | 15 | implement, analyz, mentor | 5 in metrics.json |
| 1 | 15 | 15 | implement, manag, design | 5 in metrics.json |
| 2 | 13 | 13 | model, promot, follow | 5 in metrics.json |
| 3 | 13 | 13 | creat, writ, debug | 5 in metrics.json |
| 4 | 11 | 19 | maintain, build, analyz | 5 in metrics.json |
| 5 | 12 | 13 | contribut, review, deploy | 5 in metrics.json |
| 6 | 10 | 11 | develop, driv, tak | 5 in metrics.json |
| 7 | 86 | 101 | stay, build, develop | 5 in metrics.json |
| 8 | 30 | 39 | develop, design, implement | 5 in metrics.json |
| 9 | 12 | 14 | com, build, develop | 5 in metrics.json |
| 10 | 19 | 23 | maintain, creat, updat | 5 in metrics.json |
| 11 | 23 | 33 | implement, develop, lead | 5 in metrics.json |
| 12 | 22 | 24 | lead, evaluat, build | 5 in metrics.json |
| 13 | 33 | 39 | develop, automat, manag | 5 in metrics.json |
| 14 | 12 | 12 | manag, streamlin, support | 5 in metrics.json |
| 15 | 11 | 11 | review, assist, condition | 5 in metrics.json |
| 16 | 13 | 13 | support, execut, lead | 5 in metrics.json |
| 17 | 20 | 20 | configur, troubleshoot, ensur | 5 in metrics.json |
| 18 | 18 | 21 | manag, implement, driv | 5 in metrics.json |
| 19 | 21 | 39 | build, maintain, design | 5 in metrics.json |
| 20 | 11 | 14 | creat, build, run | 5 in metrics.json |
| 21 | 39 | 56 | design, implement, optimiz | 5 in metrics.json |
| 22 | 17 | 17 | review, identify, monitor | 5 in metrics.json |
| 23 | 31 | 33 | deploy, handl, support | 5 in metrics.json |
| 24 | 38 | 42 | troubleshoot, defin, resolv | 5 in metrics.json |
| 25 | 12 | 22 | implement, test, mov | 5 in metrics.json |
| 26 | 17 | 21 | manag, configur, install | 5 in metrics.json |
| 27 | 17 | 18 | open, maintain, set | 5 in metrics.json |
| 28 | 27 | 33 | manag, build, administer | 5 in metrics.json |
| 29 | 10 | 10 | configur, support, maintain | 5 in metrics.json |
| 30 | 12 | 14 | lead, integrat, apply | 5 in metrics.json |
| 31 | 12 | 12 | maintain, perform, creat | 5 in metrics.json |
| 32 | 20 | 20 | creat, set, manag | 5 in metrics.json |
| 33 | 10 | 10 | manag, review, secur | 5 in metrics.json |
| 34 | 27 | 27 | work, prosecut, updat | 5 in metrics.json |
| 35 | 20 | 23 | manag, administer, configur | 5 in metrics.json |
| 36 | 25 | 35 | implement, clos, coordinat | 5 in metrics.json |
| 37 | 16 | 16 | migrat, develop, defin | 5 in metrics.json |
| 38 | 15 | 18 | configur, manag, creat | 5 in metrics.json |
| 39 | 14 | 14 | decommission, install, mov | 5 in metrics.json |
| 40 | 71 | 75 | resolv, updat, creat | 5 in metrics.json |
| 41 | 25 | 33 | design, optimiz, own | 5 in metrics.json |
| 42 | 17 | 17 | support, pitch, develop | 5 in metrics.json |
| 43 | 19 | 19 | act, serv, visit | 5 in metrics.json |
| 44 | 11 | 11 | support, serv, follow | 5 in metrics.json |
| 45 | 10 | 13 | manag, reset, provid | 5 in metrics.json |
| 46 | 29 | 29 | support, assist, develop | 5 in metrics.json |
| 47 | 16 | 16 | address, meet, resolv | 5 in metrics.json |
| 48 | 18 | 18 | manag, maintain, modify | 5 in metrics.json |
| 49 | 14 | 14 | support, configur, work | 5 in metrics.json |
| 50 | 13 | 14 | complet, resolv, field | 5 in metrics.json |
| 51 | 15 | 19 | participat, order, review | 5 in metrics.json |
| 52 | 15 | 16 | driv, leverag, transfer | 5 in metrics.json |
| 53 | 11 | 11 | grow, driv, conduct | 5 in metrics.json |
| 54 | 20 | 20 | work, support, adopt | 5 in metrics.json |
| 55 | 15 | 17 | design, develop, build | 5 in metrics.json |
| 56 | 14 | 14 | lead, represent, prepar | 5 in metrics.json |
| 57 | 25 | 27 | handl, prioritiz, manag | 5 in metrics.json |
| 58 | 24 | 24 | manag, deploy, configur | 5 in metrics.json |
| 59 | 23 | 24 | develop, deploy, design | 5 in metrics.json |
| 60 | 25 | 27 | assist, represent, handl | 5 in metrics.json |
| 61 | 28 | 33 | enter, updat, manag | 5 in metrics.json |
| 62 | 16 | 16 | identify, determin, find | 5 in metrics.json |
| 63 | 14 | 23 | argu, respond, propound | 5 in metrics.json |
| 64 | 25 | 27 | design, lead, oversee | 5 in metrics.json |
| 65 | 22 | 28 | manag, maintain, design | 5 in metrics.json |
| 66 | 14 | 24 | design, implement, support | 5 in metrics.json |
| 67 | 14 | 15 | optimiz, design, provid | 5 in metrics.json |

## Step 6: task -> skill
- Links 506185: explicit 59313, posting 446872; links leaving their posting 0.
- Task rows with >= 1 explicit link: 15518 (0.6947).
- Pairs (unique task x skill, explicit): 54088; support >= 5: 133; lift > 1: 123; stable: 118; shown: 118 (84 unique tasks).

## Step 7: role stats (role_group x seniority)

| variant | postings | cells | cells >= 30 | task also_common (unstable) | skill also_common (unstable) |
|---|---|---|---|---|---|
| all | 1988 | 72 | 28 | 0 (0) | 250 (117) |
| excl_needs_review | 1887 | 72 | 26 | 0 (0) | 225 (96) |

- Line decisions that change without the needs_review postings: tasks 0 of 14797, skills 18 of 14775.

## Step 8: stability
- O*NET embedding swap, top-1 IWA: raw 0.6326, chance-corrected 0.6315 (eval-148 reference 0.5946 / 0.5934); DWA raw 0.5116.
- Emerging clusters, other seeds vs seed 42: mean AMI 0.9234 (1: 0.8998, 2: 0.9326, 3: 0.9066, 4: 0.9395, 5: 0.9386).
