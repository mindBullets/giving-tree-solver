# Giving Tree route solver: portfolio demo package

**For:** the Claude session working on the aftline.com portfolio (and Jumar).
**What this is:** everything needed to turn the Giving Tree route solver into a case study on aftline.com. All data here is **fake**; real family data never leaves the solver's `data/` folder.

Start with "Rules" and then "Plan" (at the bottom).

---

## Rules (read first)

1. **Fake data only.** Use only files in `demo/`. Never read, copy or screenshot anything in `solver/data/`; it holds real families (names, phones, addresses, kids). The only real-season numbers safe to quote are counts (see "Real-season numbers").
2. **Credit the map sources** wherever a map or route picture appears: "Tiles © Esri | Map data © OpenStreetMap contributors". The pictures already carry it; keep it visible if you crop.
3. **Don't invent features.** If a page says the tool does something, it should be in this file or in `solver/CLAUDE.md` ("Decided" list).
4. Jumar is a UX designer; the build was AI-assisted (Claude wrote code and tests, Jumar made the design and data decisions). Say it that way, without overstating either side.

---

## What the tool does (one paragraph)

Giving Tree is a volunteer-run parish Christmas program: families apply, parishioners buy gifts, and 10 to 14 volunteer drivers deliver them in mid-December. Routes used to be built by hand in MapQuest. The solver takes the family spreadsheet and a list of cars, finds each family on the map, gets real drive times between every pair of stops, and splits the stops into balanced routes that all start and end at the church. It prints a packet per route: stop list, a Google Maps link for turn-by-turn on the driver's phone, and a printed route picture readable in a dark car. Routes are made ahead of time; on delivery night the coordinator hands each driver a route and writes their name on it.

## Pipeline (for a diagram)

1. **Load:** spreadsheet → one row per family. Kid names, ages, sizes and wishes are dropped at load (data minimization); only a kid count is kept.
2. **Geocode:** address → latitude/longitude with OpenStreetMap's Nominatim. Problems are flagged for a human; fixes are typed in by hand and kept on reruns.
3. **Drive times:** OSRM (open-source routing on OpenStreetMap roads) gives drive time between every pair of stops. Only coordinates are sent, never names.
4. **Solve:** Google OR-Tools vehicle routing: every route starts and ends at the church, every car gets a route, at most 20 bags per car, at least 4 stops per route, and a soft 45-minute target that spreads long trips out.
5. **Output:** Excel packet (Summary + a tab per route + Pickups), a check map, Google Maps links, and the route pictures.

## Design decisions worth telling (the case-study story)

Each one has a "why"; that's the UX story.

| Decision | Why |
|---|---|
| OpenStreetMap + OSRM, not Google | Google's terms limit storing coordinates to 30 days and require Google maps for display; OSRM is free, open and can be self-hosted. Turn-by-turn still uses a Google Maps *link*, which is free. |
| No silent fallback | If the routing server is down the run stops with a clear message instead of quietly using straight-line guesses. Estimates only with an explicit flag, and then they're labeled. |
| Straight lines → real roads | First version used straight-line distance; two routes came out ~62 min while others were ~45. With road times every route landed at 45–51 min. |
| Printed packet + phone | Drivers navigate with the Maps link but check the paper at the door. |
| Route picture: fill the frame | Map tiles zoom in steps that double the scale, so the route used half the picture. The tool picks the zoom itself and sizes the picture to the route; portrait or landscape follows the route's shape. |
| Labels readable at night | 22 px bold labels; labels never cover each other, a stop or the route. |
| Clusters: labels in an edge column | When stops are a few doors apart, labels are listed in a column at the side (like small East Coast states on a US map) with leader lines that never cross (crossing pairs are swapped until none cross). |
| Routes made ahead, assigned on the night | Drivers are known only roughly in advance. Packets say "Route R-03", how many bags, and have blank Driver/Phone lines to fill in. |
| Bags, not boxes | Capacity started as "boxes" (a mental model); it became bags, capped at 20 per car because more and drivers can't find the right bag at the door, not because more won't fit. |
| Bag tags as a check | Each family's bag tag numbers are listed in the packet; a count that doesn't match the number of bags is shaded. |
| Privacy by design | Real data stays on one laptop; output shared in chat or commits shows codes and counts only; demo uses fake people on placeholder addresses. |

## Real-season numbers (counts only; ask Jumar before publishing)

- 65 families, 64 deliveries, 1 pickup, 147 kids (2026 season).
- All 64 placed on the map (63 automatically, 1 by hand).
- 11 routes of 45–51 minutes with road times (straight-line version: two outliers ~62 min).

## Files

