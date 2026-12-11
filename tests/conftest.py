"""Datos pequeños y deterministas para los tests."""
from pathlib import Path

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
