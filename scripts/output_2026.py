"""Turns the solver's routes into what people use on delivery day.

- Excel workbook: Summary tab (one row per driver, with Google Maps links), one tab per driver
  (stops in order with names, phones, address, unit, bags, notes), Pickups tab, and a
  Not routed tab when any delivery family is missing from the routes.
- Map (HTML) for checking: one color per driver, numbered stops, the church marked. Popups show
  codes and stop numbers only. Tiles credit (c) OpenStreetMap contributors.

Usage: uv run python scripts/output_2026.py [workbook] [geocoded csv] [drivers file] [routes csv]
"""
import sys
from urllib.parse import quote

import folium
import pandas as pd
from openpyxl.styles import Font

import config_2026 as cfg
from drivers_2026 import DriverError, load_drivers
from load_2026 import LoadError, load_families

COLORS = ['red', 'blue', 'green', 'purple', 'orange', 'darkred', 'cadetblue', 'darkgreen',
          'darkblue', 'pink', 'gray', 'black', 'lightred', 'beige', 'darkpurple', 'lightblue']
STOP_COLUMNS = ['Stop', 'Code', 'Parent 1', 'Parent 2', 'Phone 1', 'Phone 2', 'Street', 'Unit',
                'City', 'Zip', 'Bags', 'Est. minutes after leaving', 'Notes']


def maps_links(points, max_waypoints=cfg.MAPS_MAX_WAYPOINTS):
    """points: address strings in driving order, church first and last.
    Returns Google Maps directions URLs; consecutive links share an endpoint."""
    links, start, size = [], 0, max_waypoints + 2
    while start < len(points) - 1:
        seg = points[start:start + size]
        url = ('https://www.google.com/maps/dir/?api=1&travelmode=driving'
               f'&origin={quote(seg[0])}&destination={quote(seg[-1])}')
        if len(seg) > 2:
            url += '&waypoints=' + quote('|'.join(seg[1:-1]))
        links.append(url)
        start += size - 1
    return links


def full_address(r):
    return f'{r["street"]}, {r["city"]}, {cfg.STATE} {r["zip"]}'.strip()


def build_tables(families, routes, drivers):
    """Returns dict of DataFrames: summary, per-driver stop tables, pickups, not_routed; plus links."""
    fam = families.set_index('code')
    church = cfg.DEPOT['address']
    summary, per_driver, links_by_driver = [], {}, {}
    for _, d in drivers.iterrows():
        did = d['driver_id']
        r = routes[routes['driver_id'] == did].sort_values('stop')
        rows = []
        for _, s in r.iterrows():
            f = fam.loc[s['code']]
            rows.append([s['stop'], s['code'], f['parent1_name'], f['parent2_name'], f['phone1'], f['phone2'],
                         f['street'], f['unit'], f['city'], f['zip'], s['bags'], s['arrive_min'], f['notes']])
        per_driver[did] = pd.DataFrame(rows, columns=STOP_COLUMNS)
        links = maps_links([church] + [full_address(fam.loc[c]) for c in r['code']] + [church]) if len(r) else []
        links_by_driver[did] = links
        summary.append({'Driver': did, 'Name': d.get('name', ''), 'Phone': d.get('phone', ''),
                        'Vehicle': d.get('vehicle', ''), 'Stops': len(r), 'Bags': int(r['bags'].sum()),
                        'Capacity (bags)': int(d['capacity_bags']),
                        'Route minutes (est.)': int(r['arrive_min'].max() + cfg.SERVICE_MINUTES) if len(r) else 0})
    pickups = families[families['is_pickup']][['code', 'parent1_name', 'parent2_name', 'phone1', 'phone2',
                                               'num_kids', 'notes']]
    pickups.columns = ['Code', 'Parent 1', 'Parent 2', 'Phone 1', 'Phone 2', 'Kids', 'Notes']
    routed = set(routes['code'])
    not_routed = families[~families['is_pickup'] & ~families['code'].isin(routed)][['code', 'num_kids']]
    not_routed.columns = ['Code', 'Kids']
    return pd.DataFrame(summary), per_driver, pickups, not_routed, links_by_driver


