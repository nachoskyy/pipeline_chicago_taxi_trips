import os
import logging
import pandas as pd


RAW_PATH = "data/raw/chicago_taxi_trips.parquet"
PROCESSED_PATH = "data/processed/chicago_taxi_clean.csv"
LOG_PATH = "logs/clean.log"


def setup_logging():
    os.makedirs("logs", exist_ok = True)

    logging.basicConfig(
        filename=LOG_PATH,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        filemode="w",
    )


def clean_data():
    setup_logging()

    logging.info("Inicio de la etapa de limpieza del dataset Chicago Taxi Trips")

    os.makedirs("data/processed", exist_ok = True)

    df = pd.read_parquet(RAW_PATH)
    logging.info(f"Dataset raw cargado correctamente. Filas iniciales: {len(df)}")

    initial_rows = len(df)

    # Eliminar registros sin identificador único
    df = df.dropna(subset=["unique_key"])
    logging.info(f"Filas después de eliminar unique_key nulos: {len(df)}")

    # Eliminar duplicados por unique_key
    df = df.drop_duplicates(subset=["unique_key"])
    logging.info(f"Filas después de eliminar duplicados: {len(df)}")

    # Convertir columnas de fecha
    df["trip_start_timestamp"] = pd.to_datetime(df["trip_start_timestamp"], errors="coerce")
    df["trip_end_timestamp"] = pd.to_datetime(df["trip_end_timestamp"], errors="coerce")

    # Eliminar registros con fechas inválidas
    df = df.dropna(subset=["trip_start_timestamp", "trip_end_timestamp"])
    logging.info(f"Filas después de eliminar fechas inválidas: {len(df)}")

    # Convertir columnas numéricas
    numeric_columns = [
        "trip_seconds",
        "trip_miles",
        "fare",
        "tips",
        "tolls",
        "extras",
        "trip_total",
        "pickup_community_area",
        "dropoff_community_area",
    ]

    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Eliminar registros con valores críticos nulos
    critical_columns = [
        "trip_seconds",
        "trip_miles",
        "fare",
        "tips",
        "tolls",
        "extras",
        "trip_total",
    ]

    df = df.dropna(subset=critical_columns)
    logging.info(f"Filas después de eliminar nulos críticos: {len(df)}")

    # Eliminar registros fuera de rango o inconsistentes
    df = df[df["trip_seconds"] > 0]
    df = df[df["trip_miles"] >= 0]
    df = df[df["fare"] >= 0]
    df = df[df["tips"] >= 0]
    df = df[df["tolls"] >= 0]
    df = df[df["extras"] >= 0]
    df = df[df["trip_total"] >= 0]

    logging.info(f"Filas después de eliminar valores negativos o inválidos: {len(df)}")

    # Estandarizar columnas de texto
    text_columns = ["payment_type", "company"]

    for col in text_columns:
        df[col] = df[col].fillna("UNKNOWN")
        df[col] = df[col].astype(str).str.strip().str.upper()

    # Crear columnas derivadas
    df["trip_date"] = df["trip_start_timestamp"].dt.date
    df["trip_hour"] = df["trip_start_timestamp"].dt.hour
    df["trip_duration_min"] = df["trip_seconds"] / 60

    # Evitar división por cero
    df["fare_per_mile"] = df.apply(
        lambda row: row["fare"] / row["trip_miles"] if row["trip_miles"] > 0 else 0,
        axis=1,
    )

    # Guardar dataset limpio
    df.to_csv(PROCESSED_PATH, index=False)

    final_rows = len(df)
    removed_rows = initial_rows - final_rows

    logging.info(f"Dataset limpio guardado en: {PROCESSED_PATH}")
    logging.info(f"Filas finales: {final_rows}")
    logging.info(f"Filas eliminadas durante limpieza: {removed_rows}")
    logging.info("Fin de la etapa de limpieza.")

    print("Limpieza completada correctamente.")
    print(f"Filas iniciales: {initial_rows}")
    print(f"Filas finales: {final_rows}")
    print(f"Filas eliminadas: {removed_rows}")
    print(f"Archivo generado: {PROCESSED_PATH}")

    return df


if __name__ == "__main__":
    clean_data()