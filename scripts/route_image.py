"""Route overview picture for one driver, for the printed driver tab.

Draws the road path (church -> stops -> church) on Esri street tiles with staticmap, then labels
each stop '<stop number> <code>' with Pillow. No names or addresses go on the picture.
Returns PNG bytes, so nothing is written to disk.

Tiles are downloaded by staticmap; if they can't be, staticmap raises RuntimeError and the
caller decides what to do. Tests replace the tile download (tile_get) so they stay offline.
"""
from io import BytesIO

from PIL import ImageDraw, ImageFont
from staticmap import CircleMarker, Line, StaticMap
from staticmap.staticmap import _lat_to_y, _lon_to_x

import config_2026 as cfg

# The check map uses folium color names; two of them aren't names Pillow knows.
PIL_COLORS = {'lightred': '#ff8e7f', 'darkpurple': '#5b396b'}
PADDING_PX = 50
FONT_PX = 14


def route_image(line, stops, color, size=cfg.ROUTE_IMAGE_PX, tile_get=None):
    """line: [[lat, long], ...] road path, church to church.
    stops: [(lat, long, label), ...] in driving order, label like '3 E-4'.
    Returns PNG bytes."""
    color = PIL_COLORS.get(color, color)
    width, height = size
    m = StaticMap(width, height, padding_x=PADDING_PX, padding_y=PADDING_PX, url_template=cfg.MAP_TILES_URL,
                  tile_request_timeout=cfg.OSRM_TIMEOUT_S, headers={'User-Agent': cfg.OSRM_USER_AGENT})
    if tile_get:
        m.get = tile_get
    depot = (cfg.DEPOT['long'], cfg.DEPOT['lat'])   # staticmap wants (long, lat)
    m.add_line(Line([(lon, lat) for lat, lon in line], color, 4))
    m.add_marker(CircleMarker(depot, 'black', 16))
    for lat, lon, _ in stops:
        m.add_marker(CircleMarker((lon, lat), 'white', 18))   # white ring so dots stand out from the line
        m.add_marker(CircleMarker((lon, lat), color, 13))
    img = m.render()   # picks the zoom that fits everything

    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=FONT_PX)

    def to_px(lon, lat):
        return m._x_to_px(_lon_to_x(lon, m.zoom)), m._y_to_px(_lat_to_y(lat, m.zoom))

    _label(draw, *to_px(*depot), 'Church', font, 'black', width)
    for lat, lon, label in stops:
        _label(draw, *to_px(lon, lat), label, font, color, width)
    _credit(draw, cfg.ROUTE_IMAGE_CREDIT, width, height)

    buf = BytesIO()
    img.save(buf, 'PNG')
    return buf.getvalue()


def _label(draw, x, y, text, font, outline, width):
    """White box with the text, right of the dot (left of it near the right edge)."""
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    w, h = right - left, bottom - top
    tx = x + 11 if x + 11 + w + 6 < width else x - 11 - w - 6
    ty = y - h // 2 - 3
    draw.rectangle([tx, ty, tx + w + 6, ty + h + 6], fill='white', outline=outline, width=2)
    draw.text((tx + 3 - left, ty + 3 - top), text, fill='black', font=font)


def _credit(draw, text, width, height):
    font = ImageFont.load_default(size=11)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    x, y = width - (right - left) - 6, height - (bottom - top) - 6
    draw.rectangle([x - 3, y - 3, width, height], fill='white')
    draw.text((x - left, y - top), text, fill='#333333', font=font)
