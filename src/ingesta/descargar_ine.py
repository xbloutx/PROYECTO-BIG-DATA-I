"""Descarga tablas del INE (API JSON de INEbase) y las guarda en data/.

Uso:
    python src/ingesta/descargar_ine.py 9950 9947

Guarda por cada tabla:
    data/ine_<id>_raw.json   respuesta original (capa cruda)
    data/ine_<id>.csv        tabla plana: serie, anyo, periodo, valor

El id de la tabla es el número que aparece en la URL de INEbase (?t=9950).
"""
import json
import sys
from pathlib import Path

import pandas as pd
import requests

URL = "https://servicios.ine.es/wstempus/js/ES/DATOS_TABLA/{id}"
DATA = Path(__file__).resolve().parents[2] / "data"


def descargar(tabla_id: str, ultimos: int = 5) -> pd.DataFrame:
    r = requests.get(URL.format(id=tabla_id), params={"nult": ultimos}, timeout=60)
    r.raise_for_status()
    series = r.json()
    (DATA / f"ine_{tabla_id}_raw.json").write_text(json.dumps(series, ensure_ascii=False, indent=1))

    filas = []
    for s in series:
        for d in s.get("Data", []):
            filas.append({
                "serie": s.get("Nombre"),
                "anyo": d.get("Anyo"),
                "periodo": d.get("T3_Periodo"),
                "valor": d.get("Valor"),
            })
    df = pd.DataFrame(filas)
    df.to_csv(DATA / f"ine_{tabla_id}.csv", index=False)
    return df


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    for tabla in sys.argv[1:] or ["9950"]:
        df = descargar(tabla)
        print(f"Tabla {tabla}: {len(df)} filas -> data/ine_{tabla}.csv")
        print(df.head(10).to_string(index=False))
