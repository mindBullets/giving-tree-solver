import pandas as pd
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter

# Nominatim returns place_rank scores. Anything 28 or greater is a deliverable address.
# 28 means that Nominatim is making a good guess as to the location
# 29 is for internal use only
# 30 is an exact match
# 28 might have to be reviewed by the route coordinator later
INTERPOLATED_PLACE_RANK = 28
DEPOT_ADDRESS = '1 Notre Dame Ave., San Mateo, CA 94402'

TEST_MODE = True

if TEST_MODE:
    INPUT_PATH = 'fixtures/families-fake.csv'
    OUTPUT_PATH = 'data/families-fake-processed.csv'
else:
    INPUT_PATH = 'data/families-2025.csv'
    OUTPUT_PATH = 'data/families-2025-processed.csv'
# read the csv, drop empty cols and rows
families = pd.read_csv(INPUT_PATH, encoding='utf-8-sig')

families = families.dropna(how='all')
families = families.dropna(axis='columns', how='all')

# separate delivery method from route assignment
# needs to be refactored later when intake is from a webpage
families['is_pickup'] = families["ROUTE"].str.lower().str.strip() == 'pick up'

# remove unit numbers from the address for nominatim
families['cleaned_address'] = families["Address"].str.replace(r'\s*#\s*\w+', '', regex=True)


# wait up to 10s since the free server can be slow
geolocator = Nominatim(user_agent="giving-tree-route-prototype", timeout=10)

geocode_rate_limited = RateLimiter(geolocator.geocode, min_delay_seconds=1)

# address_found, not_found, interpolated, no_address, pick_up, imprecise

results = []
for _, row in families.iterrows():
    # pick ups that have no address get flagged also
    if row['is_pickup']:
        results.append({'code': row['Code'], 'status': 'pick_up', 'raw_address': row['Address']})
        continue
    # no_address: no address in the input csv
    elif pd.isna(row['cleaned_address']): 
        results.append({'code': row['Code'], 'status': 'no_address'})
        continue

    # address is not na
    location = geocode_rate_limited(row['cleaned_address'])

    if location is None:
        # not_found: input csv provided an address, but the service could not find a match
        results.append({'code': row['Code'], 'status': 'not_found', 'raw_address': row['Address']})
    elif location.raw['place_rank'] > INTERPOLATED_PLACE_RANK:
        # address_found: address provided and is an exact match
        results.append({'code': row['Code'], 'status': 'address_found', 'place_rank': location.raw['place_rank'], 'raw_address': row['Address'], 'nominatim_returned': location.address, 'lat': location.latitude, 'long': location.longitude})
    elif location.raw['place_rank'] == INTERPOLATED_PLACE_RANK:
        # interpolated: address provided is between two known addresses, but is not an exact match
        results.append({'code': row['Code'], 'status': 'interpolated', 'place_rank': location.raw['place_rank'], 'raw_address': row['Address'], 'nominatim_returned': location.address, 'lat': location.latitude, 'long': location.longitude })
    else:
        # imprecise: has an address, but it points to an entire street, block, etc with no specific drop off. Most likely missing a number, but has a street
        results.append({'code': row['Code'], 'status': 'imprecise', 'place_rank': location.raw['place_rank'], 'raw_address': row['Address'], 'nominatim_returned': location.address, 'lat': location.latitude, 'long': location.longitude})


checked = pd.DataFrame(results)
print(checked)
checked.to_csv(OUTPUT_PATH, index=False)