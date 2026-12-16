"""
Assign gyms to Madrid neighbourhoods using their coordinates,
count gyms by brand, and merge the counts into the neighbourhood indicators.

BEFORE RUNNING:
1. Put the five gym CSV files in the same folder as this script (or edit GYM_FILES).
2. Download and unzip the official Madrid neighbourhood boundaries shapefile.
3. Save your existing neighbourhood indicators dataframe as a CSV.
4. Edit the file paths and column names in the CONFIGURATION section below.

Install dependencies:
    pip install pandas geopandas pyogrio
"""

from pathlib import Path
import re
import unicodedata

import geopandas as gpd
import pandas as pd


# ============================================================
# 1. CONFIGURATION — EDIT THESE VALUES
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

# Gym CSVs. Change filenames if yours are different.
GYM_FILES = {
    "Fitness Park": BASE_DIR / "fitness_park_madrid.csv",
    "Anytime Fitness": BASE_DIR / "anytime_fitness_madrid.csv",
    "GO fit": BASE_DIR / "go_fit_madrid.csv",
    "VivaGym": BASE_DIR / "vivagym_madrid.csv",
    "Basic-Fit": BASE_DIR / "basicfit_madrid.csv",
}

# Folder containing the unzipped official Madrid neighbourhood shapefile.
BOUNDARIES_FOLDER = BASE_DIR / "Barrios"

# Existing dataframe with one row per neighbourhood.
NEIGHBOURHOODS_CSV = BASE_DIR / "madrid_neighbourhoods.csv"

# Output file.
OUTPUT_CSV = BASE_DIR / "madrid_neighbourhoods_with_gym_counts.csv"

# Set these after inspecting the shapefile and your neighbourhood CSV.
# The script prints the available columns if either value is incorrect.
SHAPE_NAME_COL = "NOMBRE"             # e.g. "NOMBRE"
NEIGHBOURHOOD_NAME_COL = "neighbourhood"  # column in neighbourhoods.csv

# Coordinate columns in the gym CSVs.
LONGITUDE_COL = "longitude"
LATITUDE_COL = "latitude"

# Spatial join predicate. "within" avoids assigning a point to
# multiple polygons when it is strictly inside one neighbourhood.
SPATIAL_PREDICATE = "within"


# ============================================================
# 2. HELPER FUNCTIONS
# ============================================================

def normalize_name(value):
    """Normalize neighbourhood names for matching accents/case/spaces."""
    if pd.isna(value):
        return None

    value = str(value).strip().lower()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )
    value = re.sub(r"\s+", " ", value)

    return value


def find_shapefile(folder):
    """Find a shapefile recursively in the boundaries folder."""
    if not folder.exists():
        raise FileNotFoundError(
            f"Boundaries folder not found: {folder}\n"
            "Download and unzip the Madrid neighbourhood boundaries "
            "and update BOUNDARIES_FOLDER."
        )

    shapefiles = list(folder.rglob("*.shp"))

    if not shapefiles:
        raise FileNotFoundError(
            f"No .shp file found inside {folder}. "
            "Check that the boundaries ZIP has been unzipped."
        )

    if len(shapefiles) > 1:
        print("Several shapefiles found:")
        for shp in shapefiles:
            print(" -", shp)
        print("Using the first one:", shapefiles[0])

    return shapefiles[0]


# ============================================================
# 3. LOAD AND COMBINE GYM CSV FILES
# ============================================================

print("\n--- Loading gym CSV files ---")

gym_dfs = []

for brand, file_path in GYM_FILES.items():
    if not file_path.exists():
        raise FileNotFoundError(
            f"Gym CSV not found: {file_path}\n"
            "Edit GYM_FILES at the top of the script."
        )

    df = pd.read_csv(file_path)
    df["brand"] = brand
    gym_dfs.append(df)

gyms = pd.concat(gym_dfs, ignore_index=True)

print("Total rows loaded:", len(gyms))
print("\nRows by source brand:")
print(gyms["brand"].value_counts())


# ============================================================
# 4. CLEAN COORDINATES
# ============================================================

print("\n--- Cleaning coordinates ---")

required_coordinate_cols = [LONGITUDE_COL, LATITUDE_COL]
missing_coordinate_cols = [
    col for col in required_coordinate_cols if col not in gyms.columns
]

if missing_coordinate_cols:
    raise KeyError(
        f"Missing coordinate columns: {missing_coordinate_cols}. "
        f"Available columns: {gyms.columns.tolist()}"
    )

