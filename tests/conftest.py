"""Shared test setup: no test ever calls the real OSRM server, downloads map tiles, or writes to data/.

fake_osrm stands in for the server. It reads the coordinates out of the URL and answers in
OSRM's JSON shape: table -> durations from straight-line distance, route -> a path through the
points with one extra midpoint per leg (so tests can tell a road path from a straight line).
"""
from io import BytesIO
from urllib.parse import urlsplit

import pytest
import staticmap
from PIL import Image

import config_2026 as cfg
import routing
from geo import haversine_miles


def points_in(url):
    """'.../driving/lon,lat;lon,lat?...' -> [(lat, lon), ...]"""
    coords = urlsplit(url).path.rsplit('/', 1)[1]
    return [(float(lat), float(lon)) for lon, lat in (c.split(',') for c in coords.split(';'))]


def fake_osrm(url, timeout):
    pts = points_in(url)
    if '/nearest/' in url:   # pretend the road is 0.001 deg north of the point
        lat, lon = pts[0]
        return {'code': 'Ok', 'waypoints': [{'location': [lon, lat + 0.001]}]}
    if '/table/' in url:
        return {'code': 'Ok', 'durations': [[haversine_miles(*a, *b) / 25 * 3600 for b in pts] for a in pts]}
    line = []
    for a, b in zip(pts, pts[1:]):
        line += [[a[1], a[0]], [(a[1] + b[1]) / 2, (a[0] + b[0]) / 2]]
    line.append([pts[-1][1], pts[-1][0]])
    return {'code': 'Ok', 'routes': [{'geometry': {'type': 'LineString', 'coordinates': line}}]}


def fake_tile(url, **kwargs):
    """Stands in for staticmap's tile download: a plain light-gray 256 px tile."""
    buf = BytesIO()
    Image.new('RGB', (256, 256), '#e8e8e8').save(buf, 'PNG')
    return 200, buf.getvalue()


def tiles_down(url, **kwargs):
    return 503, b''


def osrm_down(url, timeout):
    raise routing.requests.ConnectionError('no network in tests')


@pytest.fixture(autouse=True)
def offline_osrm(tmp_path, monkeypatch):
    monkeypatch.setattr(cfg, 'OSRM_CACHE', str(tmp_path / 'osrm-cache.json'))
    monkeypatch.setattr(routing, '_http_get', fake_osrm)
    monkeypatch.setattr(staticmap.StaticMap, 'get', lambda self, url, **kw: fake_tile(url, **kw))
