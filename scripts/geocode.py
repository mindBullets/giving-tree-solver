import pandas as pd

families = pd.read_csv('fixtures/families-fake.csv', encoding='utf-8-sig')
families = families.dropna(how='all')
families = families.dropna(axis='columns', how='all')


families["is_pickup"] = families["ROUTE"].str.lower().str.strip() == "pick up"

deliveries = families[~families['is_pickup']]

print(f"Delivering to {len(deliveries)} families")

#print(len(families), "Families in this file")
print(deliveries.columns.tolist())