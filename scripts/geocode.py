import pandas as pd
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter

# Nominatim returns place_rank scores. Anything 28 or greater is a deliverable address.
# 28 means that Nominatim is making a good guess as to the location
# 29 is for internal use only
# 30 is an exact match
# 28 might have to be reviewed by the route coordinator later
MIN_PLACE_RANK = 28

# read the csv, drop empty cols and rows
families = pd.read_csv('fixtures/families-fake.csv', encoding='utf-8-sig')

families = families.dropna(how='all')
families = families.dropna(axis='columns', how='all')

# separate delivery method from route assignment
# needs to be refactored later when intake is from a webpage
families['is_pickup'] = families["ROUTE"].str.lower().str.strip() == 'pick up'

# remove unit numbers from the address for nominatim
families['cleaned_address'] = families["Address"].str.replace(r'\s*#\s*\w+', '', regex=True)
deliveries = families[~families['is_pickup']]

print(f"Delivering to {len(deliveries)} families")

#print(len(families), "Families in this file")
print(deliveries.columns.tolist())

# wait up to 10s since the free server can be slow
geolocator = Nominatim(user_agent="giving-tree-route-prototype", timeout=10)

geocode_rate_limited = RateLimiter(geolocator.geocode, min_delay_seconds=1)

for _, row in deliveries.iterrows():
    # empty address check
    if pd.isna(row['cleaned_address']): 
        print(f"{row['Code']}: Skipping, no address")
        continue
    # address is not na
    location = geocode_rate_limited(row['cleaned_address'])
    if location is None:
        print(f"{row['Code']}: Location cannot be found. Verify address: {row['Address']}")
    elif location.raw['place_rank'] >= MIN_PLACE_RANK:
        # print(f"{row['Code']}: Raw {location.raw['addresstype']}, {location.raw['class']}, {location.raw['type']} Cleaned {repr(row['cleaned_address'])} Nominatim returned: {location.address} -> Lat: {location.latitude} Long: {location.longitude}")
        print(f"{row['Code']}: Raw {location.raw['place_rank']} Cleaned: {repr(row['cleaned_address'])} Nominatim returned: {location.address} -> Lat: {location.latitude} Long: {location.longitude}")
    else:
        print(f"{row['Code']}: Delivery location not specified, verify address. Cannot deliver to {row['Address']}, Place rank: {location.raw['place_rank']}")