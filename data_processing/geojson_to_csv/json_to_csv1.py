import json
import pandas as pd

#FILE FOR THE 3 FIRST CHAINS

def geojson_to_csv(input_file, output_file, city):
    with open(input_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    locations = []

    for feature in data.get("features", []):
        properties = feature.get("properties") or {}

        feature_city = properties.get("addr:city") or ""
        feature_branch = properties.get("branch") or ""

        if city.strip().lower() not in feature_city.strip().lower() and city.strip().lower() not in feature_branch.strip().lower()  :
            continue

        row = properties.copy()

        geometry = feature.get("geometry")

        if geometry and geometry.get("type") == "Point":
            coordinates = geometry.get("coordinates", [])
            if len(coordinates) >= 2:
                row["longitude"] = coordinates[0]
                row["latitude"] = coordinates[1]

        locations.append(row)

    df = pd.DataFrame(locations)

    df = df.rename(columns={
        "addr:street_address": "street_address",
        "addr:city": "city",
        "addr:state": "state",
        "addr:postcode": "postcode",
        "addr:country": "country"
    })

    df.to_csv(output_file, index=False, encoding="utf-8-sig")

    print(f"Locations found in {city}: {len(df)}")
    print(f"CSV saved to: {output_file}")

    return df

df_fitness_park = geojson_to_csv("fitness_park.geojson","fitness_park_madrid.csv", "madrid")
df_go_fit = geojson_to_csv("go_fit.geojson","go_fit_madrid.csv", "madrid")
df_anytime_fitness = geojson_to_csv("anytime_fitness.geojson","anytime_fitness_madrid.csv", "madrid")
