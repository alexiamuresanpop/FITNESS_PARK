
import json
import pandas as pd

# ONLY FOR BASIC AND VIVA

file_path = "gimnasios_basicfit_vivagym_es.geojson"

with open(file_path, "r", encoding="utf-8") as f:
    data = json.load(f)

columns = [
    "ref",
    "@source_uri",
    "@spider",
    "leisure",
    "city",
    "state",
    "postcode",
    "country",
    "name",
    "branch",
    "website",
    "opening_hours",
    "brand",
    "brand:wikidata",
    "nsi_id",
    "street_address",
    "longitude",
    "latitude",
    "phone",
    "email"
]

gyms = []

for feature in data["features"]:

    properties = feature.get("properties", {})
    geometry = feature.get("geometry")

    # Filter Madrid city
    if properties.get("city") != "Madrid":
        continue

    brand = properties.get("brand")

    if brand not in ["VivaGym", "Basic-Fit"]:
        continue

    # Extract coordinates
    coordinates = (
        geometry.get("coordinates")
        if geometry and geometry.get("type") == "Point"
        else None
    )

    longitude = coordinates[0] if coordinates else None
    latitude = coordinates[1] if coordinates else None

    # Create record using the requested schema
    gym = {
        "ref": None,
        "@source_uri": None,
        "@spider": None,
        "leisure": properties.get("leisure"),
        "city": properties.get("city"),
        "state": None,
        "postcode": properties.get("postcode"),
        "country": properties.get("country"),
        "name": properties.get("name"),
        "branch": properties.get("branch"),
        "website": properties.get("website"),
        "opening_hours": properties.get("opening_hours"),
        "brand": brand,
        "brand:wikidata": properties.get("brand_wikidata"),
        "nsi_id": None,
        "street_address": properties.get("street_address"),
        "longitude": longitude,
        "latitude": latitude,
        "phone": None,
        "email": None
    }

    gyms.append(gym)


# 4. Create DataFrame
gyms_df = pd.DataFrame(gyms, columns=columns)


# 5. Separate brands
vivagym = gyms_df[
    gyms_df["brand"] == "VivaGym"
].copy()

basicfit = gyms_df[
    gyms_df["brand"] == "Basic-Fit"
].copy()


# 6. Export separate CSV files
vivagym.to_csv(
    "vivagym_madrid.csv",
    index=False,
    encoding="utf-8-sig"
)

basicfit.to_csv(
    "basicfit_madrid.csv",
    index=False,
    encoding="utf-8-sig"
)


# 7. Check results
print("VivaGym records:", len(vivagym))
print("Basic-Fit records:", len(basicfit))

print("\nColumns:")
print(gyms_df.columns.tolist())

print("\nMissing values:")
print(gyms_df.isnull().sum())

print("\nVivaGym preview:")
print(vivagym.head())

print("\nBasic-Fit preview:")
print(basicfit.head())
