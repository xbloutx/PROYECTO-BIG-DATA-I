"""Datos pequeños y deterministas para los tests.

Las tablas del INE se construyen en memoria: ningún test hace peticiones de red.
"""
from pathlib import Path

import pandas as pd
import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[1]
PARAMETROS_REALES = RAIZ / "src" / "ingesta" / "parametros.yaml"


@pytest.fixture
def parametros() -> dict:
    """Parámetros reducidos: tres CCAA y hogares de una a tres personas."""
    return {
        "semilla": 7,
        "n_clientes": 50,
        "fecha_inicio_datos": "2019-01-01",
        "fecha_referencia": "2026-12-31",
        "renta_media_hogar_anual_eur": 36000,
        "peso_ccaa": {"madrid": 50.0, "galicia": 30.0, "ceuta": 20.0},
        "factor_renta_ccaa": {"madrid": 1.2, "galicia": 0.95, "ceuta": 1.1},
        "peso_tamano_hogar": {1: 40, 2: 35, 3: 25},
        "factor_renta_tamano": {1: 0.55, 2: 0.98, 3: 1.22},
        "factor_renta_laboral": {
            "empleado": 1.1,
            "autonomo": 1.05,
            "desempleado": 0.55,
            "jubilado": 0.8,
            "estudiante": 0.6,
        },
        "sigma_log_renta": 0.55,
        "prob_tener_deuda": 0.5,
        "prob_patrimonio_nulo": 0.03,
    }


@pytest.fixture
def parametros_reales() -> dict:
    """Los parámetros que usa el generador fuera de los tests."""
    return yaml.safe_load(PARAMETROS_REALES.read_text())


@pytest.fixture
def clientes_validos() -> pd.DataFrame:
    """Cuatro clientes que cumplen todas las reglas del contrato de datos."""
    return pd.DataFrame({
        "id_cliente": ["CLI-0000001", "CLI-0000002", "CLI-0000003", "CLI-0000004"],
        "edad": [18, 34, 67, 100],
        "ccaa": ["madrid", "galicia", "ceuta", "cataluna"],
        "tamano_hogar": [1, 2, 4, 6],
        "situacion_laboral": ["estudiante", "empleado", "jubilado", "autonomo"],
        "antiguedad_laboral_anios": [0, 16, 0, 30],
        "ingresos_mensuales_hogar_eur": [900.0, 2100.5, 1500.0, 4200.0],
        "gastos_fijos_mensuales_eur": [600.0, 1200.0, 800.0, 2500.0],
        "deuda_total_eur": [0.0, 15000.0, 0.0, 90000.0],
        "patrimonio_eur": [1000.0, 50000.0, 120000.0, 300000.0],
        "en_fichero_morosidad": [False, True, False, False],
        "fecha_alta": pd.to_datetime(["2019-01-01", "2025-06-30", "2023-11-02", "2026-12-31"]),
    })


_RENTA_TOTAL_NACIONAL = 40000.0


@pytest.fixture
def renta_total_nacional() -> float:
    """Renta media por hogar de España en las tablas simuladas."""
    return _RENTA_TOTAL_NACIONAL


@pytest.fixture
def tabla_ine_ccaa() -> pd.DataFrame:
    """Tabla 49146 simulada: renta por hogar y comunidad autónoma.

    Incluye las filas que `renta_hogar` tiene que descartar: un año anterior,
    la serie con alquiler imputado, una serie que no es por hogar y un valor vacío.
    """
    filas = [
        ("Total Nacional. Renta neta media por hogar.", 2024, _RENTA_TOTAL_NACIONAL),
        ("Total Nacional. Renta neta media por hogar.", 2023, 38000.0),
        ("Total Nacional. Renta neta media por unidad de consumo.", 2024, 17000.0),
        ("Madrid. Renta neta media por hogar.", 2024, 48000.0),
        ("Madrid. Renta neta media por hogar (incluyendo alquiler imputado).", 2024, 52000.0),
        ("Illes Balears. Renta neta media por hogar.", 2024, 44000.0),
        ("Castilla y León. Renta neta media por hogar.", 2024, 36000.0),
        ("Galicia. Renta neta media por hogar.", 2024, 38000.0),
        ("Extremadura. Renta neta media por hogar.", 2024, None),
    ]
    return _tabla_ine(filas)


@pytest.fixture
def tabla_ine_tamano() -> pd.DataFrame:
    """Tabla 9950 simulada: renta por hogar y tamaño del hogar, sin el tramo de 6."""
    filas = [
        ("1 persona. Renta neta media por hogar.", 2024, 22000.0),
        ("2 personas. Renta neta media por hogar.", 2024, 39200.0),
        ("3 personas. Renta neta media por hogar.", 2024, 48800.0),
        ("4 personas. Renta neta media por hogar.", 2024, 55200.0),
        ("5 o más personas. Renta neta media por hogar.", 2024, 57200.0),
        ("5 o más personas. Renta neta media por hogar.", 2023, 54000.0),
    ]
    return _tabla_ine(filas)


def _tabla_ine(filas: list[tuple[str, int, float | None]]) -> pd.DataFrame:
    """Mismo esquema que deja `descargar_ine.py` en `data/ine_<id>.csv`."""
    return pd.DataFrame(
        [{"serie": serie, "anyo": anyo, "periodo": 12, "valor": valor} for serie, anyo, valor in filas]
    )
