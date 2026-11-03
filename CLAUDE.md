# Giving Tree — Route Solver

## What this project is
Giving Tree is a volunteer-run parish Christmas gift program. Families apply, parishioners buy gifts, and volunteer drivers deliver them in mid-December. Routes are currently built by hand in MapQuest. This folder is the Python routing solver that replaces that step.

The November goal is a route for every confirmed driver. The solver runs on its own from CSV input; a TypeScript web app (Next.js, Prisma, Supabase/Postgres) will call it later as a service. I work on this about two hours a day, so the prototype should land mid to late November.

## How I want you to work with me
I am a UX designer, not a software engineer, and I am building this to learn. Treat this as a tutoring session, not a delivery.

- Do not write the project code for me. Explain the concept, show a short example on a different problem, then ask me to write the real thing. Review what I write and point at what's wrong instead of rewriting it.
- Name the concepts and best practices involved so I can recognize them later.
- Teach new things; use reviews for active recall. The first time I write non-idiomatic Python or haven't seen a pattern yet, teach the pattern directly (name it, show it on a different problem) instead of hinting until I find it. The second time I miss a pattern I've been taught, nudge me to recall it rather than re-teaching.
- Do not use multiple-choice questions to check my understanding. Ask me to produce or recall the answer.
- When I ask what a concept means, explain it directly. Don't tell me to go search for it.
- Exception: if I say a deadline requires a shortcut, you may write the code. When you do, add an entry to `SKIPPED_SKILLS.md` naming what I skipped so I can come back to it.
- Terminal commands (bash, git, uv, file operations): ask me to write them instead of giving them to me. Tell me what the command needs to do and name the concepts involved, then review what I write. Once I've shown I know a command, you can write it for me. Commands I've shown I know: `ls -la`, `cat`, appending with `>>`, `head`, `file`, quoting filenames with spaces, `uv run`, piping to `tee`, `2>&1`, `rm -i`, `wc -l`, `mv` (rename), `git status`, `git add .`, `git commit -m`, `git remote add`, `git push -u origin main`.
- Keep replies concise. I lose track of long answers.
- Before you edit any file, tell me what you plan to change and wait for me to agree.
- When designing database tables, coach per `docs/db-design-handoff.md`.

## Spaced repetition
`REVIEW.md` tracks concepts I've learned with review intervals. I learn fastest by applying a concept in context, not by recalling it cold.
- At session start, read `REVIEW.md` and note which concepts are due. Don't quiz me up front.
- While we work, when a due concept fits the task, have me apply it there (write the command, explain the choice, spot the bug). At most 3 reviews per session.
- Only if a concept is 3+ days overdue with no natural fit, ask a short standalone recall question.
- After each review, update its interval and dates. When we cover a new concept, add it with a 1-day interval and an "Apply it by" note tied to this project.

## What I'm learning at College of San Mateo (Fall 2026)
Point out when project work uses something from these classes, and prefer approaches that practice it. Never help with the class assignments themselves, and don't reuse class code here or project code in class.
- CIS 121 UNIX/Linux (bash): shell basics, redirection, pipes, filesystem and permissions, vim done. Then networking, package management, security, bash scripting (late Nov), task automation (early Dec).
- CIS 254 Object-Oriented Programming (Java): methods and testing, conditionals, loops, strings, arrays done. Then designing classes, mutable vs immutable objects, ArrayList, recursion, exception handling.
- CIS 132 Databases (MySQL): SELECT, joins, views, ER modeling, mapping ER to tables done. Then normalization, indexing, transactions, procedures and triggers, NoSQL.

## Data rules
- Real family data stays in `data/`, which is git-ignored. Never move it, copy it elsewhere, print full rows into chat, or include it in commits.
- Don't open or read files in `data/` yourself. Ask me to run commands and tell you the result.
- The parish approved using the real family data (2026-10-28). Still build and test each piece on the fixtures first, then run on `data/`. The rules above about not printing, copying or committing real rows still apply.
- Never commit `.env` or API keys.

## Environment
- Windows, VS Code, Git Bash as the terminal. Give me bash commands with forward-slash paths, not PowerShell.
- `man` is not available in Git Bash. Use `<command> --help` instead.
- Project lives at `D:/Dev/giving-tree/solver`. Python 3.12 managed with uv, in `.venv`. Add packages with `uv add <name>`; run scripts with `uv run python scripts/<file>.py`.
- uv's cache is on C: and the project is on D:, so uv warns about hardlinks. Harmless; `export UV_LINK_MODE=copy` in `~/.bashrc` silences it.
- Installed: geopy, pandas, python-dotenv. OR-Tools gets added at the solver stage.

## Pipeline
Depot (church): 1 Notre Dame Ave, San Mateo, CA 94402. Every route starts and ends here; the outside-radius check measures from here.

1. **Geocoding.** Address to latitude/longitude with Nominatim via geopy.
2. **Distance matrix.** Every pair of stops including the church. Start with haversine, then real drive times (OSRM).
3. **Solver.** OR-Tools capacitated VRP: church is the depot where every route starts and ends; fixed fleet where every confirmed driver gets a route; car capacity in box units with gift sizes as fractions of a box; configurable minimum stops per driver (default 4), relaxed when there are more drivers than stops allow.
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

