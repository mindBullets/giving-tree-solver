# Spaced repetition review

Intervals: 1 → 3 → 7 → 14 → 30 days. Correct, unaided application moves a concept up one step. A miss or needing a hint resets it to 1.

Review in context first: when a due concept fits the current task, I apply it there. If it's 3+ days overdue with no natural fit, Claude asks for a short standalone recall.

| Concept | Apply it by | Interval | Last reviewed | Next due |
|---|---|---|---|---|
| Virtual environment | Explaining why a package "isn't found" or checking which interpreter VS Code uses | 1 | 2026-10-27 | 2026-10-28 |
| `uv run` | Running any project script | 1 | 2026-10-27 | 2026-10-28 |
| `uv add` / `uv sync` | Adding a package (e.g. OR-Tools) or restoring `.venv` | 1 | 2026-10-27 | 2026-10-28 |
| Manifest vs. lockfile (`pyproject.toml` vs. `uv.lock`) | Explaining what changed after `uv add`, or what to commit | 1 | 2026-10-27 | 2026-10-28 |
| Pipe `\|` | Chaining commands, e.g. inspecting the CSV | 1 | 2026-10-27 | 2026-10-28 |
| `tee` | Saving script output while still seeing it | 1 | 2026-10-27 | 2026-10-28 |
| stdout vs. stderr, `2>&1` | Capturing errors from a failing script | 1 | 2026-10-27 | 2026-10-28 |
| `>` vs. `>>` | Writing or appending output to a file | 1 | 2026-10-27 | 2026-10-28 |
| `rm -i` (permanent delete, confirm first) | Cleaning up throwaway output files | 1 | 2026-10-27 | 2026-10-28 |
| `wc -l` counts lines, not records | Sanity-checking a CSV's row count vs. pandas | 3 | 2026-10-28 | 2026-10-31 |
| Character encoding, UTF-8, BOM | Reading the families CSV in pandas (`utf-8-sig`) | 1 | 2026-10-27 | 2026-10-28 |
| `mv` renames as well as moves | Renaming exports or moving files between folders | 1 | 2026-10-27 | 2026-10-28 |
| `grep -c` | Counting matching rows in a CSV without printing them | 1 | 2026-10-27 | 2026-10-28 |
| Regex anchors `^` `$` are positions, not characters | Writing a pattern that must match the whole line | 1 | 2026-10-27 | 2026-10-28 |
| Regex quantifiers `*` `+` repeat only the thing to their left | Reading or writing any pattern with `*` or `+` | 1 | 2026-10-27 | 2026-10-28 |
| Regex `.` wildcard, `.*` | Matching "anything" between two known parts | 1 | 2026-10-27 | 2026-10-28 |

Regex is hard for me: revisit steadily, but at most 1 regex review per session so it doesn't derail solver work. Pandas string filters (`str.contains`) in step 5 are a natural place to apply it.
