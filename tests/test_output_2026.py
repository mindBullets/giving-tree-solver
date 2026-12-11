from urllib.parse import parse_qs, urlparse

import pandas as pd
import pytest
import qrcode
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

import config_2026 as cfg
import output_2026 as o
import routing
from conftest import osrm_down, tiles_down
import staticmap
from io import BytesIO
from PIL import Image, ImageFont
import route_image
from staticmap.staticmap import _lat_to_y, _lon_to_x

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
        'num_kids': [2, 3, 1, 2], 'bag_tags': ['12, 13', '', '30', '']})
    routes = pd.DataFrame({'driver_id': ['D-1', 'D-1'], 'stop': [1, 2], 'code': ['T-2', 'T-1'],
                           'bags': [3, 2], 'arrive_min': [8, 15], 'time_source': ['osrm', 'osrm']})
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

    d1 = pd.read_excel(p, sheet_name='D-1', skiprows=3, dtype=str)
    assert list(d1['Code']) == ['T-2', 'T-1']
    assert list(d1['Unit'].fillna('')) == ['', '2']
    link = wb['D-1']['A2'].hyperlink.target
    q = params(link)
    assert q['waypoints'] == '2 B St, San Carlos, CA 94070|1 A St #2, Belmont, CA 94002'   # T-1 has unit 2
    assert q['origin'] == q['destination'] == cfg.DEPOT['address']

    summary = pd.read_excel(p, sheet_name='Summary')
    assert list(summary['Stops']) == [2, 0]
    assert summary.loc[0, 'Bags'] == 5
    assert wb['Summary'].cell(row=2, column=len(summary.columns)).hyperlink is not None

    assert list(pd.read_excel(p, sheet_name='Pickups')['Code']) == ['T-3']
    assert list(pd.read_excel(p, sheet_name='Not routed')['Code']) == ['T-4']


def test_route_tab_heading_for_matching_a_driver_on_the_night(tmp_path, fake):
    families, routes, drivers, _ = fake
    drivers = drivers.assign(name='', phone='')          # routes made ahead: no names yet
    p = tmp_path / 'r.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers))
    ws = load_workbook(p)['D-1']
    assert ws['A1'].value.startswith('Route D-1     Driver: ____') and 'Phone: ____' in ws['A1'].value
    assert 'bags' not in ws['A1'].value and 'min' not in ws['A1'].value   # dropped: bundled bags, no traffic
    assert load_workbook(p)['D-2']['A1'].value.startswith('Route D-2     Driver:')
    summary = pd.read_excel(p, sheet_name='Summary')
    assert list(summary.columns[:2]) == ['Route', 'Driver'] and 'Car holds (bags)' in summary.columns


def test_contact_lines_under_last_stop(tmp_path, fake):
    families, routes, drivers, _ = fake
    p = tmp_path / 'r.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers), contact='Text Test Person\nwhen done')
    ws = load_workbook(p)['D-1']
    row = 4 + 2 + 1                                                 # header row 4, 2 stops, then the contact
    c = ws.cell(row=row, column=1)
    assert c.value == 'Text Test Person\nwhen done' and c.alignment.horizontal == 'center'
    assert f'A{row}:{get_column_letter(len(o.STOP_COLUMNS))}{row}' in {str(r) for r in ws.merged_cells.ranges}
    assert ws['A4'].value == 'Stop'                                   # stop list did not move
    assert ws.column_dimensions['A'].width < 40                     # contact text doesn't widen column A


def test_no_contact_line_without_file(tmp_path, fake):
    families, routes, drivers, _ = fake
    p = tmp_path / 'r.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers),
                     contact=o.read_contact_line(tmp_path / 'missing.txt'))
    ws = load_workbook(p)['D-1']
    assert ws.cell(row=2, column=len(o.STOP_COLUMNS)).value is None
    f = tmp_path / 'contact.txt'
    f.write_text("\n  Call Test Person  \n\n when done \n", encoding="utf-8")
    assert o.read_contact_line(f) == "Call Test Person\nwhen done"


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
                  'vehicle': ['SUV', 'sedan'], 'capacity_bags': [20, 10], 'confirmed': ['yes', 'yes']}).to_csv(drv, index=False)
    out_wb, out_map = tmp_path / 'out.xlsx', tmp_path / 'out.html'
    o.main([str(wb), str(geo), str(drv), str(rt)], out_workbook=out_wb, out_map=out_map)
    assert out_wb.exists() and out_map.exists()


