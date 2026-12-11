"""Calcula los parámetros de casos judiciales a partir de los CSV del CGPJ.

Antes hay que descargar las tablas:
    python src/ingesta/descargar_cgpj.py

Uso:
    python src/ingesta/calcular_parametros_casos.py            # último año disponible
    python src/ingesta/calcular_parametros_casos.py --anyo 2024

Imprime los valores en YAML para compararlos con parametros_casos.yaml. No escribe
ese fichero: cada valor lleva allí un comentario con su fuente y su año, y los
comentarios se mantienen a mano.
"""
import argparse
from pathlib import Path

import pandas as pd
import yaml

DATA = Path(__file__).resolve().parents[2] / "data"

JURISDICCIONES = ("civil", "penal", "social", "contencioso")

# Agregados de asuntos ingresados que delimitan cada jurisdicción
TOTAL_ASUNTOS = {
    "civil": [
        "PROCESOS CONTENCIOSOS DE LA L.E.C. VIGENTE (SIN INCLUIR DERECHO DE FAMILIA)",
        "PROCESOS RELATIVOS AL DERECHO DE FAMILIA E INFANCIA",
    ],
    "penal": ["HASTA SENTENCIA. PROCEDIMIENTOS ABREVIADOS", "DILIGENCIAS URGENTES"],
    "social": ["ASUNTOS SOCIALES"],
    "contencioso": ["ASUNTOS POR MATERIAS"],
}

# Filas que no son un tipo de procedimiento del desglose. En civil el derecho de
# familia sí lo es, porque la estadística no lo incluye en los procesos de la LEC.
# Los monitorios sociales quedan fuera del total de asuntos sociales.
AGREGADOS_SIN_DESGLOSE = {
    "civil": ["PROCESOS CONTENCIOSOS DE LA L.E.C. VIGENTE (SIN INCLUIR DERECHO DE FAMILIA)"],
    "penal": [],
    "social": ["ASUNTOS SOCIALES", "PROCESOS MONITORIOS"],
    "contencioso": ["ASUNTOS POR MATERIAS"],
}

# jurisdicción -> (etiqueta de sentencias favorables, etiqueta de sentencias contrarias)
SENTIDO_SENTENCIA = {
    "civil": ("TOTAL ESTIMATORIAS CONTENCIOSO", "TOTAL DESESTIMATORIAS  CONTENCIOSO"),
    "penal": ("Total Condenatorias", "Total Absolutorias"),
    "social": ("Total Estimando", "Total Desestimando"),
    "contencioso": ("TOTAL Sent. Estimando", "TOTAL Sent. Desestimando"),
}

# Etiqueta de la estadística judicial -> clave del parámetro
CLAVES_PROCEDIMIENTO = {
    "Ordinarios": "ordinarios",
    "Verbales arrendaticios": "verbales_arrendaticios",
    "Verbales posesorios ocupacion ilegal de viviendas": "verbales_ocupacion_ilegal",
    "Verbales posesorios restantes (incluidos precarios)": "verbales_posesorios",
    "Verbales trafico aereo": "verbales_trafico_aereo",
    "Verbales del art. 250.1.14 LEC": "verbales_art_250_1_14_lec",
    "Demas verbales": "demas_verbales",
    "Cambiarios": "cambiarios",
    "Monitorios europeos": "monitorios_europeos",
    "Monitorios restantes": "monitorios",
    "Procesos europeos de escasa cuantia Rgl.CE 861/07": "procesos_escasa_cuantia",
    "División de Patrimonios": "division_patrimonios",
    "Quiebras y Concurso de Acreedores": "quiebras_y_concursos",
    "Suspension de pagos y Quitas y Espera": "suspension_de_pagos",
    "Otros contenciosos": "otros_contenciosos",
    "PROCESOS RELATIVOS AL DERECHO DE FAMILIA E INFANCIA": "familia_e_infancia",
    "HASTA SENTENCIA. PROCEDIMIENTOS ABREVIADOS": "procedimientos_abreviados",
    "DILIGENCIAS URGENTES": "diligencias_urgentes",
    "Conflictos colectivos": "conflictos_colectivos",
    "Despidos": "despidos",
    "Cantidades": "cantidades",
    "Seguridad Social": "seguridad_social",
    "Accid.trabajo,enfermedades profesionales y prevencion riesgos laborales": "accidentes_de_trabajo",
    "Movilidad geografica y modificaciones sustanciales de las condiciones de trabajo": "movilidad_y_modificaciones",
    "Proc. de impugnacion de actos administrativos en materia laboral y de Seguridad Social": (
        "impugnacion_actos_administrativos"
    ),
    "Derechos fundamentales y libertades publicas": "derechos_fundamentales",
    "Materia Electoral": "materia_electoral",
    "Otra índole": "otra_indole",
    "Derechos fundamentales": "derechos_fundamentales",
    "Urbanismo y ordenacion territorio": "urbanismo",
    "Expropiacion forzosa": "expropiacion_forzosa",
    "Contratos administrativos": "contratos_administrativos",
    "Dominio publico y propiedades Especiales": "dominio_publico",
    "Administracion Tributaria": "administracion_tributaria",
    "Medio Ambiente": "medio_ambiente",
    "Funcion Publica": "funcion_publica",
    "Administracion Laboral y Seguridad Social": "administracion_laboral",
    "Extranjeria": "extranjeria",
    "Actividad  Administrativa Sancionadora": "actividad_sancionadora",
    "Electoral": "electoral",
    "Autorizaciones Entradas en domicilio": "entradas_en_domicilio",
    "Responsabilidad patrimonial": "responsabilidad_patrimonial",
    "Disciplina Deportiva en materia de Dopaje": "disciplina_deportiva",
    "Otras": "otras_materias",
    "Por Sentencia": "sentencia",
    "Por Conciliacion": "conciliacion",
    "Por Desistimiento": "desistimiento",
    "Por Otras Causas": "otras_causas",
}

