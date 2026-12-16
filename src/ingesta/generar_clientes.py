"""Generador sintético de la tabla `clientes` (contrato de datos v0.1).

Uso:
    python src/ingesta/generar_clientes.py              # genera data/clientes_raw.csv
    python src/ingesta/generar_clientes.py --n 10000    # otro tamaño
    python src/ingesta/generar_clientes.py --db         # además lo carga en Postgres

Los parámetros (renta media, reparto por CCAA, etc.) están en parametros.yaml.
"""
import argparse
import os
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

    # Latentes (contrato v1.0, sección 3): no van a la tabla clientes
    estabilidad = rng.normal(0, 1, n)
    fiabilidad = 0.3 * estabilidad + np.sqrt(0.91) * rng.normal(0, 1, n)

    ccaa = _elegir(rng, params["peso_ccaa"], n)
    tamano = _elegir(rng, params["peso_tamano_hogar"], n).astype(int)

    # Edad: mezcla de adultos jóvenes, mediana edad y mayores
    edad = np.clip(rng.normal(47, 16, n).round(), 18, 100).astype(int)
    laboral = _situacion_laboral(rng, edad)

    # Antigüedad laboral: solo empleados y autónomos, más años cuanto más estable
    activo = np.isin(laboral, ["empleado", "autonomo"])
    antiguedad = np.minimum(edad - 18, rng.poisson(np.exp(1.6 + 0.3 * estabilidad)))
    antiguedad = np.where(activo, antiguedad, 0)

    # Ingresos del hogar: lognormal ajustada para que la media coincida con la de la ECV
    f_ccaa = np.array([params["factor_renta_ccaa"][c] for c in ccaa])
    f_tam = np.array([params["factor_renta_tamano"][t] for t in tamano])
    f_lab = np.array([params["factor_renta_laboral"][s] for s in laboral])
    sigma = params["sigma_log_renta"]
    media_mensual = params["renta_media_hogar_anual_eur"] / 12 * f_ccaa * f_tam * f_lab
    mediana = media_mensual / np.exp(sigma**2 / 2)
    # Ingresos reales: los más estables ganan algo más; -0.15²/2 mantiene la media del INE
    ingresos_reales = rng.lognormal(np.log(mediana) + 0.15 * estabilidad - 0.15**2 / 2, sigma)

    # Gastos reales: % de los ingresos que baja con E, más un mínimo de vivienda
    pct_gasto = np.clip(0.525 - 0.06 * estabilidad + rng.normal(0, 0.08, n), 0.30, 0.85)
    gastos_reales = ingresos_reales * pct_gasto + rng.uniform(150, 400, n)

    # Deuda real: menos probable cuanto más estable
    p = params["prob_tener_deuda"]
    prob_deuda = 1 / (1 + np.exp(-(np.log(p / (1 - p)) - 0.6 * estabilidad)))
    tiene_deuda = rng.random(n) < prob_deuda
    deuda_real = np.where(tiene_deuda, ingresos_reales * 12 * rng.lognormal(0, 0.9, n) * 0.6, 0.0)

    # Valores declarados (van a la tabla clientes)
    ingresos_decl = ingresos_reales * rng.lognormal(0, 0.15, n)
    gastos_decl = gastos_reales * rng.lognormal(0, 0.10, n)
    deuda_decl = deuda_real * rng.uniform(0.6, 1.0, n)

    # Patrimonio: crece con la edad y la renta; algunos valores vacíos
    patrimonio = ingresos_reales * 12 * (edad / 45) * rng.lognormal(0.5, 1.0, n) * np.exp(0.4 * estabilidad)
    patrimonio = np.where(rng.random(n) < params["prob_patrimonio_nulo"], np.nan, patrimonio)

    # Fichero de morosidad: depende sobre todo de la fiabilidad de pago (F)
    prob_moroso = 1 / (1 + np.exp(-(-2.2 - 1.0 * fiabilidad - 0.4 * estabilidad)))
    moroso = rng.random(n) < prob_moroso

    # Fecha de alta: uniforme entre max(inicio datos, 18 cumpleaños) y fecha de referencia
    inicio = pd.Timestamp(params["fecha_inicio_datos"])
    ref = pd.Timestamp(params["fecha_referencia"])
    nacimiento = ref - pd.to_timedelta(edad * 365.25 + rng.uniform(0, 365, n), unit="D")
    cumple_18 = nacimiento + pd.Timedelta(days=round(18 * 365.25))
    desde = cumple_18.where(cumple_18 > inicio, inicio)
    dias = ((ref - desde).days * rng.random(n)).astype(int)
    fecha_alta = (desde + pd.to_timedelta(dias, unit="D")).normalize()

    ids = [f"CLI-{i:07d}" for i in range(1, n + 1)]

    clientes = pd.DataFrame({
        "id_cliente": ids,
        "edad": edad,
        "ccaa": ccaa,
        "tamano_hogar": tamano,
        "situacion_laboral": laboral,
        "antiguedad_laboral_anios": antiguedad,
        "ingresos_mensuales_hogar_eur": ingresos_decl.round(2),
        "gastos_fijos_mensuales_eur": gastos_decl.round(2),
        "deuda_total_eur": deuda_decl.round(2),
        "patrimonio_eur": np.round(patrimonio, 2),
        "en_fichero_morosidad": moroso,
        "fecha_alta": fecha_alta,
    })
    latentes = pd.DataFrame({
        "id_cliente": ids,
        "estabilidad_financiera": estabilidad,
        "fiabilidad_pago": fiabilidad,
        "ingresos_reales_mensuales_eur": ingresos_reales.round(2),
        "gastos_reales_mensuales_eur": gastos_reales.round(2),
        "deuda_real_eur": deuda_real.round(2),
    })
    return clientes, latentes


def cargar_en_postgres(df: pd.DataFrame, tabla: str = "clientes"):
    from sqlalchemy import create_engine, text
    url = (f"postgresql+psycopg2://{os.environ['POSTGRES_USER']}:{os.environ['POSTGRES_PASSWORD']}"
           f"@{os.environ.get('DB_HOST', 'db')}:{os.environ.get('DB_PORT', '5432')}"
           f"/{os.environ['POSTGRES_DB']}")
    engine = create_engine(url)
    # La tabla la crea init.sql: se vacía y se rellena, nunca se reemplaza
    with engine.begin() as con:
        con.execute(text(f"TRUNCATE TABLE public.{tabla} CASCADE"))
        df.to_sql(tabla, con, schema="public", if_exists="append", index=False, chunksize=10_000)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=None, help="número de clientes")
    ap.add_argument("--db", action="store_true", help="cargar también en Postgres")
    args = ap.parse_args()

    params = yaml.safe_load(PARAMS.read_text())
    n = args.n or params["n_clientes"]
    clientes, latentes = generar_clientes(n, params)

    #Comprobación del contrato antes de publicar la tabla (se reactiva en el paso 8)
    import sys
    sys.path.insert(0, str(RAIZ))
    from src.calidad.validar_clientes import validar
    validar(clientes)

    raw = RAIZ / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    clientes.to_parquet(raw / "clientes.parquet", index=False)
    latentes.to_parquet(raw / "latentes_clientes.parquet", index=False)
    print(f"{len(clientes)} clientes -> data/raw/clientes.parquet (+ latentes_clientes.parquet)")
    print(clientes.describe(include="all").T[["count", "mean", "min", "max"]].to_string())

    if args.db:
        cargar_en_postgres(clientes)
        print("Cargado en Postgres (tabla clientes)")
