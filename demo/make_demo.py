"""Builds the public demo: a fake delivery season run through the real pipeline.

Every family is invented. Stops are random points around the church moved onto the nearest real
road with OSRM (snap_to_road); no address is looked up, and street addresses are placeholders
('101 Example St'), so the demo can never point at a real household.

Then it runs the same solve and output steps as a real season and saves what the portfolio uses:
  demo/output/demo-families.xlsx   fake input workbook (Families + Kids sheets)
  demo/output/demo-cars.csv        12 cars, R-01..R-12, names blank (assigned on the night)
  demo/output/demo-routes.csv      solver result
  demo/output/demo-routes.xlsx     printed packet: Summary + one tab per route + pickups
  demo/output/demo-map.html        check map, one color per route, following real roads
  demo/output/pictures/R-01.png    each route's printed picture

Usage (from solver/): uv run python demo/make_demo.py
Needs internet (OSRM demo server, map tiles). Answers are cached in demo/.osrm-cache.json,
so a rerun with the same SEED is fast and gives the same demo.
"""
import random
import sys
from math import cos, radians
from pathlib import Path

import pandas as pd
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import config_2026 as cfg          # noqa: E402
import output_2026                 # noqa: E402
import routing                     # noqa: E402
import solve_2026                  # noqa: E402
from drivers_2026 import load_drivers   # noqa: E402
from geo import haversine_miles    # noqa: E402

SEED = 2026
N_FAMILIES = 60
N_PICKUPS = 3
N_CARS = 12
MAX_MILES = 5           # random points within this many miles of the church
MAX_SNAP_MILES = 0.15   # farther than this from a road = water or open space; try another point
OUT = Path(__file__).with_name('output')
CACHE = Path(__file__).with_name('.osrm-cache.json')

FIRST = ['Avery', 'Blake', 'Casey', 'Devon', 'Emery', 'Finley', 'Gray', 'Harper', 'Indigo', 'Jules',
         'Kai', 'Lane', 'Morgan', 'Noel', 'Oakley', 'Parker', 'Quinn', 'Reese', 'Sage', 'Taylor']
LAST = ['Sample', 'Example', 'Testa', 'Demo', 'Mockley', 'Placer', 'Fakeman', 'Dummy']
SIZES = ['4T', '5T', '6', '8', '10', '12', 'S', 'M', 'L']
WISHES = ['bike helmet', 'art set', 'books', 'soccer ball', 'lego', 'puzzle', 'coat', 'shoes']


def random_point(rng):
    """Uniform random point within MAX_MILES of the church, as (lat, long)."""
    miles = MAX_MILES * rng.random() ** 0.5
    angle = rng.random() * 360
    lat0, lon0 = cfg.DEPOT['lat'], cfg.DEPOT['long']
    dlat = miles * cos(radians(angle)) / 69.0
    dlon = miles * cos(radians(90 - angle)) / (69.0 * cos(radians(lat0)))
    return lat0 + dlat, lon0 + dlon


def road_points(rng, n):
    """n random points moved onto real roads, skipping ones that landed in the bay or a park."""
    points = []
    while len(points) < n:
        p = random_point(rng)
        snapped = routing.snap_to_road(p)
        if haversine_miles(*p, *snapped) <= MAX_SNAP_MILES:
            points.append(snapped)
    return points


def make_families(rng):
    """(families rows, kids rows). Codes like A-1; addresses are placeholders."""
    families, kids, tag = [], [], 101
    pickups = set(rng.sample(range(N_FAMILIES), N_PICKUPS))
    for i in range(N_FAMILIES):
        code = f'{"ABCDEFG"[i // 9]}-{i % 9 + 1}'
        last = rng.choice(LAST)
        n_kids = rng.choices([1, 2, 3, 4], weights=[3, 4, 2, 1])[0]
        parent2 = f'{rng.choice(FIRST)} {last}' if rng.random() < 0.4 else ''
        tags = ', '.join(str(t) for t in range(tag, tag + n_kids))
        tag += n_kids
        families.append([code, f'{rng.choice(FIRST)} {last}', parent2, f'650 555-{1000 + i:04d}', '',
                         f'{101 + i} Example St', '', 'San Mateo', '94401',
                         'yes' if i in pickups else '', '', tags])
        for _ in range(n_kids):
            kids.append([code, 'Demo Kid', rng.choice(['Girl', 'Boy']), str(rng.randint(2, 15)),
                         rng.choice(SIZES), rng.choice(WISHES)])
    return families, kids


def write_workbook(path, families, kids):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Families'
    ws.append(['Code', 'Parent1_Name', 'Parent2_Name', 'Phone1', 'Phone2', 'Street', 'Unit', 'City', 'Zip',
               'Pickup', 'Notes', 'Bag_Tags'])
    for row in families:
        ws.append(row)
    ws = wb.create_sheet('Kids')
    ws.append(['Code', 'Child_Name', 'Gender', 'Age', 'Size', 'Wishes'])
    for row in kids:
        ws.append(row)
    wb.save(path)


def write_geocoded(path, families, points):
    """Same columns as geocode_2026's output, filled from the road points instead of Nominatim."""
    rows, it = [], iter(points)
    for f in families:
        code, pickup = f[0], f[9] == 'yes'
        lat, lon = ('', '') if pickup else next(it)
        rows.append({'code': code, 'status': 'pick_up' if pickup else 'address_found', 'method': 'demo',
                     'needs_review': False, 'review_reason': '', 'lat': lat, 'long': lon,
                     'miles_from_depot': '' if pickup else round(haversine_miles(
                         cfg.DEPOT['lat'], cfg.DEPOT['long'], lat, lon), 2),
                     'place_rank': '', 'geocode_query': '', 'nominatim_returned': ''})
    pd.DataFrame(rows).to_csv(path, index=False)


def main():
    cfg.OSRM_CACHE = str(CACHE)
    rng = random.Random(SEED)
    (OUT / 'pictures').mkdir(parents=True, exist_ok=True)
    workbook, geocoded = OUT / 'demo-families.xlsx', OUT / 'demo-geocoded.csv'
    cars, routes_csv = OUT / 'demo-cars.csv', OUT / 'demo-routes.csv'

    families, kids = make_families(rng)
    print(f'placing {N_FAMILIES - N_PICKUPS} fake stops on real roads (1 request per second the first time)...')
    points = road_points(rng, N_FAMILIES - N_PICKUPS)
    write_workbook(workbook, families, kids)
    write_geocoded(geocoded, families, points)
    pd.DataFrame({'driver_id': [f'R-{k:02d}' for k in range(1, N_CARS + 1)], 'name': '', 'phone': '',
                  'vehicle': '', 'capacity_bags': '', 'confirmed': 'yes'}).to_csv(cars, index=False)

    args = [str(workbook), str(geocoded), str(cars), str(routes_csv)]
    solve_2026.main(args)
    output_2026.main(args, out_workbook=str(OUT / 'demo-routes.xlsx'), out_map=str(OUT / 'demo-map.html'),
                       contact_file=None)   # no real contact line in the portfolio demo

    routes = pd.read_csv(routes_csv, dtype={'code': str, 'driver_id': str})
    drivers, _ = load_drivers(cars)
    geo = pd.read_csv(geocoded, dtype={'code': str}, keep_default_na=False)
    for did, png in output_2026.build_route_images(routes, geo, drivers).items():
        (OUT / 'pictures' / f'{did}.png').write_bytes(png)
    print(f'wrote demo files to {OUT}')


if __name__ == '__main__':
    main()
