"""Route overview picture for one driver, for the printed driver tab.

Draws the road path (church -> stops -> church) on Esri street tiles with staticmap, then labels
each stop '<stop number> <code>' with Pillow. No names or addresses go on the picture.
Returns PNG bytes, so nothing is written to disk.

Filling the frame: map tiles only come in zoom steps that double the scale, so letting staticmap
pick the zoom can leave the route using half the picture. Instead frame() picks the closest zoom
and makes the picture just big enough (up to ROUTE_IMAGE_MAX_SCALE times the printed size) to hold
the route plus a small margin. The workbook then shows it at the printed size, so the route fills
the frame and prints sharper. The picture is 4:3, portrait or landscape following the route's
long side. Labels, dots and line are scaled with the picture so they print at a fixed size.

Labels: place_labels() puts each label beside its dot if there's room; when stops are bunched or
the route is in the way it moves the label farther out to a free spot and draws a leader line from
the dot to the label. Labels never cover each other or a dot, and cover the route only when no
spot within reach is clear of it.

Tiles are downloaded by staticmap; if they can't be, staticmap raises RuntimeError and the
caller decides what to do. Tests replace the tile download (tile_get) so they stay offline.
"""
from io import BytesIO

import numpy as np

from PIL import Image, ImageDraw, ImageFont
from staticmap import CircleMarker, Line, StaticMap
from staticmap.staticmap import _lat_to_y, _lon_to_x, _x_to_lon, _y_to_lat

import config_2026 as cfg

# The check map uses folium color names; two of them aren't names Pillow knows.
PIL_COLORS = {'lightred': '#ff8e7f', 'darkpurple': '#5b396b'}
TILE_PX = 256
MAX_ZOOM = 18

# Sizes below are in printed pixels (the size the picture is shown at), not picture pixels.
LINE_PX = 5
STOP_DOT_PX = 16       # colored dot, inside a white ring
STOP_RING_PX = 22
DEPOT_DOT_PX = 20
LABEL_GAP_PX = 14      # from dot center to label box
LABEL_STEP_PX = 40     # each ring farther out when the spot beside the dot is taken
LABEL_RINGS = 6        # beside the dot, then 5 rings farther out
LINE_SAMPLE_PX = 3     # route line is checked every this many printed pixels


def display_size(long_side, landscape):
    """Printed size (width, height) in pixels: 4:3, following the route's long side."""
    short = long_side * 3 // 4
    return (long_side, short) if landscape else (short, long_side)


def frame(points, long_side=cfg.ROUTE_IMAGE_LONG_PX, margin=cfg.ROUTE_IMAGE_MARGIN_PX,
          max_scale=cfg.ROUTE_IMAGE_MAX_SCALE):
    """points: [(lat, long), ...] everything that must show.
    Returns (zoom, (center_long, center_lat), picture size (w, h), scale, printed size (w, h)).
    scale = picture pixels per printed pixel; the route fills the printed size minus margin."""
    lons, lats = [p[1] for p in points], [p[0] for p in points]

    def extent(zoom):   # route width and height in picture pixels at this zoom
        return ((_lon_to_x(max(lons), zoom) - _lon_to_x(min(lons), zoom)) * TILE_PX,
                (_lat_to_y(min(lats), zoom) - _lat_to_y(max(lats), zoom)) * TILE_PX)

    w0, h0 = extent(0)
    shown = display_size(long_side, landscape=w0 >= h0)
    room = (shown[0] - 2 * margin, shown[1] - 2 * margin)
    for zoom in range(MAX_ZOOM, -1, -1):   # closest zoom whose picture stays within max_scale
        w, h = extent(zoom)
        need = max(w / room[0], h / room[1])
        if need <= max_scale:
            break
    scale = max(need, 1.0)
    center = (_x_to_lon((_lon_to_x(min(lons), zoom) + _lon_to_x(max(lons), zoom)) / 2, zoom),
              _y_to_lat((_lat_to_y(min(lats), zoom) + _lat_to_y(max(lats), zoom)) / 2, zoom))
    size = (round(shown[0] * scale), round(shown[1] * scale))
    return zoom, center, size, scale, shown


