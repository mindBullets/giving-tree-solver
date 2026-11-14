# Skipped skills

Code Claude wrote for me. Come back and learn these myself.

From 2026-11-13 the project is AI-assisted (deadline 2026-11-16), so every code change gets a row with its commit hash.

| Date | What Claude did | Skill I skipped | Why | Commit |
|---|---|---|---|---|
| 2026-11-03 | Renamed fixture headers to `Code,Family,Name,Phone,Route,City,Address,Num_Kids,Num_Bags,Special_Instructions` with `sed '1s/old/new/'` | Editing only line 1 of a file with `sed` (line address `1s`), checking the BOM survived with `od -c` | UX portfolio due for review | 0e8f4b2 |
| 2026-11-13 | Wrote `scripts/convert_2026.py` (block layout -> Families/Kids/Review sheets), fake fixture generator, 45 pytest tests | Regex for messy cells (phones, units, zips, name separators); grouping block rows by "last code seen"; pytest parametrize and fixtures; writing multi-sheet xlsx with openpyxl | Deadline 2026-11-16 | 92d6977 |
| 2026-11-13 | Wrote `scripts/load_2026.py` (tabular workbook -> one row per family, kid count, pickup flag, geocode query) + 16 tests | Reading selected sheets/columns with pandas; value_counts + map for counting; custom exception for hard stops vs. warnings; building test workbooks in pytest tmp_path | Deadline 2026-11-16 | aec0d24 |
| 2026-11-13 | Wrote `scripts/geocode_2026.py`, `config_2026.py`, `geo.py` (haversine) + 20 tests with a fake geocoder | Nominatim structured queries; haversine formula; dependency injection (passing the geocoder in) so tests run offline; CSV round-trip reuse | Deadline 2026-11-16 | 9449ea6 |
| 2026-11-13 | Fixed geocode summary crash (pickup rows left `needs_review` blank, so the column was not boolean) | Reading a pandas KeyError from boolean indexing; why mixed-type columns break masks | Deadline 2026-11-16 | 590d00f |
| 2026-11-13 | Wrote `scripts/distance_2026.py` (depot-first drive-time matrix) + 6 tests | Building a square matrix with nested comprehensions; converting distance to integer seconds; labeled CSV with index | Deadline 2026-11-16 | 0607cd8 |
| 2026-11-13 | Wrote `scripts/solve_2026.py` (OR-Tools CVRP) and `drivers_2026.py` + 15 tests | OR-Tools routing model: index manager, transit callbacks, dimensions (time, capacity, stop count), soft bounds, disjunctions for dropping, guided local search | Deadline 2026-11-16 | d060f58 |
| 2026-11-13 | Fixed solver giving a driver 0 stops (empty routes skip soft bounds in OR-Tools; SetVehicleUsedWhenEmpty) + regression test | Isolating a solver bug by switching off one cost term at a time; OR-Tools empty-route behavior; ranking penalties by priority | Deadline 2026-11-16 | a957f1f |
| 2026-11-13 | Wrote `scripts/output_2026.py` (driver workbook with hyperlinks, split Google Maps links, folium map) + 11 tests | Google Maps URL parameters and encoding; chunking a list with shared endpoints; openpyxl hyperlinks and column widths; folium markers/polylines | Deadline 2026-11-16 | 32aa95c |
| 2026-11-13 | Switched map tiles to CARTO (OSM blocks file:// pages); added soft per-route time target to the solver | Tile usage policies and Referer headers; why a max-only balance term stalls on ties; soft upper bounds as per-route penalties | Deadline 2026-11-16 | 9612f93 |
| 2026-11-13 | Switched check-map tiles to Esri (CARTO watermarks keyless use); tiles are a config setting | Checking a tile provider by fetching and viewing one tile; map attribution requirements | Deadline 2026-11-16 | 97b7fd1 |