def write_workbook(path, summary, per_driver, pickups, not_routed, links_by_driver):
    n_links = max((len(v) for v in links_by_driver.values()), default=0)
    with pd.ExcelWriter(path, engine='openpyxl') as xw:
        summary.to_excel(xw, sheet_name='Summary', index=False)
        ws = xw.sheets['Summary']
        base = len(summary.columns)
        for i in range(n_links):
            ws.cell(row=1, column=base + 1 + i, value=f'Google Maps {i + 1}' if n_links > 1 else 'Google Maps')
        for r, did in enumerate(summary['Driver'], start=2):
            for i, url in enumerate(links_by_driver[did]):
                _link(ws.cell(row=r, column=base + 1 + i), url, 'Open route' + (f' part {i + 1}' if len(links_by_driver[did]) > 1 else ''))
        for did, table in per_driver.items():
            name = str(did)[:31]
            table.to_excel(xw, sheet_name=name, index=False, startrow=len(links_by_driver[did]) + 1)
            ws = xw.sheets[name]
            for i, url in enumerate(links_by_driver[did]):
                _link(ws.cell(row=1 + i, column=1), url,
                      'Google Maps route' + (f' part {i + 1} of {len(links_by_driver[did])}' if len(links_by_driver[did]) > 1 else ''))
        pickups.to_excel(xw, sheet_name='Pickups', index=False)
        if len(not_routed):
            not_routed.to_excel(xw, sheet_name='Not routed', index=False)
        for ws in xw.book.worksheets:
            for col in ws.columns:
                width = max(len(str(c.value or '')) for c in col if not str(c.value or '').startswith('http'))
                ws.column_dimensions[col[0].column_letter].width = min(max(width + 2, 6), 40)


def _link(cell, url, text):
    cell.value = text
    cell.hyperlink = url
    cell.font = Font(color='0563C1', underline='single')


def build_map(path, routes, geocoded, drivers):
    geo = geocoded.set_index('code')
    # OSM's own tile servers block pages opened from disk (file://), so use CARTO's OSM-based
    # tiles, which allow it. Attribution credits (c) OpenStreetMap contributors and (c) CARTO.
    m = folium.Map(location=[cfg.DEPOT['lat'], cfg.DEPOT['long']], zoom_start=13, tiles='cartodbpositron')
    folium.Marker([cfg.DEPOT['lat'], cfg.DEPOT['long']], tooltip='Church (start and end)',
                  icon=folium.Icon(color='black', icon='home')).add_to(m)
    for k, did in enumerate(drivers['driver_id']):
        color = COLORS[k % len(COLORS)]
        r = routes[routes['driver_id'] == did].sort_values('stop')
        line = [[cfg.DEPOT['lat'], cfg.DEPOT['long']]]
        for _, s in r.iterrows():
            lat, lon = float(geo.at[s['code'], 'lat']), float(geo.at[s['code'], 'long'])
            line.append([lat, lon])
            folium.CircleMarker([lat, lon], radius=7, color=color, fill=True, fill_opacity=0.9,
                                tooltip=f'{did} stop {s["stop"]}: {s["code"]}').add_to(m)
        line.append(line[0])
        if len(r):
            folium.PolyLine(line, color=color, weight=3, opacity=0.7, tooltip=did).add_to(m)
    m.save(path)


def main(argv=None, out_workbook=cfg.OUTPUT_WORKBOOK, out_map=cfg.OUTPUT_MAP):
    argv = sys.argv[1:] if argv is None else argv
    p = argv + [None] * (4 - len(argv))
    workbook, geocoded_path = p[0] or cfg.LOADER_INPUT, p[1] or cfg.GEOCODED_OUTPUT
    drivers_path, routes_path = p[2] or cfg.DRIVERS_INPUT, p[3] or cfg.ROUTES_OUTPUT
    try:
        families, _ = load_families(workbook)
        drivers, _ = load_drivers(drivers_path)
    except (LoadError, DriverError) as e:
        sys.exit(f'STOP: {e}')
    routes = pd.read_csv(routes_path, dtype={'code': str, 'driver_id': str})
    geocoded = pd.read_csv(geocoded_path, dtype={'code': str}, keep_default_na=False)
    unknown = sorted(set(routes['driver_id']) - set(drivers['driver_id']))
    if unknown:
        sys.exit(f'STOP: routes use drivers not in the driver list: {unknown}. Rerun solve_2026.py.')

    summary, per_driver, pickups, not_routed, links = build_tables(families, routes, drivers)
    write_workbook(out_workbook, summary, per_driver, pickups, not_routed, links)
    build_map(out_map, routes, geocoded, drivers)
    split = [d for d, l in links.items() if len(l) > 1]
    print(f'driver tabs: {len(per_driver)}  pickups: {len(pickups)}  not routed: {len(not_routed)}')
    print(f'routes split into more than one Maps link: {", ".join(split) if split else "none"}')
    print(f'wrote {out_workbook} and {out_map}')


if __name__ == '__main__':
    main()
