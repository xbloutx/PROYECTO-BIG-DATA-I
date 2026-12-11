"""Tests del cálculo de factores de renta a partir de las tablas de la ECV."""
import pytest

from src.ingesta.actualizar_parametros import factores_ccaa, factores_tamano, normalizar, renta_hogar


def test_normalizar_quita_acentos_mayusculas_y_espacios_repetidos():
    assert normalizar("Castilla  y   LEÓN") == "castilla y leon"


def test_renta_hogar_se_queda_solo_con_el_ultimo_anyo(tabla_ine_ccaa):
    assert set(renta_hogar(tabla_ine_ccaa)["anyo"]) == {2024}


def test_renta_hogar_descarta_las_series_que_no_son_renta_por_hogar(tabla_ine_ccaa):
    series = set(renta_hogar(tabla_ine_ccaa)["n"])
    assert all("media por hogar" in serie for serie in series)
    assert not any("alquiler imputado" in serie for serie in series)


def test_renta_hogar_descarta_las_filas_sin_valor(tabla_ine_ccaa):
    assert renta_hogar(tabla_ine_ccaa)["valor"].notna().all()


def test_factores_ccaa_traduce_los_nombres_del_ine_a_las_claves_del_contrato(tabla_ine_ccaa, renta_total_nacional):
    total, factores = factores_ccaa(tabla_ine_ccaa)
    assert total == renta_total_nacional
    assert factores == {"baleares": 1.1, "castilla_y_leon": 0.9, "galicia": 0.95, "madrid": 1.2}


def test_factores_ccaa_devuelve_las_claves_ordenadas(tabla_ine_ccaa):
    _, factores = factores_ccaa(tabla_ine_ccaa)
    assert list(factores) == sorted(factores)


def test_factores_ccaa_avisa_si_la_tabla_no_trae_el_total_nacional(tabla_ine_ccaa):
    sin_total = tabla_ine_ccaa[~tabla_ine_ccaa["serie"].str.startswith("Total Nacional")]
    with pytest.raises(ValueError, match="Total Nacional"):
        factores_ccaa(sin_total)


def test_factores_tamano_calcula_un_factor_por_tamano_de_hogar(tabla_ine_tamano, renta_total_nacional):
    factores = factores_tamano(tabla_ine_tamano, renta_total_nacional)
    assert factores == {1: 0.55, 2: 0.98, 3: 1.22, 4: 1.38, 5: 1.43, 6: 1.43}


def test_factores_tamano_completa_los_hogares_grandes_con_el_mayor_tamano(tabla_ine_tamano, renta_total_nacional):
    sin_cinco_o_mas = tabla_ine_tamano[~tabla_ine_tamano["serie"].str.startswith("5 o más")]
    factores = factores_tamano(sin_cinco_o_mas, renta_total_nacional)
    assert list(factores) == [1, 2, 3, 4, 5, 6]
    assert factores[5] == factores[6] == factores[4]


def test_factores_tamano_avisa_si_la_tabla_no_trae_ningun_tamano(tabla_ine_tamano, renta_total_nacional):
    sin_tamanos = tabla_ine_tamano.assign(serie="Total. Renta neta media por hogar.")
    with pytest.raises(ValueError, match="tamaño del hogar"):
        factores_tamano(sin_tamanos, renta_total_nacional)
