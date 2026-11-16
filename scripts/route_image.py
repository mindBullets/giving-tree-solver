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

Tiles are downloaded by staticmap; if they can't be, staticmap raises RuntimeError and the
caller decides what to do. Tests replace the tile download (tile_get) so they stay offline.
"""
from io import BytesIO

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

    _label(draw, *to_px(*depot), 'Church', font, 'black', px)
    for lat, lon, label in stops:
        _label(draw, *to_px(lat, lon), label, font, color, px)
    _credit(draw, cfg.ROUTE_IMAGE_CREDIT, width, height, px)

    buf = BytesIO()
    img.save(buf, 'PNG')
    return buf.getvalue()


def printed_size(png):
    """Printed (width, height) for a picture made by route_image."""
    w, h = Image.open(BytesIO(png)).size
    return display_size(cfg.ROUTE_IMAGE_LONG_PX, landscape=w >= h)


def _label(draw, x, y, text, font, outline, px):
    """White box with bold black text, right of the dot (left of it near the right edge),
    kept inside the picture top and bottom."""
    width, height = draw.im.size
    stroke, pad, gap = px(0.6), px(4), px(LABEL_GAP_PX)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font, stroke_width=stroke)
    w, h = right - left + 2 * pad, bottom - top + 2 * pad
    bx = x + gap if x + gap + w < width else x - gap - w
    by = min(max(y - h // 2, 0), height - h)
    draw.rectangle([bx, by, bx + w, by + h], fill='white', outline=outline, width=px(3))
    draw.text((bx + pad - left, by + pad - top), text, fill='black', font=font,
              stroke_width=stroke, stroke_fill='black')   # stroke thickens the default font for night reading


def _credit(draw, text, width, height, px):
    font = ImageFont.load_default(size=px(11))
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    x, y = width - (right - left) - px(6), height - (bottom - top) - px(6)
    draw.rectangle([x - px(3), y - px(3), width, height], fill='white')
    draw.text((x - left, y - top), text, fill='#333333', font=font)