def test_map_draws_road_path_church_to_church(tmp_path, fake):
    _, routes, drivers, geocoded = fake
    asked = []

    def path(points):
        asked.append(points)
        return [[37.0, -122.0], [37.123456, -122.654321], [37.0, -122.0]]
    straight = o.build_map(tmp_path / 'm.html', routes, geocoded, drivers, path_fn=path)
    assert straight is False and len(asked) == 1   # D-2 has no stops, so no path asked
    church = (cfg.DEPOT['lat'], cfg.DEPOT['long'])
    assert asked[0] == [church, (37.53, -122.29), (37.52, -122.28), church]
    html = (tmp_path / 'm.html').read_text(encoding='utf-8')
    assert '37.123456' in html and 'ESTIMATED' not in html


def test_map_osrm_down_stops_without_flag(tmp_path, fake, monkeypatch):
    monkeypatch.setattr(routing, '_http_get', osrm_down)
    _, routes, drivers, geocoded = fake
    with pytest.raises(routing.RoutingUnavailable):
        o.build_map(tmp_path / 'm.html', routes, geocoded, drivers)


def test_map_osrm_down_with_flag_draws_straight_and_labels(tmp_path, fake, monkeypatch):
    monkeypatch.setattr(routing, '_http_get', osrm_down)
    _, routes, drivers, geocoded = fake
    assert o.build_map(tmp_path / 'm.html', routes, geocoded, drivers, allow_estimate=True) is True
    assert 'routes drawn as straight lines' in (tmp_path / 'm.html').read_text(encoding='utf-8')


@pytest.mark.parametrize('sources, expected', [(['osrm', 'osrm'], False), (['estimate', 'estimate'], True), (None, True)])
def test_times_estimated(fake, sources, expected):
    _, routes, _, _ = fake
    routes = routes.drop(columns='time_source') if sources is None else routes.assign(time_source=sources)
    assert o.times_estimated(routes) is expected


def test_estimated_routes_labeled_in_workbook_and_map(tmp_path, fake):
    families, routes, drivers, geocoded = fake
    routes = routes.assign(time_source='estimate')
    p = tmp_path / 'r.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers), note=o.ESTIMATE_NOTE)
    ws = load_workbook(p)['Summary']
    assert any('ESTIMATED' in str(c.value) for row in ws.iter_rows() for c in row)
    o.build_map(tmp_path / 'm.html', routes, geocoded, drivers)
    assert 'ESTIMATED: times from straight-line distance' in (tmp_path / 'm.html').read_text(encoding='utf-8')


@pytest.mark.parametrize('unit, expected', [('2', '1 A St #2, Belmont, CA 94002'), ('B', '1 A St #B, Belmont, CA 94002'),
                                            ('', '1 A St, Belmont, CA 94002'), (None, '1 A St, Belmont, CA 94002')])
def test_full_address_adds_unit_with_hash(unit, expected):
    assert o.full_address({'street': '1 A St', 'unit': unit, 'city': 'Belmont', 'zip': '94002'}) == expected


# ---- bag tags ----

def test_bag_tags_in_driver_tab_and_pickups(tmp_path, fake):
    families, routes, drivers, _ = fake
    p = tmp_path / 'r.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers))
    d1 = pd.read_excel(p, sheet_name='D-1', skiprows=3, dtype=str).fillna('')
    assert list(d1['Bag tags']) == ['', '12, 13']           # T-2 untagged, T-1 tagged
    assert list(pd.read_excel(p, sheet_name='Pickups', dtype=str)['Bag tags']) == ['30']


def test_bag_tag_check(fake):
    families, routes, _, _ = fake
    assert o.bag_tag_check(families, routes) == ([], ['T-2'])
    families = families.assign(bag_tags=['12', '1, 2, 3', '', ''])   # T-1: 2 bags, 1 tag
    assert o.bag_tag_check(families, routes) == ([('T-1', 2, 1)], [])


