# Chicago Taxi Trips Data Pipeline

Pipeline de datos reproducible que ingesta, limpia, valida y carga una muestra del dataset **Chicago Taxi Trips** en PostgreSQL.  
La infraestructura de base de datos se ejecuta con Docker.

---

## Dataset

**Fuente:** Google BigQuery  
**Tabla pública:** `bigquery-public-data.chicago_taxi_trips.taxi_trips`  
**Archivo raw:** `data/raw/chicago_taxi_trips.parquet`

Para la demo funcional se utilizó una muestra de **10.000 registros** correspondientes al período entre enero y mayo de 2023.

Columnas principales utilizadas:

| Columna | Descripción |
|---|---|
| `unique_key` | Identificador único del viaje |
| `taxi_id` | Identificador del taxi |
| `trip_start_timestamp` | Fecha y hora de inicio del viaje |
| `trip_end_timestamp` | Fecha y hora de término del viaje |
| `trip_seconds` | Duración del viaje en segundos |
| `trip_miles` | Distancia del viaje en millas |
| `pickup_community_area` | Área comunitaria de origen |
| `dropoff_community_area` | Área comunitaria de destino |
| `fare` | Tarifa base |
| `tips` | Propina |
| `tolls` | Peajes |
| `extras` | Cargos extra |
| `trip_total` | Total del viaje |
| `payment_type` | Tipo de pago |
| `company` | Empresa asociada |

---

## Arquitectura del pipeline

```text
data/raw/
  └── chicago_taxi_trips.parquet
        │
        ▼  src/clean.py  (Stage 1)
data/processed/
  └── chicago_taxi_clean.csv
        │
        ▼  src/validate.py  (Stage 2)
data/validated/
  ├── chicago_taxi_validated.csv
  └── chicago_taxi_rejected.csv
data/reports/
  └── validation_report.txt
        │
        ▼  src/load.py  (Stage 3)
PostgreSQL  (contenedor Docker)
data/validated/
  ├── chicago_taxi_inserted.csv
  └── chicago_taxi_db_rejected.csv
logs/
  ├── clean.log
  ├── validate.log
  └── load.log
```

---

## Infraestructura Docker

```text
chicago_taxi_postgres — PostgreSQL 16, puerto 5432
```

Credenciales utilizadas para desarrollo local:

```text
POSTGRES_DB=chicago_taxi_db
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_PORT=5432
```

---

## 4. Requisitos previos

- Python 3.10+
- Docker Desktop
- Docker Compose
- Git

Instalar dependencias:

```bash
pip install -r requirements.txt
```

---

## Puesta en marcha

### 1. Levantar PostgreSQL

```bash
docker compose up -d
```

Verificar contenedor:

```bash
docker ps
```

Debe aparecer el contenedor:

```text
chicago_taxi_postgres
```

### 2. Ejecutar el pipeline completo

```bash
python main.py
```

### 3. Ejecutar etapas por separado

```bash
python src/clean.py
python src/validate.py
python src/load.py
```

---

## Etapa 1 — Limpieza (`src/clean.py`)

Transformaciones aplicadas:

| Transformación | Detalle |
|---|---|
| Eliminar nulos críticos | Se eliminan registros sin identificador o valores críticos nulos |
| Eliminar duplicados | Se eliminan duplicados por `unique_key` |
| Convertir fechas | `trip_start_timestamp` y `trip_end_timestamp` a formato datetime |
| Convertir numéricos | Duración, millas y montos a valores numéricos |
| Filtrar inválidos | Se eliminan duraciones negativas, millas negativas y montos negativos |
| Estandarizar texto | `payment_type` y `company` se normalizan a mayúsculas |
| Crear derivadas | `trip_date`, `trip_hour`, `trip_duration_min`, `fare_per_mile` |

**Salida:** `data/processed/chicago_taxi_clean.csv`

Resultado:

```text
Filas iniciales: 10000
Filas finales: 9225
Filas eliminadas: 775
```

---

## Etapa 2 — Validación semántica (`src/validate.py`)

