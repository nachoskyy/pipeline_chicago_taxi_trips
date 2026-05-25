from src.clean import clean_data
from src.validate import validate_data
from src.load import load_data

def main():
    print("=" * 60)
    print("Inicio Pipeline DataOPS - Chicago Taxi Trips")
    print("=" * 60)

    print ("\n[1/3] Ejecutando limpieza y transformacion...")
    clean_data()

    print("\n[2/3] Ejecutando validacion estructural y semantica...")
    validate_data()

    print("\n[3/3] Ejecutando carga a PostgreSQL...")
    load_data()

    print("\n" + "=" * 60)
    print("Pipeline finalizado correctamente")
    print("=" * 60)

if __name__ == "__main__":
    main()