def test_mismatch_cell_is_shaded(tmp_path, fake):
    families, routes, drivers, _ = fake
    p = tmp_path / 'r.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers), flag_codes={'T-1'})
    ws = load_workbook(p)['D-1']
    col = o.STOP_COLUMNS.index('Bag tags') + 1
    assert ws.cell(row=6, column=col).fill.fgColor.rgb.endswith('F4CCCC')   # heading row 1, link row 2, header row 4, T-1 is stop 2 -> row 6
    assert ws.cell(row=5, column=col).fill.fill_type is None             # T-2 not flagged


# ---- route pictures ----

def png_size(data):
    return Image.open(BytesIO(data)).size


def test_route_image_is_png_printed_at_4_by_3():
    line = [[cfg.DEPOT['lat'], cfg.DEPOT['long']], [37.54, -122.25], [cfg.DEPOT['lat'], cfg.DEPOT['long']]]
    data = route_image.route_image(line, [(37.54, -122.25, '1 T-2')], 'darkpurple')
    w, h = png_size(data)
    assert Image.open(BytesIO(data)).format == 'PNG'
    assert route_image.printed_size(data) == (760, 570)        # wider than tall
    assert abs(w / h - 4 / 3) < 0.01 and 760 <= w <= 760 * cfg.ROUTE_IMAGE_MAX_SCALE
    assert route_image.display_size(760, landscape=False) == (525, 700)   # tall routes: height cap


def route_extent_px(points, zoom):
    lons, lats = [p[1] for p in points], [p[0] for p in points]
    return ((_lon_to_x(max(lons), zoom) - _lon_to_x(min(lons), zoom)) * 256,
            (_lat_to_y(min(lats), zoom) - _lat_to_y(max(lats), zoom)) * 256)


@pytest.mark.parametrize('points, landscape', [
    ([(37.558, -122.323), (37.630, -122.410)], False),   # tall: San Mateo up to San Bruno
    ([(37.558, -122.323), (37.570, -122.250)], True),    # wide
    ([(37.558, -122.323), (37.5582, -122.3225)], True),  # tiny: hits the top zoom
])
def test_frame_fills_picture_with_route(points, landscape):
    zoom, _, (w, h), scale, shown = route_image.frame(points)
    assert (shown[0] > shown[1]) == landscape and abs(w / h - shown[0] / shown[1]) < 0.01
    rw, rh = route_extent_px(points, zoom)
    room_w, room_h = (shown[0] - 2 * cfg.ROUTE_IMAGE_MARGIN_PX) * scale, (shown[1] - 2 * cfg.ROUTE_IMAGE_MARGIN_PX) * scale
    assert rw <= room_w + 1 and rh <= room_h + 1                  # whole route fits inside the margin
    if zoom < route_image.MAX_ZOOM:
        assert max(rw / room_w, rh / room_h) > 0.99               # and reaches the margin on its long side


def boxes_overlap(a, b):
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def test_bunched_labels_move_apart_with_leader_lines():
    anchors = [(300 + 12 * i, 200 + 4 * i) for i in range(5)]   # five stops in one block
    dots = [(x, y, 11) for x, y in anchors]
    placed = route_image.place_labels(anchors, [(80, 28)] * 5, dots, 720, 540, gap=14, step=20)
    boxes = [b for b, _ in placed]
    assert not any(boxes_overlap(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1:])
    assert not any(boxes_overlap(b, (x - r, y - r, x + r, y + r)) for b in boxes for x, y, r in dots)
    assert any(moved for _, moved in placed)
    assert all(0 <= b[0] and 0 <= b[1] and b[2] <= 720 and b[3] <= 540 for b in boxes)


def leaders(anchors, placed):
    return [((x, y), route_image._nearest((x, y), box)) for (x, y), (box, moved) in zip(anchors, placed) if moved]


