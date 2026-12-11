"""Turns the solver's routes into what people use on delivery day.

- Excel workbook: Summary tab (one row per route, with Google Maps links), one tab per route
  (heading: route id, stops, bags, and Driver/Phone lines to write in on
  the night; then stops in order with names, phones, address, unit, bags, bag tags, notes, then a printable
  route picture labeled with stop number and code), Pickups tab, and a Not routed tab when any
  delivery family is missing from the routes.
- Bag tags check: a family whose number of tags differs from its bags is reported and its
  Bag tags cell is shaded. Families with no tags yet are only counted.
- Map (HTML) for checking: one color per driver, numbered stops, the church marked, each route
  drawn along real roads from OSRM. Popups show codes and stop numbers only. Credits OpenStreetMap.
- If the routes were solved on straight-line estimates, or OSRM can't draw the roads, the workbook
  and the map both say ESTIMATED. Without --allow-estimate an unreachable OSRM stops the run.

Usage: uv run python scripts/output_2026.py [workbook] [geocoded csv] [drivers file] [routes csv] [--allow-estimate]
"""
import math
import textwrap
import sys
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import folium
import pandas as pd
import qrcode
from openpyxl.drawing.image import Image as XlImage
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.utils.units import pixels_to_EMU
from openpyxl.worksheet.pagebreak import Break
from PIL import Image, ImageDraw, ImageFont
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.page import PageMargins

import config_2026 as cfg
import route_image
import routing
from distance_2026 import ALLOW_ESTIMATE_FLAG, split_flag
from drivers_2026 import DriverError, load_drivers
from load_2026 import LoadError, load_families, tag_list

COLORS = ['red', 'blue', 'green', 'purple', 'orange', 'darkred', 'cadetblue', 'darkgreen',
          'darkblue', 'pink', 'gray', 'black', 'lightred', 'beige', 'darkpurple', 'lightblue']
STOP_COLUMNS = ['Stop', 'Code', 'Parent 1', 'Parent 2', 'Phone 1', 'Phone 2', 'Street', 'Unit',
                'City', 'Zip', 'Bags', 'Bikes', 'Bag tags', 'Est. minutes after leaving', 'Notes']
HEADING_ROWS = 1   # route id + driver write-in line at the top of each route tab
CONTACT_PT = 18    # contact lines under the stop list
GRID = Border(*(Side(style='thin', color='808080'),) * 4)   # grid lines around stop-list cells (printed)
DEFAULT_PT = 11       # Excel's default font size; column widths are counted in its characters
LINE_HEIGHT = 1.35    # row height per line of text, in points per point of font size
QR_CAPTION_PX = 22    # QR caption text height (same as the map labels)
NOTES_WIDTH = 40      # widest a column gets in the other tabs (characters)
PAGE_W_PX = 10.5 * 96         # printable width, Letter landscape with 0.25 in side margins (96 px per inch)
PAGE_H_PT = 7.5 * 72 * 0.97   # printable height (0.5 in top/bottom margins) in points, with a little slack
PICTURE_GAP_PX = 30   # space between the QR codes and the route picture beside them
FLAG_FILL = PatternFill('solid', fgColor='F4CCCC')   # light red: bag tag count differs from bags
OSRM_NOTE = 'Drive times: OSRM road times (no traffic), plus {service} min at each door.'
ESTIMATE_NOTE = ('Drive times are ESTIMATED from straight-line distance (OSRM was not used). '
                 'Rerun solve_2026.py without --allow-estimate when OSRM is reachable.')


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
    """Address for Google Maps links: 'Street #Unit, City, CA Zip'. The '#' keeps a bare unit
    like '2' from reading as part of the house number; Google treats it as an apartment."""
    unit = str(r.get('unit', '') or '').strip()
    street = f'{r["street"]} #{unit}' if unit else r['street']
    return f'{street}, {r["city"]}, {cfg.STATE} {r["zip"]}'.strip()


def driver_notes(notes, parent2, phone2):
    """Notes plus Parent 2 and Phone 2 on their own lines (those columns are hidden in route tabs)."""
    notes, parent2, phone2 = ('' if pd.isna(v) else str(v).strip() for v in (notes, parent2, phone2))
    lines = [notes, f'Parent 2: {parent2}' if parent2 else '', f'Phone 2: {phone2}' if phone2 else '']
    return '\n'.join(l for l in lines if l)