gyms[LONGITUDE_COL] = pd.to_numeric(
    gyms[LONGITUDE_COL], errors="coerce"
)
gyms[LATITUDE_COL] = pd.to_numeric(
    gyms[LATITUDE_COL], errors="coerce"
)

before = len(gyms)

gyms = gyms.dropna(
    subset=[LONGITUDE_COL, LATITUDE_COL]
).copy()

# Remove impossible longitude/latitude values.
gyms = gyms[
    gyms[LONGITUDE_COL].between(-180, 180)
    & gyms[LATITUDE_COL].between(-90, 90)
].copy()

print("Rows removed due to missing/invalid coordinates:", before - len(gyms))
print("Gyms with valid coordinates:", len(gyms))


# ============================================================
# 5. CONVERT GYMS TO GEOGRAPHIC POINTS
# ============================================================

# Important: points_from_xy expects x=longitude and y=latitude.
gyms_geo = gpd.GeoDataFrame(
    gyms,
    geometry=gpd.points_from_xy(
        gyms[LONGITUDE_COL],
        gyms[LATITUDE_COL]
    ),
    crs="EPSG:4326"
)


# ============================================================
# 6. LOAD MADRID NEIGHBOURHOOD POLYGONS
# ============================================================

print("\n--- Loading neighbourhood boundaries ---")

shapefile_path = find_shapefile(BOUNDARIES_FOLDER)
print("Using shapefile:", shapefile_path)

neighbourhoods_geo = gpd.read_file(shapefile_path)

print("\nColumns available in the shapefile:")
print(neighbourhoods_geo.columns.tolist())

if SHAPE_NAME_COL not in neighbourhoods_geo.columns:
    raise KeyError(
        f"SHAPE_NAME_COL='{SHAPE_NAME_COL}' was not found.\n"
        f"Available columns: {neighbourhoods_geo.columns.tolist()}\n"
        "Change SHAPE_NAME_COL in the configuration section."
    )

neighbourhoods_geo = neighbourhoods_geo[
    [SHAPE_NAME_COL, "geometry"]
].copy()

neighbourhoods_geo = neighbourhoods_geo.rename(
    columns={SHAPE_NAME_COL: "neighbourhood_name"}
)

neighbourhoods_geo = neighbourhoods_geo[
    neighbourhoods_geo.geometry.notna()
    & ~neighbourhoods_geo.geometry.is_empty
].copy()

if neighbourhoods_geo.crs is None:
    raise ValueError(
        "The shapefile has no CRS defined. Check the shapefile's "
        "supporting .prj file before continuing."
    )

# Put polygons in the same CRS as the gym points.
neighbourhoods_geo = neighbourhoods_geo.to_crs(gyms_geo.crs)


# ============================================================
# 7. SPATIAL JOIN: ASSIGN EACH GYM TO A NEIGHBOURHOOD
# ============================================================

print("\n--- Assigning gyms to neighbourhoods ---")

gyms_with_neighbourhood = gpd.sjoin(
    gyms_geo,
    neighbourhoods_geo,
    how="left",
    predicate=SPATIAL_PREDICATE
)

# Report assignment quality.
assigned_mask = gyms_with_neighbourhood["neighbourhood_name"].notna()
n_assigned = int(assigned_mask.sum())
n_unmatched = int((~assigned_mask).sum())

print("Gyms assigned to a neighbourhood:", n_assigned)
print("Gyms without a neighbourhood:", n_unmatched)

unmatched_gyms = gyms_with_neighbourhood.loc[~assigned_mask].copy()

if not unmatched_gyms.empty:
    unmatched_path = BASE_DIR / "unmatched_gyms.csv"

    columns_to_export = [
        col for col in [
            "brand", "name", "street_address",
            LONGITUDE_COL, LATITUDE_COL
        ]
        if col in unmatched_gyms.columns
    ]

    unmatched_gyms[columns_to_export].to_csv(
        unmatched_path,
        index=False,
        encoding="utf-8-sig"
    )

    print("Unmatched gyms exported to:", unmatched_path)
    print(
        "Do not automatically assign these to the nearest "
        "neighbourhood without checking their coordinates."
    )


# ============================================================
# 8. COUNT GYMS BY NEIGHBOURHOOD AND BRAND
# ============================================================

print("\n--- Counting gyms by neighbourhood and brand ---")

brands = list(GYM_FILES.keys())

gym_counts = (
    gyms_with_neighbourhood
    .dropna(subset=["neighbourhood_name"])
    .groupby(["neighbourhood_name", "brand"])
    .size()
    .unstack(fill_value=0)
)

# Ensure all brand columns are present, even if a brand has no matches.
gym_counts = gym_counts.reindex(columns=brands, fill_value=0)

