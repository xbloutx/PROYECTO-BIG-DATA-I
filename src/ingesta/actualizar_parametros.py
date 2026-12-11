"""Actualiza parametros.yaml con las tablas de la ECV descargadas del INE.

Antes hay que descargar las tablas:
    python src/ingesta/descargar_ine.py 49146 9950

Uso:
    python src/ingesta/actualizar_parametros.py            # solo muestra los valores
    python src/ingesta/actualizar_parametros.py --guardar  # además los escribe en parametros.yaml

Tablas:
    49146  Renta por hogar por comunidades autónomas (ECV)
    9950   Renta por hogar por tamaño del hogar (ECV)
"""
import argparse
import re
import unicodedata
from pathlib import Path

import pandas as pd
import yaml

RAIZ = Path(__file__).resolve().parents[2]
DATA = RAIZ / "data"
PARAMS = Path(__file__).with_name("parametros.yaml")

# Nombre del INE (normalizado) -> clave del contrato
CCAA_INE = {
    "andalucia": "andalucia", "aragon": "aragon", "asturias": "asturias",
    "balears": "baleares", "baleares": "baleares", "canarias": "canarias",
    "cantabria": "cantabria", "castilla y leon": "castilla_y_leon",
    "castilla - la mancha": "castilla_la_mancha", "castilla-la mancha": "castilla_la_mancha",
    "castilla la mancha": "castilla_la_mancha", "cataluna": "cataluna",
    "comunitat valenciana": "c_valenciana", "comunidad valenciana": "c_valenciana",
    "extremadura": "extremadura", "galicia": "galicia", "madrid": "madrid",
    "murcia": "murcia", "navarra": "navarra", "pais vasco": "pais_vasco",
    "rioja": "la_rioja", "ceuta": "ceuta", "melilla": "melilla",
    "total nacional": "total",
}


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", t)


def renta_hogar(df: pd.DataFrame) -> pd.DataFrame:
    """Se queda con la renta neta media por hogar (sin alquiler imputado) del último año con datos."""
    df = df.copy()
    df["n"] = df["serie"].map(normalizar)
    df = df[df["n"].str.contains("media por hogar") & ~df["n"].str.contains("alquiler imputado")]
    df = df.dropna(subset=["valor"])
    df = df[df["anyo"] == df["anyo"].max()]
    return df


def factores_ccaa(df: pd.DataFrame) -> tuple[float, dict]:
    df = renta_hogar(df)
    valores = {}
    for _, fila in df.iterrows():
        for nombre, clave in CCAA_INE.items():
            if nombre in fila["n"]:
                valores[clave] = float(fila["valor"])
                break
    if "total" not in valores:
        raise ValueError(
            "La tabla del INE no trae la fila 'Total Nacional': sin ella no se puede "
            "calcular el factor de renta por CCAA"
        )
    total = valores.pop("total")
    return total, {k: round(v / total, 3) for k, v in sorted(valores.items())}


def factores_tamano(df: pd.DataFrame, total: float) -> dict:
    df = renta_hogar(df)
    fact = {}
    for _, fila in df.iterrows():
        m = re.search(r"(\d)\s*(?:o mas\s*)?(?:persona|miembro)", fila["n"])
        if m:
            fact[int(m.group(1))] = round(float(fila["valor"]) / total, 3)
    if not fact:
        raise ValueError(
            "La tabla del INE no trae ninguna serie por tamaño del hogar: sin ellas no se "
            "puede calcular el factor de renta por tamaño"
        )
    # Los hogares de 6 usan el valor del mayor tamaño disponible ("5 o más")
    for t in range(1, 7):
        fact.setdefault(t, fact[max(fact)])
    return dict(sorted(fact.items()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--guardar", action="store_true")
    args = ap.parse_args()

    ccaa_df = pd.read_csv(DATA / "ine_49146.csv")
    total, f_ccaa = factores_ccaa(ccaa_df)
    print(f"Año: {renta_hogar(ccaa_df)['anyo'].max()}  ·  Renta media por hogar (España): {total:,.0f} €")
    print("Factor por CCAA:", f_ccaa)

    f_tam = None
    if (DATA / "ine_9950.csv").exists():
        f_tam = factores_tamano(pd.read_csv(DATA / "ine_9950.csv"), total)
        print("Factor por tamaño del hogar:", f_tam)

    faltan = set(yaml.safe_load(PARAMS.read_text())["peso_ccaa"]) - set(f_ccaa)
    if faltan:
        print("⚠️  No encontradas en la tabla (se mantienen los valores actuales):", sorted(faltan))

    if args.guardar:
        params = yaml.safe_load(PARAMS.read_text())
        params["renta_media_hogar_anual_eur"] = round(total)
        params["factor_renta_ccaa"].update(f_ccaa)
        if f_tam:
            params["factor_renta_tamano"] = f_tam
        PARAMS.write_text(yaml.safe_dump(params, allow_unicode=True, sort_keys=False))
        print("parametros.yaml actualizado")