FAMILIA_ESTIMATORIAS = "TOTAL ESTIMATORIAS FAMILIA INFANCIA Y CAPACIDAD"
FAMILIA_DESESTIMATORIAS = "TOTAL DESESTIMATORIAS FAMILIA INFANCIA Y CAPACIDAD"

TOTAL_SENTENCIAS = {
    "civil": ["SENTENCIAS PROCESOS  CONTENCIOSOS", "SENTENCIAS PROCESOS FAMILIA INFANCIA Y CAPACIDAD"],
    "penal": ["TOTAL SENTENCIAS"],
    "social": ["Total Sentencias"],
    "contencioso": ["SENTENCIAS TOTALES"],
}

RECURSOS_CONTRA_SENTENCIAS = {
    "civil": "CONTRA SENTENCIAS",
    "penal": "CONTRA SENTENCIAS",
    "social": "Contra Sentencias",
    "contencioso": "CONTRA SENTENCIAS",
}

# En civil y contencioso-administrativo la estadística solo publica los recursos
# elevados al tribunal superior; en penal y social publica los interpuestos.
RECURSOS_PRESENTADOS = {
    "civil": "Recursos/Actualciones. Elevados al Trimestre",
    "penal": "Interpuestos",
    "social": "Interpuestos",
    "contencioso": "Recursos/Actualciones. Elevados al Trimestre",
}

MEDIACION = {
    "civil": ("mediacion_civil", "TOTAL MEDIACION CIVIL"),
    "civil_familia": ("mediacion_civil", "TOTAL MEDIACION FAMILIAR"),
    "penal": ("mediacion_civil", "TOTAL MEDIACION PENAL"),
    "social": ("mediacion_social", "MEDIACION JDO SOCIAL"),
}
CON_AVENENCIA = "Finalizados. Con avenencia"
SIN_AVENENCIA = "Finalizados. Sin avenencia"

CONFIRMANDO = "Devueltos.Confirmando Totalmente"
REVOCANDO = [
    "Devueltos.Revocando Totalmente",
    "Devueltos.Revocando Parcialmente",
    "Devueltos. Anulando",
]


def leer(clave: str, anyo: int) -> pd.DataFrame:
    df = pd.read_csv(DATA / f"cgpj_{clave}.csv")
    return df[df["anyo"] == anyo]


def anyo_mas_reciente() -> int:
    return int(pd.read_csv(DATA / "cgpj_asuntos_social.csv")["anyo"].max())


def suma(df: pd.DataFrame, columna: str, etiquetas: list[str]) -> float:
    return float(df.loc[df[columna].isin(etiquetas), "valor"].sum())


def reparto(valores: dict, decimales: int = 2) -> dict:
    total = sum(valores.values())
    return {
        CLAVES_PROCEDIMIENTO.get(k, k): round(100 * v / total, decimales)
        for k, v in sorted(valores.items(), key=lambda par: CLAVES_PROCEDIMIENTO.get(par[0], par[0]))
    }


def proporcion(favorables: float, contrarias: float, decimales: int = 3) -> float:
    return round(favorables / (favorables + contrarias), decimales)


def ingresados(anyo: int) -> dict[str, pd.DataFrame]:
    return {j: leer(f"asuntos_{j}", anyo) for j in JURISDICCIONES}


def peso_jurisdiccion(asuntos: dict[str, pd.DataFrame]) -> dict:
    return reparto({
        j: suma(df, "procedimiento", TOTAL_ASUNTOS[j]) for j, df in asuntos.items()
    })