def build_tables(families, routes, drivers):
    """Returns dict of DataFrames: summary, per-driver stop tables, pickups, not_routed; plus links."""
    fam = families.set_index('code')
    if 'bikes' not in routes.columns:   # routes file from before the bike rule
        routes = routes.assign(bikes=0)
    church = cfg.DEPOT['address']
    summary, per_driver, links_by_driver = [], {}, {}
    for _, d in drivers.iterrows():
        did = d['driver_id']
        r = routes[routes['driver_id'] == did].sort_values('stop')
        rows = []
        for _, s in r.iterrows():
            f = fam.loc[s['code']]
            rows.append([s['stop'], s['code'], f['parent1_name'], f['parent2_name'], f['phone1'], f['phone2'],
                         f['street'], f['unit'], f['city'], f['zip'], s['bags'], int(s['bikes']), f['bag_tags'], s['arrive_min'],
                         driver_notes(f['notes'], f['parent2_name'], f['phone2'])])
        per_driver[did] = pd.DataFrame(rows, columns=STOP_COLUMNS)
        links = maps_links([church] + [full_address(fam.loc[c]) for c in r['code']] + [church]) if len(r) else []
        links_by_driver[did] = links
        # Routes are made ahead and handed to drivers on the night: 'Route' is the id from the cars
        # list; Driver/Phone are blank to write in unless the list names someone.
        summary.append({'Route': did, 'Driver': d.get('name', ''), 'Phone': d.get('phone', ''),
                        'Vehicle': d.get('vehicle', ''), 'Stops': len(r), 'Bags': int(r['bags'].sum()),
                        'Bikes': int(r['bikes'].sum()),
                        'Car holds (bags)': int(d['capacity_bags']),
                        'Route minutes (est.)': int(r['arrive_min'].max() + cfg.SERVICE_MINUTES) if len(r) else 0})
    pickups = families[families['is_pickup']][['code', 'parent1_name', 'parent2_name', 'phone1', 'phone2',
                                               'num_kids', 'bag_tags', 'notes']]
    pickups.columns = ['Code', 'Parent 1', 'Parent 2', 'Phone 1', 'Phone 2', 'Kids', 'Bag tags', 'Notes']
    routed = set(routes['code'])
    not_routed = families[~families['is_pickup'] & ~families['code'].isin(routed)][['code', 'num_kids']]
    not_routed.columns = ['Code', 'Kids']
    return pd.DataFrame(summary), per_driver, pickups, not_routed, links_by_driver


def route_heading(row):
    """One line at the top of a route tab, for matching a driver to the route on the night. Stops, bags and
    minutes were dropped 2026-12-10: bags go out bundled and minutes ignore traffic."""
    return [f'Route {row["Route"]}     Driver: {row["Driver"] or "_" * 24}     Phone: {row["Phone"] or "_" * 16}']


def times_estimated(routes):
    """True if the solver used straight-line estimates (or the routes file predates time_source)."""
    return 'time_source' not in routes.columns or bool((routes['time_source'] != 'osrm').any())


def bag_tag_check(families, routes):
    """Returns (mismatches [(code, bags, tags)], untagged codes) for routed families.
    No tags yet is not a mismatch: tags get assigned late."""
    tags = dict(zip(families['code'], families['bag_tags']))
    mismatches, untagged = [], []
    for code, bags in zip(routes['code'], routes['bags']):
        n = len(tag_list(tags.get(code, '')))
        if n == 0:
            untagged.append(code)
        elif n != bags:
            mismatches.append((code, int(bags), n))
    return mismatches, untagged


def read_contact_line(path):
    """Non-blank lines of the contact file joined by line breaks, or '' if there is no file."""
    if not path or not Path(path).exists():
        return ''
    lines = [l.strip() for l in Path(path).read_text(encoding='utf-8-sig').splitlines()]
    return '\n'.join(l for l in lines if l)


def cell_text(v):
    return '' if v is None or (isinstance(v, float) and math.isnan(v)) else str(v)


def wrapped_lines(text, width):
    """Lines a cell needs when wrapped at about `width` characters (a little generous: Excel's letters are
    mostly narrower than the digit width columns are measured in)."""
    return sum(max(1, len(textwrap.wrap(l, max(1, width)))) for l in cell_text(text).split('\n'))


def contact_height(contact):
    return (contact.count('\n') + 1) * CONTACT_PT * 1.4


