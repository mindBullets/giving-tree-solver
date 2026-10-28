from geopy.geocoders import Nominatim

geolocator = Nominatim(user_agent="giving-tree-route-prototype")
location = geolocator.geocode("1 Twin Pines Ln, Belmont, CA")
print(location.address, location.latitude, location.longitude)