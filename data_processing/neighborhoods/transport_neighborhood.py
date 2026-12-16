
from pathlib import Path
import json
import pandas as pd


# ---------------------------------------------------------------------
# CONFIGURACIÓN: modifica estas rutas si tus archivos están en otra carpeta
# ---------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

BARRIOS_FILE = BASE_DIR / "Barrios.txt"
METRO_FILE = BASE_DIR / "M4_Red_-6648291083838182629.csv"
BUS_FILE = BASE_DIR / "M6_Red_-5579192853883013758.csv"
NEIGHBOURHOODS_CSV = BASE_DIR / "madrid_neighbourhoods_with_gym_counts.csv"

OUTPUT_TRANSPORT = BASE_DIR / "transporte_por_barrio.csv"
OUTPUT_MERGED = BASE_DIR / "barrios_con_transporte.csv"


def normalize_code(value):
    """Convierte códigos como 93, 93.0 o '093' a '093'."""
    if pd.isna(value):
        return pd.NA

    value = str(value).strip()

    if value == "":
        return pd.NA

    # Los códigos de los CSV pueden llegar como números decimales (93.0).
    try:
        numeric_value = float(value.replace(",", "."))
        if numeric_value.is_integer():
            return str(int(numeric_value)).zfill(3)
    except ValueError:
        pass

    # Para códigos que ya vienen como texto.
    return value.zfill(3)


def read_barrios_txt(path):
    """
    Lee el TopoJSON Barrios.txt y extrae la tabla oficial:
    COD_BAR (código) y NOMBRE (nombre del barrio).
    """
    if not path.exists():
        raise FileNotFoundError(f"No se encuentra el archivo: {path}")

    with path.open("r", encoding="utf-8") as file:
        topojson = json.load(file)

    geometries = topojson["objects"]["Barrios"]["geometries"]
    barrios = pd.DataFrame(
        [feature["properties"] for feature in geometries]
    )

    required_columns = {"COD_BAR", "NOMBRE"}
    missing = required_columns - set(barrios.columns)
    if missing:
        raise ValueError(
            f"En Barrios.txt faltan las columnas necesarias: {missing}"
        )

    barrios = barrios[["COD_BAR", "NOMBRE"]].copy()
    barrios["COD_BAR"] = barrios["COD_BAR"].apply(normalize_code)
    barrios["NOMBRE"] = barrios["NOMBRE"].astype("string").str.strip()

    # Un registro por código oficial.
    barrios = barrios.dropna(subset=["COD_BAR"]).drop_duplicates("COD_BAR")

    return barrios


def count_transport_by_barrio(path, barrios, output_column):
    """
    Cuenta identificadores únicos de estación/parada por barrio.
    El BARRIO de los CSV de transporte se relaciona con COD_BAR de Barrios.txt.
    """
    if not path.exists():
        raise FileNotFoundError(f"No se encuentra el archivo: {path}")

    data = pd.read_csv(path, low_memory=False)

    required_columns = {"BARRIO", "IDESTACION"}
    missing = required_columns - set(data.columns)
    if missing:
        raise ValueError(
            f"En {path.name} faltan las columnas necesarias: {missing}"
        )

    data = data[["BARRIO", "IDESTACION"]].copy()
    data["COD_BAR"] = data["BARRIO"].apply(normalize_code)
    data["IDESTACION"] = data["IDESTACION"].astype("string").str.strip()

    # Nos quedamos solo con códigos que existen en Barrios.txt.
    valid_codes = set(barrios["COD_BAR"].dropna())
    data = data[
        data["COD_BAR"].isin(valid_codes)
        & data["IDESTACION"].notna()
        & data["IDESTACION"].ne("")
    ]

    counts = (
        data.groupby("COD_BAR")["IDESTACION"]
        .nunique()
        .rename(output_column)
        .reset_index()
    )

    return counts


def main():
    print("Leyendo los códigos oficiales de Barrios.txt...")
    barrios = read_barrios_txt(BARRIOS_FILE)
    print(f"Barrios encontrados en Barrios.txt: {len(barrios)}")

    print("Contando estaciones de metro...")
    metro_counts = count_transport_by_barrio(
        METRO_FILE, barrios, "metro_stations_count"
    )

    print("Contando paradas de autobús...")
    bus_counts = count_transport_by_barrio(
        BUS_FILE, barrios, "bus_stops_count"
    )

    # Partimos de los 131 barrios del TXT para conservar también los barrios
    # que no tengan ninguna estación/parada registrada.
    transport = barrios.merge(metro_counts, on="COD_BAR", how="left")
    transport = transport.merge(bus_counts, on="COD_BAR", how="left")

    count_columns = ["metro_stations_count", "bus_stops_count"]
    transport[count_columns] = (
        transport[count_columns].fillna(0).astype(int)
    )

    # Se mantiene separado el número de estaciones de metro y paradas de bus.
    # Esta suma representa el total de puntos/paradas de transporte registrados.
    transport["total_transport_stops_count"] = (
        transport["metro_stations_count"] + transport["bus_stops_count"]
    )

    transport = transport[
        [
            "COD_BAR",
            "NOMBRE",
            "metro_stations_count",
            "bus_stops_count",
            "total_transport_stops_count",
        ]
    ].sort_values("COD_BAR")

    transport.to_csv(
        OUTPUT_TRANSPORT, index=False, encoding="utf-8-sig"
    )
    print(f"\nCSV de transporte guardado en: {OUTPUT_TRANSPORT}")

    # Merge opcional con el CSV principal que contiene el resto de variables.
    if NEIGHBOURHOODS_CSV is not None:
        neighbourhoods_path = Path(NEIGHBOURHOODS_CSV)

        if not neighbourhoods_path.exists():
            raise FileNotFoundError(
                f"No se encuentra el CSV principal: {neighbourhoods_path}"
            )

        neighbourhoods = pd.read_csv(
            neighbourhoods_path, low_memory=False
        )

        if "COD_BAR" not in neighbourhoods.columns:
            raise ValueError(
                "Tu CSV principal debe contener una columna COD_BAR "
                "para poder unirlo con los códigos oficiales de Barrios.txt."
            )

        neighbourhoods["COD_BAR"] = (
            neighbourhoods["COD_BAR"].apply(normalize_code)
        )

        # Evita duplicar columnas si ya se habían añadido en una ejecución previa.
        columns_to_replace = [
            "metro_stations_count",
            "bus_stops_count",
            "total_transport_stops_count",
        ]
        neighbourhoods = neighbourhoods.drop(
            columns=[
                col for col in columns_to_replace
                if col in neighbourhoods.columns
            ],
            errors="ignore",
        )

        final = neighbourhoods.merge(
            transport[
                ["COD_BAR"] + columns_to_replace
            ],
            on="COD_BAR",
            how="left",
            validate="many_to_one",
        )

        final[columns_to_replace] = (
            final[columns_to_replace].fillna(0).astype(int)
        )

        final.to_csv(
            OUTPUT_MERGED, index=False, encoding="utf-8-sig"
        )
        print(f"CSV principal actualizado guardado en: {OUTPUT_MERGED}")

    print("\nResumen:")
    print(f"Barrios procesados: {len(transport)}")
    print(f"Total estaciones de metro asignadas: {transport['metro_stations_count'].sum()}")
    print(f"Total paradas de autobús asignadas: {transport['bus_stops_count'].sum()}")
    print("\nPrimeras filas:")
    print(transport.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