def route_image(line, stops, color, tile_get=None):
    """line: [[lat, long], ...] road path, church to church.
    stops: [(lat, long, label), ...] in driving order, label like '3 E-4'.
    Returns PNG bytes; show it at printed_size(png)."""
    color = PIL_COLORS.get(color, color)
    depot = (cfg.DEPOT['lat'], cfg.DEPOT['long'])
    zoom, center, (width, height), scale, _ = frame([tuple(p) for p in line] + [s[:2] for s in stops] + [depot])

    def px(n):
        return max(1, round(n * scale))

    m = StaticMap(width, height, url_template=cfg.MAP_TILES_URL,
                  tile_request_timeout=cfg.OSRM_TIMEOUT_S, headers={'User-Agent': cfg.OSRM_USER_AGENT})
    if tile_get:
        m.get = tile_get
    m.add_line(Line([(lon, lat) for lat, lon in line], color, px(LINE_PX)))   # staticmap wants (long, lat)
    m.add_marker(CircleMarker((depot[1], depot[0]), 'black', px(DEPOT_DOT_PX)))
    for lat, lon, _ in stops:
        m.add_marker(CircleMarker((lon, lat), 'white', px(STOP_RING_PX)))   # white ring so dots stand out from the line
        m.add_marker(CircleMarker((lon, lat), color, px(STOP_DOT_PX)))
    img = m.render(zoom=zoom, center=center)

    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=px(cfg.ROUTE_IMAGE_LABEL_PX))

    def to_px(lat, lon):
        return m._x_to_px(_lon_to_x(lon, zoom)), m._y_to_px(_lat_to_y(lat, zoom))

    points = [(to_px(*depot), 'Church', 'black')] + [(to_px(lat, lon), label, color) for lat, lon, label in stops]
    route_px = sample_line([to_px(lat, lon) for lat, lon in line], px(LINE_SAMPLE_PX))
    credit_box = _credit(draw, cfg.ROUTE_IMAGE_CREDIT, width, height, px)   # drawn first so labels can avoid it
    _draw_labels(draw, points, font, px, route_px, px(LINE_PX), blocked=[credit_box])

    buf = BytesIO()
    img.save(buf, 'PNG')
    return buf.getvalue()


def printed_size(png):
    """Printed (width, height) for a picture made by route_image."""
    w, h = Image.open(BytesIO(png)).size
    return display_size(cfg.ROUTE_IMAGE_LONG_PX, landscape=w >= h)


