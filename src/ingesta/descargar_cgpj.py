"""Descarga tablas de la estadística judicial del CGPJ y las guarda en data/.

La fuente es la API PxWeb de la Base de Datos de la Estadística Judicial:
https://www6.poderjudicial.es/PxWeb-2025-v1/pxweb/es

Uso:
    python src/ingesta/descargar_cgpj.py                  # todas las tablas
    python src/ingesta/descargar_cgpj.py asuntos_social   # solo las claves indicadas

Guarda por cada clave:
    data/cgpj_<clave>_raw.json   respuesta json-stat2 original (capa cruda)
    data/cgpj_<clave>.csv        tabla plana: anyo, codigo_organo, organo, ccaa, dimensiones, valor

Los datos están desglosados por órgano judicial. La comunidad autónoma se deduce
de los dos primeros dígitos del código de órgano, que identifican el Tribunal
Superior de Justicia. Ceuta y Melilla pertenecen al TSJ de Andalucía y se
separan por el nombre del partido judicial.
"""
import itertools
import json
import sys
import time
from pathlib import Path

import pandas as pd
import requests

URL = "https://www6.poderjudicial.es/PxWeb-2025-v1/api/v1/es/{base}/{tabla}"
DATA = Path(__file__).resolve().parents[2] / "data"
ANYOS_POR_DEFECTO = 5

# El servidor PxWeb del CGPJ responde 403 al agente de usuario por defecto de requests.
CABECERAS = {"User-Agent": "Mozilla/5.0 (compatible; ingesta-estadistica-judicial)"}

# PxWeb limita el número de llamadas por minuto y responde 429 al superarlo.
ESPERA_ENTRE_LLAMADAS_S = 3
REINTENTOS = 4

CCAA_POR_TSJ = {
    "01": "andalucia", "02": "aragon", "03": "asturias", "04": "baleares",
    "05": "canarias", "06": "cantabria", "07": "castilla_y_leon",
    "08": "castilla_la_mancha", "09": "cataluna", "10": "c_valenciana",
    "11": "extremadura", "12": "galicia", "13": "madrid", "14": "murcia",
    "15": "navarra", "16": "pais_vasco", "17": "la_rioja",
}

COLUMNAS = {
    "ANNOS": "anyo",
    "ORGJUD": "organo",
    "PROCEDIMIENTOS": "procedimiento",
    "SITUACION": "situacion",
    "RESOLUCIONES": "resolucion",
}

CIVIL_CONTENCIOSOS = [
    "113", "114", "115", "116", "117", "118", "119",
    "120", "121", "122", "123", "124", "125", "126", "127",
]
SOCIAL_MATERIAS = ["101", "102", "103", "104", "105", "106", "107", "108", "109", "110", "111"]
CONTENCIOSO_MATERIAS = [
    "101", "102", "103", "104", "105", "106", "107", "108",
    "109", "110", "111", "112", "113", "114", "116", "117",
]

# clave -> base PxWeb, tabla .px y valores pedidos de cada dimensión distinta del año
TABLAS = {
    "asuntos_civil": (
        "10.-Juzgados de Primera Instancia e Instrucción", "OUJII008.px",
        {"PROCEDIMIENTOS": ["110", *CIVIL_CONTENCIOSOS, "140"], "SITUACION": ["2"]},
    ),
    "asuntos_penal": (
        "07.-Juzgados de lo Penal", "OUJP001.px",
        {"PROCEDIMIENTOS": ["100", "105"], "SITUACION": ["2"]},
    ),
    "asuntos_social": (
        "08.-Juzgados de lo Social", "OUJSO001.px",
        {"PROCEDIMIENTOS": ["100", *SOCIAL_MATERIAS], "SITUACION": ["2"]},
    ),
    "asuntos_contencioso": (
        "05.-Juzgados de lo Contencioso-Administrativo", "OUJCA001.px",
        {"PROCEDIMIENTOS": ["100", *CONTENCIOSO_MATERIAS], "SITUACION": ["2"]},
    ),
    "sentencias_civil": (
        "10.-Juzgados de Primera Instancia e Instrucción", "OUJII025.px",
        {"RESOLUCIONES": ["100", "101", "105", "120", "121", "125"]},
    ),
    "sentencias_penal": (
        "07.-Juzgados de lo Penal", "OUJP002.px",
        {"RESOLUCIONES": ["100", "101", "110", "120", "121"]},
    ),
    "sentencias_social": (
        "08.-Juzgados de lo Social", "OUJSO050.px",
        {"RESOLUCIONES": ["140", "141", "142"]},
    ),
    "sentencias_contencioso": (
        "05.-Juzgados de lo Contencioso-Administrativo", "OUJCA010.px",
        {"RESOLUCIONES": ["400", "401", "402"]},
    ),
    "terminacion_social": (
        "08.-Juzgados de lo Social", "OUJSO022.px",
        {"PROCEDIMIENTOS": ["100", "200", "300", "400", "500"], "SITUACION": ["1"]},
    ),
    "recursos_civil": (
        "10.-Juzgados de Primera Instancia e Instrucción", "OUJII092.px",
        {"PROCEDIMIENTOS": ["100", "120"], "SITUACION": ["1", "2", "3", "4", "5"]},
    ),
    "recursos_penal": (
        "07.-Juzgados de lo Penal", "OUJP091.px",
        {"PROCEDIMIENTOS": ["100", "120"], "SITUACION": ["1", "2", "3", "4", "5", "6"]},
    ),
    "recursos_social": (
        "08.-Juzgados de lo Social", "OUJSO090.px",
        {"PROCEDIMIENTOS": ["100", "110"], "SITUACION": ["1", "2", "3", "4", "5", "6"]},
    ),
    "mediacion_civil": (
        "10.-Juzgados de Primera Instancia e Instrucción", "OUJII099.px",
        {"PROCEDIMIENTOS": ["100", "200", "300"], "SITUACION": ["1", "2", "3"]},
    ),
    "mediacion_social": (
        "08.-Juzgados de lo Social", "OUJSO073.px",
        {"PROCEDIMIENTOS": ["100"], "SITUACION": ["1", "2", "3"]},
    ),
    "recursos_contencioso": (
        "05.-Juzgados de lo Contencioso-Administrativo", "OUJCA090.px",
        {"PROCEDIMIENTOS": ["100", "120"], "SITUACION": ["1", "2", "3", "4", "5"]},
    ),
}


