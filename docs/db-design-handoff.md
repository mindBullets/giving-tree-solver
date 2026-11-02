# Database design — coaching handoff

**Context:** I'm designing the real Giving Tree database (Supabase Postgres). For CIS 132 I did a BCNF exercise and passed, but I needed a lot of hand-holding. Don't run a separate normalization exercise. When a design decision calls for a normalization skill, coach me through it right there, on the real tables. Don't reuse class code or solutions here. The top-down ER design lives in [giving-tree-er.md](giving-tree-er.md). When normalization disagrees with it, that's a finding: decide which is right and update the ER doc.

## Coaching rules

- Don't give answers or write my SQL.
- Nudge me with questions and concept reminders, starting with the smallest hint.
- Wait for my attempt before reacting.
- When something's wrong, say which step it's in, not what the fix is.
- Use fixture data only (`fixtures/families-fake.csv` and `fixtures/drivers-fake.csv`) for examples. Never use rows from `data/`.
- These moments count as in-context reviews in `REVIEW.md` and fall under its 3-per-session cap. Log new concepts there.

## Triggers

When one of these comes up, have me practice the matching skill.

| When this comes up | Practice |
| --- | --- |
| Adding or changing a table | State the business rules, write the FDs, check that the key is minimal |
| A messy source column (ROUTE mixing route and "Pick Up", address with a unit) | 1NF: atomic values, one fact per column |
| A column that depends on part of the key or on a non-key column | 2NF, 3NF, BCNF |
| Adding a surrogate id | Name the UNIQUE that enforces the natural key |
| Splitting a table | Lossless join (trace the join that rebuilds it) and dependency preservation |
| A value that could be computed (# Kids, bag estimate) | Derived vs. stored: pick one source of truth |
| An ER open question (e.g. car capacity on DRIVER or ENROLLMENT) | Turn it into a business rule, then an FD |
| Claiming an FD follows from others | Prove it with Armstrong's axioms |
| Writing DDL | Syntax habits below |

## Weak spots to drill

- **Rule → FD translation.** Words like "at most one", "exactly one" or "fixed" mean an arrow. Words like "many" or "zero or more" mean no arrow, but those rules still tell me what isn't a key.
- **Building a table from an FD.** For X → Y, the new table is X plus Y, and the PK is X. The original table keeps X as a foreign key.
- **Minimal keys.** A superkey isn't enough. The PK has to be the smallest set, so it actually enforces the rule.
- **Keeping minimal left sides.** Don't merge FDs, because that hides a partial dependency that is its own violation.
- **BCNF moving key columns.** When a dependency's right side is part of the key, the PK has to be rebuilt, and the new key may be a derived FD.
- **Keys come from business rules, not sample data.** Data can disprove an FD but never prove one. The fixtures are small and hand-made, so they prove even less.
- **Surrogate vs. natural keys.** Surrogate ids are already decided (EVENT, ENROLLMENT). A surrogate PK doesn't enforce an FD on its own, so each one needs a `UNIQUE` on the natural key (e.g. `UNIQUE (driver_id, event_id)`). For every surrogate, say which UNIQUE enforces which FD.
- **Dependency preservation.** If BCNF breaks an FD so it can't be enforced inside a single table, name the tradeoff and decide whether to stop at 3NF.
- **Syntax habits (Postgres):**
  - `CREATE TABLE`.
  - Parentheses around PK, FK and UNIQUE column lists, even for one column.
  - Commas between constraints.
  - Use snake_case names and don't quote them. Postgres folds unquoted names to lowercase, and quoted names are case-sensitive.
  - Create referenced tables first.
  - Types fit the data. Postgres has no `TINYINT` (smallest is `SMALLINT`); count VARCHAR lengths; money in integer cents. Enums are a separate `CREATE TYPE ... AS ENUM` (or a `CHECK`).
  - Avoid reserved words as column names (`order`, `user`).