def test_crowded_labels_go_in_an_edge_column_without_crossing_leaders():
    # a cluster at different heights and distances, like a route with stops a few doors apart
    anchors = [(560, 300), (572, 306), (566, 316), (580, 298), (556, 312), (588, 318)]
    dots = [(x, y, 11) for x, y in anchors]
    placed = route_image.place_labels(anchors, [(80, 28)] * 6, dots, 720, 540, gap=14, step=20)
    column = [box for box, moved in placed if moved]
    assert len(column) >= 3
    assert len({b[0] for b in column}) == 1 and (column[0][0] < 20 or column[0][2] > 700)   # one column at an edge
    lines = leaders(anchors, placed)
    assert not any(route_image._crosses(*a, *b) for i, a in enumerate(lines) for b in lines[i + 1:])
    boxes = [b for b, _ in placed]
    assert not any(boxes_overlap(a, b) for i, a in enumerate(boxes) for b in boxes[i + 1:])


def test_uncross_swaps_crossing_leaders():
    # dot A is higher but far from the column, dot B lower and right next to it:
    # top-to-bottom order would cross, so the slots swap
    dots = [(100, 100), (690, 140)]
    slots = [(700, 90, 780, 118), (700, 124, 780, 152)]
    order = route_image.uncross(dots, slots)
    a = (dots[0], route_image._nearest(dots[0], slots[order[0]]))
    b = (dots[1], route_image._nearest(dots[1], slots[order[1]]))
    assert not route_image._crosses(*a, *b)


def test_labels_avoid_the_route_line():
    # route runs right along the row of the dot, so the spot beside it (right) is taken by the line
    line = route_image.sample_line([(300, 200), (700, 200)], 3)
    [(box, moved)] = route_image.place_labels([(300, 200)], [(80, 28)], [(300, 200, 11)], 720, 540,
                                              gap=14, step=20, line=line, line_pad=5)
    assert box[2] < 300 or box[1] > 205 or box[3] < 195   # left of the dot, or above/below the line
    assert not moved                                       # a free spot was still beside the dot


def test_label_moves_out_when_line_surrounds_dot():
    # route loops around the dot and crosses through it: no room beside the dot
    line = route_image.sample_line([(270, 170), (330, 170), (330, 230), (270, 230), (270, 170),
                                    (270, 200), (330, 200)], 3)   # loop smaller than a label
    [(box, moved)] = route_image.place_labels([(300, 200)], [(80, 28)], [(300, 200, 11)], 720, 540,
                                              gap=14, step=20, line=line, line_pad=5)
    xs, ys = line
    assert not ((xs >= box[0]) & (xs <= box[2]) & (ys >= box[1]) & (ys <= box[3])).any()
    assert moved


def test_label_avoids_blocked_box():
    # dot just above the map credit in the bottom-right corner
    credit = (400, 520, 720, 540)
    [(box, _)] = route_image.place_labels([(600, 510)], [(80, 28)], [(600, 510, 11)], 720, 540,
                                          gap=14, step=20, blocked=[credit])
    assert box[3] <= credit[1] or box[2] <= credit[0]


def test_lone_label_sits_beside_its_dot():
    [(box, moved)] = route_image.place_labels([(300, 200)], [(80, 28)], [(300, 200, 11)], 720, 540, gap=14, step=20)
    assert not moved and box == (314, 186, 394, 214)   # right of the dot, centered on it


def test_label_near_right_edge_goes_left():
    [(box, moved)] = route_image.place_labels([(700, 200)], [(80, 28)], [(700, 200, 11)], 720, 540, gap=14, step=20)
    assert not moved and box[2] <= 700


def test_route_images_only_for_drivers_with_stops(fake):
    _, routes, drivers, geocoded = fake
    labels = []
    real = route_image.route_image

    def spy(line, stops, color, **kw):
        labels.append([s[2] for s in stops])
        return real(line, stops, color, **kw)
    route_image.route_image, saved = spy, real
    try:
        images = o.build_route_images(routes, geocoded, drivers)
    finally:
        route_image.route_image = saved
    assert list(images) == ['D-1'] and labels == [['1 T-2', '2 T-1']]   # stop number + code, no names


