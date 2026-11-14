from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest
from openpyxl import load_workbook

import config_2026 as cfg
import output_2026 as o

CHURCH = 'Church, San Mateo'


def params(url):
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


def test_single_link_when_it_fits():
    pts = [CHURCH, 'A', 'B', 'C', CHURCH]
    links = o.maps_links(pts, max_waypoints=9)
    assert len(links) == 1
    q = params(links[0])
    assert (q['origin'], q['destination'], q['waypoints']) == (CHURCH, CHURCH, 'A|B|C')
    assert q['travelmode'] == 'driving'


def test_nine_stops_fit_one_link():
    pts = [CHURCH] + [f'S{i}' for i in range(1, 10)] + [CHURCH]
    assert len(o.maps_links(pts, max_waypoints=9)) == 1


@pytest.mark.parametrize('n_stops, max_wp, n_links', [(10, 9, 2), (20, 9, 3), (4, 3, 2), (1, 9, 1)])
def test_split_links_cover_every_stop_once_in_order(n_stops, max_wp, n_links):
    stops = [f'S{i}' for i in range(1, n_stops + 1)]
    links = o.maps_links([CHURCH] + stops + [CHURCH], max_waypoints=max_wp)
    assert len(links) == n_links
    seq = []
    for i, url in enumerate(links):
        q = params(url)
        if i:
            assert q['origin'] == seq[-1]        # each link starts where the last one ended
        else:
            assert q['origin'] == CHURCH
            seq.append(CHURCH)
        mids = q['waypoints'].split('|') if 'waypoints' in q else []
        assert len(mids) <= max_wp
        seq += mids + [q['destination']]
    assert seq == [CHURCH] + stops + [CHURCH]


def test_address_with_unit_and_ampersand_is_encoded():
    url = o.maps_links([CHURCH, '1 A & B St, Belmont, CA 94002', CHURCH])[0]
    assert params(url)['waypoints'] == '1 A & B St, Belmont, CA 94002'


# ---- workbook and map on fake data ----

@pytest.fixture
def fake():
    families = pd.DataFrame({
        'code': ['T-1', 'T-2', 'T-3', 'T-4'],
        'parent1_name': ['Ana Fake', 'Ben Fake', 'Cy Fake', 'Di Fake'], 'parent2_name': ['', 'Bea Fake', '', ''],
        'phone1': ['650-555-0101', '650-555-0102', '650-555-0103', '650-555-0104'], 'phone2': ['', '', '', ''],
        'street': ['1 A St', '2 B St', '', '4 D St'], 'unit': ['2', '', '', ''],
        'city': ['Belmont', 'San Carlos', 'Hayward', 'Belmont'], 'zip': ['94002', '94070', '', '94002'],
        'is_pickup': [False, False, True, False], 'notes': ['dog', '', 'pickup note', ''],
        'num_kids': [2, 3, 1, 2]})
    routes = pd.DataFrame({'driver_id': ['D-1', 'D-1'], 'stop': [1, 2], 'code': ['T-2', 'T-1'],
                           'bags': [3, 2], 'arrive_min': [8, 15]})
    drivers = pd.DataFrame({'driver_id': ['D-1', 'D-2'], 'name': ['Test Driver', 'Idle Driver'],
                            'phone': ['', ''], 'vehicle': ['SUV', 'sedan'], 'capacity_bags': [16, 8]})
    geocoded = pd.DataFrame({'code': ['T-1', 'T-2', 'T-3', 'T-4'],
                             'status': ['address_found', 'manual', 'pick_up', 'address_found'],
                             'lat': [37.52, 37.53, '', 37.54], 'long': [-122.28, -122.29, '', -122.30]})
    return families, routes, drivers, geocoded


def test_workbook(tmp_path, fake):
    families, routes, drivers, _ = fake
    tables = o.build_tables(families, routes, drivers)
    p = tmp_path / 'routes.xlsx'
    o.write_workbook(p, *tables)
    wb = load_workbook(p)
    assert wb.sheetnames == ['Summary', 'D-1', 'D-2', 'Pickups', 'Not routed']

    d1 = pd.read_excel(p, sheet_name='D-1', skiprows=2, dtype=str)
    assert list(d1['Code']) == ['T-2', 'T-1']
    assert list(d1['Unit'].fillna('')) == ['', '2']
    link = wb['D-1']['A1'].hyperlink.target
    q = params(link)
    assert q['waypoints'] == '2 B St, San Carlos, CA 94070|1 A St, Belmont, CA 94002'
    assert q['origin'] == q['destination'] == cfg.DEPOT['address']

    summary = pd.read_excel(p, sheet_name='Summary')
    assert list(summary['Stops']) == [2, 0]
    assert summary.loc[0, 'Bags'] == 5
    assert wb['Summary'].cell(row=2, column=len(summary.columns)).hyperlink is not None

    assert list(pd.read_excel(p, sheet_name='Pickups')['Code']) == ['T-3']
    assert list(pd.read_excel(p, sheet_name='Not routed')['Code']) == ['T-4']


def test_no_not_routed_tab_when_all_routed(tmp_path, fake):
    families, routes, drivers, _ = fake
    families = families[families['code'] != 'T-4']
    p = tmp_path / 'r.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers))
    assert 'Not routed' not in load_workbook(p).sheetnames


def test_map_has_codes_not_names_and_osm_credit(tmp_path, fake):
    _, routes, drivers, geocoded = fake
    p = tmp_path / 'map.html'
    o.build_map(p, routes, geocoded, drivers)
    html = p.read_text(encoding='utf-8')
    assert 'D-1 stop 1: T-2' in html
    assert 'Ben Fake' not in html and 'Ana Fake' not in html
    assert 'OpenStreetMap' in html


def test_main_end_to_end(tmp_path, fake):
    families, routes, drivers, geocoded = fake
    import load_2026, drivers_2026
    wb, geo, drv, rt = (tmp_path / n for n in ('t.xlsx', 'g.csv', 'd.csv', 'r.csv'))
    fam_sheet = pd.DataFrame({
        'Code': families['code'], 'Parent1_Name': families['parent1_name'], 'Parent2_Name': families['parent2_name'],
        'Phone1': families['phone1'], 'Phone2': families['phone2'], 'Street': families['street'],
        'Unit': families['unit'], 'City': families['city'], 'Zip': families['zip'],
        'Pickup': ['', '', 'yes', ''], 'Notes': families['notes']})
    with pd.ExcelWriter(wb) as xw:
        fam_sheet.to_excel(xw, sheet_name='Families', index=False)
        pd.DataFrame({'Code': ['T-1', 'T-1', 'T-2', 'T-2', 'T-2', 'T-3', 'T-4', 'T-4']}).to_excel(
            xw, sheet_name='Kids', index=False)
    geocoded.to_csv(geo, index=False)
    routes.to_csv(rt, index=False)
    pd.DataFrame({'driver_id': ['D-1', 'D-2'], 'name': ['Test Driver', 'Idle Driver'], 'phone': ['', ''],
                  'vehicle': ['SUV', 'sedan'], 'capacity_boxes': [4, 2], 'confirmed': ['yes', 'yes']}).to_csv(drv, index=False)
    out_wb, out_map = tmp_path / 'out.xlsx', tmp_path / 'out.html'
    o.main([str(wb), str(geo), str(drv), str(rt)], out_workbook=out_wb, out_map=out_map)
    assert out_wb.exists() and out_map.exists()
