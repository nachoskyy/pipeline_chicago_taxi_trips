import os
import logging
import pandas as pd


PROCESSED_PATH = "data/processed/chicago_taxi_clean.csv"
VALIDATED_PATH = "data/validated/chicago_taxi_validated.csv"
REJECTED_PATH = "data/validated/chicago_taxi_rejected.csv"
REPORT_PATH = "data/reports/validation_report.txt"
LOG_PATH = "logs/validate.log"


REQUIRED_COLUMNS = [
    "unique_key",
    "taxi_id",
    "trip_start_timestamp",
    "trip_end_timestamp",
    "trip_seconds",
    "trip_miles",
    "fare",
    "tips",
    "tolls",
    "extras",
    "trip_total",
    "payment_type",
    "company",
]


VALID_PAYMENT_TYPES = [
    "CASH",
    "CREDIT CARD",
    "MOBILE",
    "PRCARD",
    "PREPAID",
    "DISPUTE",
    "NO CHARGE",
    "UNKNOWN",
]


def setup_logging():
    os.makedirs("logs", exist_ok=True)

    logging.basicConfig(
        filename=LOG_PATH,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        filemode="w",
    )


def add_error(errors, condition, message):
    errors.loc[condition, "validation_error"] = (
        errors.loc[condition, "validation_error"].fillna("") + message + " | "
    )


