"""Generador sintético de la tabla `abogados` (contrato de datos v1.0, sección 4.2).

Uso:
    python -m src.ingesta.generar_abogados          # genera data/raw/abogados.parquet
    python -m src.ingesta.generar_abogados --db     # además lo carga en Postgres
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.ingesta.generar_clientes import _elegir, cargar_en_postgres
from src.calidad.validar_abogados import validar

RAIZ = Path(__file__).resolve().parents[2]
PARAMS = Path(__file__).with_name("parametros.yaml")
# Ventana de altas en el despacho (contrato 4.2)
INICIO_ALTAS = pd.Timestamp("2010-01-01")
FIN_ALTAS = pd.Timestamp("2025-12-31")


def generar_abogados(n: int, params: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(params["semilla"] + params["desplazamiento_semilla_abogados"])

    experiencia = np.clip(np.round(rng.gamma(2, 6, n)), 0, 45).astype(int)
    especialidad = _elegir(rng, params["peso_especialidad"], n)
    ccaa = _elegir(rng, params["peso_ccaa"], n)

    # Latente H (contrato sección 3): la experiencia ayuda, con rendimientos decrecientes
    log_exp = np.log1p(experiencia)
    z_exp = (log_exp - log_exp.mean()) / log_exp.std()
    habilidad = 0.4 * z_exp + np.sqrt(0.84) * rng.normal(0, 1, n)

    # Alta en el despacho: después de empezar la carrera y dentro de 2010-2025
    ref = pd.Timestamp(params["fecha_referencia"])
    inicio_carrera = (ref - pd.to_timedelta(experiencia * 365.25, unit="D")).normalize()
    desde = inicio_carrera.where(inicio_carrera > INICIO_ALTAS, INICIO_ALTAS)
    dias = (((FIN_ALTAS - desde).days + 1) * rng.random(n)).astype(int)
    fecha_alta = desde + pd.to_timedelta(dias, unit="D")
    fecha_alta = fecha_alta.where(inicio_carrera <= FIN_ALTAS, inicio_carrera)

    ids = [f"ABG-{i:05d}" for i in range(1, n + 1)]
    abogados = pd.DataFrame({
        "id_abogado": ids,
        "anios_experiencia": experiencia,
        "especialidad": especialidad,
        "ccaa": ccaa,
        "fecha_alta_despacho": fecha_alta,
    })
    latentes = pd.DataFrame({"id_abogado": ids, "habilidad": habilidad})
    return abogados, latentes


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=None, help="número de abogados")
    ap.add_argument("--db", action="store_true", help="cargar también en Postgres")
    args = ap.parse_args()

    params = yaml.safe_load(PARAMS.read_text())
    n = args.n or max(30, params["n_clientes"] // 25)
    abogados, latentes = generar_abogados(n, params)
    validar(abogados)

    raw = RAIZ / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    abogados.to_parquet(raw / "abogados.parquet", index=False)
    latentes.to_parquet(raw / "latentes_abogados.parquet", index=False)
    print(f"{len(abogados)} abogados -> data/raw/abogados.parquet (+ latentes_abogados.parquet)")
    print(abogados.describe(include="all").T.to_string())

    if args.db:
        cargar_en_postgres(abogados, "abogados")
        print("Cargado en Postgres (tabla abogados)")