| File | What it is | Use it for |
|---|---|---|
| `output/demo-map.html` | Interactive check map: 12 routes in colors, following real roads | Embed (iframe) or screenshot. Self-contained HTML; loads Leaflet and tiles from the web. |
| `output/pictures/R-01.png` … | Printed route pictures (one per route), up to 2x print resolution | Hero image, gallery, "what drivers hold" |
| `output/demo-routes.xlsx` | The printed packet (Summary, a tab per route, Pickups) | Screenshot a route tab; offer as a download |
| `output/demo-families.xlsx` | Fake input spreadsheet (Families + Kids) | "Input" side of an input → output graphic |
| `output/demo-cars.csv`, `demo-routes.csv`, `demo-geocoded.csv` | Intermediate files | Usually not needed |
| `iterations/1-…png` to `5-…png` | The route picture's design iterations, made-up stops | Before/after or step-through of the label design |

Iterations, in order:
1. First picture: route uses only part of the frame, small labels.
2. Fills the frame, bigger bold labels.
3. Bunched labels pushed apart with leader lines (but still covering the route).
4. Labels avoid covering the route (leader lines start to cross).
5. Cluster labels listed in an edge column, leader lines never cross.

Demo run: 60 fake families (57 deliveries, 3 pickups), 12 cars, all routed, routes 45–61 min (demo stops are spread wider than the real ones).

To regenerate (needs internet; same result each time):
```bash
cd D:/Dev/giving-tree/solver
uv run python demo/make_demo.py
```

---

## How we worked together (the main story)

The portfolio piece is about **how Jumar works with AI**, not only what was built. Show that Jumar drove: set the rules, made the calls, caught what the AI missed, and changed direction when the AI's recommendation didn't fit reality. Quotes below are Jumar's own words from the sessions (typos lightly fixed); none contain family data.

### The working agreement (set by Jumar, in `solver/CLAUDE.md`)
- Started as a **tutoring** project (Jumar writing the code, Claude teaching with spaced repetition in `REVIEW.md`). On 2026-11-13, facing the deadline, Jumar **switched it to AI-assisted implementation**: "you write the code, I own the design."
- **Options before choices:** for anything involving a choice (data shape, defaults, what gets flagged, libraries) Claude must give options with a recommendation and wait for Jumar's call.
- **Plan before edits:** Claude says what it will change and waits for agreement.
- **Learning debt ledger:** every code change is logged in `SKIPPED_SKILLS.md` with the skill Jumar skipped and the commit hash, so it can be learned after delivery. (Good artifact to show: it turns "the AI did it" into a to-learn list.)
- **Privacy rules:** Claude never opens real data; Jumar runs real-data commands and pastes back codes and counts only; one narrow, logged exception for fixing geocoding.
- **Communication rules:** concise replies; name concepts in a few words so Jumar can look them up; point out when the work uses something from Jumar's college classes (UNIX, Java, databases).

### Skills and tooling Jumar set up
- A personal `CLAUDE.md` and project memory (progress doc, time log from hooks, per-session log rows).
- `design-decision-walkthrough` skill: animated before -> after walkthroughs for portfolio case studies.
- A progress tracker doc (Claude Docs) updated as tasks finish; a session time log (`D:/Dev/giving-tree/time-log.csv`).
- Spaced-repetition review file (`REVIEW.md`), paused during the sprint and kept as a record.

