import pandas as pd
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter

# read the csv, drop empty cols and rows
families = pd.read_csv('fixtures/families-fake.csv', encoding='utf-8-sig')

families = families.dropna(how='all')
families = families.dropna(axis='columns', how='all')

# separate delivery method from route assignment
# needs to be refactored later when intake is from a webpage
families['is_pickup'] = families["ROUTE"].str.lower().str.strip() == 'pick up'

# remove unit numbers from the address for nominatum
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
    else:
        print(f"{row['Code']}: Raw {repr(row['Address'])} Cleaned {repr(row['cleaned_address'])} Nominatim returned: {location.address} -> Lat: {location.latitude} Long: {location.longitude}")