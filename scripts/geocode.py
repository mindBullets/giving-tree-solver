import pandas as pd
from geopy.geocoders import Nominatim

families = pd.read_csv('fixtures/families-fake.csv', encoding='utf-8-sig')

families = families.dropna(how='all')
families = families.dropna(axis='columns', how='all')

families["is_pickup"] = families["ROUTE"].str.lower().str.strip() == "pick up"
deliveries = families[~families['is_pickup']]

print(f"Delivering to {len(deliveries)} families")

#print(len(families), "Families in this file")
print(deliveries.columns.tolist())



geolocator = Nominatim(user_agent="giving-tree-route-prototype", timeout=10)
current = deliveries.iloc[0]
location = geolocator.geocode(current["Address"], timeout=10)
print(f"{location.address} -> Lat: {location.latitude} Long: {location.longitude}")