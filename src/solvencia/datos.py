"""
Resumen Rapido

No fija db, localhost ni un puerto como tal.
Utiliza DB_HOST, DB_PORT y variables presentes en PSQL
Permite el entreno desde docker(psql)
Permite trabajar local usando parquet
"""

#Solucin a un problema "quoted name" q se encontro a la hora de ejecucuion de los notebooks

"""Carga de datos para el modelo de solvencia."""
import os
from pathlib import Path

import pandas as pd
from sqlalchemy import URL, create_engine
from sqlalchemy.exc import SQLAlchemyError


RAIZ = Path(__file__).resolve().parents[2]
CARPETA_RAW = RAIZ / "data" / "raw"


def crear_engine_desde_entorno():
    """Crea la conexión usando solamente variables de entorno."""

    nombres = [
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_DB",
        "DB_HOST",
        "DB_PORT",
    ]

    configuracion = {
        nombre: os.getenv(nombre)
        for nombre in nombres
    }

    faltantes = [
        nombre
        for nombre, valor in configuracion.items()
        if not valor
    ]

    if faltantes:
        return None

    url = URL.create(
        "postgresql+psycopg2",
        username=configuracion["POSTGRES_USER"],
        password=configuracion["POSTGRES_PASSWORD"],
        host=configuracion["DB_HOST"],
        port=int(configuracion["DB_PORT"]),
        database=configuracion["POSTGRES_DB"],
    )

    return create_engine(url)


def normalizar_columnas(tabla: pd.DataFrame) -> pd.DataFrame:
    """Convierte todos los nombres de columna a cadenas normales."""

    tabla = tabla.copy()
    tabla.columns = tabla.columns.map(str)

    return tabla


def cargar_clientes_y_encargos():
    """Carga las tablas necesarias para entrenar el modelo."""

    engine = crear_engine_desde_entorno()

    if engine is not None:
        try:
            clientes = pd.read_sql_table(
                "clientes",
                engine,
                schema="public",
            )

            encargos = pd.read_sql_table(
                "encargos",
                engine,
                schema="public",
            )

            return (
                normalizar_columnas(clientes),
                normalizar_columnas(encargos),
            )

        except SQLAlchemyError as error:
            print(
                "No se ha podido leer PostgreSQL. "
                f"Se usarán los parquet: {error.__class__.__name__}"
            )

        finally:
            engine.dispose()

    ruta_clientes = CARPETA_RAW / "clientes.parquet"
    ruta_encargos = CARPETA_RAW / "encargos.parquet"

    if not ruta_clientes.exists():
        raise FileNotFoundError(
            "No existe data/raw/clientes.parquet. "
            "Ejecuta primero el proceso de ingesta."
        )

    if not ruta_encargos.exists():
        raise FileNotFoundError(
            "No existe data/raw/encargos.parquet. "
            "Ejecuta primero el proceso de ingesta."
        )

    clientes = pd.read_parquet(ruta_clientes)
    encargos = pd.read_parquet(ruta_encargos)

    return (
        normalizar_columnas(clientes),
        normalizar_columnas(encargos),
    )