"""Settings for the 2026 pipeline. Change values here, not in the scripts."""

# Depot: every route starts and ends here; the radius check measures from here.
# Coordinates looked up once with Nominatim on 2026-11-13 (place_rank 30, exact match).
DEPOT = {
    'name': "St Matthew's Catholic Church",
    'address': '1 Notre Dame Ave, San Mateo, CA 94402',
    'lat': 37.5583197,
    'long': -122.322813,
}

# Deliveries farther than this (straight-line miles from the depot) are flagged for review.
# Kept as a setting so it can be widened later rather than removed.
RADIUS_MILES = 15

# Nominatim place_rank: 30 exact, 28 interpolated (a guess between known addresses), lower = street/area.
INTERPOLATED_PLACE_RANK = 28

STATE = 'CA'
COUNTRY = 'USA'

LOADER_INPUT = 'data/Giving Tree 2026 tabular.xlsx'
GEOCODED_OUTPUT = 'data/families-2026-geocoded.csv'

# Distance matrix (straight-line estimate until real road times are added).
DETOUR_FACTOR = 1.3      # roads are longer than a straight line
AVG_SPEED_MPH = 25       # average driving speed for the time estimate
MATRIX_OUTPUT = 'data/distance-matrix-2026.csv'
DEPOT_LABEL = 'DEPOT'