def ccaa_de_organo(codigo: str, nombre: str) -> str:
    mayusculas = nombre.upper()
    if "CEUTA" in mayusculas:
        return "ceuta"
    if "MELILLA" in mayusculas:
        return "melilla"
    return CCAA_POR_TSJ.get(codigo[:2], "desconocida")


def ultimos_anyos(base: str, tabla: str, cuantos: int) -> list[str]:
    r = requests.get(URL.format(base=base, tabla=tabla), headers=CABECERAS, timeout=60)
    r.raise_for_status()
    anyos = next(v for v in r.json()["variables"] if v["code"] == "ANNOS")["values"]
    return anyos[-cuantos:]


def consultar(base: str, tabla: str, seleccion: dict) -> dict:
    cuerpo = {
        "query": [
            {"code": dimension, "selection": {"filter": "item", "values": valores}}
            for dimension, valores in seleccion.items()
        ],
        "response": {"format": "json-stat2"},
    }
    # La dimensión de órgano judicial no publica sus valores cuando hay demasiados
    # órganos, así que se piden todos con el filtro "all".
    cuerpo["query"].append({"code": "ORGJUD", "selection": {"filter": "all", "values": ["*"]}})
    url = URL.format(base=base, tabla=tabla)
    for intento in range(REINTENTOS):
        r = requests.post(url, json=cuerpo, headers=CABECERAS, timeout=180)
        if r.status_code != 429:
            break
        time.sleep(ESPERA_ENTRE_LLAMADAS_S * 2 ** intento)
    r.raise_for_status()
    return r.json()


def aplanar(respuesta: dict) -> pd.DataFrame:
    dimensiones = [d for d in respuesta["id"] if d in COLUMNAS]
    etiquetas = {
        d: list(respuesta["dimension"][d]["category"]["label"].items()) for d in dimensiones
    }
    posiciones = {d: respuesta["id"].index(d) for d in dimensiones}

    filas = []
    for celda, indices in enumerate(itertools.product(*[range(s) for s in respuesta["size"]])):
        valor = respuesta["value"][celda]
        if valor is None:
            continue
        fila = {}
        for dimension in dimensiones:
            codigo, nombre = etiquetas[dimension][indices[posiciones[dimension]]]
            fila[COLUMNAS[dimension]] = nombre
            if dimension == "ORGJUD":
                fila["codigo_organo"] = codigo
                fila["ccaa"] = ccaa_de_organo(codigo, nombre)
        fila["valor"] = valor
        filas.append(fila)

    df = pd.DataFrame(filas)
    orden = ["anyo", "codigo_organo", "organo", "ccaa"]
    return df[[c for c in orden if c in df] + [c for c in df if c not in orden]]


def descargar(clave: str, anyos: int = ANYOS_POR_DEFECTO) -> pd.DataFrame:
    """Descarga una tabla año a año, porque PxWeb rechaza con 403 las consultas muy grandes."""
    base, tabla, seleccion = TABLAS[clave]
    respuestas = {}
    tablas = []
    for anyo in ultimos_anyos(base, tabla, anyos):
        respuestas[anyo] = consultar(base, tabla, {"ANNOS": [anyo], **seleccion})
        tablas.append(aplanar(respuestas[anyo]))
        time.sleep(ESPERA_ENTRE_LLAMADAS_S)

    (DATA / f"cgpj_{clave}_raw.json").write_text(
        json.dumps(respuestas, ensure_ascii=False, indent=1)
    )
    df = pd.concat(tablas, ignore_index=True)
    df.to_csv(DATA / f"cgpj_{clave}.csv", index=False)
    return df


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    for clave in sys.argv[1:] or list(TABLAS):
        df = descargar(clave)
        print(f"{clave}: {len(df)} filas -> data/cgpj_{clave}.csv")