def route_tab_layout(table, n_links, contact):
    """Front page of a route tab (route/driver line, Maps link, stop list, contact lines) on one Letter
    landscape page with the biggest printed text. Tries stop-list sizes from ROUTE_TAB_FONT_PT down; long
    text wraps at ROUTE_TAB_WRAP_CHARS, so rows get taller instead of the page getting wider.
    Returns {pt, chars (column -> width in characters), row_lines, scale, printed_pt}."""
    visible = [c for c in STOP_COLUMNS if c not in cfg.ROUTE_TAB_HIDDEN_COLUMNS]
    best = None
    for pt in range(cfg.ROUTE_TAB_FONT_PT, 9, -1):
        chars = {}
        for c in visible:
            natural = max([len(c)] + [len(l) for v in table[c] for l in cell_text(v).split('\n')])
            chars[c] = min(natural, cfg.ROUTE_TAB_WRAP_CHARS.get(c, natural))
        width_px = sum(column_px((chars[c] + 2) * pt / DEFAULT_PT) for c in visible)
        row_lines = [max(wrapped_lines(r[c], chars[c]) for c in visible) for _, r in table.iterrows()]
        height_pt = ((pt + 2) * LINE_HEIGHT + 15 * (n_links + 1)          # route line, link(s), blank row
                     + pt * LINE_HEIGHT * (1 + sum(row_lines))            # header + stops
                     + (contact_height(contact) if contact else 0))
        scale = min(1, PAGE_W_PX / width_px, PAGE_H_PT / height_pt)
        if best is None or pt * scale > best['printed_pt'] + 0.05:
            best = dict(pt=pt, chars=chars, row_lines=row_lines, scale=scale, printed_pt=pt * scale)
    return best


def fit_box(size, max_w, max_h):
    """(w, h) scaled to fit inside max_w x max_h, keeping its shape."""
    w, h = size
    k = min(max_w / w, max_h / h)
    return int(w * k), int(h * k)