Reglas de validación aplicadas:

| Regla | Descripción |
|---|---|
| `not_null:unique_key` | `unique_key` no puede ser nulo |
| `unique:unique_key` | `unique_key` debe ser único |
| `date:trip_start_timestamp` | Fecha de inicio válida |
| `date:trip_end_timestamp` | Fecha de término válida |
| `semantic:start_before_end` | La fecha de inicio no puede ser mayor que la fecha de término |
| `range:trip_seconds` | Duración mayor a 0 |
| `range:trip_miles` | Millas mayor o igual a 0 |
| `range:monetary_values` | Montos no negativos |
| `semantic:trip_total` | `trip_total` debe ser coherente con sus componentes |
| `domain:payment_type` | Tipo de pago dentro de lista válida |
| `range:community_area` | Áreas comunitarias entre 1 y 77 |

**Salidas:**

```text
data/validated/chicago_taxi_validated.csv
data/validated/chicago_taxi_rejected.csv
data/reports/validation_report.txt
```

Resultado:

```text
Registros recibidos: 9225
Registros válidos: 9219
Registros rechazados: 6
```

---

## Etapa 3 — Carga a PostgreSQL (`src/load.py`)

La carga realiza:

1. Conexión a PostgreSQL.
2. Creación de la tabla `chicago_taxi_trips` si no existe.
3. Inserción controlada de registros validados.
4. Manejo de conflictos mediante `ON CONFLICT (unique_key) DO NOTHING`.
5. Generación de archivos de insertados y rechazados por base de datos.
6. Registro de ejecución en `logs/load.log`.

### Tabla en PostgreSQL

El DDL de la tabla se encuentra en:

```text
sql/create_table.sql
```

Tabla principal:

```sql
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
```

**Salidas:**

```text
data/validated/chicago_taxi_inserted.csv
data/validated/chicago_taxi_db_rejected.csv
logs/load.log
```

Resultado:

```text
Registros enviados a PostgreSQL: 9219
```

---

## Verificación en PostgreSQL

Ingresar al contenedor:

```bash
docker exec -it chicago_taxi_postgres psql -U postgres -d chicago_taxi_db
```

Consultar registros cargados:

```sql
SELECT COUNT(*) FROM chicago_taxi_trips;
```

Consultar muestra:

```sql
SELECT 
    unique_key,
    trip_start_timestamp,
    trip_miles,
    fare,
    trip_total,
    payment_type
FROM chicago_taxi_trips
LIMIT 10;
```

Salir de PostgreSQL:

```sql
\q
```

---

## KPIs del pipeline

| KPI | Resultado |
|---|---:|
| Registros raw | 10000 |
| Registros después de limpieza | 9225 |
| Registros eliminados en limpieza | 775 |
| Registros validados | 9219 |
| Registros rechazados | 6 |
| Registros cargados en PostgreSQL | 9219 |
| Errores de carga a BD | 0 |

---

## Estructura de archivos

```text
pipeline_chicago_taxi/
├── data/
│   ├── raw/
│   │   └── chicago_taxi_trips.parquet
│   ├── processed/
│   │   └── chicago_taxi_clean.csv
│   ├── validated/
│   │   ├── chicago_taxi_validated.csv
│   │   ├── chicago_taxi_rejected.csv
│   │   ├── chicago_taxi_inserted.csv
│   │   └── chicago_taxi_db_rejected.csv
│   └── reports/
│       └── validation_report.txt
├── logs/
│   ├── clean.log
│   ├── validate.log
│   └── load.log
├── sql/
│   └── create_table.sql
├── src/
│   ├── clean.py
│   ├── validate.py
│   └── load.py
├── main.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Seguridad y trazabilidad

- Separación entre datos raw, procesados, validados, insertados y rechazados.
- Validación previa antes de la carga a PostgreSQL.
- Restricciones en la tabla mediante clave primaria y checks.
- Logs por etapa en la carpeta `logs/`.
- Aislamiento de PostgreSQL mediante Docker.
- Manejo de errores durante la carga.

---