def peso_ccaa(asuntos: dict[str, pd.DataFrame]) -> dict:
    pesos = {}
    for jurisdiccion, df in asuntos.items():
        total = df[df["procedimiento"].isin(TOTAL_ASUNTOS[jurisdiccion])]
        pesos[jurisdiccion] = reparto(total.groupby("ccaa")["valor"].sum().to_dict())
    return pesos


def peso_tipo_procedimiento(asuntos: dict[str, pd.DataFrame]) -> dict:
    pesos = {}
    for jurisdiccion, df in asuntos.items():
        detalle = df[~df["procedimiento"].isin(AGREGADOS_SIN_DESGLOSE[jurisdiccion])]
        pesos[jurisdiccion] = reparto(detalle.groupby("procedimiento")["valor"].sum().to_dict())
    return pesos


def prob_sentencia_favorable(anyo: int) -> dict:
    probabilidades = {}
    for jurisdiccion in JURISDICCIONES:
        df = leer(f"sentencias_{jurisdiccion}", anyo)
        favorable, contraria = SENTIDO_SENTENCIA[jurisdiccion]
        probabilidades[jurisdiccion] = proporcion(
            suma(df, "resolucion", [favorable]), suma(df, "resolucion", [contraria])
        )
    familia = leer("sentencias_civil", anyo)
    probabilidades["civil_familia"] = proporcion(
        suma(familia, "resolucion", [FAMILIA_ESTIMATORIAS]),
        suma(familia, "resolucion", [FAMILIA_DESESTIMATORIAS]),
    )
    return probabilidades


def prob_conformidad_penal(anyo: int) -> float:
    df = leer("sentencias_penal", anyo)
    conformidades = suma(df, "resolucion", ["TOTAL Previa Conformidad Acusado"])
    return round(conformidades / suma(df, "resolucion", ["TOTAL SENTENCIAS"]), 3)


def terminacion_social(anyo: int) -> dict:
    df = leer("terminacion_social", anyo)
    formas = ["Por Sentencia", "Por Conciliacion", "Por Desistimiento", "Por Otras Causas"]
    return reparto({f: suma(df, "procedimiento", [f]) for f in formas})


def tasa_avenencia_mediacion(anyo: int) -> dict:
    tasas = {}
    for ambito, (clave, procedimiento) in MEDIACION.items():
        df = leer(clave, anyo)
        df = df[df["procedimiento"] == procedimiento]
        tasas[ambito] = proporcion(
            suma(df, "situacion", [CON_AVENENCIA]), suma(df, "situacion", [SIN_AVENENCIA])
        )
    return tasas


def tasa_recurso(anyo: int) -> dict:
    tasas = {}
    for jurisdiccion in JURISDICCIONES:
        recursos = leer(f"recursos_{jurisdiccion}", anyo)
        presentados = recursos[
            (recursos["procedimiento"] == RECURSOS_CONTRA_SENTENCIAS[jurisdiccion])
            & (recursos["situacion"] == RECURSOS_PRESENTADOS[jurisdiccion])
        ]["valor"].sum()
        sentencias = suma(
            leer(f"sentencias_{jurisdiccion}", anyo), "resolucion", TOTAL_SENTENCIAS[jurisdiccion]
        )
        tasas[jurisdiccion] = round(float(presentados) / sentencias, 3)
    return tasas


def tasa_revocacion_recurso(anyo: int) -> dict:
    tasas = {}
    for jurisdiccion in JURISDICCIONES:
        df = leer(f"recursos_{jurisdiccion}", anyo)
        df = df[df["procedimiento"] == RECURSOS_CONTRA_SENTENCIAS[jurisdiccion]]
        tasas[jurisdiccion] = proporcion(
            suma(df, "situacion", REVOCANDO), suma(df, "situacion", [CONFIRMANDO])
        )
    return tasas


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--anyo", type=int, default=None)
    args = ap.parse_args()
    anyo = args.anyo or anyo_mas_reciente()

    asuntos = ingresados(anyo)
    calculado = {
        "anyo_referencia": anyo,
        "peso_jurisdiccion": peso_jurisdiccion(asuntos),
        "peso_ccaa": peso_ccaa(asuntos),
        "peso_tipo_procedimiento": peso_tipo_procedimiento(asuntos),
        "prob_sentencia_favorable": prob_sentencia_favorable(anyo),
        "prob_conformidad_penal": prob_conformidad_penal(anyo),
        "terminacion_social": terminacion_social(anyo),
        "tasa_avenencia_mediacion": tasa_avenencia_mediacion(anyo),
        "tasa_recurso": tasa_recurso(anyo),
        "tasa_revocacion_recurso": tasa_revocacion_recurso(anyo),
    }
    print(yaml.safe_dump(calculado, allow_unicode=True, sort_keys=False))
