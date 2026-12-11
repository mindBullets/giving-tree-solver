# Giving Tree — Route Solver

## What this project is
Giving Tree is a volunteer-run parish Christmas gift program. Families apply, parishioners buy gifts, and volunteer drivers deliver them in mid-December. Routes are currently built by hand in MapQuest. This folder is the Python routing solver that replaces that step.

The goal is a route for every confirmed driver. The solver runs on its own from the family spreadsheet; a TypeScript web app (Next.js, Prisma, Supabase/Postgres) will call it later as a service.

**Deadline (relaxed 2026-11-13): routes done in December, before mid-December delivery. Goal is a clean, non-hacky build I can inspect, learn from and rebuild myself, not speed.**

## How I want you to work with me
I am a UX designer, not a software engineer. As of 2026-11-13 this is an AI-assisted implementation project, not a tutoring project: you write the code, I own the design.

- You write the code, tests and terminal commands, and make the commits on the `ai-implementation` branch. Merge to `main` only after the real-data end-to-end test passes and I agree.
- I review design and implementation decisions. Before building anything that involves a choice (data shape, statuses, defaults, what gets flagged, library choice), give me the options with your recommendation first and wait for my call. Purely mechanical work doesn't need a check-in.
- Log every code change in `SKIPPED_SKILLS.md`: one row naming the skill I skipped and the commit hash, so I can come back and learn it after delivery.
- Build and test each piece on the fixtures first (add pytest tests as you go), then I run it on `data/`.
- When you use a concept, name it in a few words so I can look it up later. No quizzes or reviews.
- Keep replies concise. I lose track of long answers.
- Before you edit any file, tell me what you plan to change and wait for me to agree.
- Database design coaching (`docs/db-design-handoff.md`) is paused until after delivery.

## Spaced repetition (paused 2026-11-13)
Paused with the switch to AI-assisted implementation. `REVIEW.md` is frozen as a record; don't read it at session start, run reviews, or add concepts. New concepts go in `SKIPPED_SKILLS.md`. When I resume, restart every row at interval 1 or do one recall pass to sort them.

The rules below applied while tutoring and are kept for when it resumes.
`REVIEW.md` tracks concepts I've learned with review intervals. I learn fastest by applying a concept in context, not by recalling it cold.
- At session start, read `REVIEW.md` and note which concepts are due. Don't quiz me up front.
- While we work, when a due concept fits the task, have me apply it there (write the command, explain the choice, spot the bug). At most 3 reviews per session.
- Only if a concept is 3+ days overdue with no natural fit, ask a short standalone recall question.
- After each review, update its interval and dates. When we cover a new concept, add it with a 1-day interval and an "Apply it by" note tied to this project.

## What I'm learning at College of San Mateo (Fall 2026)
Point out when project work uses something from these classes (in one line; no practice detours during the sprint). Never help with the class assignments themselves, and don't reuse class code here or project code in class.
- CIS 121 UNIX/Linux (bash): shell basics, redirection, pipes, filesystem and permissions, vim done. Then networking, package management, security, bash scripting (late Nov), task automation (early Dec).
- CIS 254 Object-Oriented Programming (Java): methods and testing, conditionals, loops, strings, arrays done. Then designing classes, mutable vs immutable objects, ArrayList, recursion, exception handling.
- CIS 132 Databases (MySQL): SELECT, joins, views, ER modeling, mapping ER to tables done. Then normalization, indexing, transactions, procedures and triggers, NoSQL.

