"""Testes de normalizacao de CNPJ, datas e etiquetas."""

from fiscal_app.domain.normalizers import normalizar_cnpj, normalizar_etiqueta, parse_data_emissao
from datetime import datetime


def test_normalizar_cnpj_com_pontuacao():
    assert normalizar_cnpj("19.117.785/0001-05") == "19117785000105"


def test_normalizar_cnpj_ja_limpo():
    assert normalizar_cnpj("19117785000105") == "19117785000105"


def test_normalizar_cnpj_none():
    assert normalizar_cnpj(None) == ""


def test_normalizar_etiqueta_vazia():
    assert normalizar_etiqueta("") is None
    assert normalizar_etiqueta(None) is None


def test_normalizar_etiqueta_com_espacos():
    assert normalizar_etiqueta("  S-Pedido  ") == "S-Pedido"


def test_parse_data_formato_br():
    dt = parse_data_emissao("24/11/2026 10:00:30")
    assert dt == datetime(2026, 11, 24, 10, 0, 30)


def test_parse_data_datetime_direto():
    dt_input = datetime(2026, 11, 24, 8, 43)
    assert parse_data_emissao(dt_input) == dt_input