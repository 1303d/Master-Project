# Rolesmith UI: 8 corrections (guide)

For: Dhanush, and the Claude session that applies the fix. From: Priyanka (8 Dec 2026).

There are two files:

- **`rolesmith-ui-fixes.patch`** holds the code: one git patch, 10 files, all in `ui/`. No backend changes.
- **This guide** says what each fix is, where it goes, why, and how to check it.

## 1. Apply it

- **Built on:** `ui-integration-v2` at commit **`880e733`** ("UI access link: #access=CODE...").
- **On `ui-integration-v2`:** the patch applies cleanly. Run `git apply --check` first.
- **On `auth-approval`:** it applies with `-3`. Two files conflict, and both conflicts are "add to the end" ones: keep **both sides**.
  - `ui/css/theme.css`: keep your lines, then add the patch's new block after them.
  - `ui/admin.html`: keep your `<link>` lines and add `<link rel="stylesheet" href="css/theme.css">` once.

```
git checkout ui-integration-v2        # or the branch picked at the freeze
git pull
git checkout -b ui-fixes-dec8
git apply --check rolesmith-ui-fixes.patch   # on auth-approval: git apply -3 rolesmith-ui-fixes.patch
git apply rolesmith-ui-fixes.patch
```

**How it was checked:**
- `node --check` passes on every `ui/js` file.
- I opened the HR list, HR review, HM list and employee Openings in a browser against a **small stand-in API** with sample roles. That was not the real API, because I don't have `serving_v1.sqlite`.
- `scripts/ui_e2e.py` only uses ids the patch keeps (`#approve`, `#changes`, `#hr-note`, `#decide-msg`, `#o-loc`, `#o-min`, `#o-max`, `#post-inside`, `#filled`), so it should still pass. **Please run it on SQLite before merging.**

---

## 2. The corrections

Line numbers are the **new** lines after the patch, on `880e733`.

### #1 HR review page: show the role as the job posting, no people
**What Priyanka saw:**
- HR had a "People inside" tab with employee names, emails and their matched tasks and skills.
- The "What was asked for" tab was a table with "In postings", "added by manager", "Recognised inside", "7× · 4 people" and "gap".

**What was agreed:** HR approves the **posting**, not people. HR sees the role laid out like the job posting, then sets the offer and approves.

| File | Change |
|---|---|
| `ui/hr-review.html` | **Removed** the `.seg` tab bar (old lines 43–47: "What was asked for" / "People inside"). `#tab-body`, `#offer` and `#decide` stay. |
| `ui/js/review.js` lines 1–40 | **Replaced** `share()`, `askedTab()` and `peopleTab()` with `bullets()` + `postingPreview()`. It keeps: the HM's note, the summary (posting asked for, experience, education), and a **"Job posting preview"** card with bullets: *What you will do* (tasks), *What you need* (Core skills), *Nice to have* (other skills). That's the same three blocks as `ta.js`. The "Recognised inside N of M" row is removed. |
| `ui/js/review.js` line 78 | `render()` now writes `postingPreview()` into `#tab-body` (no tab state). |
| `ui/js/review.js` click handler | Removed the `data-tab` branch. Approve and Request changes are **unchanged** (same checks: note required, location required, both salaries or neither). |
| `ui/css/theme.css` | `.posting-preview` styles (coral bullets) and `#tab-body` spacing. |

**Check:**
1. Sign in as Ana and open a role With HR.
2. You should see no tabs, no names, no numbers and no "gap". The bullets are under the three headings.
3. Approve and Request changes behave as before.

### #2 The employee doesn't see a role HR posted (status changed, pages didn't)
**What I found:** the API is right. `app/write.py` line 132, `EMP_VISIBLE = {"Posted internally", "Posted"}`, and `GET /requisitions` returns those roles to `u-emp`. With fresh data, Openings lists the role. The cause is that **every page reads the API once, when it opens**. In the three-window demo, the employee window was opened before HR posted, so it kept the old list until someone reloaded it.