def write_workbook(path, summary, per_driver, pickups, not_routed, links_by_driver, note='',
                   images=None, flag_codes=(), contact=''):
    images = images or {}
    pictures = {}   # route tab -> (picture, row, left edge in px)
    scales = {}   # route tab -> print scale (route tabs set their own widths and scale)
    n_links = max((len(v) for v in links_by_driver.values()), default=0)
    with pd.ExcelWriter(path, engine='openpyxl') as xw:
        summary.to_excel(xw, sheet_name='Summary', index=False)
        ws = xw.sheets['Summary']
        base = len(summary.columns)
        for i in range(n_links):
            ws.cell(row=1, column=base + 1 + i, value=f'Google Maps {i + 1}' if n_links > 1 else 'Google Maps')
        for r, did in enumerate(summary['Route'], start=2):
            for i, url in enumerate(links_by_driver[did]):
                _link(ws.cell(row=r, column=base + 1 + i), url, 'Open route' + (f' part {i + 1}' if len(links_by_driver[did]) > 1 else ''))
        if note:
            ws.cell(row=len(summary) + 3, column=1, value=note).font = Font(bold='ESTIMATED' in note)
        heading = {row['Route']: route_heading(row) for _, row in summary.iterrows()}
        for did, table in per_driver.items():
            name = str(did)[:31]
            links = links_by_driver[did]
            table.to_excel(xw, sheet_name=name, index=False, startrow=HEADING_ROWS + len(links) + 1)
            ws = xw.sheets[name]
            lay = route_tab_layout(table, len(links), contact)
            pt = lay['pt']
            for i, text in enumerate(heading[did]):
                ws.cell(row=1 + i, column=1, value=text).font = Font(bold=True, size=pt + 2)
                ws.row_dimensions[1 + i].height = (pt + 2) * LINE_HEIGHT
            for i, url in enumerate(links):
                _link(ws.cell(row=HEADING_ROWS + 1 + i, column=1), url,
                      'Google Maps route' + (f' part {i + 1} of {len(links)}' if len(links) > 1 else ''))
            header_row = HEADING_ROWS + len(links) + 2          # Excel rows count from 1
            for name_ in cfg.ROUTE_TAB_HIDDEN_COLUMNS:   # kept in the file, just not shown or printed
                ws.column_dimensions[get_column_letter(STOP_COLUMNS.index(name_) + 1)].hidden = True
            for col_name, chars in lay['chars'].items():
                ws.column_dimensions[get_column_letter(STOP_COLUMNS.index(col_name) + 1)].width = \
                    (chars + 2) * pt / DEFAULT_PT
            for c in range(1, len(table.columns) + 1):
                cell = ws.cell(row=header_row, column=c)
                cell.font, cell.border = Font(bold=True, size=pt), GRID
                cell.alignment = Alignment(wrap_text=True, vertical='top')
            ws.row_dimensions[header_row].height = pt * LINE_HEIGHT
            for i, lines in enumerate(lay['row_lines']):   # long text wraps; the row grows to fit
                for c in range(1, len(table.columns) + 1):
                    cell = ws.cell(row=header_row + 1 + i, column=c)
                    cell.font, cell.border = Font(size=pt), GRID
                    cell.alignment = Alignment(wrap_text=True, vertical='top')
                ws.row_dimensions[header_row + 1 + i].height = pt * LINE_HEIGHT * lines
            tag_col = STOP_COLUMNS.index('Bag tags') + 1
            for i, code in enumerate(table['Code']):
                if code in flag_codes:
                    ws.cell(row=header_row + 1 + i, column=tag_col).fill = FLAG_FILL
            back_row = header_row + len(table) + 1    # back of the page: QR codes and map
            if contact:   # right under the last stop, across the whole table, centered
                ws.merge_cells(start_row=back_row, start_column=1, end_row=back_row, end_column=len(table.columns))
                c = ws.cell(row=back_row, column=1, value=contact)
                c.font = Font(bold=True, size=CONTACT_PT)
                c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
                ws.row_dimensions[back_row].height = contact_height(contact)
                back_row += 1
            ws.print_title_rows = f'{header_row}:{header_row}'   # if the list ever runs on, its header repeats
            scales[name] = lay['scale']
            if not len(table):
                continue
            ws.row_breaks.append(Break(id=back_row - 1))   # QR codes and map print on the back
            qr_w = qr_h = 0
            if links:
                qr_png = qr_block(links)
                ws.add_image(XlImage(BytesIO(qr_png)), f'A{back_row}')
                qr_w, qr_h = Image.open(BytesIO(qr_png)).size
            if did in images:   # beside the QR codes, as big as the back page allows; placed once widths are known
                pic = XlImage(BytesIO(images[did]))
                left = qr_w + PICTURE_GAP_PX if qr_w else 0
                pic.width, pic.height = fit_box(route_image.printed_size(images[did]),
                                                PAGE_W_PX / lay['scale'] - left - 10,
                                                PAGE_H_PT * 4 / 3 / lay['scale'] - 10)
                pictures[name] = (pic, back_row, left)
        pickups.to_excel(xw, sheet_name='Pickups', index=False)
        if len(not_routed):
            not_routed.to_excel(xw, sheet_name='Not routed', index=False)
        route_tabs = {str(did)[:31] for did in per_driver}
        for ws in xw.book.worksheets:
            if ws.title not in route_tabs:
                for col in ws.columns:
                    width = max((len(str(c.value or '')) for c in col
                                 if not str(c.value or '').startswith('http') and c.value != note), default=0)
                    ws.column_dimensions[col[0].column_letter].width = min(max(width + 2, 6), NOTES_WIDTH)
            if ws.title in pictures:   # exactly left_px from the left edge, not snapped to a column
                pic, row, left_px = pictures[ws.title]
                col, off = column_at(ws, left_px)
                pic.anchor = OneCellAnchor(_from=AnchorMarker(col=col - 1, colOff=pixels_to_EMU(off), row=row - 1),
                                           ext=XDRPositiveSize2D(pixels_to_EMU(pic.width), pixels_to_EMU(pic.height)))
                ws.add_image(pic)
            set_print_setup(ws, scale=scales.get(ws.title))


def qr_image(url):
    """QR code with every module the same whole number of pixels (sharp to scan), at least QR_CODE_PX wide.
    Low error correction keeps long Maps links (~700 characters) at a lower density."""
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L, border=4, box_size=1)   # 4 = standard quiet zone
    qr.add_data(url)
    qr.make(fit=True)
    modules = qr.modules_count + 2 * qr.border
    qr.box_size = math.ceil(cfg.QR_CODE_PX / modules)
    return qr.make_image(fill_color='black', back_color='white').convert('RGB')


QR_CAPTION = 'Scan with your phone camera to open the route in Google Maps'


def caption_lines(text, font, width):
    """Words of text wrapped to lines no wider than width pixels."""
    lines = []
    for word in text.split():
        if lines and font.getlength(lines[-1] + ' ' + word) <= width:
            lines[-1] += ' ' + word
        else:
            lines.append(word)
    return lines


def qr_caption_height(n_lines):
    return n_lines * (QR_CAPTION_PX + 6) + 12