def sample_line(points, every):
    """Points along a polyline about `every` pixels apart, as numpy arrays (xs, ys)."""
    xs, ys = [], []
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        n = max(1, int(np.hypot(x1 - x0, y1 - y0) // every))
        t = np.arange(n) / n
        xs.append(x0 + (x1 - x0) * t)
        ys.append(y0 + (y1 - y0) * t)
    if points:
        xs.append(np.array([points[-1][0]], float))
        ys.append(np.array([points[-1][1]], float))
    return (np.concatenate(xs), np.concatenate(ys)) if xs else (np.array([]), np.array([]))


def place_labels(anchors, sizes, dots, width, height, gap, step, rings=LABEL_RINGS, line=None, line_pad=0,
                 blocked=()):
    """Greedy label placement: each label, in order, takes the first free spot around its anchor,
    trying beside it first and then rings farther out.
    anchors: [(x, y)] dot centers; sizes: [(w, h)] label boxes; dots: [(x, y, radius)] to keep clear;
    line: (xs, ys) route samples from sample_line, kept clear by line_pad pixels;
    blocked: [(x0, y0, x1, y1)] other boxes to keep clear (the map credit).
    A spot is free when it's inside the picture and covers no placed label, no dot and no route.
    If none is free, the best spot is the one covering the least label/dot area, then the least
    route: labels may cover the route as a last resort, never each other.
    Returns [(box (x0, y0, x1, y1), moved)], moved = placed away from its dot (needs a leader line)."""
    placed, result = [], []
    xs, ys = line if line is not None else (np.array([]), np.array([]))
    dot_boxes = [(x - r, y - r, x + r, y + r) for x, y, r in dots] + list(blocked)
    for (x, y), (w, h) in zip(anchors, sizes):
        best = None
        for ring in range(rings):
            d = gap + ring * step
            k = d * 0.7   # diagonals
            for bx, by in [(x + d, y - h / 2), (x - d - w, y - h / 2), (x - w / 2, y - d - h), (x - w / 2, y + d),
                           (x + k, y - k - h), (x - k - w, y - k - h), (x + k, y + k), (x - k - w, y + k)]:
                box = (round(bx), round(by), round(bx) + w, round(by) + h)
                if box[0] < 0 or box[1] < 0 or box[2] > width or box[3] > height:
                    continue
                hits = int(((xs >= box[0] - line_pad) & (xs <= box[2] + line_pad)
                            & (ys >= box[1] - line_pad) & (ys <= box[3] + line_pad)).sum())
                cost = (sum(_overlap(box, o) for o in placed + dot_boxes), hits)
                if best is None or cost < best[0]:
                    best = (cost, box, ring > 0)
                if cost == (0, 0):
                    break
            if best and best[0] == (0, 0):
                break
        if best is None:   # nothing fits inside the picture: clamp the spot beside the dot
            bx, by = min(max(x + gap, 0), width - w), min(max(y - h / 2, 0), height - h)
            best = ((0, 0), (round(bx), round(by), round(bx) + w, round(by) + h), False)
        placed.append(best[1])
        result.append((best[1], best[2]))
    return result


def _overlap(a, b):
    """Area two boxes share."""
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def _draw_labels(draw, points, font, px, line=None, line_pad=0, blocked=()):
    """points: [((x, y), text, outline color)]. White box with bold black text per point,
    with a leader line when the label had to move away from its dot."""
    width, height = draw.im.size
    stroke, pad = px(0.6), px(4)
    texts = []
    for _, text, _ in points:
        left, top, right, bottom = draw.textbbox((0, 0), text, font=font, stroke_width=stroke)
        texts.append((left, top, right - left + 2 * pad, bottom - top + 2 * pad))
    dots = [(x, y, px(STOP_RING_PX) / 2) for (x, y), _, _ in points]
    boxes = place_labels([p[0] for p in points], [(w, h) for _, _, w, h in texts], dots,
                         width, height, px(LABEL_GAP_PX), px(LABEL_STEP_PX), line=line, line_pad=line_pad,
                         blocked=blocked)
    for ((x, y), _, _), (box, moved) in zip(points, boxes):   # leader lines first, so boxes sit on top
        if moved:
            end = (min(max(x, box[0]), box[2]), min(max(y, box[1]), box[3]))   # nearest point on the box
            draw.line([(x, y), end], fill='white', width=px(6))
            draw.line([(x, y), end], fill='#222222', width=px(2))
    for (_, text, outline), (box, _), (left, top, _, _) in zip(points, boxes, texts):
        draw.rectangle(box, fill='white', outline=outline, width=px(3))
        draw.text((box[0] + pad - left, box[1] + pad - top), text, fill='black', font=font,
                  stroke_width=stroke, stroke_fill='black')   # stroke thickens the default font for night reading


def _credit(draw, text, width, height, px):
    """Map credit, bottom right. Returns its box."""
    font = ImageFont.load_default(size=px(11))
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    x, y = width - (right - left) - px(6), height - (bottom - top) - px(6)
    draw.rectangle([x - px(3), y - px(3), width, height], fill='white')
    draw.text((x - left, y - top), text, fill='#333333', font=font)
    return (x - px(3), y - px(3), width, height)
