"""Builds the drive-time matrix for the solver: depot first, then every delivery family.

Times are whole seconds of road driving from OSRM (see routing.py). Pickups are left out. Stops
with no lat/long stop the run, because a route can't be built around an unknown location.

If OSRM can't be reached the run stops, unless --allow-estimate is given: then times are
straight-line miles x DETOUR_FACTOR at AVG_SPEED_MPH, and the run says so.

Usage: uv run python scripts/distance_2026.py [geocoded csv] [matrix csv] [--allow-estimate]
"""
import sys

import pandas as pd

import config_2026 as cfg
import routing
from geo import haversine_miles

ALLOW_ESTIMATE_FLAG = '--allow-estimate'


class MissingCoordinates(Exception):
    pass


def load_stops(geocoded):
    """geocoded: DataFrame from geocode_2026. Returns DataFrame code, lat, long with the depot first."""
    deliveries = geocoded[geocoded['status'] != 'pick_up'].copy()
    deliveries['lat'] = pd.to_numeric(deliveries['lat'], errors='coerce')
    deliveries['long'] = pd.to_numeric(deliveries['long'], errors='coerce')
    missing = deliveries.loc[deliveries['lat'].isna() | deliveries['long'].isna(), 'code'].tolist()
    if missing:
        raise MissingCoordinates(f'deliveries with no lat/long: {missing}')
    depot = pd.DataFrame([{'code': cfg.DEPOT_LABEL, 'lat': cfg.DEPOT['lat'], 'long': cfg.DEPOT['long']}])
    return pd.concat([depot, deliveries[['code', 'lat', 'long']]], ignore_index=True)


def travel_seconds(lat1, lon1, lat2, lon2, detour=cfg.DETOUR_FACTOR, mph=cfg.AVG_SPEED_MPH):
    miles = haversine_miles(lat1, lon1, lat2, lon2) * detour
    return int(round(miles / mph * 3600))


def estimate_matrix(stops, **kw):
    """Straight-line estimate: square list-of-lists of seconds, same order as stops."""
    pts = list(zip(stops['lat'], stops['long']))
    return [[0 if i == j else travel_seconds(*a, *b, **kw) for j, b in enumerate(pts)]
            for i, a in enumerate(pts)]


def build_matrix(stops, allow_estimate=False, matrix_fn=None):
    """Returns (matrix of seconds, estimated). Road times from OSRM; on RoutingUnavailable,
    re-raise unless allow_estimate, then fall back to estimate_matrix and print a warning."""
    matrix_fn = matrix_fn or routing.travel_matrix
    try:
        return matrix_fn(list(zip(stops['lat'], stops['long']))), False
    except routing.RoutingUnavailable as e:
        if not allow_estimate:
            raise
        print(f'WARNING: {e}. Using straight-line ESTIMATES ({ALLOW_ESTIMATE_FLAG}).')
        return estimate_matrix(stops), True


def split_flag(argv):
    """Returns (positional args, allow_estimate)."""
    return [a for a in argv if a != ALLOW_ESTIMATE_FLAG], ALLOW_ESTIMATE_FLAG in argv


def main(argv=None):
    argv, allow_estimate = split_flag(sys.argv[1:] if argv is None else argv)
    src = argv[0] if len(argv) > 0 else cfg.GEOCODED_OUTPUT
    dst = argv[1] if len(argv) > 1 else cfg.MATRIX_OUTPUT
    geocoded = pd.read_csv(src, dtype={'code': str}, keep_default_na=False)
    try:
        stops = load_stops(geocoded)
    except MissingCoordinates as e:
        sys.exit(f'STOP: {e}. Fix them in {src} (status manual + lat/long) and rerun.')
    try:
        matrix, estimated = build_matrix(stops, allow_estimate)
    except routing.RoutingUnavailable as e:
        sys.exit(f'STOP: {e}. Try again later, or rerun with {ALLOW_ESTIMATE_FLAG} for straight-line estimates.')
    labels = list(stops['code'])
    pd.DataFrame(matrix, index=labels, columns=labels).to_csv(dst)
    flat = [v for i, row in enumerate(matrix) for j, v in enumerate(row) if i != j]
    print(f'stops: {len(labels)} (depot + {len(labels) - 1} deliveries)  times: '
          f'{"ESTIMATED (straight line)" if estimated else "OSRM road times"}')
    print(f'drive time between stops: median {sorted(flat)[len(flat) // 2] / 60:.1f} min, '
          f'max {max(flat) / 60:.1f} min')
    print(f'wrote {dst}')


if __name__ == '__main__':
    main()
