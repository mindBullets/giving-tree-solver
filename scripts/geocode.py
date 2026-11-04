from pathlib import Path
import pandas as pd
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter

# Nominatim returns place_rank scores. Anything 28 or greater is a deliverable address.
# 28 means that Nominatim is making a good guess as to the location
# 29 is for internal-Nominatim use only
# 30 is an exact match
# 28 might have to be reviewed by the route coordinator later
INTERPOLATED_PLACE_RANK = 28
DEPOT_ADDRESS = '1 Notre Dame Ave., San Mateo, CA 94402'
REUSABLE_STATUSES = ['address_found', 'interpolated']
NEEDS_ATTENTION_STATUSES = ['not_found', 'no_address', 'interpolated', 'imprecise']
REQUIRED_COLUMNS = ['code','family','name','phone','route','city','address','num_kids','num_bags','special_instructions']

TEST_MODE = False

if TEST_MODE:
    INPUT_PATH = 'fixtures/families-fake.csv'
    OUTPUT_PATH = 'data/families-fake-processed.csv'
else:
    INPUT_PATH = 'data/families-2025.csv'
    OUTPUT_PATH = 'data/families-2025-processed.csv'
# read the csv, drop empty cols and rows
families = pd.read_csv(INPUT_PATH, encoding='utf-8-sig')
families.columns = families.columns.str.strip().str.lower().str.replace(' ', '_')

families = families.dropna(how='all')
families = families.dropna(axis='columns', how='all')

# separate delivery method from route assignment
# needs to be refactored later when intake is from a webpage
families['is_pickup'] = families["route"].str.lower().str.strip() == 'pick up'

# remove unit numbers from the address for nominatim
families['cleaned_address'] = families["address"].str.replace(r'\s*#\s*\w+', '', regex=True)

# opens an existing csv from a previous output run if it exists
# set the index as the code for look ups
# change it to a dict
previous_run_path = Path(OUTPUT_PATH)
if previous_run_path.is_file():
    previous_by_code = pd.read_csv(OUTPUT_PATH, encoding='utf-8-sig').set_index('code').to_dict('index')
else:
    print(f"{previous_run_path} will be created after this run")
    # set to an empty dict
    previous_by_code = {} 


# wait up to 10s since the free server can be slow
geolocator = Nominatim(user_agent="giving-tree-route-prototype", timeout=10)

geocode_rate_limited = RateLimiter(geolocator.geocode, min_delay_seconds=1)

# Statuses to assign: address_found, not_found, interpolated, no_address, pick_up, imprecise
results = []
for _, row in families.iterrows():
    # pick ups that have no address get flagged also
    if row['is_pickup']:
        results.append({'code': row['code'], 'status': 'pick_up', 'raw_address': row['address']})
        continue
    # no_address: no address in the input csv
    elif pd.isna(row['cleaned_address']): 
        results.append({'code': row['code'], 'status': 'no_address'})
        continue

    cur_code = row['code']
    if cur_code in previous_by_code:
        previous_by_code_row = previous_by_code[cur_code]
        if previous_by_code_row['status'] in REUSABLE_STATUSES:
            # check for any address updates 
            if row['address'] == previous_by_code_row['raw_address']:
                print(f"reusing {cur_code}") # TODO: remove this print for prod
                new_row = {'code': cur_code, **previous_by_code_row}
                results.append(new_row)
                continue

    
    # address is not na
    location = geocode_rate_limited(row['cleaned_address'])

    if location is None:
        # not_found: input csv provided an address, but the service could not find a match
        results.append({'code': row['code'], 'status': 'not_found', 'raw_address': row['address']})
    elif location.raw['place_rank'] > INTERPOLATED_PLACE_RANK:
        # address_found: address provided and is an exact match
        results.append({'code': row['code'], 'status': 'address_found', 'place_rank': location.raw['place_rank'], 'raw_address': row['address'], 'nominatim_returned': location.address, 'lat': location.latitude, 'long': location.longitude})
    elif location.raw['place_rank'] == INTERPOLATED_PLACE_RANK:
        # interpolated: address provided is between two known addresses, but is not an exact match
        results.append({'code': row['code'], 'status': 'interpolated', 'place_rank': location.raw['place_rank'], 'raw_address': row['address'], 'nominatim_returned': location.address, 'lat': location.latitude, 'long': location.longitude })
    else:
        # imprecise: has an address, but it points to an entire street, block, etc with no specific drop off. Most likely missing a number, but has a street
        results.append({'code': row['code'], 'status': 'imprecise', 'place_rank': location.raw['place_rank'], 'raw_address': row['address'], 'nominatim_returned': location.address, 'lat': location.latitude, 'long': location.longitude})


checked = pd.DataFrame(results)
print(checked['status'].value_counts())
manual_checks = checked['status'].isin(NEEDS_ATTENTION_STATUSES)
print(f"Manually check the following codes: {checked[manual_checks]['code'].tolist()}")
checked.to_csv(OUTPUT_PATH, index=False)