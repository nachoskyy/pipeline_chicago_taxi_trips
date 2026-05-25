import os
import logging
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values


VALIDATED_PATH = "data/validated/chicago_taxi_validated.csv"
INSERTED_PATH = "data/validated/chicago_taxi_inserted.csv"
DB_REJECTED_PATH = "data/validated/chicago_taxi_db_rejected.csv"
LOG_PATH = "logs/load.log"


DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "database": "chicago_taxi_db",
    "user": "postgres",
    "password": "postgres",
}


CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS chicago_taxi_trips (
    unique_key TEXT PRIMARY KEY,
    taxi_id TEXT,
    trip_start_timestamp TIMESTAMP NOT NULL,
    trip_end_timestamp TIMESTAMP NOT NULL,
    trip_seconds NUMERIC CHECK (trip_seconds > 0),
    trip_miles NUMERIC CHECK (trip_miles >= 0),
    pickup_community_area NUMERIC,
    dropoff_community_area NUMERIC,
    fare NUMERIC CHECK (fare >= 0),
    tips NUMERIC CHECK (tips >= 0),
    tolls NUMERIC CHECK (tolls >= 0),
    extras NUMERIC CHECK (extras >= 0),
    trip_total NUMERIC CHECK (trip_total >= 0),
    payment_type TEXT,
    company TEXT,
    trip_date DATE,
    trip_hour NUMERIC,
    trip_duration_min NUMERIC,
    fare_per_mile NUMERIC,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


INSERT_SQL = """
INSERT INTO chicago_taxi_trips (
    unique_key,
    taxi_id,
    trip_start_timestamp,
    trip_end_timestamp,
    trip_seconds,
    trip_miles,
    pickup_community_area,
    dropoff_community_area,
    fare,
    tips,
    tolls,
    extras,
    trip_total,
    payment_type,
    company,
    trip_date,
    trip_hour,
    trip_duration_min,
    fare_per_mile
)
VALUES %s
ON CONFLICT (unique_key) DO NOTHING;
"""


COLUMNS_TO_INSERT = [
    "unique_key",
    "taxi_id",
    "trip_start_timestamp",
    "trip_end_timestamp",
    "trip_seconds",
    "trip_miles",
    "pickup_community_area",
    "dropoff_community_area",
    "fare",
    "tips",
    "tolls",
    "extras",
    "trip_total",
    "payment_type",
    "company",
    "trip_date",
    "trip_hour",
    "trip_duration_min",
    "fare_per_mile",
]


def setup_logging():
    os.makedirs("logs", exist_ok = True)

    logging.basicConfig(
        filename = LOG_PATH,
        level = logging.INFO,
        format = "%(asctime)s - %(levelname)s - %(message)s",
        filemode = "w",
    )


def connect_db():
    return psycopg2.connect(**DB_CONFIG)


def load_data():
    setup_logging()

    logging.info("Inicio de la etapa de carga a PostgreSQL.")

    os.makedirs("data/validated", exist_ok = True)

    df = pd.read_csv(VALIDATED_PATH)
    initial_rows = len(df)

    logging.info(f"Dataset validado cargado correctamente. Registros a insertar: {initial_rows}")

    missing_columns = [col for col in COLUMNS_TO_INSERT if col not in df.columns]

    if missing_columns:
        error_message = f"Faltan columnas para la carga: {missing_columns}"
        logging.error(error_message)
        raise ValueError(error_message)

    df_to_insert = df[COLUMNS_TO_INSERT].where(pd.notnull(df[COLUMNS_TO_INSERT]), None)

    try:
        conn = connect_db()
        conn.autocommit = False
        cursor = conn.cursor()

        logging.info("Conexión a PostgreSQL establecida correctamente.")

        cursor.execute(CREATE_TABLE_SQL)
        logging.info("Tabla chicago_taxi_trips creada o verificada correctamente.")

        records = [tuple(row) for row in df_to_insert.to_numpy()]

        execute_values(cursor, INSERT_SQL, records, page_size = 1000)

        conn.commit()

        df_to_insert.to_csv(INSERTED_PATH, index = False)

        pd.DataFrame(columns = list(df_to_insert.columns) + ["db_error"]).to_csv(
            DB_REJECTED_PATH,
            index = False,
        )

        logging.info(f"Carga completada correctamente. Registros procesados: {initial_rows}")
        logging.info(f"Archivo de insertados generado en: {INSERTED_PATH}")
        logging.info(f"Archivo de rechazados por BD generado en: {DB_REJECTED_PATH}")

        print("Carga a PostgreSQL completada correctamente.")
        print(f"Registros enviados a PostgreSQL: {initial_rows}")
        print(f"Archivo de insertados: {INSERTED_PATH}")
        print(f"Archivo de rechazados por BD: {DB_REJECTED_PATH}")

    except Exception as error:
        logging.error(f"Error durante la carga a PostgreSQL: {error}")

        rejected = df_to_insert.copy()
        rejected["db_error"] = str(error)
        rejected.to_csv(DB_REJECTED_PATH, index = False)

        print("Error durante la carga a PostgreSQL.")
        print(error)
        print(f"Registros rechazados guardados en: {DB_REJECTED_PATH}")

        if "conn" in locals():
            conn.rollback()

    finally:
        if "cursor" in locals():
            cursor.close()

        if "conn" in locals():
            conn.close()

        logging.info("Conexión a PostgreSQL cerrada.")
        logging.info("Fin de la etapa de carga.")


if __name__ == "__main__":
    load_data()