def qr_block(links):
    """One PNG: a QR code per Google Maps link, side by side, with a caption above (wrapped to the codes'
    width, so the map beside it gets the room) and part labels below."""
    gap = 30
    font = ImageFont.load_default(size=QR_CAPTION_PX)
    parts = len(links) > 1
    codes = [qr_image(url) for url in links]
    size = max(c.width for c in codes)
    width = len(links) * size + (len(links) - 1) * gap
    lines = caption_lines(QR_CAPTION, font, width)
    width = max(width, math.ceil(max(font.getlength(l) for l in lines)))
    cap_h = qr_caption_height(len(lines))
    label_h = qr_caption_height(1) if parts else 0
    img = Image.new('RGB', (width, cap_h + size + label_h), 'white')
    draw = ImageDraw.Draw(img)
    draw.multiline_text((0, 4), '\n'.join(lines), fill='black', font=font, spacing=6)
    for i, code in enumerate(codes):
        x = i * (size + gap)
        img.paste(code, (x, cap_h))
        if parts:
            draw.text((x, cap_h + size + 6), f'Part {i + 1} of {len(links)}', fill='black', font=font)
    out = BytesIO()
    img.save(out, format='PNG')
    return out.getvalue()


def column_px(width):
    """Excel column width (characters of the default font) in screen pixels."""
    return int(width * 7 + 5)


def column_at(ws, px):
    """(1-based column holding the point px from the sheet's left edge, px offset inside that column).
    Hidden columns take no space."""
    col, left = 1, 0
    while True:
        dim = ws.column_dimensions[get_column_letter(col)]
        w = 0 if dim.hidden else column_px(dim.width or 8.43)
        if left + w > px:
            return col, px - left
        left += w
        col += 1


def set_print_setup(ws, scale=None):
    """US Letter, landscape, narrow margins. Other tabs: all columns on one page width, as many pages tall as
    needed. Route tabs: a fixed scale worked out by route_tab_layout, because Excel ignores manual page
    breaks (front/back) when 'fit to page' is on."""
    ws.page_setup.paperSize = ws.PAPERSIZE_LETTER
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    if scale is None:
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0   # 0 = no limit on pages tall
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    else:
        ws.page_setup.scale = max(10, int(scale * 100))   # Excel takes whole percents, 10-400
        ws.sheet_properties.pageSetUpPr.fitToPage = False
    ws.page_margins = PageMargins(left=0.25, right=0.25, top=0.5, bottom=0.5, header=0.3, footer=0.3)
    ws.print_options.horizontalCentered = True


def _link(cell, url, text):
    cell.value = text
    cell.hyperlink = url
    cell.font = Font(color='0563C1', underline='single')


def driver_stops(routes, geo, did):
    """[(lat, long, stop, code), ...] in driving order. geo: geocoded indexed by code."""
    r = routes[routes['driver_id'] == did].sort_values('stop')
    return [(float(geo.at[c, 'lat']), float(geo.at[c, 'long']), stop, c) for stop, c in zip(r['stop'], r['code'])]


def driver_line(stops, allow_estimate=False, path_fn=None):
    """Road path church -> stops -> church, and whether it fell back to straight lines
    (only with allow_estimate, when OSRM can't be reached)."""
    church = (cfg.DEPOT['lat'], cfg.DEPOT['long'])
    points = [church] + [(lat, lon) for lat, lon, _, _ in stops] + [church]
    try:
        return (path_fn or routing.route_path)(points), False
    except routing.RoutingUnavailable:
        if not allow_estimate:
            raise
        return [list(p) for p in points], True


def build_route_images(routes, geocoded, drivers, allow_estimate=False, path_fn=None, tile_get=None):
    """{driver_id: PNG bytes} for drivers with stops; same colors as the check map."""
    geo = geocoded.set_index('code')
    images = {}
    for k, did in enumerate(drivers['driver_id']):
        stops = driver_stops(routes, geo, did)
        if stops:
            line, _ = driver_line(stops, allow_estimate, path_fn)
            images[did] = route_image.route_image(line, [(lat, lon, f'{n} {c}') for lat, lon, n, c in stops],
                                                  COLORS[k % len(COLORS)], tile_get=tile_get)
    return images


