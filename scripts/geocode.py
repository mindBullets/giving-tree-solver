import pandas as pd
from geopy.geocoders import Nominatim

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
current = deliveries.iloc[0]
location = geolocator.geocode(current['Address'])
if location is None:
    print(f"Location cannot be found. Verify address at {current['Code']}: {current['Address']}")
else:
    print(f"{location.address} -> Lat: {location.latitude} Long: {location.longitude}")