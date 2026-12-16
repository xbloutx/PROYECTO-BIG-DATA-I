"""Creación de variables para el modelo de solvencia."""
# Se crean las variables que se utilizaran en entrenamiento y en produccion
from pathlib import Path

import numpy as np
import pandas as pd
import yaml


RAIZ = Path(__file__).resolve().parents[2]
PARAMETROS = RAIZ / "src" / "ingesta" / "parametros.yaml"

params = yaml.safe_load(
    PARAMETROS.read_text(encoding="utf-8")
)

FECHA_REFERENCIA = pd.Timestamp(
    params["fecha_referencia"]
)


COLUMNAS_CLIENTE = [
    "id_cliente",
    "edad",
    "ccaa",
    "tamano_hogar",
    "situacion_laboral",
    "antiguedad_laboral_anios",
    "ingresos_mensuales_hogar_eur",
    "gastos_fijos_mensuales_eur",
    "deuda_total_eur",
    "patrimonio_eur",
    "en_fichero_morosidad",
]

COLUMNAS_ENCARGO = [
    "id_cliente",
    "fecha_encargo",
    "tipo_servicio",
    "materia",
    "honorarios_eur",
    "numero_cuotas",
    "cuota_mensual_eur",
]

COLUMNAS_NUMERICAS = [
    "edad_encargo",
    "tamano_hogar",
    "antiguedad_laboral_anios",
    "ingresos_mensuales_hogar_eur",
    "gastos_fijos_mensuales_eur",
    "deuda_total_eur",
    "patrimonio_eur",
    "en_fichero_morosidad",
    "honorarios_eur",
    "numero_cuotas",
    "cuota_mensual_eur",
    "renta_disponible",
    "ingresos_por_persona",
    "ratio_gastos",
    "ratio_deuda",
    "ratio_cuota",
    "patrimonio_desconocido",
]

COLUMNAS_CATEGORICAS = [
    "ccaa",
    "situacion_laboral",
    "tipo_servicio",
    "materia",
]

COLUMNAS_MODELO = (
    COLUMNAS_NUMERICAS
    + COLUMNAS_CATEGORICAS
)


def comprobar_columnas(
    tabla: pd.DataFrame,
    requeridas: list[str],
    nombre: str,
) -> None:
    """Comprueba que una tabla tenga las columnas necesarias."""

    faltantes = sorted(
        set(requeridas) - set(tabla.columns)
    )

    if faltantes:
        raise ValueError(
            f"Faltan columnas en {nombre}: {faltantes}"
        )

# seutiliza desde entrenar.py y predecir.py, en los tet y en la api
def construir_features(
    clientes: pd.DataFrame,
    encargos: pd.DataFrame,
) -> pd.DataFrame:
    """Genera las variables observables utilizadas por el modelo."""

    comprobar_columnas(
        clientes,
        COLUMNAS_CLIENTE,
        "clientes",
    )

    comprobar_columnas(
        encargos,
        COLUMNAS_ENCARGO,
        "encargos",
    )

    datos = encargos.merge(
        clientes,
        on="id_cliente",
        how="left",
        validate="many_to_one",
        sort=False,
    )

    if datos["edad"].isna().any():
        raise ValueError(
            "Hay encargos relacionados con clientes inexistentes"
        )

    columnas_importes = [
        "ingresos_mensuales_hogar_eur",
        "gastos_fijos_mensuales_eur",
        "deuda_total_eur",
        "patrimonio_eur",
        "honorarios_eur",
        "cuota_mensual_eur",
    ]

    for columna in columnas_importes:
        datos[columna] = pd.to_numeric(
            datos[columna],
            errors="coerce",
        )

    datos["fecha_encargo"] = pd.to_datetime(
        datos["fecha_encargo"]
    )

    # La edad original está calculada en la fecha de referencia.
    # Restamos los años transcurridos desde cada encargo.
    anios_hasta_referencia = np.floor(
        (
            FECHA_REFERENCIA
            - datos["fecha_encargo"]
        ).dt.days / 365.25
    )

    datos["edad_encargo"] = (
        datos["edad"]
        - anios_hasta_referencia
    ).clip(lower=18, upper=100)

    ingresos = datos[
        "ingresos_mensuales_hogar_eur"
    ].replace(0, np.nan)

    datos["renta_disponible"] = (
        datos["ingresos_mensuales_hogar_eur"]
        - datos["gastos_fijos_mensuales_eur"]
    )

    datos["ingresos_por_persona"] = (
        datos["ingresos_mensuales_hogar_eur"]
        / datos["tamano_hogar"]
    )

    datos["ratio_gastos"] = (
        datos["gastos_fijos_mensuales_eur"]
        / ingresos
    )

    datos["ratio_deuda"] = (
        datos["deuda_total_eur"]
        / (ingresos * 12)
    )

    datos["ratio_cuota"] = (
        datos["cuota_mensual_eur"]
        / ingresos
    )

    datos["patrimonio_desconocido"] = (
        datos["patrimonio_eur"]
        .isna()
        .astype(int)
    )

    datos["en_fichero_morosidad"] = (
        datos["en_fichero_morosidad"]
        .astype(int)
    )

    return datos[COLUMNAS_MODELO].copy()