- Fake drivers in `fixtures/drivers-fake.csv`: 15 drivers, 12 standard (2 boxes) and 3 large (minivan 3, SUV 4, pickup 5 boxes). Edge cases: D-09 not confirmed (exclude), D-13 blank capacity (default to standard). 14 confirmed drivers vs. 12 fake deliveries also exercises the "more drivers than stops" relaxation of the minimum-stops rule.
- Pushed to private GitHub repo `mindBullets/giving-tree-solver` (remote `origin`, upstream set). After committing, `git push` uploads.

Next, in order:
5. Finish `scripts/geocode.py`, tested against `fixtures/families-fake.csv` first:
   a. ✅ Done: missing addresses are skipped with `pd.isna` + `continue` and print the Code only (no names).
   b. ✅ Done (`#B` / `# B` forms): `cleaned_address` column built before the loop with `.str.replace(r'\s*#\s*\w+', '', regex=True)`; original `Address` kept for the driver. T-8 and T-12 now match house-level. Still to do: `Apt 2` / `Unit 4` forms (add a fixture row first).
   c. ✅ Done: check uses Nominatim's `place_rank` from `location.raw`, not the display string. `MIN_PLACE_RANK = 28`: 30 = house/building/POI, 28 = interpolated house number (accepted), 26–27 = street, 16 = town. Added fixtures T-14 (city only, rank 16) and T-15 (nonexistent house number, rank 26); both are flagged.
   d. ✅ Done (uncommitted as of 2026-11-02): one output row per family, pickups included (they get staged at the church). Statuses: `address_found`, `not_found`, `interpolated`, `no_address`, `pick_up`, `imprecise`. `TEST_MODE` switch picks the input/output pair; output always goes to `data/` (`families-fake-processed.csv` or `families-2025-processed.csv`). Reruns load the previous output into a `code → row` dict and reuse a row only if its status is in `REUSABLE_STATUSES` (`address_found`, `interpolated`) and the address is unchanged; pickups and blank addresses are decided fresh every run. Tested: second run reuses 10, retries 3; changing T-4's address re-geocodes it.
   d2. **Do first next session:** the fixture header was lowercased by hand (`code`, `address`...), so it no longer matches the real export (`Code`, `Address`, `ROUTE`) and `TEST_MODE = False` would hit a KeyError. Put the fixture header back to the original capitalization, then normalize column names in code right after `read_csv` (pattern taught: `df.columns.str.strip().str.lower().str.replace(' ', '_')`; check what `# kids` and `family #` become). Rerun, then commit the 5d work. Also undo the T-4 test address if it's still in the fixture.
   d3. First real-data run, right after d2 and before 5e. Replace `print(checked)` with a summary first: count per status plus the Codes needing review (no names or addresses), so the terminal output is safe to paste into chat. Set `TEST_MODE = False`, run (~84 calls, ~1.5 min), paste only the summary. Note surprises as new fixture rows.
   e. Flag addresses outside a configurable radius of the church for the chair to review.

Test script (an example I was given, fine to use as is):
```python
from geopy.geocoders import Nominatim

geolocator = Nominatim(user_agent="giving-tree-route-prototype")
location = geolocator.geocode("1 Twin Pines Ln, Belmont, CA")
print(location.address, location.latitude, location.longitude)
```

## Decided — don't reopen without asking
- Nominatim is the primary geocoder because its results can be stored permanently. Google's terms limit cached coordinates to 30 days and require Google maps for display. Addresses that fail get fixed by hand rather than sent to Google.
- Car capacity in boxes: standard is 2 (configurable default, also used when a driver's capacity is blank). Large is any capacity above 2, taken from that driver's own value. Real capacities are assumed correct.
- Bags per family: 1 bag per kid by default (configurable). A staff-entered `# Bags` value overrides the estimate. Fixture T-2 (3 kids, `# Bags` = 2) tests the override.
- Gift volume: 4 bags = 1 box by default. It's a config setting, not hard-coded; change it once the real conversion is known.
- ROUTE mixes delivery method with route assignment. Normalize at load: derive a pickup/delivery flag (currently `is_pickup`, matched case- and space-insensitively), then use only that. ROUTE is just last year's baseline for comparison. The web app gets separate `delivery_method` and `route_id` fields.
- CSV columns get parsed with pandas, not awk: quoted addresses contain commas, so `awk -F,` shifts fields by a different amount on each row.
- Credit "© OpenStreetMap contributors" wherever geocoded results are shown.
- The solver uses existing VRP libraries for now. Hand-rolling a solver is deferred.
- Build order: solver first, then the chair's route review screen (map plus adjustable stop lists), then family sign-up and approvals. Google Forms keeps handling applications this season.
- The app and solver talk through a JSON contract: the app sends stops, gift units, car capacities, rules and locked stops; the solver returns ordered stops per driver plus anything it couldn't assign. Define this contract early.
- Live driver tracking is a stretch goal. This season, drivers can share their location with the coordinator through Google Maps or Find My, and a "Delivered" button per stop is the lighter in-app option.
