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

LOADER_INPUT = 'data/Giving Tree 2026 tabular 09Dec.xlsx'
GEOCODED_OUTPUT = 'data/families-2026-geocoded.csv'

# Road routing (OSRM: drive times between stops and road paths for the map, no traffic).
# Public demo server for now; switch to a self-hosted copy (Docker) by changing OSRM_URL only.
# Only lat/long is sent, never codes or names. Answers are saved in OSRM_CACHE so reruns don't ask again.
OSRM_URL = 'https://router.project-osrm.org'
OSRM_PROFILE = 'driving'
OSRM_TIMEOUT_S = 30
OSRM_MIN_INTERVAL_S = 1         # demo server policy: at most 1 request per second
OSRM_MAX_TABLE_POINTS = 100     # demo server's limit on points in one matrix request
OSRM_USER_AGENT = 'giving-tree-route-solver'   # demo server policy: identify the app
OSRM_CACHE = 'data/osrm-cache.json'

# Straight-line estimate, used only when a run is started with --allow-estimate and OSRM is unreachable.
DETOUR_FACTOR = 1.3      # roads are longer than a straight line
AVG_SPEED_MPH = 25       # average driving speed for the time estimate
MATRIX_OUTPUT = 'data/distance-matrix-2026.csv'
DEPOT_LABEL = 'DEPOT'

# Drivers and capacity.
DRIVERS_INPUT = 'data/cars-2026.csv'   # CSV or .xlsx; columns driver_id, name, phone, vehicle, capacity_bags, confirmed
STANDARD_CAPACITY_BAGS = 20   # used when a car's capacity is blank. Practical cap: more bags and the
                              # driver can't find the right one at the door, even if more would fit
BAGS_PER_KID = 1
MAX_BIKE_FAMILIES_PER_ROUTE = 1   # bikes are bulky: one family with a bike per car (decided 2026-11-23)

# Solver.
MIN_STOPS_PER_DRIVER = 4      # lowered automatically when there are too many drivers for the stops
SERVICE_MINUTES = 5           # time at each door
SOLVER_TIME_LIMIT_S = 30
ROUTES_OUTPUT = 'data/routes-2026.csv'

# Output.
OUTPUT_WORKBOOK = 'data/routes-2026.xlsx'
OUTPUT_MAP = 'data/routes-2026-map.html'
OUTPUT_PICTURES = 'data/route-pictures'   # one PNG per route, for the web page
# Contact line printed at the far right of each route tab's Driver/Phone row. The text (a real name and
# phone) lives in a git-ignored file so it stays out of the repo and the portfolio demo. No file = no line.
CONTACT_LINE_FILE = 'data/contact-line.txt'
# Stop-list columns hidden in route tabs (kept in the file; unhide in Excel to see them). Decided 2026-12-10:
# Parent 2 / Phone 2 move into Notes; bags go out in one bundle; minutes ignore traffic.
ROUTE_TAB_HIDDEN_COLUMNS = ['Parent 2', 'Phone 2', 'Bags', 'Bikes', 'Bag tags', 'Est. minutes after leaving']
# Stop-list text size in route tabs (the Route/Driver line is 2 pt bigger). Drivers can be 60-70, with reading
# glasses, in a dark car with a flashlight: aim for capital letters covering 20-22 arcmin (preferred; 16 is the
# minimum) at ~60 cm, i.e. about 16 pt on paper. Each route tab uses the biggest size up to this one that keeps
# the stop list on the front page; the QR codes and map print on the back.
ROUTE_TAB_FONT_PT = 16
# Longest line (characters) before these columns wrap; narrower columns leave room for bigger text.
ROUTE_TAB_WRAP_CHARS = {'Parent 1': 12, 'Street': 14, 'City': 11, 'Notes': 18}
# Google Maps directions links: 9 stops between start and end fit in one link in the app and on
# desktop (mobile browsers without the app allow only 3). Longer routes are split into more links.
MAPS_MAX_WAYPOINTS = 9
TARGET_ROUTE_MINUTES = 45     # routes longer than this are penalized (soft), which spreads long trips out
# Map background tiles. OSM's own servers block pages opened from disk and CARTO now watermarks
# keyless use, so default to Esri World Street Map. Geocoding still credits OpenStreetMap.
MAP_TILES_URL = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}'
# Route overview image in each driver tab (printed). 4:3, portrait or landscape following the
# route's long side; the long side prints at 720 px (about 7.5 in at 96 dpi). The picture itself is
# made up to MAX_SCALE times bigger so the route fills the frame and prints sharp.
# Tiles are the same Esri street map as the check map.
# QR code of each Google Maps link, printed on page 1 of the driver tab. Minimum width; the real size is
# rounded up so every square is whole pixels (a 700-character link prints about 3 in square).
QR_CODE_PX = 240
ROUTE_IMAGE_LONG_PX = 760
ROUTE_IMAGE_MAX_HEIGHT_PX = 700   # printed height cap; the map fills the back page beside the QR codes
ROUTE_IMAGE_MARGIN_PX = 30     # space between the route's outer edge and the picture edge
ROUTE_IMAGE_MAX_SCALE = 2
ROUTE_IMAGE_LABEL_PX = 26      # stop label text height, sized for older readers at night
ROUTE_IMAGE_CREDIT = 'Tiles (c) Esri | Map data (c) OpenStreetMap contributors'
MAP_TILES_ATTRIBUTION = ('Tiles &copy; Esri | Geocoding &copy; '
                         '<a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors')
