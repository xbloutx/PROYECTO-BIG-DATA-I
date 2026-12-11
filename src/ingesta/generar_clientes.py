"""Generador sintético de la tabla `clientes` (contrato de datos v0.1).

Uso:
    python src/ingesta/generar_clientes.py              # genera data/clientes_raw.csv
    python src/ingesta/generar_clientes.py --n 10000    # otro tamaño
    python src/ingesta/generar_clientes.py --db         # además lo carga en Postgres

Los parámetros (renta media, reparto por CCAA, etc.) están en parametros.yaml.
"""
import argparse
import os
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

RAIZ = Path(__file__).resolve().parents[2]
PARAMS = Path(__file__).with_name("parametros.yaml")


def _elegir(rng, pesos: dict, n: int):
    claves = list(pesos.keys())
    p = np.array(list(pesos.values()), dtype=float)
    return rng.choice(claves, size=n, p=p / p.sum())


def _situacion_laboral(rng, edad: np.ndarray) -> np.ndarray:
    """La situación laboral depende de la edad."""
    sit = np.empty(len(edad), dtype=object)
    for i, e in enumerate(edad):
        if e >= 67:
            opciones, p = ["jubilado", "autonomo", "empleado"], [0.90, 0.05, 0.05]
        elif e < 25:
            opciones, p = ["estudiante", "empleado", "desempleado", "autonomo"], [0.45, 0.35, 0.17, 0.03]
        else:
            opciones, p = ["empleado", "autonomo", "desempleado", "jubilado"], [0.72, 0.15, 0.11, 0.02]
        sit[i] = rng.choice(opciones, p=p)
    return sit


def generar_clientes(n: int, params: dict) -> pd.DataFrame:
    rng = np.random.default_rng(params["semilla"])

    ccaa = _elegir(rng, params["peso_ccaa"], n)
    tamano = _elegir(rng, params["peso_tamano_hogar"], n).astype(int)

    # Edad: mezcla de adultos jóvenes, mediana edad y mayores
    edad = np.clip(rng.normal(47, 16, n).round(), 18, 100).astype(int)
    laboral = _situacion_laboral(rng, edad)

    # Ingresos del hogar: lognormal ajustada para que la media coincida con la de la ECV
    f_ccaa = np.array([params["factor_renta_ccaa"][c] for c in ccaa])
    f_tam = np.array([params["factor_renta_tamano"][t] for t in tamano])
    f_lab = np.array([params["factor_renta_laboral"][s] for s in laboral])
    sigma = params["sigma_log_renta"]
    media_mensual = params["renta_media_hogar_anual_eur"] / 12 * f_ccaa * f_tam * f_lab
    mediana = media_mensual / np.exp(sigma**2 / 2)
    ingresos = rng.lognormal(np.log(mediana), sigma)

    # Gastos fijos: entre el 35 % y el 70 % de los ingresos, con un mínimo de vivienda
    gastos = ingresos * rng.uniform(0.35, 0.70, n) + rng.uniform(150, 400, n)

    # Deuda: la mitad de los hogares tiene; proporcional a los ingresos anuales
    tiene_deuda = rng.random(n) < params["prob_tener_deuda"]
    deuda = np.where(tiene_deuda, ingresos * 12 * rng.lognormal(0, 0.9, n) * 0.6, 0.0)

    # Patrimonio: crece con la edad y la renta; algunos valores vacíos
    patrimonio = ingresos * 12 * (edad / 45) * rng.lognormal(0.5, 1.0, n)
    patrimonio = np.where(rng.random(n) < params["prob_patrimonio_nulo"], np.nan, patrimonio)

    # Fecha de alta en los últimos 3 años
    hoy = date.today()
    fecha_alta = [hoy - timedelta(days=int(d)) for d in rng.integers(0, 3 * 365, n)]

    return pd.DataFrame({
        "id_cliente": [f"CLI-{i:06d}" for i in range(1, n + 1)],
        "edad": edad,
        "ccaa": ccaa,
        "tamano_hogar": tamano,
        "situacion_laboral": laboral,
        "ingresos_mensuales_hogar_eur": ingresos.round(2),
        "gastos_fijos_mensuales_eur": gastos.round(2),
        "deuda_total_eur": deuda.round(2),
        "patrimonio_eur": np.round(patrimonio, 2),
        "fecha_alta": pd.to_datetime(fecha_alta),
    })


def cargar_en_postgres(df: pd.DataFrame, tabla: str = "clientes"):
    from sqlalchemy import create_engine
    url = (f"postgresql+psycopg2://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}"
           f"@{os.environ.get('DB_HOST', 'localhost')}:{os.environ.get('DB_PORT', '5433')}"
           f"/{os.environ['POSTGRES_DB']}")
    df.to_sql(tabla, create_engine(url), if_exists="replace", index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=None, help="número de clientes")
    ap.add_argument("--db", action="store_true", help="cargar también en Postgres")
    args = ap.parse_args()

    params = yaml.safe_load(PARAMS.read_text())
    n = args.n or params["n_clientes"]
    df = generar_clientes(n, params)

    # Comprobación del contrato antes de publicar la tabla
    import sys
    sys.path.insert(0, str(RAIZ))
    from src.calidad.validar_clientes import validar
    validar(df)

    salida = RAIZ / "data" / "clientes_raw.csv"
    salida.parent.mkdir(exist_ok=True)
    df.to_csv(salida, index=False)
    print(f"{len(df)} clientes -> {salida.relative_to(RAIZ)}")
    print(df.describe(include="all").T[["count", "mean", "min", "max"]].to_string())

    if args.db:
        cargar_en_postgres(df)
        print("Cargado en Postgres (tabla clientes)")
