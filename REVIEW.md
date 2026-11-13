# Spaced repetition review

> **Frozen 2026-11-13.** Paused when the project switched to AI-assisted implementation for the 2026-11-16 deadline. No reviews run and no rows change while frozen. When resuming, restart every row at interval 1 or do one recall pass. New concepts from the sprint are in `SKIPPED_SKILLS.md`.

Intervals: 1 → 3 → 7 → 14 → 30 days. Correct, unaided application moves a concept up one step. A miss or needing a hint resets it to 1.

Review in context first: when a due concept fits the current task, I apply it there. If it's 3+ days overdue with no natural fit, Claude asks for a short standalone recall.

| Concept | Apply it by | Interval | Last reviewed | Next due |
|---|---|---|---|---|
| Virtual environment | Explaining why a package "isn't found" or checking which interpreter VS Code uses | 1 | 2026-10-27 | 2026-10-28 |
| `uv run` | Running any project script | 1 | 2026-10-28 | 2026-10-29 |
| `uv add` / `uv sync` | Adding a package (e.g. OR-Tools) or restoring `.venv` | 1 | 2026-10-27 | 2026-10-28 |
| Manifest vs. lockfile (`pyproject.toml` vs. `uv.lock`) | Explaining what changed after `uv add`, or what to commit | 1 | 2026-10-27 | 2026-10-28 |
| Pipe `\|` | Chaining commands, e.g. inspecting the CSV | 3 | 2026-10-28 | 2026-10-31 |
| `tee` | Saving script output while still seeing it | 1 | 2026-10-27 | 2026-10-28 |
| stdout vs. stderr, `2>&1` | Capturing errors from a failing script | 1 | 2026-10-27 | 2026-10-28 |
| `>` vs. `>>` | Writing or appending output to a file | 1 | 2026-10-27 | 2026-10-28 |
| `rm -i` (permanent delete, confirm first) | Cleaning up throwaway output files | 1 | 2026-10-27 | 2026-10-28 |
| `wc -l` counts lines, not records | Sanity-checking a CSV's row count vs. pandas | 3 | 2026-10-28 | 2026-10-31 |
| Character encoding, UTF-8, BOM | Reading the families CSV in pandas (`utf-8-sig`) | 1 | 2026-10-28 | 2026-10-29 |
| Relative paths resolve from `pwd`, not the script's folder | Writing file paths in scripts run from `solver/` | 1 | 2026-10-28 | 2026-10-29 |
| `mv` renames as well as moves | Renaming exports or moving files between folders | 1 | 2026-10-27 | 2026-10-28 |
| Git's three areas: working dir → staging → commit | Every commit: `git add`, `git status`, `git commit` | 1 | 2026-10-28 | 2026-10-29 |
| `git add .` respects `.gitignore`; check `git status` before commit | Committing without leaking `data/` or `.env` | 1 | 2026-10-28 | 2026-10-29 |
| Line endings: CRLF (Windows) vs. LF | Reading git's CRLF warning; files from Excel or the solver | 1 | 2026-10-28 | 2026-10-29 |
| Python blocks: `:` + indentation | Every `if`, `for`, `def` I write | 1 | 2026-11-02 | 2026-11-03 |
| Python function call: positional args, keyword args (`how="all"`) | Calling pandas/geopy functions with options | 1 | 2026-11-02 | 2026-11-03 |
| Method chaining, read left to right (`books.columns.tolist()`) | Reading or writing any pandas line with several dots | 1 | 2026-10-28 | 2026-10-29 |
| f-strings `f"{x}"` | Printing progress and status messages | 1 | 2026-11-02 | 2026-11-03 |
| list `[]` vs. dict `{}` | Holding results, config settings, JSON contract | 1 | 2026-10-28 | 2026-10-29 |
| DataFrame vs. Series vs. Index | Pulling a column or the column names | 1 | 2026-10-28 | 2026-10-29 |
| `dropna(how="all")` vs. `how="any"` | Removing the blank comma rows without losing families | 1 | 2026-10-28 | 2026-10-29 |
| `to_csv` overwrites silently; `index=False` | Writing the geocoded output file | 3 | 2026-11-02 | 2026-11-05 |
| `git restore <file>` discards uncommitted changes | Undoing a bad edit to a committed file (e.g. Excel re-saving the fixture) | 1 | 2026-10-28 | 2026-10-29 |
| Boolean mask `df[mask]`, `~` flips it | Keeping delivery families, dropping pickups | 1 | 2026-10-28 | 2026-10-29 |
| Methods return new values: reassign or use inline | Any pandas cleanup line that "does nothing" | 1 | 2026-10-28 | 2026-10-29 |
| `.str` accessor + normalization (`lower`, `strip`) | Matching messy text like "  Pick Up " | 1 | 2026-10-28 | 2026-10-29 |
| Reading a traceback: bottom line first, then find my file | Any crash while running a script | 1 | 2026-11-02 | 2026-11-03 |
| `None` and the guard clause `if x is None:` | Handling a failed geocode without crashing | 3 | 2026-11-02 | 2026-11-05 |
| `.iloc[n]` picks a row by position | Grabbing one family to test with | 1 | 2026-11-02 | 2026-11-03 |
| Network calls fail: timeouts | Calling Nominatim or OSRM | 1 | 2026-10-28 | 2026-10-29 |
| Imports: `import x as y` vs. `from pkg.module import Name`; which names I need for geocoding | Writing the top of a new script from memory (pandas, Nominatim, RateLimiter) | 1 | 2026-10-28 | 2026-10-29 |
| `for _, row in df.iterrows():` and tuple unpacking | Looping over families one row at a time | 1 | 2026-10-28 | 2026-10-29 |
| First-class functions: `f` (the function) vs. `f()` (call it) | Passing `geolocator.geocode` to `RateLimiter`; later `.apply(func)` | 1 | 2026-10-28 | 2026-10-29 |
| Wrapper: a function that takes a function and returns a new one | Explaining what `RateLimiter` gives back | 1 | 2026-10-28 | 2026-10-29 |
| `pd.isna(x)` + `continue` guard at top of loop | Skipping rows with missing data | 1 | 2026-10-28 | 2026-10-29 |
| `repr()` shows a value's raw form (`nan` vs `'text'`) | Debugging by printing the input | 1 | 2026-10-28 | 2026-10-29 |
| Naming: snake_case vars/functions, CapWords classes, UPPER_SNAKE constants | Naming anything new; config settings | 3 | 2026-11-02 | 2026-11-05 |
| Module function (`pd.isna`) vs. object method (`df.isna()`) | Reading where a pandas call comes from | 1 | 2026-10-28 | 2026-10-29 |
| Data minimization: print Code, not names | Any log or message touching real families | 1 | 2026-10-28 | 2026-10-29 |
| Remote, `origin`, push, upstream (`-u`) | Backing up commits to GitHub after each session | 1 | 2026-10-28 | 2026-10-29 |
| `grep -c` | Counting matching rows in a CSV without printing them | 1 | 2026-10-27 | 2026-10-28 |
| Regex anchors `^` `$` are positions, not characters | Writing a pattern that must match the whole line | 1 | 2026-10-27 | 2026-10-28 |
| Regex quantifiers `*` `+` repeat only the thing to their left | Reading or writing any pattern with `*` or `+` | 1 | 2026-11-02 | 2026-11-03 |
| Regex `.` wildcard, `.*` | Matching "anything" between two known parts | 1 | 2026-10-27 | 2026-10-28 |
| Regex substitution: `.str.replace(pattern, repl, regex=True)`, raw strings `r''` | Stripping `Apt 2` / `Unit 4` from addresses | 1 | 2026-11-02 | 2026-11-03 |
| Regex shorthand classes `\s` `\w` `\d` | Writing any address-cleaning pattern | 1 | 2026-11-02 | 2026-11-03 |
| Vectorized column ops vs. per-row loop work | Deciding where a cleanup step goes in `geocode.py` | 1 | 2026-11-02 | 2026-11-03 |
| Structured data (`location.raw`) vs. parsing display strings | Reading any API result (Nominatim, OSRM, OR-Tools) | 1 | 2026-11-02 | 2026-11-03 |
| Nominatim `place_rank`; fallback house → street → town | Explaining why a geocode got status `imprecise` | 1 | 2026-11-02 | 2026-11-03 |
| Self-documenting names; comments say why, not what | Naming config constants; writing comments | 1 | 2026-11-02 | 2026-11-03 |
| Status values describe what happened, one per outcome | Writing the 5d status column | 1 | 2026-11-02 | 2026-11-03 |
| `None` (Python) vs. NaN (pandas empty cell); `null` is Java | Checking a missing geocode vs. a blank CSV cell | 1 | 2026-11-02 | 2026-11-03 |
| Persistence: variables vanish when the script ends; files survive | Explaining why reruns read the output CSV | 1 | 2026-11-02 | 2026-11-03 |
| List vs. dict vs. DataFrame for lookups; loop over one, look up the other | Matching current families to saved results by code | 1 | 2026-11-02 | 2026-11-03 |
| `set_index(col).to_dict('index')`; dict of dicts `d[key][field]` | Building a code → row lookup from a CSV | 1 | 2026-11-02 | 2026-11-03 |
| `in` membership on dict keys and lists | `code in previous_by_code`, `status in REUSABLE_STATUSES` | 1 | 2026-11-02 | 2026-11-03 |
| Empty container instead of `None` as a default | First run with no previous output file | 1 | 2026-11-02 | 2026-11-03 |
| NaN never equals NaN; use `pd.isna` | Comparing possibly-blank values | 1 | 2026-11-02 | 2026-11-03 |
| Config switch constant that picks settings together | `TEST_MODE` choosing input/output paths | 1 | 2026-11-02 | 2026-11-03 |
| References: assignment doesn't copy; `{'k': v, **d}` makes a new dict | Reusing a saved row with its code put back first | 1 | 2026-11-02 | 2026-11-03 |
| DRY: look a value up once into a named variable | Any line repeating the same lookup | 1 | 2026-11-02 | 2026-11-03 |
| Branch order: checks that skip work go first | Placing pickup / no-address / reuse checks before geocoding | 1 | 2026-11-02 | 2026-11-03 |
| Normalize at load: fix input quirks once in code, don't edit the input | Column names, `Pick Up` spacing, unit numbers | 1 | 2026-11-02 | 2026-11-03 |
| `value_counts()`; reading an API page: signature defaults → Parameters → Returns → Examples | Summarizing a column; looking up any new pandas function | 1 | 2026-11-03 | 2026-11-04 |
| Boolean indexing: `df[col.isin([...])]` keeps True rows; API reference vs. user guide | Listing codes that need review; finding how pieces combine in docs | 1 | 2026-11-03 | 2026-11-04 |
| VS Code debugger: breakpoint, F5, Variables/Watch, Debug Console, `launch.json` `cwd`; watch `len()` when a count looks off | Any bug where output doesn't match expectations | 1 | 2026-11-03 | 2026-11-04 |
| `# TODO` / `# FIXME` comments; find with Ctrl+Shift+F or `grep -rn TODO` | Leaving work for later without losing it | 1 | 2026-11-03 | 2026-11-04 |

Regex is hard for me: revisit steadily, but at most 1 regex review per session so it doesn't derail solver work. Pandas string filters (`str.contains`) in step 5 are a natural place to apply it.

Python syntax is also new to me: reinforce it every session by having me write the line, not just read it. Compare to Java (CIS 254) where it helps. Passing functions around is new to me: build comfort steadily with small, real uses (`RateLimiter`, `.apply`, `key=` in sorting, OR-Tools callbacks) rather than abstract drills. Python syntax reviews don't count toward the 3-per-session cap when they come up naturally while I write code.
