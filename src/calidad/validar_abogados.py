"""Reglas de calidad de la tabla `abogados` (contrato de datos v1.0, sección 4.2).

Solo usa pandas: si una regla no se cumple, lanza ValueError y el generador se para.
"""
import pandas as pd

from src.calidad.validar_clientes import CCAA_VALIDAS, FECHA_REFERENCIA

ESPECIALIDADES_VALIDAS = {"civil", "familia", "mercantil", "penal", "laboral", "administrativo"}
COLUMNAS = ["id_abogado", "anios_experiencia", "especialidad", "ccaa", "fecha_alta_despacho"]
INICIO_ALTAS = pd.Timestamp("2010-01-01")


def validar(df: pd.DataFrame) -> pd.DataFrame:
    if list(df.columns) != COLUMNAS:
        raise ValueError(f"Columnas distintas al contrato: {list(df.columns)}")

    # Clave: sin nulos, sin duplicados y con formato ABG-00001
    if df["id_abogado"].isna().any() or df["id_abogado"].duplicated().any():
        raise ValueError("id_abogado tiene nulos o duplicados")
    if not df["id_abogado"].str.fullmatch(r"ABG-\d{5}").all():
        raise ValueError("id_abogado no sigue el formato ABG-NNNNN")

    # Ninguna columna admite nulos
    if df[COLUMNAS].isna().any().any():
        raise ValueError("Hay nulos en la tabla abogados")

    # Rangos y categorías
    if not df["anios_experiencia"].between(0, 45).all():
        raise ValueError("anios_experiencia fuera de 0-45")
    if not df["especialidad"].isin(ESPECIALIDADES_VALIDAS).all():
        raise ValueError(f"especialidad no válida: {set(df['especialidad']) - ESPECIALIDADES_VALIDAS}")
    if not df["ccaa"].isin(CCAA_VALIDAS).all():
        raise ValueError(f"CCAA no válidas: {set(df['ccaa']) - CCAA_VALIDAS}")

    # Fechas: dentro de la ventana y nunca antes de empezar la carrera
    if not df["fecha_alta_despacho"].between(INICIO_ALTAS, FECHA_REFERENCIA).all():
        raise ValueError("fecha_alta_despacho fuera de 2010-01-01 / 2026-12-31")
    inicio_carrera = (FECHA_REFERENCIA - pd.to_timedelta(df["anios_experiencia"] * 365.25, unit="D")).dt.normalize()
    if (df["fecha_alta_despacho"] < inicio_carrera).any():
        raise ValueError("Hay altas en el despacho anteriores al inicio de la carrera")

    print("✔ abogados cumple el contrato de datos")
    return df