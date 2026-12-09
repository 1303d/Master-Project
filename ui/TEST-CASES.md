# Rolesmith UI · use-case tests

Front-end only: no backend is connected yet. Everything is stored in the browser (localStorage).
Last run: 7 Dec 2026, from a clean browser (Safari: Develop → Empty Caches, or clear site data). **77 of 77 passed**, no page errors.
Re-run after the redesign (7 Dec 2026): **64 of 64** end-to-end checks across all three personas and **16 of 16** design checks passed, no page errors.

Demo logins (password `demo` for all): `maya@northbeam.io` (hiring manager), `ana@northbeam.io` (HR),
`amara.okafor@northbeam.io` (employee, open to internal moves), `hannah.brooks@northbeam.io` (employee, not open).

## Sign in

| ID | Steps | Expected |
|---|---|---|
| A1 | Sign in with a wrong password | "Email or password not recognised", stays on sign-in |
| A2 | Sign in as Maya | Lands on My roles |
| A3 | Look at the browser's saved data | No password stored |

## Internal flow (Maya → Ana → Amara)

| ID | Steps | Expected |
|---|---|---|
| I1 | Maya types "Data Engineer" on My roles | New role, status Draft |
| I2 | Open Requirements | Pre-filled from market data, core items present |
| I3 | Open Look inside | Tabs for people open to moves (Amara, Marcus, Sofia) |
| I4 | Same page | Hannah (opted out) never named |
| I5 | Open Send to HR before choosing | Send blocked, "Still needed" message |
| I6 | Look inside → **Post internally** | Goes to Send to HR, Posting = "Internal · employees only" |
| I7 | Send | Status With HR |
| I8 | Recall | Back to Draft |
| I9 | Send again, sign in as Ana | Reviews list shows the role, tagged "Post internally" |
| I10 | Open Review | "Posting asked for: Internal · employees only" |
| I11 | Request changes with no note | Asks for a note |
| I12 | Add note, Request changes | Status Changes requested |
| I13 | Sign in as Maya | My roles shows an update from HR |
| I14 | Open Send to HR | HR's note is shown |
| I15 | Send again | Status With HR |
| I16 | Ana: Approve with no location | Asks for a location |
| I17 | Only a minimum salary | Asks for both salary numbers |
| I18 | Location + both salaries, Approve | Status Approved |
| I19 | Open Post | "Internal posting · employees only", button **Post internally** |
| I20 | Post internally | Status Posted internally |
| I21 | Open the public careers page | Role not listed |
| I22 | Open the role's public link | "This posting is not live" |
| I23 | Amara: Openings | Role listed, tagged "Employees only" |
| I24 | Open it, Apply | "Applied", Apply button gone |
| I25 | Check Maya's mail | Application mail from Amara with the role card |
| I26 | Maya: Look inside | Amara tagged **Applied** |
| I27 | Maya: Send to HR page | "1 employee has applied" |
| I28 | Ana: Post page → **Mark filled** | Status Filled internally |
| I29 | Amara: Openings | Role gone |
| I30 | Amara: My profile | Application shows "Closed" |

## External flow

| ID | Steps | Expected |
|---|---|---|
| E1 | Maya: new role → **Hire externally** | Send to HR shows "External · public careers page" |
| E2 | Back on Look inside → Change | Choice cleared, can pick again |
| E3 | Send; Ana approves with offer; open Post | "Public job posting", button **Post externally** |
| E4 | Post externally | Status Posted |
| E5 | Public careers page | Role listed |
| E6 | Open the posting | Location, salary, "What you bring" shown |
| E7 | Same page | No employee names, no recognition, no awards |
| E8 | Amara: Openings | Role listed, tagged "Also public" |
| E9 | Internal posting → Ana clicks **Post externally** | Status Posted (posted both ways) |
| E10 | Public careers page | Now listed |

## Employee side

| ID | Steps | Expected |
|---|---|---|
| P1 | Sign in as Amara | Lands on Feed ("Hi Amara") |
| P2 | Open the front page | Sent to the Feed |
| P3 | Logo | Goes to the Feed |
| P4 | Feed | Pinned HR post, New openings card, recognition, "Sample data" label |
| P5 | Feed | Hannah never named |
| P6 | Openings: Department = Cloud Ops | Only Site Reliability Engineer |
| P7 | Who can apply = Employees only | Only "Employees only" roles |
| P8 | Who can apply = Also public | Only "Also public" roles |
| P9 | Work type = Remote | Only remote roles |
| P10 | Good match (3+ core) | Only roles with 3+ core matched |
| P11 | Search "dbt" | Analytics Engineer |
| P12 | Search "zzzz" | "No openings match" |
| P13 | Sort = Best match | Highest match first |
| P14 | Open ML Engineer | Hiring manager, salary, "3 of 5" match |
| P15 | Ask Aisha | Mail to the hiring manager, pre-filled |
| P16 | Apply, then look again | Applied once only |
| P17 | Check mail | Aisha received the application |
| P18 | Mail from Maya → click a suggested time | Reply sent, time marked agreed |
| P19 | Maya opens the thread | "Time agreed" |
| P20 | My profile → switch off | "Hidden" |
| P21 | Maya: Look inside | Amara no longer listed |
| P22 | Same page | Still counted ("1 more would fit") |
| P23 | Maya: New message | Amara not offered as a recipient |
| P24 | Amara switches back on | "Visible" |
| P25 | Sign in as Hannah | Lands on Feed |
| P26 | Hannah: My profile | "Hidden" |
| P27 | Hannah applies | Application saved (opting out doesn't block applying) |

## Access between sides

| ID | Steps | Expected |
|---|---|---|
| G1 | Amara opens My roles (hm.html) | Sent to her Feed |
| G2 | Amara opens the HR dashboard | Sent to her Feed |
| G3 | Maya opens HR Reviews | Sent to My roles |
| G4 | Maya opens the employee page | Sent to My roles |
| G5 | Ana opens Look inside | Sent to Reviews |
| G6 | Ana opens the employee page | Sent to Reviews |
| G7 | Signed out, open the employee page | Sign-in page |

## Bugs found and fixed in this run

- G1/G2: an employee opening a hiring manager or HR page bounced between the two forever. Pages now send anyone to their own home (`requireRole` in `js/session.js`).
- P23: an opted-out employee was still offered in the mail "To" list. Opted-out people are now left out (`recipients()` in `js/messages.js`).

## Not covered (needs the backend)

Real sign-in and permissions, data shared between people's browsers, real recognition data, email delivery, and calendar invites.
The mock sign-in is **not** security: anyone can change the saved user in the browser.
