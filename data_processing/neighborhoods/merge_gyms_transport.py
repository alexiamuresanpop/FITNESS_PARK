import pandas as pd
import unicodedata

# Leer los dos CSV
transporte = pd.read_csv("transporte_por_barrio.csv")
barrios = pd.read_csv("madrid_neighbourhoods_with_gym_counts.csv")

# Normalizar nombres para evitar problemas con mayúsculas y acentos
def normalizar(nombre):
    nombre = str(nombre).strip().lower()
    nombre = unicodedata.normalize("NFKD", nombre)
    return "".join(c for c in nombre if not unicodedata.combining(c))

transporte["nombre_merge"] = transporte["NOMBRE"].apply(normalizar)
barrios["nombre_merge"] = barrios["neighbourhood"].apply(normalizar)

# Merge por nombre del barrio
resultado = barrios.merge(
    transporte[
        [
            "nombre_merge",
            "metro_stations_count",
            "bus_stops_count",
            "total_transport_stops_count"
        ]
    ],
    on="nombre_merge",
    how="left"
)

# Barrios sin estaciones/paradas = 0
columnas = [
    "metro_stations_count",
    "bus_stops_count",
    "total_transport_stops_count"
]

resultado[columnas] = resultado[columnas].fillna(0).astype(int)

# Eliminar columna auxiliar
resultado.drop(columns="nombre_merge", inplace=True)

# Guardar resultado
resultado.to_csv("barrios_con_transporte.csv", index=False, encoding="utf-8-sig")