# Giving Tree — ER diagram handoff

Oct 28, 2026 · @Jumar

## Status

DRIVER, EVENT and ENROLLMENT are drawn with attributes and keys; ROUTE, STOP, FAMILY and GIFT are designed but not yet drawn. The diagram lives in Mermaid Chart as GivingTree / Route Solver. Scope is the routing slice for the November MVP, designed for a single event. Decisions are also logged in Giving Tree — Routing design, which holds the parking lot for multi-event work.

## Entities

Intake creates DRIVER, EVENT, ENROLLMENT, FAMILY and GIFT; routing creates ROUTE and STOP.

| Entity | Created by | Keys | Attributes | Diagram |
| --- | --- | --- | --- | --- |
| DRIVER | Driver sign-up | id (PK) | name, email, carBoxCapacity, carBoxCapacityOverride | Drawn |
| EVENT (was SEASON) | Coordinator | id (PK, surrogate) | year, giftPriceLimitInCents, familyAcceptanceCap | Drawn |
| ENROLLMENT (was DRIVER\_SEASON) | Driver sign-up | id (PK); driverId, eventId (FKs, unique together) | status (EnrollmentStatus) | Drawn, needs fixes |
| ROUTE | Routing | id (PK); enrollmentId (FK) | Not yet defined | Not drawn |
| STOP | Routing | id (PK); routeId, familyId (FKs) | order on route, ETA, distance | Not drawn |
| FAMILY | Intake | id (PK) | address; later intake data such as income and parent names | Not drawn |
| GIFT (same thing as a bag) | Intake | id (PK); familyId (FK) | size in box units, photo; bag ID still to confirm | Not drawn |
| CHILD | Intake | — | name, age | Deferred placeholder |

EnrollmentStatus values: pending\_route, assigned\_route, acknowledged\_route, confirmed\_loadout, delivering, finished, withdrew. reassigned\_route is proposed but unresolved.

## Relationships

Every child here has its own id, so every line is non-identifying (dashed, `..`).

| Line | Reads as | Label | Status |
| --- | --- | --- | --- |
| DRIVER – ENROLLMENT | Each driver has zero or more enrollments; each enrollment has exactly one driver | has | Drawn with `--`; switch to `..` |
| EVENT – ENROLLMENT | Each event has zero or more enrollments; each enrollment has exactly one event | has | Drawn with `--`; switch to `..` |
| ENROLLMENT – ROUTE | Each route has exactly one enrollment; an enrollment can hold many routes | — | Minimum (zero or one) open |
| ROUTE – STOP | Each stop belongs to exactly one route; a route has multiple stops | — | Minimum to confirm |
| FAMILY – STOP | Each stop serves exactly one family; a family has zero or one stop | — | Decided |
| FAMILY – GIFT | Each gift belongs to exactly one family; a family has zero or more gifts | — | Decided |
| FAMILY – CHILD | One family, many children | — | Deferred |

## Decisions

| Decision | Why |
| --- | --- |
| Mermaid with crow's foot notation, not Chen | Industry standard; source lives in the repo and renders on GitHub |
| Design for one event; multi-event work goes to the parking lot | Can't design for events that may never happen |
| Rename SEASON to EVENT, with a surrogate id as PK | Several events could share a year, so year isn't unique |
| Rename DRIVER\_SEASON to ENROLLMENT; driverId + eventId unique together | Name says what a row is; one enrollment per driver per event |
| Keep ENROLLMENT's surrogate id | ROUTE references it through a single-column FK |
| Status is one attribute typed as an enum | Each enrollment holds exactly one status at a time |
| A driver can hold multiple routes | Absorbs a withdrawn driver's route on reassignment |
| No clustering: each stop is one family | Keeps the solver standard VRP; families at one address are separate nodes |
| BAG and GIFT are one entity, named GIFT | Each bag holds exactly one gift |
| A family can have zero gifts | Families exist before any gifts arrive |
| STOP is separate from FAMILY | Stop is routing output; family is intake input and will grow |

## Business rules

These rules can't be expressed as keys or cardinality; note them as comments on the diagram.

| Rule | Enforced in |
| --- | --- |
| Only enrollments whose status isn't withdrew get routes | Solver input selection |
| Every family on a route has at least one gift | Solver input selection |
| A driver can withdraw at any time; an admin or coordinator starts reassignment of their route | App workflow |
| Drivers see only the family data needed for delivery | Access rules |

## Next steps

Start with the fixes to what's drawn, then settle the open questions before drawing the routing entities.

**Fix what's drawn**

- [ ] Rename seasonId to eventId on ENROLLMENT
- [ ] Rename DriverStatus to EnrollmentStatus
- [ ] Add "unique with" comments to driverId and eventId
- [ ] Shorten the status comment so it stops widening ENROLLMENT
- [ ] Change both relationship lines from `--` to `..`

**Open questions**

- [ ] reassigned\_route: which enrollment would carry it, or should reassignment be an audit-log event instead?
- [ ] Reassignment history: overwrite ROUTE's enrollmentId, or log who held the route and who triggered the change?
- [ ] ENROLLMENT – ROUTE: can an enrollment have zero routes, or at least one?
- [ ] ROUTE – STOP: minimum stops per route
- [ ] Attributes for ROUTE, and whether bag ID belongs on GIFT
- [ ] Which FAMILY fields drivers may see
- [ ] Which ID is printed on the giving-tree tags: Code or Family #? It decides how GIFT links to FAMILY. The answer comes late in the season (current coordinator). Known so far: Code is unique and never blank, so it's the identifier; Family # is blank on some pickup and some routed rows, so it can't be a key. Keep both as `family_code` and `family_num`, and keep tags showing codes, never names.

**Draw next**

- [ ] ROUTE, STOP, FAMILY and GIFT with keys and attributes
- [ ] CHILD as an empty placeholder box

## Review log (Oct 28, 2026)

To fix tomorrow, most important first.

**Contradictions**

- [ ] Move the Mermaid source into this file as a mermaid block (the Decisions table says the source lives in the repo, but it's only in Mermaid Chart)
- [ ] ROUTE – STOP: the solver can return unassigned stops, so should a stop belong to zero or one route instead of exactly one?
- [ ] FAMILY: add delivery_method (pickup or deliver), geocode results (lat, lon, matched address, status) and a staff bags override
- [ ] Bags vs. GIFT rows: is the solver's capacity input the estimate (1 bag per kid, staff override) or a count of GIFT rows? Pick one source of truth

**Design improvements**

- [ ] Split FAMILY address into street, unit, city, ZIP (units break Nominatim; normalization)
- [ ] Rename STOP's "order" (SQL reserved word) to sequence or stopOrder
- [ ] Add locked to STOP (staff pinned it to a route; part of the JSON contract)
- [ ] Store the depot (church address and coordinates), probably on EVENT
- [ ] Open question: capacity on DRIVER or ENROLLMENT (cars change by year), and why both carBoxCapacity and carBoxCapacityOverride exist

**Syntax**

- [ ] Use lowercase `o` in cardinality markers (`o{`, `o|`); uppercase `O` may not render
- [ ] In `solver-er.md`: put the status comment on one line (multi-line comments likely break rendering), and switch ENROLLMENT–ROUTE and ROUTE–STOP from `--` to `..`
- [ ] Link `solver-er.md` from this doc (one copy of the diagram), and consider renaming it, since it covers the whole app's database
- [ ] Preview with Ctrl+Shift+V or on GitHub to confirm it renders