def test_qr_codes_are_sharp_and_big_enough():
    for n in (50, 700):   # short and real-length Maps links
        code = o.qr_image('https://www.google.com/maps/dir/?api=1&x=' + 'a' * n)
        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L, border=4)
        qr.add_data('https://www.google.com/maps/dir/?api=1&x=' + 'a' * n)
        qr.make(fit=True)
        modules = qr.modules_count + 8
        assert code.width >= cfg.QR_CODE_PX and code.width % modules == 0   # whole pixels per square


def test_qr_block_one_code_per_link_with_part_labels():
    url = 'https://www.google.com/maps/dir/?api=1&a'
    one = Image.open(BytesIO(o.qr_block([url])))
    two = Image.open(BytesIO(o.qr_block([url, url])))
    size = o.qr_image(url).width
    assert one.width == size                              # caption wraps to the code's width
    font = ImageFont.load_default(size=o.QR_CAPTION_PX)
    cap = o.qr_caption_height(len(o.caption_lines(o.QR_CAPTION, font, size)))
    assert one.height == cap + size
    cap2 = o.qr_caption_height(len(o.caption_lines(o.QR_CAPTION, font, 2 * size + 30)))
    assert two.width == 2 * size + 30 and two.height == cap2 + size + o.qr_caption_height(1)   # part labels


def test_qr_caption_wraps_by_words():
    font = ImageFont.load_default(size=o.QR_CAPTION_PX)
    lines = o.caption_lines(o.QR_CAPTION, font, 260)
    assert ' '.join(lines) == o.QR_CAPTION and len(lines) > 1
    assert all(font.getlength(l) <= 260 for l in lines)


def test_qr_code_holds_the_maps_link():
    url = 'https://www.google.com/maps/dir/?api=1&origin=1%20Notre%20Dame%20Ave'
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    expected = o.qr_image(url)
    block = Image.open(BytesIO(o.qr_block([url]))).convert('RGB')
    cap = block.height - expected.height                  # caption sits above the code
    assert block.crop((0, cap, expected.width, cap + expected.height)).tobytes() == expected.tobytes()
    small = qr.make_image().convert('RGB').resize(expected.size, Image.NEAREST)   # same modules, scaled up
    assert small.tobytes() == expected.tobytes()


def test_qr_codes_and_map_print_on_the_back(tmp_path, fake):
    families, routes, drivers, geocoded = fake
    images = o.build_route_images(routes, geocoded, drivers)
    p = tmp_path / 'r.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers), images=images, contact='Text Test\nwhen done')
    wb = load_workbook(p)
    ws = wb['D-1']
    pic = next(i for i in ws._images if hasattr(i.anchor, 'pos'))       # map: placed by position
    qr = next(i for i in ws._images if i is not pic)
    assert len(wb['D-2']._images) == 0                    # no stops: no QR code, no picture
    # route line 1, link 2, blank, header 4, stops 5-6, contact 7, back of the page from row 8 (0-based 7)
    assert [b.id for b in ws.row_breaks.brk] == [7]       # page break after the contact row
    assert qr.anchor._from.row == 7 and qr.anchor._from.col == 0
    qr_px = Image.open(BytesIO(o.qr_block([ws['A2'].hyperlink.target]))).width
    top_pt = sum(ws.row_dimensions[r].height for r in range(1, 8))   # rows above the back of the page
    assert pic.anchor.pos.x == (qr_px + o.PICTURE_GAP_PX) * 9525      # beside the QR codes, by position
    assert pic.anchor.pos.y == int(top_pt * 12700)                    # same top as the QR codes
    w, h = pic.anchor.ext.width // 9525, pic.anchor.ext.height // 9525   # shown size (EMU, 9525 per pixel)
    pw, ph = route_image.printed_size(images['D-1'])
    assert abs(w / h - pw / ph) < 0.01                    # same shape, sized to the back page
    scale = ws.page_setup.scale / 100
    assert qr_px + o.PICTURE_GAP_PX + w <= o.PAGE_W_PX / scale and h <= o.PAGE_H_PT * 4 / 3 / scale


