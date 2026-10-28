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
deliveries = families[~families['is_pickup']]

print(f"Delivering to {len(deliveries)} families")

#print(len(families), "Families in this file")
print(deliveries.columns.tolist())

# convert one address to lat long
# wait up to 10s since the free server can be slow
geolocator = Nominatim(user_agent="giving-tree-route-prototype", timeout=10)

geocodeRateLimited = RateLimiter(geolocator.geocode, min_delay_seconds=1)

for _, row in deliveries.iterrows():
    location = geocodeRateLimited(row['Address'])
    if location is None:
        print(f"{row['Code']}: Location cannot be found. Verify address: {row['Address']}")
    else:
        print(f"{row['Code']}: {location.address} -> Lat: {location.latitude} Long: {location.longitude}")