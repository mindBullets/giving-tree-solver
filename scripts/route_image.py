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

Labels (boundary labeling, like small states listed beside a map of the East Coast):
place_labels() keeps a label beside its dot when that spot is clear of other labels, dots, the
route and the credit. Otherwise, a stop with another stop close by (a cluster) gets its label in a
column; a stop on its own moves its label a short way out with a leader line. The column sits at the left or right edge, stacked top to bottom, each with a straight leader line to its dot. Leader lines are uncrossed by swapping column slots.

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
LABEL_STEP_PX = 20     # column positions tried this far apart, up and down from the dots' middle
CLUSTER_PX = 40        # stops closer than this count as a cluster (their labels go in the column)
SHORT_MOVES = 3        # rings tried farther out when only the route is in the way
COLUMN_GAP_PX = 6      # between stacked column labels, and from the picture edge
LINE_SAMPLE_PX = 3     # route line is checked every this many printed pixels


def display_size(long_side, landscape, max_height=cfg.ROUTE_IMAGE_MAX_HEIGHT_PX):
    """Printed size (width, height) in pixels: 4:3, following the route's long side, never taller than
    max_height (so the picture fits beside the QR codes on page 1)."""
    if landscape:
        long_side = min(long_side, max_height * 4 // 3)
        return long_side, long_side * 3 // 4
    long_side = min(long_side, max_height)
    return long_side * 3 // 4, long_side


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


def place_labels(anchors, sizes, dots, width, height, gap, step, line=None, line_pad=0, blocked=(),
                 col_gap=COLUMN_GAP_PX, cluster_px=CLUSTER_PX):
    """anchors: [(x, y)] dot centers; sizes: [(w, h)] label boxes; dots: [(x, y, radius)] to keep clear;
    line: (xs, ys) route samples from sample_line, kept clear by line_pad pixels;
    blocked: [(x0, y0, x1, y1)] other boxes to keep clear (the map credit).
    1. Beside the dot: each label, in order, tries 8 spots around its dot (right first) and keeps
       the first that is inside the picture and covers no label, dot, route or blocked box.
    2. No clear spot and another stop within cluster_px: the label goes to the column (step 4).
    3. No clear spot, stop on its own: the same 8 directions a little farther out (SHORT_MOVES
       rings, 2 * step apart), else the beside spot covering the least.
    4. Column: cluster labels go in a column at the left or right edge, all the same
       width, stacked top to bottom. The side and height covering the least (labels/dots first,
       then route, then total leader length) win.
    Returns [(box (x0, y0, x1, y1), moved)], moved = away from its dot (needs a leader line)."""
    xs, ys = line if line is not None else (np.array([]), np.array([]))
    keep_clear = [(x - r, y - r, x + r, y + r) for x, y, r in dots] + list(blocked)

    def cost(box, placed):
        hits = int(((xs >= box[0] - line_pad) & (xs <= box[2] + line_pad)
                    & (ys >= box[1] - line_pad) & (ys <= box[3] + line_pad)).sum())
        return sum(_overlap(box, o) for o in placed + keep_clear), hits

    def spots(x, y, w, h, d):
        k = d * 0.7   # diagonals
        for bx, by in [(x + d, y - h / 2), (x - d - w, y - h / 2), (x - w / 2, y - d - h), (x - w / 2, y + d),
                       (x + k, y - k - h), (x - k - w, y - k - h), (x + k, y + k), (x - k - w, y + k)]:
            box = (round(bx), round(by), round(bx) + w, round(by) + h)
            if box[0] >= 0 and box[1] >= 0 and box[2] <= width and box[3] <= height:
                yield box, cost(box, placed)

    result, placed, crowded = [None] * len(anchors), [], []
    for i, ((x, y), (w, h)) in enumerate(zip(anchors, sizes)):
        beside = sorted(spots(x, y, w, h, gap), key=lambda s: s[1])   # stable: keeps right-first order on ties
        if beside and beside[0][1] == (0, 0):
            result[i] = (beside[0][0], False)
            placed.append(beside[0][0])
            continue
        if any(np.hypot(x - ax, y - ay) < cluster_px for j, (ax, ay) in enumerate(anchors) if j != i):
            crowded.append(i)                 # part of a cluster: column
            continue
        if not beside:                        # can't fit inside the picture: clamp beside the dot
            bx, by = min(max(x + gap, 0), width - w), min(max(y - h / 2, 0), height - h)
            beside = [((round(bx), round(by), round(bx) + w, round(by) + h), None)]
        choice = (beside[0][0], False)        # on its own: try a little farther out
        for ring in range(1, SHORT_MOVES + 1):
            free = [box for box, c in spots(x, y, w, h, gap + ring * 2 * step) if c == (0, 0)]
            if free:
                choice = (free[0], True)
                break
        result[i] = choice
        placed.append(choice[0])
    if not crowded:
        return result

    col_w = max(sizes[i][0] for i in crowded)
    slot_h = max(sizes[i][1] for i in crowded)
    col_h = len(crowded) * slot_h + (len(crowded) - 1) * col_gap
    middle = sum(anchors[i][1] for i in crowded) / len(crowded)
    best = None
    for x0 in (col_gap, width - col_gap - col_w):                  # left edge, right edge
        for shift in sorted(range(-height, height + 1, step), key=abs):
            top = round(middle - col_h / 2 + shift)
            if top < 0 or top + col_h > height:
                continue
            slots = [(x0, top + j * (slot_h + col_gap), x0 + col_w, top + j * (slot_h + col_gap) + slot_h)
                     for j in range(len(crowded))]
            order = uncross([anchors[i] for i in crowded], slots)
            costs = [cost(slots[j], placed) for j in order]
            leader = sum(np.hypot(*np.subtract(anchors[i], _nearest(anchors[i], slots[j])))
                         for i, j in zip(crowded, order))
            total = (sum(c[0] for c in costs), sum(c[1] for c in costs), leader)
            if best is None or total < best[0]:
                best = (total, slots, order)
    if best is None:   # column taller than the picture: fall back to beside the dot, clamped inside
        for i in crowded:
            (x, y), (w, h) = anchors[i], sizes[i]
            bx, by = min(max(x + gap, 0), width - w), min(max(y - h / 2, 0), height - h)
            result[i] = ((round(bx), round(by), round(bx) + w, round(by) + h), False)
        return result
    _, slots, order = best
    for i, j in zip(crowded, order):
        result[i] = (slots[j], True)
    return result


def uncross(dots, slots):
    """Assigns column slots to dots so no two leader lines cross. Starts in top-to-bottom order,
    then swaps any crossing pair; each swap makes the lines shorter in total, so it always ends.
    Returns slot index per dot."""
    order = sorted(range(len(dots)), key=lambda i: dots[i][1])
    order = [order.index(i) for i in range(len(dots))]   # dot i -> its rank top to bottom
    for _ in range(len(dots) ** 3 + 1):
        swapped = False
        for a in range(len(dots)):
            for b in range(a + 1, len(dots)):
                if _crosses(dots[a], _nearest(dots[a], slots[order[a]]), dots[b], _nearest(dots[b], slots[order[b]])):
                    order[a], order[b] = order[b], order[a]
                    swapped = True
        if not swapped:
            break
    return order


def _nearest(point, box):
    """Nearest point on a box to a point: where the leader line meets the label."""
    return min(max(point[0], box[0]), box[2]), min(max(point[1], box[1]), box[3])


def _crosses(p1, p2, q1, q2):
    """True if segment p1-p2 crosses segment q1-q2 (touching at an end doesn't count)."""
    def side(a, b, c):
        return np.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
    return (side(p1, p2, q1) * side(p1, p2, q2) < 0) and (side(q1, q2, p1) * side(q1, q2, p2) < 0)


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
                         blocked=blocked, col_gap=px(COLUMN_GAP_PX),
                         cluster_px=px(CLUSTER_PX))
    for ((x, y), _, _), (box, moved) in zip(points, boxes):   # leader lines first, so boxes sit on top
        if moved:
            end = _nearest((x, y), box)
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