def build_map(path, routes, geocoded, drivers, allow_estimate=False, path_fn=None):
    """Writes the check map. Returns True if any route had to be drawn as straight lines."""
    geo = geocoded.set_index('code')
    straight = False
    # Tile source and credit live in config_2026 (see the note there on why not OSM or CARTO).
    m = folium.Map(location=[cfg.DEPOT['lat'], cfg.DEPOT['long']], zoom_start=13,
                   tiles=cfg.MAP_TILES_URL, attr=cfg.MAP_TILES_ATTRIBUTION)
    folium.Marker([cfg.DEPOT['lat'], cfg.DEPOT['long']], tooltip='Church (start and end)',
                  icon=folium.Icon(color='black', icon='home')).add_to(m)
    for k, did in enumerate(drivers['driver_id']):
        color = COLORS[k % len(COLORS)]
        stops = driver_stops(routes, geo, did)
        for lat, lon, n, code in stops:
            folium.CircleMarker([lat, lon], radius=7, color=color, fill=True, fill_opacity=0.9,
                                tooltip=f'{did} stop {n}: {code}').add_to(m)
        if not stops:
            continue
        line, fell_back = driver_line(stops, allow_estimate, path_fn)
        straight = straight or fell_back
        folium.PolyLine(line, color=color, weight=3, opacity=0.7, tooltip=did).add_to(m)
    if straight or times_estimated(routes):
        m.get_root().html.add_child(folium.Element(
            '<div style="position:fixed;top:10px;left:50px;z-index:1000;background:#fff3cd;'
            'border:1px solid #b58900;padding:6px 10px;font:bold 14px sans-serif">'
            'ESTIMATED: times from straight-line distance'
            + (', routes drawn as straight lines' if straight else '') + '</div>'))
    m.save(path)
    return straight


def save_pictures(folder, images):
    """Writes {route: PNG bytes} as <route>.png, replacing the folder's old pictures."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob('*.png'):
        old.unlink()
    for did, png in images.items():
        (folder / f'{did}.png').write_bytes(png)


def main(argv=None, out_workbook=cfg.OUTPUT_WORKBOOK, out_map=cfg.OUTPUT_MAP, out_pictures=None,
         contact_file=cfg.CONTACT_LINE_FILE):
    """out_pictures: folder to also save each route picture as <route>.png (the web page shows them).
    contact_file: text file holding the contact line for route tabs (None = no line)."""
    argv, allow_estimate = split_flag(sys.argv[1:] if argv is None else argv)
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
    estimated = times_estimated(routes)
    note = ESTIMATE_NOTE if estimated else OSRM_NOTE.format(service=cfg.SERVICE_MINUTES)
    mismatches, untagged = bag_tag_check(families, routes)
    try:
        images = build_route_images(routes, geocoded, drivers, allow_estimate)
    except routing.RoutingUnavailable as e:
        sys.exit(f'STOP: route pictures not drawn: {e}. Try again later, or rerun with {ALLOW_ESTIMATE_FLAG}.')
    except (RuntimeError, OSError) as e:   # staticmap could not download map tiles
        images = {}
        print(f'WARNING: route pictures left out of the driver tabs (map tiles failed: {e})')
    write_workbook(out_workbook, summary, per_driver, pickups, not_routed, links, note,
                   images=images, flag_codes={c for c, _, _ in mismatches},
                   contact=read_contact_line(contact_file))
    if out_pictures:
        save_pictures(out_pictures, images)
    try:
        straight = build_map(out_map, routes, geocoded, drivers, allow_estimate)
    except routing.RoutingUnavailable as e:
        sys.exit(f'STOP: map not drawn: {e}. Try again later, or rerun with {ALLOW_ESTIMATE_FLAG} '
                 'to draw straight lines. The workbook was written.')
    split = [d for d, l in links.items() if len(l) > 1]
    print(f'driver tabs: {len(per_driver)}  with route picture: {len(images)}  pickups: {len(pickups)}  '
          f'not routed: {len(not_routed)}')
    print(f'bag tags: {len(routes) - len(untagged)} of {len(routes)} routed families tagged')
    if mismatches:
        print('BAG TAGS DIFFER FROM BAGS (shaded in driver tabs): '
              + ', '.join(f'{c} ({b} bags, {n} tags)' for c, b, n in mismatches))
    print(f'routes split into more than one Maps link: {", ".join(split) if split else "none"}')
    if estimated:
        print('TIMES ARE ESTIMATED (straight line): labeled in the workbook and on the map')
    if straight:
        print('OSRM unreachable: map routes drawn as straight lines (labeled)')
    print(f'wrote {out_workbook} and {out_map}')


if __name__ == '__main__':
    main()
