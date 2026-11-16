"""Road routing through an OSRM server: the only file that talks to OSRM.

Two questions, two functions:
- travel_matrix(points): drive seconds between every pair of points (for the solver).
- route_path(points): the road shape through points in order (for the map).

points are (lat, long) pairs. OSRM wants long,lat, so the swap happens here and nowhere else.

Every answer is saved in a JSON cache keyed by the request URL, so a rerun with the same points
never calls the server, and you can open the file to see exactly what came back. If the server
can't be reached or refuses the request, RoutingUnavailable is raised; deciding what to do then
(stop, or fall back to an estimate) is the caller's job.

Server, timeout, cache file and rate limit come from config_2026.
"""
import json
import os
import time

import requests

import config_2026 as cfg


class RoutingUnavailable(Exception):
    pass


_last_call = 0.0


def _http_get(url, timeout):
    """One GET to OSRM, spaced at least OSRM_MIN_INTERVAL_S after the previous one. Returns parsed JSON.
    Tests replace this function so they never touch the network."""
    global _last_call
    wait = cfg.OSRM_MIN_INTERVAL_S - (time.monotonic() - _last_call)
    if wait > 0:
        time.sleep(wait)
    try:
        resp = requests.get(url, timeout=timeout, headers={'User-Agent': cfg.OSRM_USER_AGENT})
    finally:
        _last_call = time.monotonic()
    try:
        return resp.json()
    except ValueError:
        raise RoutingUnavailable(f'OSRM sent a non-JSON answer (HTTP {resp.status_code})')


def _coords(points):
    """[(lat, long), ...] -> 'long,lat;long,lat' as OSRM's URL expects (6 decimals is ~10 cm)."""
    if len(points) < 2:
        raise ValueError('need at least 2 points')
    return ';'.join(f'{float(lon):.6f},{float(lat):.6f}' for lat, lon in points)


def _load_cache(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _save_cache(path, cache):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(cache, f, indent=1)
    os.replace(tmp, path)   # write-then-rename, so a crash never leaves half a file


def _ask(url, keep, get=None, cache_path=None):
    """Answer from the cache, or call OSRM and save keep(response) under url."""
    cache_path = cache_path or cfg.OSRM_CACHE
    cache = _load_cache(cache_path)
    if url in cache:
        return cache[url]
    get = get or _http_get
    try:
        data = get(url, cfg.OSRM_TIMEOUT_S)
    except requests.RequestException as e:
        raise RoutingUnavailable(f'could not reach OSRM at {cfg.OSRM_URL}: {type(e).__name__}') from e
    if data.get('code') != 'Ok':
        raise RoutingUnavailable(f'OSRM refused the request: {data.get("code")} {data.get("message", "")}'.strip())
    answer = keep(data)
    cache[url] = answer
    _save_cache(cache_path, cache)
    return answer


def travel_matrix(points, get=None, cache_path=None):
    """Square list of whole drive seconds, same order as points. matrix[i][j] is i -> j
    (it can differ from j -> i because of one-way streets)."""
    if len(points) > cfg.OSRM_MAX_TABLE_POINTS:
        raise RoutingUnavailable(f'{len(points)} points is more than OSRM_MAX_TABLE_POINTS '
                                 f'({cfg.OSRM_MAX_TABLE_POINTS}); the matrix would need splitting')
    url = f'{cfg.OSRM_URL}/table/v1/{cfg.OSRM_PROFILE}/{_coords(points)}?annotations=duration'

    def keep(data):
        durations = data['durations']
        unroutable = [(i, j) for i, row in enumerate(durations) for j, v in enumerate(row) if v is None]
        if unroutable:
            raise RoutingUnavailable(f'OSRM found no road between points (by position): {unroutable[:5]}')
        return [[int(round(v)) for v in row] for row in durations]   # OR-Tools needs integers

    return _ask(url, keep, get, cache_path)


def snap_to_road(point, get=None, cache_path=None):
    """Nearest point on a drivable road to (lat, long), as (lat, long).
    Used to place fake demo stops on real streets; no address is looked up."""
    lat, lon = point
    url = f'{cfg.OSRM_URL}/nearest/v1/{cfg.OSRM_PROFILE}/{float(lon):.6f},{float(lat):.6f}?number=1'

    def keep(data):
        lon, lat = data['waypoints'][0]['location']
        return [lat, lon]
    return tuple(_ask(url, keep, get, cache_path))


def route_path(points, get=None, cache_path=None):
    """Road shape through points in the given order, as [[lat, long], ...] for drawing."""
    url = (f'{cfg.OSRM_URL}/route/v1/{cfg.OSRM_PROFILE}/{_coords(points)}'
           '?overview=full&geometries=geojson')

    def keep(data):
        return [[lat, lon] for lon, lat in data['routes'][0]['geometry']['coordinates']]

    return _ask(url, keep, get, cache_path)
