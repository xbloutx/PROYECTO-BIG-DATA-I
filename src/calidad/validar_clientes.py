"""Reglas de calidad de la tabla `clientes` (contrato de datos v1.0).

Solo usa pandas: si una regla no se cumple, lanza ValueError y el generador se para.
"""
import pandas as pd

CCAA_VALIDAS = {"andalucia", "aragon", "asturias", "baleares", "canarias", "cantabria",
                "castilla_y_leon", "castilla_la_mancha", "cataluna", "c_valenciana",
                "extremadura", "galicia", "madrid", "murcia", "navarra", "pais_vasco",
                "la_rioja", "ceuta", "melilla"}
LABORAL_VALIDAS = {"empleado", "autonomo", "desempleado", "jubilado", "estudiante"}
COLUMNAS = ["id_cliente", "edad", "ccaa", "tamano_hogar", "situacion_laboral",
            "antiguedad_laboral_anios", "ingresos_mensuales_hogar_eur", "gastos_fijos_mensuales_eur",
            "deuda_total_eur", "patrimonio_eur", "en_fichero_morosidad", "fecha_alta"]
IMPORTES = ["ingresos_mensuales_hogar_eur", "gastos_fijos_mensuales_eur",
            "deuda_total_eur", "patrimonio_eur"]
# Ventana de datos del contrato (sección 2), igual que en parametros.yaml
FECHA_INICIO = pd.Timestamp("2019-01-01")
FECHA_REFERENCIA = pd.Timestamp("2026-12-31")


def validar(df: pd.DataFrame) -> pd.DataFrame:
    if list(df.columns) != COLUMNAS:
        raise ValueError(f"Columnas distintas al contrato: {list(df.columns)}")

    # Clave: sin nulos, sin duplicados y con formato CLI-0000001
    if df["id_cliente"].isna().any() or df["id_cliente"].duplicated().any():
        raise ValueError("id_cliente tiene nulos o duplicados")
    if not df["id_cliente"].str.fullmatch(r"CLI-\d{7}").all():
        raise ValueError("id_cliente no sigue el formato CLI-NNNNNNN")

    # Columnas obligatorias sin nulos (patrimonio es la única opcional)
    obligatorias = [c for c in COLUMNAS if c != "patrimonio_eur"]
    if df[obligatorias].isna().any().any():
        raise ValueError("Hay nulos en columnas obligatorias")
    if df["patrimonio_eur"].isna().mean() >= 0.05:
        raise ValueError("Más del 5 % de nulos en patrimonio_eur")

    # Rangos y categorías
    if not df["edad"].between(18, 100).all():
        raise ValueError("edad fuera de 18-100")
    if not df["tamano_hogar"].between(1, 6).all():
        raise ValueError("tamano_hogar fuera de 1-6")
    if not df["ccaa"].isin(CCAA_VALIDAS).all():
        raise ValueError(f"CCAA no válidas: {set(df['ccaa']) - CCAA_VALIDAS}")
    if not df["situacion_laboral"].isin(LABORAL_VALIDAS).all():
        raise ValueError(f"situacion_laboral no válida: {set(df['situacion_laboral']) - LABORAL_VALIDAS}")
    if not df["antiguedad_laboral_anios"].between(0, df["edad"] - 18).all():
        raise ValueError("antiguedad_laboral_anios fuera de 0 - (edad-18)")
    if (df[IMPORTES] < 0).any().any():
        raise ValueError("Hay importes negativos")
    if df["en_fichero_morosidad"].dtype != bool:
        raise ValueError("en_fichero_morosidad no es booleana")
    if not df["fecha_alta"].between(FECHA_INICIO, FECHA_REFERENCIA).all():
        raise ValueError("fecha_alta fuera de la ventana 2019-01-01 / 2026-12-31")

    print("✔ clientes cumple el contrato de datos")
    return df