## Data rules
- Real family data stays in `data/`, which is git-ignored. Never move it, copy it elsewhere, print full rows into chat, or include it in commits.
- Don't open or read files in `data/` yourself. Ask me to run commands and tell you the result.
- Exception (agreed 2026-11-13), geocoding fixes only, and only after asking me each time (I may say no): for codes the geocoder flags, you may read `Code`, `Street`, `Unit`, `City` and `Zip`, selected by a command that pulls only those columns. Never in the same read as names, phones, notes or kid data, so an address is never tied to a person in what you see. Don't repeat addresses in replies, commits, fixtures, docs or memory. Log each use (date, codes, why) in the case-study material file.
- The parish approved using the real family data (2026-10-28). Still build and test each piece on the fixtures first, then run on `data/`. The rules above about not printing, copying or committing real rows still apply.
- Current input (2026-12-09, final addresses): `data/Giving Tree 2026 tabular 09Dec.xlsx` (made from the coordinator's `data/Giving Tree 2026_09Dec26.xlsx`; earlier files stay for reference). In that sheet column K holds delivery notes (door codes, call when outside), so its headers were set to `... | Num_Kids | Notes | Pickup`. Edits after conversion (pickups, address fixes, Bag_Tags, Bikes) go in the tabular file, never the source sheet; reconverting would wipe them. The coordinator's raw sheet has blank/duplicate headers: rename row 1 to the converter's headers before converting. To learn about its structure, write probe scripts outside the repo that print counts and value shapes only, and have me run them.
- Script output that I paste into chat shows codes and counts only, never names, phones, addresses or child details.
- Never commit `.env` or API keys.

## Environment
- Windows, VS Code, Git Bash as the terminal. Give me bash commands with forward-slash paths, not PowerShell.
- `man` is not available in Git Bash. Use `<command> --help` instead.
- Project lives at `D:/Dev/giving-tree/solver`. Python 3.12 managed with uv, in `.venv`. Add packages with `uv add <name>`; run scripts with `uv run python scripts/<file>.py`.
- uv's cache is on C: and the project is on D:, so uv warns about hardlinks. Harmless; `export UV_LINK_MODE=copy` in `~/.bashrc` silences it.
- Installed: geopy, pandas, python-dotenv, openpyxl (reads `.xlsx`). OR-Tools gets added at the solver stage.

## Pipeline
Depot (church): 1 Notre Dame Ave, San Mateo, CA 94402. Every route starts and ends here; the outside-radius check measures from here.

1. **Geocoding.** Address to latitude/longitude with Nominatim via geopy.
2. **Distance matrix.** Every pair of stops including the church. Start with haversine, then real drive times (OSRM).
3. **Solver.** OR-Tools capacitated VRP: church is the depot where every route starts and ends; fixed fleet where every confirmed driver gets a route; car capacity in bags (default 20); configurable minimum stops per driver (default 4), relaxed when there are more drivers than stops allow.
4. **Output.** A stop list per driver, a folium map for checking, and a Google Maps link per driver for turn-by-turn navigation.

Every step must be auditable and overridable by a human.

## Status and next steps (update this as we go)
Done:
- Environment set up: uv, Python 3.12 venv, packages installed, `data/` and `scripts/` folders created, `.gitignore` covers `.venv`, `data/` and `.env`.
- VS Code confirmed on the `.venv` interpreter (status bar shows `solver (3.12.13)`).
- Nominatim test geocode works: `scripts/test_geocode.py` printed Belmont City Hall with lat/long.

- Family list exported to `data/families-2025.csv` (UTF-8 with BOM, so read with `encoding="utf-8-sig"`). 808 lines = header + 84 families + 723 all-comma blank rows. Every real row has a Code.
- Columns: Code, Family #, Name, Phone, ROUTE, City, Address, # Kids, # Bags, Special Instructions, plus ~10 empty trailing columns. Address is a full one-line address, ready to geocode. City is mostly blank. ROUTE holds last year's hand-built routes (a baseline to compare against) and "Pick Up" for families who collect at the parish office (exclude from routing). # Bags is mostly empty; gift volume estimate still to decide.
- Some names/addresses show `□` in the terminal even though the file is UTF-8. Likely bad characters in the source spreadsheet, not the export. Not yet checked in Excel.

- Synthetic test file `fixtures/families-fake.csv` (safe to commit): same columns, BOM and trailing blank rows as the real export. 13 fake families at public places. Edge cases: accented name (T-2), quoted comma (T-3), line break inside a field (T-5, so `wc -l` says 18 but there are 13 records), unit numbers written two ways at one address (T-8/T-12), Pick Up (T-9), fake address (T-10), far away in Sacramento (T-11), missing address (T-13).
- First git commit `201d749` (deleted the `main.py` placeholder first).

- `scripts/geocode.py` pieces 1–4 done: load fixture with `utf-8-sig`, drop blank rows/columns, flag pickups (case/space-insensitive) and keep deliveries (12 of 13), geocode one family with a 10s timeout, guard `None` with a message naming Code and address. `"Pickup"` without a space still isn't matched.
- Piece 5 done: loops all deliveries through `RateLimiter` (1/sec, ~1s per family). Fixture run findings:
  - T-13 (blank address): NaN became the text "nan" and geocoded to Nangarhar, Afghanistan. Silent failure.
  - T-12 (`610 Elm St # B`): matched only "San Carlos" (city center). Silent failure.
  - T-8 (`610 Elm St #B`): returned None. Unit numbers break Nominatim, and the real data has many.
  - T-10 (fake street): None, as expected. T-11 (Sacramento): geocoded correctly but ~80 miles away.
  - Lesson: a non-None result isn't necessarily right; validate after geocoding too.

- Fake drivers in `fixtures/drivers-fake.csv`: 15 drivers, capacities in bags (converted from the old boxes x 5 on 2026-11-16). Edge cases: D-09 not confirmed (exclude), D-13 blank capacity (default to standard). 14 confirmed drivers vs. 12 fake deliveries also exercises the "more drivers than stops" relaxation of the minimum-stops rule.
- Pushed to private GitHub repo `mindBullets/giving-tree-solver` (remote `origin`, upstream set). After committing, `git push` uploads.

Build to December (AI-assisted), branch `ai-implementation` (pushed to origin 2026-11-16; ask before merging). Every code commit is logged in `SKIPPED_SKILLS.md`. 201 tests pass (`uv run pytest`). Mode: full auto except design decisions; I run every real-data command.
1. ✅ 2026 data: `scripts/convert_2026.py` (one-time; already run, I hand-edited the output `data/Giving Tree 2026 tabular.xlsx` — never rerun it with `--force`) and `scripts/load_2026.py`. Real: 65 families, 64 deliveries, 1 pickup (E-4), 147 kids.
2. ✅ Geocode: `scripts/geocode_2026.py` -> `data/families-2026-geocoded.csv`. Real: 63 address_found + 1 manual (E-10), 0 to review, farthest 6.8 mi (radius 15). Backups: `data/families-2026-geocoded.bak.csv`, `.manual-backup.csv`. Hand fix = enter lat/long and set status (col B) to `manual`; review_reason is recomputed.
3. ✅ Distance: `scripts/distance_2026.py`, OSRM road times (step 5b); haversine x 1.3 at 25 mph only with `--allow-estimate`.
4. ✅ Solver: `scripts/solve_2026.py` + `scripts/drivers_2026.py`. Min 4 stops/driver (soft, applies to empty routes too), soft 45-min target per route, drops reported. Real run with fake drivers (`fixtures/drivers-2026-fake.csv`, 11 confirmed): all 64 routed. Straight-line run: most 42–45 min, two sedans ~62. OSRM run (2026-11-15): 45–51 min, spread 6 min, outlier gone.
5. ✅ Output (code done 2026-11-13, my checks pending): `scripts/output_2026.py` -> `data/routes-2026.xlsx` (Summary with Maps links, a tab per driver, Pickups, Not routed if any) and `data/routes-2026-map.html` (codes only; Esri tiles because OSM blocks file:// pages and CARTO now watermarks keyless use). Checks: (a) ✅ map shows streets (2026-11-13); (b) ✅ Maps links work on my phone (2026-11-15); (c) driver tab columns suit drivers — pending.
5b. ✅ Code (2026-11-13): `scripts/routing.py` (OSRM adapter, cache `data/osrm-cache.json`), wired into distance/solve/output; `--allow-estimate` flag on all three; offline fake OSRM in `tests/conftest.py`. ✅ Real run 2026-11-15: map follows roads; all 64 routed, routes 45–51 min.
Decided 2026-11-15: units in Maps links (`Street #Unit`, 25b666e); keep soft 45-min target; driver tab columns OK.
5c. ✅ Code (2026-11-15, 5db2283): optional `Bag_Tags` column in the Families sheet (comma/semicolon list; blank until assigned) shown in driver and Pickups tabs; tag count vs. Bags checked (mismatch printed by code + cell shaded; untagged only counted). Route picture per driver tab below the stop list (`scripts/route_image.py`, staticmap + Pillow, Esri tiles, labels `<stop> <code>`); tile failure = loud warning, workbook still written. 155 tests.
   2026-11-16 (6751d62): picture fills the frame (own zoom, up to 2x resolution, printed size), 4:3 following the route's long side, 22 px bold labels for night reading; bunched labels move apart with leader lines (cfba338) and avoid covering the route (7bc23a7) and the map credit (1d18a43); cluster labels listed in an edge column with non-crossing leader lines (4840322).
   ✅ Picture checked in print preview 2026-11-16 (looks good).
   Decided 2026-11-16 (option A follow-up): routes labeled R-01.. in the cars list (names blank), each route tab has a heading (stops, bags, minutes) and Driver/Phone write-in lines (bf1fe08; fake list `fixtures/cars-2026-fake.csv`). No lock on the routes file (timelines are fluid). A late family change = rerun solve and reprint all packets.
   ~~Start next session here~~ (done 2026-11-23, see step 6): step 6 with a real cars list `data/cars-2026.csv` (columns `driver_id, name, phone, vehicle, capacity_bags, confirmed`; R-01.., names blank, capacity blank = 20). Expect 10–14 cars; could dry-run 10, 12 and 14 now. Still to do: I add a `Bag_Tags` column to the Families sheet of `data/Giving Tree 2026 tabular.xlsx` (blank is fine), rerun `output_2026.py`, and check a printed/print-preview driver tab (picture placement, size, legibility). Optional: `run_2026.py` wrapper.
6. Real-data end-to-end test with real drivers saved as `data/drivers-2026.csv` (now a cars list `data/cars-2026.csv`, see 5c); fixes; merge to main after I agree. Then a walkthrough doc of the routing build so I can rebuild it.
   2026-11-23: new family list converted to `data/Giving Tree 2026 tabular 23Nov.xlsx` (69 families, 160 kids; G-6..G-9 new; Nov 15 hand fixes carried over by me). Config points at it and at `data/cars-2026.csv` (5622964): 9 cars R-01..R-09, 20 bags each. G-8 not found (typo, fixed). Bike rule added (b173180). Final run: 68 deliveries routed, 1 pickup (E-4), 3 bike families (B-7, C-7, F-5) on separate routes; first 9-car run was 47–60 min per route. I checked it looks right.
   2026-12-09: final family list (addresses confirmed) converted to `data/Giving Tree 2026 tabular 09Dec.xlsx` (69 families, 160 kids, no adds/removals; config 7401cd0). Hand edits carried over from 23Nov (cleaner street spellings, E-10 kept for its manual lat/long, G-8 typo fix, D-3 street spelling that geocodes). Pickups now E-4, B-4, G-3 (B-4 and G-3 from coordinator notes). G-8 still street-level (imprecise), accepted. Cars list now 10, all SUVs (vehicle column only; capacity stays the 20-bag cap) (R-10 added; 9-car list in `data/cars-2026.9cars.bak.csv`). Run: 66 deliveries routed, 3 pickups, routes 47–56 min, bike families on R-03, R-05, R-09.
   Print setup (c1f8110): every tab US Letter, landscape, fit 1 page wide, narrow margins, header row repeats, route picture on its own page.
   QR codes (bf5b9b1, library `qrcode`): one per Google Maps link on page 1 of each driver tab, under the stop list; whole-pixel modules, standard quiet zone, about 3 in square. All 10 decode with ZXing; I confirmed one scans on my phone.
   Opening in the Google Maps app: Android usually opens the app directly; iPhone may open Safari first (tap "Open in app"). Browsers keep only ~3 stops between start and end, so drivers should use the app. Option if iPhones keep landing in Safari: a second iPhone-only QR with `comgooglemapsurl://` (not built).
   Contact lines (197afd3, moved b48a960, 2026-12-10): one merged, centered row right under the last stop (16 pt bold, one line per line of git-ignored `data/contact-line.txt`; no file = no row); QR code and picture one row lower. Demo passes none.
   Page 1 layout (43912e1, 2026-12-10): route picture beside the QR codes, printed at most 480 px (~5 in) tall (labels stay 22 px; the picture is framed for the smaller size), no page break; route tabs fit 1 page wide and 1 tall. All 12 demo routes fit with room to spare.
   Route tab cleanup (cc0f254, 2026-12-10, decided by me): hidden columns Parent 2, Phone 2, Bags (parish bundles a super bag), Bikes, Bag tags, Est. minutes (no traffic); Parent 2/Phone 2 added to Notes on new lines. Heading row (stops, bags, minutes) removed as inaccurate; one line 'Route R-01  Driver: ___  Phone: ___'. Text size check (HE75-style, 16 arcmin min / 20-22 preferred at ~60 cm => 12 pt min, 17 pt preferred printed): 11 pt now prints ~9.5-11 pt; Fonts raised (16a8554): stop list 16 pt (prints ~14 pt, ~18 arcmin; width-bound, bigger shrinks back), Route/Driver line 18 pt bold, grid lines on stop list, QR caption 2 lines 22 px.
   Front/back packets (6405728, 2026-12-10, decided by me): front = Route/Driver line, Maps link, stop list, contact row; back = QR codes + map as big as fits (labels 26 px). Text target for 60-70-year-olds with reading glasses in a dark car with a flashlight: 16 pt printed (~21 arcmin at 60 cm). Each route tab picks the biggest size up to 16 pt that keeps the front on one page; Parent 1, Street, City, Notes wrap (taller rows, grid lines). City and Zip stay visible (my call). Route tabs use a fixed print scale, not fit-to-page, because Excel ignores manual page breaks under fit-to-page. Demo: 15-16 pt printed, map ~7.7 x 5.8 in. Fix fe13126: Notes and map ran past the page width in print preview, so 12% width slack and the map is placed by absolute position. Fix 32b728f: maps ran onto a 3rd page because the repeated stop-list header row ate the back page; header no longer repeats, map max 92% of page height. I confirmed in print preview (2026-12-10): all 10 real maps fit on the back.
   **Start next session here:** print-preview a driver tab and test a QR on an iPhone; fill `Bag_Tags` when tags are assigned and rerun; then merge to main after I agree, and the walkthrough doc.

Run order (from `solver/`): `uv run python scripts/geocode_2026.py` -> `uv run python scripts/solve_2026.py` -> `uv run python scripts/output_2026.py`. Defaults point at `data/` files; for fake drivers pass the workbook, geocoded csv and `fixtures/drivers-2026-fake.csv` as the first three args to solve and output.

Portfolio demo (2026-11-16, 5f01012): `demo/` holds a fake season run through the real pipeline (`demo/make_demo.py`), the route-picture iterations and `demo/README.md` (brief + plan for the aftline.com portfolio Claude). Fake data only.
Local web page (2026-11-16, 6f354e5): Streamlit (`scripts/app_2026.py`), localhost only, started by double-clicking `Giving Tree Routes.bat` (make a desktop shortcut to it). Tabs: Make routes (runs `run_2026.py`: geocode -> solve -> output, stops at first failure), Route pictures (`data/route-pictures/`), Address problems. Looks plain on purpose: function first, polish after coordinator feedback.
Not doing: hosted coordinator tool on a subdomain (decided 2026-11-16 to keep running on my computer).

Open/optional: a check for lat/long hand-edited without status=manual; self-hosted OSRM in Docker (later); case-study material Phase 2 section (proposed, not approved; log any data-exception use there).

Older plan (pre-sprint; items above supersede where they overlap). Next, in order:
5. Finish `scripts/geocode.py`, tested against `fixtures/families-fake.csv` first:
   a. ✅ Done: missing addresses are skipped with `pd.isna` + `continue` and print the Code only (no names).
   b. ✅ Done (`#B` / `# B` forms): `cleaned_address` column built before the loop with `.str.replace(r'\s*#\s*\w+', '', regex=True)`; original `Address` kept for the driver. T-8 and T-12 now match house-level. Still to do: `Apt 2` / `Unit 4` forms (add a fixture row first).
   c. ✅ Done: check uses Nominatim's `place_rank` from `location.raw`, not the display string. `MIN_PLACE_RANK = 28`: 30 = house/building/POI, 28 = interpolated house number (accepted), 26–27 = street, 16 = town. Added fixtures T-14 (city only, rank 16) and T-15 (nonexistent house number, rank 26); both are flagged.
   d. ✅ Done (uncommitted as of 2026-11-02): one output row per family, pickups included (they get staged at the church). Statuses: `address_found`, `not_found`, `interpolated`, `no_address`, `pick_up`, `imprecise`. `TEST_MODE` switch picks the input/output pair; output always goes to `data/` (`families-fake-processed.csv` or `families-2025-processed.csv`). Reruns load the previous output into a `code → row` dict and reuse a row only if its status is in `REUSABLE_STATUSES` (`address_found`, `interpolated`) and the address is unchanged; pickups and blank addresses are decided fresh every run. Tested: second run reuses 10, retries 3; changing T-4's address re-geocodes it.
   d2. **Do first next session:** the fixture header was lowercased by hand (`code`, `address`...), so it no longer matches the real export (`Code`, `Address`, `ROUTE`) and `TEST_MODE = False` would hit a KeyError. Put the fixture header back to the original capitalization, then normalize column names in code right after `read_csv` (pattern taught: `df.columns.str.strip().str.lower().str.replace(' ', '_')`; check what `# kids` and `family #` become). Rerun, then commit the 5d work. Also undo the T-4 test address if it's still in the fixture.
   d3. ✅ Done (Nov 3): summary prints status counts + Codes needing review (`NEEDS_ATTENTION_STATUSES`). Real run: 71/84 address_found, 10 not_found, 1 imprecise, 2 pick_up; rerun reuse works on real data. Bar: every delivery family must have a deliverable address before routing.
   d4. d3 follow-up (next session; start with a warm-up recall of geocode.py). Clean stray spaces out of codes at load (real data has `E- 3`, `F -1`; add a fake fixture row). I inspect the 10 not_found rows myself in Excel and describe patterns (never paste addresses); each pattern becomes a fake fixture row; fix what code can, send the rest to the coordinator. Later, in the solver stage: fail fast if any delivery family has no lat/long.
   e. Flag addresses outside a configurable radius of the church for the chair to review.

Test script (an example I was given, fine to use as is):
```python
from geopy.geocoders import Nominatim

geolocator = Nominatim(user_agent="giving-tree-route-prototype")
location = geolocator.geocode("1 Twin Pines Ln, Belmont, CA")
print(location.address, location.latitude, location.longitude)
```

## 2026 data (learned 2026-11-13 from probes and anonymized screenshots)
- Source: one sheet, `Giving Tree 2026`, Excel A–L, header in row 1: `Code | Name | Phone | Address | Gender | Child_Name | Age | Size | Wishes | Num_Kids | Pickup | Notes` (B = one or two parents; K and L added by me).
- Block layout: a code row (family fields + Num_Kids), then one row per kid. 65 families, 146 kid rows (1–4 per family). Codes unique; 2 have stray spaces.
- Messy cells: B has 1–2 parents (`Fname y/and/& Fname Lname`, `Fname Lname & Fname Lname`, `Lname, Fname`, middle names, notes in `[..]` or `(..)`); C has 1–2 phones (`### ### ####`, `###-###-####`, `### ### -####`, two separated by ` - ` or a space); D is `street [unit], city, zip` with units like `#2`, `# 2`, `Apt`, `Unit`; one kid row has a note in D, one in B. Kid ages are text, 4 sizes were turned into dates by Excel.
- Target (decided 2026-11-13): two sheets. **Families**: `Code | Parent1_Name | Parent2_Name | Phone1 | Phone2 | Street | Unit | City | Zip | Pickup | Notes`. **Kids**: `Code | Child_Name | Gender | Age | Size | Wishes`. Linked by `Code`; number of kids is counted from Kids, not typed.

## Decided — don't reopen without asking
- 2026 input is read straight from the `.xlsx` (no CSV export step).
- 2026 sheet moves to the two-sheet tabular layout above, via a one-time converter I run; original file stays untouched. Goal: solve the format once and have it stay solved.
- Converter grouping: a value in Code starts a new family; rows after it up to the next code are its kids. Family fields come only from the code row; text on a kid row in B/C/D/J/K/L goes to the Review sheet, never silently dropped.
- Converter splits parents (on ` y `, ` and `, `&`; flips `Lname, Fname`; copies a shared last name to a first-name-only Parent1) and phones, splits Address into Street/Unit/City/Zip, moves `[..]`/`(..)` notes from names into Notes. Every inference or failure gets a Review row with its Excel row number.
- Pickups: explicit `Pickup` column (`yes` or blank). The loader reads only that column.
- Number of kids is counted from the Kids sheet. The converter checks the old Num_Kids once and flags mismatches. Bags stay 1 per kid by default.
- The loader keeps family-level fields plus a kid count and drops child names, ages, sizes, gender and wishes at load (data minimization).
- Nominatim is the primary geocoder because its results can be stored permanently. Google's terms limit cached coordinates to 30 days and require Google maps for display. Addresses that fail get fixed by hand rather than sent to Google.
- Car capacity in bags (changed 2026-11-16, 4269271): cars carry bags, not boxes. Column `capacity_bags`; blank = 20 (config `STANDARD_CAPACITY_BAGS`). 20 is a practical cap: more and the driver can't find the right bag at the door, even though a sedan could hold far more. ~147 bags / 20 = 8 cars minimum; we get 10–14 drivers a year, so capacity rarely binds.
- Bags per family: 1 bag per kid by default (configurable). A staff-entered `# Bags` value overrides the estimate. Fixture T-2 (3 kids, `# Bags` = 2) tests the override.
- Gift volume: boxes were only my way to estimate volume (a big cardboard box holds 4–5 bags). Dropped 2026-11-16; everything is counted in bags.
- ROUTE mixes delivery method with route assignment. Normalize at load: derive a pickup/delivery flag (currently `is_pickup`, matched case- and space-insensitively), then use only that. ROUTE is just last year's baseline for comparison. The web app gets separate `delivery_method` and `route_id` fields.
- CSV columns get parsed with pandas, not awk: quoted addresses contain commas, so `awk -F,` shifts fields by a different amount on each row.
- Credit "© OpenStreetMap contributors" wherever geocoded results are shown.
- The solver uses existing VRP libraries for now. Hand-rolling a solver is deferred.
- Build order: solver first, then the chair's route review screen (map plus adjustable stop lists), then family sign-up and approvals. Google Forms keeps handling applications this season.
- The app and solver talk through a JSON contract: the app sends stops, gift units, car capacities, rules and locked stops; the solver returns ordered stops per driver plus anything it couldn't assign. Define this contract early.
- Live driver tracking is a stretch goal. This season, drivers can share their location with the coordinator through Google Maps or Find My, and a "Delivered" button per stop is the lighter in-app option.
- Real road times come from OSRM, not Google (decided 2026-11-13). Google's terms block caching past 30 days and require Google maps for display, and need a billing key. All OSRM calls go through one adapter (`travel_matrix`, `route_path`); the server URL is config, so the public demo server now swaps for a self-hosted Docker copy later. Responses are cached in `data/`. Only lat/long is sent, never codes or names.
- No silent fallback: if OSRM is unreachable the run stops. Straight-line estimates only with an explicit `--allow-estimate` flag, and output is labeled as estimated.
- Bikes (decided 2026-11-23, b173180): at most one bike family per route (`MAX_BIKE_FAMILIES_PER_ROUTE`); the limit counts families, so a family with 2 bikes still routes. Found by whole-word match on Kids.Wishes (bike, bicycle, bici, bicicleta, plurals); optional Families `Bikes` column overrides (blank = wishes, number = use it). Only the count is kept, never the wish text. A bike counts as its kid's 1 bag. Too many bike families for the cars = reported as not routed. Bikes column in Summary and stop lists, count in route heading.
- Bag tags (decided 2026-11-15): optional `Bag_Tags` column in the Families sheet, written as a comma list (`12, 13, 14`); no range expansion (tags may contain dashes). Shown in driver tabs as a check against Bags.
- Routes meet drivers (decided 2026-11-16): solve ahead, assign the night of (option A). I calculate routes ahead of time from the expected cars and capacities; packets are printed ahead and a driver is handed a route on delivery night. Once calculated, routes stay fixed: a family cutoff comes first (no more families after it), and drivers are locked the first week of December. No laptop or internet needed on the night.
- Driver route overview (decided 2026-11-15): drivers get a printed packet plus phone. Each driver tab carries a static route picture below the stop list (staticmap + Pillow), labeled stop number + code, no names or addresses. Phone navigation stays the Google Maps link.
- Getting the Maps link to drivers (decided 2026-12-09, app stays local): a QR code of each Google Maps link printed in the packet (option A over texting links). Packets print on US Letter, landscape.