# Use stable feature names for modelling.
brand_column_names = {
    "Fitness Park": "fitness_park_count",
    "Anytime Fitness": "anytime_fitness_count",
    "GO fit": "gofit_count",
    "VivaGym": "vivagym_count",
    "Basic-Fit": "basicfit_count",
}

gym_counts = gym_counts.rename(columns=brand_column_names)
count_columns = list(brand_column_names.values())

gym_counts["total_gyms_count"] = gym_counts[count_columns].sum(axis=1)
gym_counts = gym_counts.reset_index()

print("\nExample gym counts:")
print(gym_counts.head())


# ============================================================
# 9. LOAD EXISTING NEIGHBOURHOOD INDICATORS
# ============================================================

print("\n--- Loading neighbourhood indicators ---")

if not NEIGHBOURHOODS_CSV.exists():
    raise FileNotFoundError(
        f"Neighbourhood indicators CSV not found: {NEIGHBOURHOODS_CSV}\n"
        "Export your existing neighbourhoods dataframe to this CSV, "
        "or update NEIGHBOURHOODS_CSV."
    )

neighbourhoods = pd.read_csv(NEIGHBOURHOODS_CSV)

print("Columns in neighbourhood indicators CSV:")
print(neighbourhoods.columns.tolist())

if NEIGHBOURHOOD_NAME_COL not in neighbourhoods.columns:
    raise KeyError(
        f"NEIGHBOURHOOD_NAME_COL='{NEIGHBOURHOOD_NAME_COL}' was not found.\n"
        f"Available columns: {neighbourhoods.columns.tolist()}\n"
        "Change NEIGHBOURHOOD_NAME_COL in the configuration section."
    )


# ============================================================
# 10. MERGE COUNTS INTO NEIGHBOURHOOD INDICATORS
# ============================================================

print("\n--- Merging gym counts into neighbourhood indicators ---")

neighbourhoods = neighbourhoods.copy()
gym_counts = gym_counts.copy()

neighbourhoods["_neighbourhood_key"] = (
    neighbourhoods[NEIGHBOURHOOD_NAME_COL].apply(normalize_name)
)

gym_counts["_neighbourhood_key"] = (
    gym_counts["neighbourhood_name"].apply(normalize_name)
)

# Check for duplicate normalized names before merging.
if neighbourhoods["_neighbourhood_key"].duplicated().any():
    duplicates = neighbourhoods.loc[
        neighbourhoods["_neighbourhood_key"].duplicated(keep=False),
        NEIGHBOURHOOD_NAME_COL
    ].tolist()
    raise ValueError(
        "The neighbourhood indicators contain duplicate neighbourhood "
        f"names after normalization: {duplicates}"
    )

if gym_counts["_neighbourhood_key"].duplicated().any():
    duplicates = gym_counts.loc[
        gym_counts["_neighbourhood_key"].duplicated(keep=False),
        "neighbourhood_name"
    ].tolist()
    raise ValueError(
        "The gym counts contain duplicate neighbourhood names after "
        f"normalization: {duplicates}. Check the spatial join."
    )

neighbourhoods = neighbourhoods.merge(
    gym_counts.drop(columns=["neighbourhood_name"]),
    on="_neighbourhood_key",
    how="left",
    validate="one_to_one"
)

# No matched gym record means zero gyms in that neighbourhood.
all_count_columns = count_columns + ["total_gyms_count"]

for col in all_count_columns:
    neighbourhoods[col] = (
        neighbourhoods[col].fillna(0).astype(int)
    )

neighbourhoods = neighbourhoods.drop(
    columns=["_neighbourhood_key"]
)


# ============================================================
# 11. VALIDATION
# ============================================================

print("\n--- Validation ---")

print("Number of neighbourhood rows:", len(neighbourhoods))

print("\nTotal gyms counted by brand:")
print(neighbourhoods[all_count_columns].sum())

print(
    "\nNeighbourhoods with zero gyms:",
    int((neighbourhoods["total_gyms_count"] == 0).sum())
)

print("\nTen neighbourhoods with the most gyms:")
print(
    neighbourhoods[
        [NEIGHBOURHOOD_NAME_COL] + all_count_columns
    ]
    .sort_values("total_gyms_count", ascending=False)
    .head(10)
    .to_string(index=False)
)


# ============================================================
# 12. SAVE FINAL DATASET
# ============================================================

neighbourhoods.to_csv(
    OUTPUT_CSV,
    index=False,
    encoding="utf-8-sig"
)

print("\nFinished!")
print("Final dataset saved to:", OUTPUT_CSV)