def validate_data():
    setup_logging()

    logging.info("Inicio de la etapa de validación estructural y semántica.")

    os.makedirs("data/validated", exist_ok=True)
    os.makedirs("data/reports", exist_ok=True)

    df = pd.read_csv(PROCESSED_PATH)

    initial_rows = len(df)
    logging.info(f"Dataset limpio cargado correctamente. Filas recibidas: {initial_rows}")

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in df.columns]

    if missing_columns:
        error_message = f"Faltan columnas obligatorias: {missing_columns}"
        logging.error(error_message)
        raise ValueError(error_message)

    # Crear columna auxiliar para registrar errores
    errors = pd.DataFrame(index=df.index)
    errors["validation_error"] = ""

    # Conversión de tipos
    df["trip_start_timestamp"] = pd.to_datetime(df["trip_start_timestamp"], errors="coerce")
    df["trip_end_timestamp"] = pd.to_datetime(df["trip_end_timestamp"], errors="coerce")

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
        "trip_hour",
        "trip_duration_min",
        "fare_per_mile",
    ]

    for col in numeric_columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Validaciones estructurales
    add_error(errors, df["unique_key"].isna(), "unique_key nulo")
    add_error(errors, df["unique_key"].duplicated(keep=False), "unique_key duplicado")

    # Validaciones de fechas
    add_error(errors, df["trip_start_timestamp"].isna(), "fecha inicio inválida")
    add_error(errors, df["trip_end_timestamp"].isna(), "fecha fin inválida")
    add_error(
        errors,
        df["trip_start_timestamp"] > df["trip_end_timestamp"],
        "fecha inicio mayor que fecha fin",
    )

    # Validaciones numéricas
    add_error(errors, df["trip_seconds"].isna(), "trip_seconds inválido")
    add_error(errors, df["trip_seconds"] <= 0, "trip_seconds menor o igual a cero")

    add_error(errors, df["trip_miles"].isna(), "trip_miles inválido")
    add_error(errors, df["trip_miles"] < 0, "trip_miles negativo")

    monetary_columns = ["fare", "tips", "tolls", "extras", "trip_total"]

    for col in monetary_columns:
        add_error(errors, df[col].isna(), f"{col} inválido")
        add_error(errors, df[col] < 0, f"{col} negativo")

    # Validación de coherencia del total
    calculated_total = df["fare"] + df["tips"] + df["tolls"] + df["extras"]
    difference = (df["trip_total"] - calculated_total).abs()

    add_error(
        errors,
        difference > 1.0,
        "trip_total no coincide con fare + tips + tolls + extras",
    )

    # Validación semántica de payment_type
    df["payment_type"] = df["payment_type"].fillna("UNKNOWN").astype(str).str.strip().str.upper()

    add_error(
        errors,
        ~df["payment_type"].isin(VALID_PAYMENT_TYPES),
        "payment_type fuera de lista válida",
    )

    # Validación de áreas comunitarias de Chicago
    if "pickup_community_area" in df.columns:
        add_error(
            errors,
            df["pickup_community_area"].notna()
            & ((df["pickup_community_area"] < 1) | (df["pickup_community_area"] > 77)),
            "pickup_community_area fuera de rango",
        )

    if "dropoff_community_area" in df.columns:
        add_error(
            errors,
            df["dropoff_community_area"].notna()
            & ((df["dropoff_community_area"] < 1) | (df["dropoff_community_area"] > 77)),
            "dropoff_community_area fuera de rango",
        )

    # Separar válidos y rechazados
    has_error = errors["validation_error"].str.strip() != ""

    df_valid = df[~has_error].copy()
    df_rejected = df[has_error].copy()
    df_rejected["validation_error"] = errors.loc[has_error, "validation_error"].str.rstrip(" | ")

    # Guardar archivos
    df_valid.to_csv(VALIDATED_PATH, index=False)
    df_rejected.to_csv(REJECTED_PATH, index=False)

    valid_rows = len(df_valid)
    rejected_rows = len(df_rejected)

    # Generar reporte
    error_summary = (
        df_rejected["validation_error"]
        .str.split(" | ", regex=False)
        .explode()
        .value_counts()
        if rejected_rows > 0
        else pd.Series(dtype=int)
    )

    with open(REPORT_PATH, "w", encoding="utf-8") as report:
        report.write("Reporte de validación estructural y semántica\n")
        report.write("Dataset: Chicago Taxi Trips\n")
        report.write("=" * 55 + "\n\n")
        report.write(f"Registros recibidos desde limpieza: {initial_rows}\n")
        report.write(f"Registros válidos: {valid_rows}\n")
        report.write(f"Registros rechazados: {rejected_rows}\n\n")

        report.write("Reglas aplicadas:\n")
        report.write("- Verificación de columnas obligatorias.\n")
        report.write("- Validación de unique_key no nulo y único.\n")
        report.write("- Validación de fechas de inicio y término del viaje.\n")
        report.write("- Validación de duración positiva del viaje.\n")
        report.write("- Validación de millas no negativas.\n")
        report.write("- Validación de montos monetarios no negativos.\n")
        report.write("- Validación de coherencia entre trip_total y componentes monetarios.\n")
        report.write("- Validación de payment_type contra lista permitida.\n")
        report.write("- Validación de áreas comunitarias de Chicago en rango 1 a 77.\n\n")

        report.write("Resumen de errores detectados:\n")
        if rejected_rows > 0:
            for error, count in error_summary.items():
                report.write(f"- {error}: {count}\n")
        else:
            report.write("- No se detectaron errores.\n")

    logging.info(f"Registros válidos: {valid_rows}")
    logging.info(f"Registros rechazados: {rejected_rows}")
    logging.info(f"Archivo validado generado en: {VALIDATED_PATH}")
    logging.info(f"Archivo de rechazados generado en: {REJECTED_PATH}")
    logging.info(f"Reporte generado en: {REPORT_PATH}")
    logging.info("Fin de la etapa de validación.")

    print("Validación completada correctamente.")
    print(f"Registros recibidos: {initial_rows}")
    print(f"Registros válidos: {valid_rows}")
    print(f"Registros rechazados: {rejected_rows}")
    print(f"Archivo validado: {VALIDATED_PATH}")
    print(f"Archivo de rechazados: {REJECTED_PATH}")
    print(f"Reporte: {REPORT_PATH}")

    return df_valid, df_rejected


if __name__ == "__main__":
    validate_data()