def test_route_tab_text_as_big_as_the_front_page_allows(fake):
    families, routes, drivers, _ = fake
    table = o.build_tables(families, routes, drivers)[1]['D-1']
    lay = o.route_tab_layout(table, 1, '')
    assert lay['pt'] == cfg.ROUTE_TAB_FONT_PT and lay['printed_pt'] >= 14   # 2 short stops: about full size
    long_table = pd.concat([table] * 15, ignore_index=True)           # 30 stops: must shrink to fit
    big = o.route_tab_layout(long_table, 1, '')
    assert big['printed_pt'] < cfg.ROUTE_TAB_FONT_PT
    assert big['scale'] * (big['pt'] * o.LINE_HEIGHT * (1 + sum(big['row_lines']))) <= o.PAGE_H_PT
    assert all(w <= cfg.ROUTE_TAB_WRAP_CHARS.get(c, 99) for c, w in lay['chars'].items())


def test_every_tab_prints_letter_landscape(tmp_path, fake):
    families, routes, drivers, geocoded = fake
    images = o.build_route_images(routes, geocoded, drivers)
    p = tmp_path / 'r.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers), images=images)
    wb = load_workbook(p)
    for ws in wb.worksheets:
        ps = ws.page_setup
        assert int(ps.paperSize) == int(ws.PAPERSIZE_LETTER) and ps.orientation == 'landscape'
        if ws.title in ('D-1', 'D-2'):   # route tabs: fixed scale, so the front/back page break holds
            assert not ws.sheet_properties.pageSetUpPr.fitToPage and 10 <= int(ps.scale) <= 100
        else:                            # other tabs: one page wide, as many pages tall as needed
            assert ws.sheet_properties.pageSetUpPr.fitToPage and int(ps.fitToWidth) == 1 and int(ps.fitToHeight) == 0
    assert wb['D-1'].print_title_rows is None             # no repeated header: it pushed the map off the back


def test_main_tiles_down_warns_and_still_writes(tmp_path, fake, monkeypatch, capsys):
    monkeypatch.setattr(staticmap.StaticMap, 'get', lambda self, url, **kw: tiles_down(url, **kw))
    test_main_end_to_end(tmp_path, fake)
    out = capsys.readouterr().out
    assert 'WARNING: route pictures left out' in out and 'with route picture: 0' in out


def test_bikes_shown_in_summary_and_stop_list(tmp_path, fake):
    families, routes, drivers, _ = fake
    routes = routes.assign(bikes=[1 if c == 'T-1' else 0 for c in routes['code']])
    p = tmp_path / 'b.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers))
    assert list(pd.read_excel(p, sheet_name='Summary')['Bikes']) == [1, 0]
    d1 = pd.read_excel(p, sheet_name='D-1', skiprows=3)
    assert dict(zip(d1['Code'], d1['Bikes'])) == {'T-2': 0, 'T-1': 1}


def test_routes_file_without_bikes_still_works(fake):
    families, routes, drivers, _ = fake
    summary, per_driver, *_ = o.build_tables(families, routes.drop(columns='bikes', errors='ignore'), drivers)
    assert list(summary['Bikes']) == [0, 0]


def test_route_tab_hides_columns_and_moves_parent2_phone2_into_notes(tmp_path, fake):
    families, routes, drivers, _ = fake
    p = tmp_path / 'h.xlsx'
    o.write_workbook(p, *o.build_tables(families, routes, drivers))
    ws = load_workbook(p)['D-1']
    hidden = {o.STOP_COLUMNS[c - 1] for c in range(1, len(o.STOP_COLUMNS) + 1)
              if ws.column_dimensions[get_column_letter(c)].hidden}
    assert hidden == set(cfg.ROUTE_TAB_HIDDEN_COLUMNS)
    assert not load_workbook(p)['Summary'].column_dimensions['B'].hidden   # other tabs untouched


def test_driver_notes_lines():
    assert o.driver_notes('Door code 12', 'Ana Fake', '650-555-0101') == \
        'Door code 12\nParent 2: Ana Fake\nPhone 2: 650-555-0101'
    assert o.driver_notes(float('nan'), '', None) == ''
    assert o.driver_notes('', 'Ana Fake', '') == 'Parent 2: Ana Fake'