### Jumar correcting or redirecting the AI (evidence of driving)
| Moment | What happened | What it shows |
|---|---|---|
| Straight lines | Jumar sent a map screenshot: "the routes don't look right because they are all haversine distance and not actual routes." Led to real road routing (OSRM). | Caught a quality problem by looking at the output, not the code |
| Google vs. OSRM, deadline | "I can relax the monday deadline i just need something that isn't a hacky solution and also something when done I can inspect, learn from, and rebuild myself." | Traded speed for a build they can own |
| Unit numbers | "those should have the unit numbers. did you include those in the google maps links" (it hadn't) | Checked the AI's work against the real use (a driver at an apartment) |
| Driver feedback | "drivers also appreciated that they know the bag tags ... and that they have a map overview of their route" -> bag tags column + printed route picture | Brought real user feedback into the build |
| Route picture framing | "fill the screenshot with the entire route ... it is more helpful if drivers can see the route bigger" | Visual design critique on the output |
| Orientation | Claude proposed always-landscape; Jumar: "4:3 but follow the long side so orientation can be portrait or landscape" | Overrode the AI's recommendation |
| Night readability | "the labels could be bigger they're quite small. I want them easy to read because this will be at night." | Designed for the real context of use |
| Labels, rounds 1-4 | Jumar reviewed each version: labels overlapping -> "move the labels away and then draw lines"; then "still not enough because the labels cover the route"; then a label cut off by the map credit; then "lines cross over other lines" | Iterated by inspection, four rounds; each round is in `iterations/` |
| The East Coast idea | "can you do something like how a map of the east coast lists out small states on the side top to bottom then the lines go to each target without overlapping" | The design solution (boundary labeling) came from Jumar; Claude implemented it |
| Routes vs. drivers | "Assigning drivers is done the night of though so it's gonna be a manual thing." Reframed the output: route IDs and write-in lines instead of driver names | Corrected a wrong assumption about the real process |
| Lock vs. fluid | Claude recommended locking routes after the cutoff; Jumar declined ("i'm dealing with non-operations here so things like timelines and deadlines are fluid") and chose re-solving over hand fixes | Knows the organization; rejected two AI recommendations |
| Boxes vs. bags | "a box is a big container ... It was just my way to grok volume ... Cars don't actually have boxes in them." Then set capacity from experience: "you could probably fit half of the donations in one sedan but we don't because getting the right bag would be a nightmare so probably each sedan can max out at 20" | Corrected a model the AI took too literally; a real-world constraint no data would show |
| Overcaution | Claude listed the engine as not fully proven; Jumar: "its been run on real family data though" | Pushed back on hedging |
| Hosting | Jumar asked for a web tool, then: "I do not understand what you are proposing ... break it down for me so I can make an informed decision." After a plain-language breakdown, decided to keep it on their own computer | Insisted on understanding before deciding; chose the simpler, private option |

### Times Jumar was surprised (honest learning moments)
- "python makes webpages????" (on Streamlit)
- "wait i gotta pay to rent a computer? So cloudflare isn't a computer?"
- "cloudflare is a phone book that I pay 20 bucks for each year?" (it's the domain name; the phone book and the login gate are free)

- 2026-11-16, near the end of the build: "i feel uneasy delivering something that I don't fully understand." Answered with an estimate for working through the learning-debt ledger (`SKIPPED_SKILLS.md`) and a plan to understand the parts of the pipeline first, before learning every skill.

These show the edge of Jumar's technical knowledge and how the collaboration handled it: plain-language explanations, then Jumar made the call.

### Times the AI caught something for Jumar
- Flagged a screenshot that showed a family's name, phone and address, and asked to crop next time (nothing was copied).
- Pointed out that the old "2 boxes per car" default could leave half the families unrouted, which led to the bags correction.
- Pointed out that a hosted tool would move family data off the laptop without the parish's OK.

### Where to find more (careful)
- `solver/CLAUDE.md` ("Decided" list with dates), `solver/SKIPPED_SKILLS.md`, `git log` on branch `ai-implementation`: safe to read and quote.
- Raw session transcripts (`~/.claude/projects/d--Dev-giving-tree/*.jsonl`) have more examples from earlier sessions, but **may include real codes or address fragments from geocoding fixes. Don't quote them directly; ask Jumar** and use only lines they approve.

---

## Plan: bringing it into aftline.com

**Goal:** a case study page (for example `aftline.com/work/giving-tree`) about **how Jumar works with AI**, told through a real project: a UX designer driving an AI to solve a real operations problem, from mental model to printed artifact.

**Hosting:** everything here is static (images, one HTML map, one xlsx), so it goes in the portfolio's static folder on Vercel (Next.js: `public/giving-tree/`). No server, no cost, no real data.

### Steps
1. **Check the portfolio stack** (framework, how case studies are structured, existing components) and match it.
2. **Copy assets** into `public/giving-tree/`: `output/pictures/*.png`, `output/demo-map.html`, `iterations/*.png`, and optionally `output/demo-routes.xlsx` as a download.
3. **Page outline** (adapt to the existing case-study template):
   1. Hero: one route picture + one-line summary ("Turning a hand-built MapQuest process into routes that print, balance and read in the dark").
   2. Context: the program, the night, volunteers; old process and its pain.
   3. Users: coordinator (makes routes ahead, assigns on the night) and drivers (phone + paper, dark car, finding the right bag).
   4. Pipeline diagram: the 5 steps above.
   5. Key decisions: pick 4–6 rows from the table above; each as problem → choice → why.
   6. Iterations: the 5 route-picture iterations as a step-through or before/after slider. (Jumar has a `design-decision-walkthrough` skill for animated before → after walkthroughs; consider it here.)
   7. Interactive map: embed `demo-map.html` in an iframe, labeled "demo data".
   8. Results: real-season counts (after Jumar confirms) and the 45–51 min balance.
   9. **How we worked together** (give this the most space): the working agreement, the corrections table (pick 5-7, quote Jumar), the East Coast idea as the turning point, the surprised moments, the learning-debt ledger. Privacy rules belong here too.
   10. What's next: a coordinator web page (local), self-hosted routing, the parish web app.
4. **Label everything "demo data"** near the map and pictures.
5. **Check:** phone width (the map iframe needs a fixed height), image alt text, the map credit visible, no file from `solver/data/` anywhere.

### Open questions for Jumar
- Page URL and where it sits in the portfolio nav.
- Whether to publish the real-season counts.
- Whether to offer the sample packet as a download.
- Tone: process-heavy case study or short project card linking to a longer write-up.
- Which quotes Jumar is comfortable publishing (all above are theirs, but they should pick).