Separately, "Mark filled" removes the role from Openings on purpose (Filled internally isn't visible to employees). Check Openings **before** marking it filled.

| File | Change |
|---|---|
| `ui/js/api.js` lines 143–168 | `boot()` now ends with `watchForChanges()`. When the tab comes back into view (at most once every 5 s), it calls `GET /requisitions` once and compares `req_id:status:row_version`. If anything changed, it **reloads the page**. It skips the reload while the user has typed into a field, and does nothing for ADMIN or when signed out. |
| `ui/js/store.js` (`toRole`, `postedOn`) | The employee persona gets no history, so "posted" was always empty and Openings said "Today". It now falls back to the role's `updated_at`. |

**Check:**
1. Keep Amara's window open on Openings.
2. In Ana's window, post the role internally.
3. Click back into Amara's window: it reloads by itself and shows "Data Engineer · Employees only".

**Not fixed (needs a backend decision):** the public careers page `ta.html` (no sign-in) uses `boot(..., { public: true })`. With no session, `CACHE.list` is empty, so **a visitor who isn't signed in sees "No open roles"**. Showing external postings publicly needs a public read endpoint, for example `GET /public/postings` returning title, offer and items for `Posted` only, with no names. Your call.

### #3 HR dashboard ("Workforce")
**What I found:** it exists, at **HR sidebar → Workforce** (`hr-dashboard.html`, linked from `ui/js/hrnav.js`). Priyanka hadn't spotted it. One fragile thing: `workforce-data.js` was loaded **after** the `boot()` call.

| File | Change |
|---|---|
| `ui/hr-dashboard.html` lines 34–39 | `<script src="js/workforce-data.js">` moved **before** `api.js`, so the data is always there before `dashboard.js` runs. |

**Check:** as Ana, click Workforce. The charts and tables load, and the Console shows no errors.

### #4 The full ID shows in HR's list
**What Priyanka saw:** `7024744d-87fb-45aa-ab9f-b3c2efad725b · Data Engineer` on HR → Reviews, while the HM list shows `RS-5F11`. Sample roles showed as `S-REQ-3`.

| File | Change |
|---|---|
| `ui/js/store.js` lines 30–37 | `shortId()`: UUIDs → `RS-7024` (as before). **New:** `S-REQ-3` → `RS-S03`, so every list uses one format. Links still use the full ID. |
| `ui/js/hr.js` lines 20, 32 | `${r.id}` → `${shortId(r.id)}` in both tables. |
| `ui/js/ta.js` lines 25, 40 | Same on the careers list and the posting header. |

**Check:** HR Reviews, the HM list and the careers page all show `RS-XXXX` / `RS-S0N`.

### #5 Pages don't use the full width
**Cause:** `ui/css/style.css` line 678 sets `.work { max-width: 1040px; }`, with the column left-aligned next to the sidebar, so wide screens get an empty right side. The HM search bar (`.startbox`) was also capped at 760px.

| File | Change |
|---|---|
| `ui/css/theme.css` (new block at the end) | `body.light .work { max-width: 1400px; width: 100%; margin: 0 auto; padding: 40px clamp(24px, 4vw, 64px) 72px; }`. `.work .startbox { max-width: none; }` lines the search bar up with the table. `.page` gets the same max width and padding. |

**Check:** on a 1440px-wide screen, My roles and Reviews fill the area next to the sidebar, and the search bar and table are the same width.

### #6 Relative time, newest first
**What Priyanka asked for:** "Updated" should say *27 min ago / 3 h ago*, then the date after a day, so the role worked on last is easy to find.

| File | Change |
|---|---|
| `ui/js/store.js` lines 39–61 | New helpers: `relTime(iso)` returns *just now · N min ago · N h ago · Yesterday · 4 Dec*. `fullTime(iso)` returns *8 Dec 2026, 14:32* in the **viewer's own time zone**. `timeCell(iso, fallback)` returns `<time title="full time">relative</time>`. The new name avoids clashing with `ago()` in `employee.js`. |
| `ui/js/store.js` (`toRole`) | New fields: `updatedAt` (`r.updated_at`) and `sentAt` (the last "→ With HR" history time). The old `updated` and `sent` stay. |
| `ui/js/hm.js` lines 14–21 | My roles is **sorted newest first** and uses `timeCell(r.updatedAt)`. |
| `ui/js/hr.js` lines 17–35 | Both HR tables are sorted newest first. "Sent" and "Updated" use `timeCell`. |

**Check:** create a draft and it's on top with "just now". Hovering over the time shows the full date and time.

### #7 Old colours still showing
**What I found:**
- Every work page loads `theme.css` last.
- What looked "old" were **leftover blue borders** in `style.css` (`rgba(43,108,163,…)`, about 90 rules) and the **blue "calm" note** (`light.css` line 145, `#EEF4FB`).
- `admin.html` didn't load `theme.css` at all.

| File | Change |
|---|---|
| `ui/css/theme.css` (end) | On light pages, the border colour of the affected components (cards, inputs, chips, rows, tabs…) is set to `var(--line)`. It only changes colour, adding no new borders. Hover on clickable cards is coral. `.hr-note.calm` → warm `#F7F5F1`. |
| `ui/admin.html` lines 8, 10 | Adds the Geist font link and `css/theme.css`. |

### #8 Premium polish in her own style (nothing copied)
This uses only her tokens (Geist, warm neutrals, one coral accent), and everything is in the new block at the end of `ui/css/theme.css`:
- **Page titles:** bigger and tighter (`clamp(32px, 2.6vw, 40px)`, letter-spacing −.035em).
- **Cards and tables:** 16px corners, a hairline warm border and a very soft shadow.
- **Tables:** 14px row padding, a warm hover, and times that never wrap.
- **Sidebar:** the active item is a soft coral pill with the coral edge.
- **Inputs:** the coral focus glow from the front page's title box.
- **Main button:** a 1px lift and a coral shadow on hover.
- **Reduced motion:** all motion is off when the user turns motion off in their settings.

---

## 3. Ideas (suggestions, not in the patch: ask Priyanka first)
1. **Footer branding:** the footer says "Northeastern University × Workhuman". Her rule is no branding that implies an endorsement. Suggested: "Capstone project · fictional company and people".
2. **Runbook order** (`docs/demo_runbook.md` section 2): step 11 "Mark filled" comes **before** step 12 "Apply". Once the role is filled, Amara can't find it to apply. Move Mark filled to the end.
3. **Public careers page:** see #2. Either add a public read endpoint, or say in the demo that the careers page is shown while signed in.
4. **Empty states:** a short line and a small version of the star logo instead of an empty table ("No roles yet. Type a job title above to start.").
5. **Loading state:** during `boot()`, show a faint version of the page layout (no fake delay) so slow API calls don't flash an empty page.

## 4. Test checklist after applying (SQLite, reset first)
1. `python scripts/ui_e2e.py`: all checks pass.
2. HR review: no tabs, no names, no "gap". There are three bullet blocks, and Approve and Request changes work.
3. HR Reviews: short IDs and relative times, newest first.
4. HM My roles: newest first, "just now" on a new draft, and the full time on hover.
5. Three windows: Ana posts internally → click into Amara's window → it reloads and shows the role.
6. Mark filled → the role leaves Amara's Openings (on purpose).
7. Workforce opens with charts and no Console errors.
8. Wide screen: no big empty right side, and the search bar matches the table width.
9. No blue borders or notes left on light pages.

## 5. Prompt for Claude (paste as is)
> Apply `rolesmith-ui-fixes.patch` to this repo, following `rolesmith-ui-fixes-GUIDE.md`.
> 1. Make a branch from the branch picked at the freeze (`ui-integration-v2` or `auth-approval`): `git checkout -b ui-fixes-dec8`.
> 2. `git apply --check` first. On `auth-approval`, use `git apply -3`, and resolve the two conflicts (`ui/css/theme.css`, `ui/admin.html`) by keeping both sides as section 1 says.
> 3. Don't change the backend. Don't add the ideas in section 3 unless I say so.
> 4. Start the stack on SQLite, reset the demo data, run `python scripts/ui_e2e.py`, then go through the checklist in section 4. Report any failure with its output.
> 5. Never put `SUPABASE_DB_URL` in code, the image, the repo or logs. Show me the diff before committing.
