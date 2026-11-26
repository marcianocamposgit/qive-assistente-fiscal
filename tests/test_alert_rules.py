"""Testes das regras de alerta R1, R2, R3."""

from datetime import datetime, timedelta
from fiscal_app.domain.models import NotaFiscal, TipoDocumento, ChaveMerge, StatusAlerta
from fiscal_app.domain.alert_rules import aplicar_alertas

CONFIG_MOCK = {
    "alertas": {
        "nfse_sem_tratamento": {
            "horas_limite": 48,
            "etiquetas_pendentes": ["", "S-Pedido"],
        },
        "nfe_intraestadual": {"dias_limite": 7},
        "nfe_interestadual": {"dias_limite": 15},
    }
}

def _nota_base(**kwargs):
    defaults = dict(
        tipo=TipoDocumento.NFE,
        chave=ChaveMerge("123", "11111111000100", "22222222000100"),
        emissao=datetime.now(),
        valor=1000.0,
        razao_social_emitente="Teste LTDA",
    )
    defaults.update(kwargs)
    return NotaFiscal(**defaults)


def test_r1_nfse_alerta_apos_48h():
    nota = _nota_base(
        tipo=TipoDocumento.NFSE,
        emissao=datetime.now() - timedelta(hours=49),
        etiqueta=None,
    )
    resultado = aplicar_alertas(nota, datetime.now(), CONFIG_MOCK)
    assert resultado.status_alerta == StatusAlerta.ATRASADA


def test_r1_nfse_sem_alerta_antes_48h():
    nota = _nota_base(
        tipo=TipoDocumento.NFSE,
        emissao=datetime.now() - timedelta(hours=10),
        etiqueta=None,
    )
    resultado = aplicar_alertas(nota, datetime.now(), CONFIG_MOCK)
    assert resultado.status_alerta == StatusAlerta.NORMAL


def test_r1_nfse_ja_lancada_sem_alerta():
    nota = _nota_base(
        tipo=TipoDocumento.NFSE,
        emissao=datetime.now() - timedelta(hours=100),
        etiqueta="ja lancada",
    )
    resultado = aplicar_alertas(nota, datetime.now(), CONFIG_MOCK)
    assert resultado.status_alerta == StatusAlerta.NORMAL


def test_r2_nfe_intra_alerta_apos_7dias():
    nota = _nota_base(
        emissao=datetime.now() - timedelta(days=8),
        uf_origem="AM",
        uf_destino="AM",
        manifestacao=None,
    )
    resultado = aplicar_alertas(nota, datetime.now(), CONFIG_MOCK)
    assert resultado.status_alerta == StatusAlerta.ATRASADA


def test_r2_nfe_intra_com_manifestacao_sem_alerta():
    nota = _nota_base(
        emissao=datetime.now() - timedelta(days=30),
        uf_origem="AM",
        uf_destino="AM",
        manifestacao="Ciente",
    )
    resultado = aplicar_alertas(nota, datetime.now(), CONFIG_MOCK)
    assert resultado.status_alerta == StatusAlerta.NORMAL


def test_r3_nfe_inter_alerta_apos_15dias():
    nota = _nota_base(
        emissao=datetime.now() - timedelta(days=16),
        uf_origem="SP",
        uf_destino="AM",
        manifestacao=None,
    )
    resultado = aplicar_alertas(nota, datetime.now(), CONFIG_MOCK)
    assert resultado.status_alerta == StatusAlerta.ATRASADA


def test_r3_nfe_inter_sem_alerta_antes_15dias():
    nota = _nota_base(
        emissao=datetime.now() - timedelta(days=10),
        uf_origem="SP",
        uf_destino="AM",
        manifestacao=None,
    )
    resultado = aplicar_alertas(nota, datetime.now(), CONFIG_MOCK)
    assert resultado.status_alerta == StatusAlerta.NORMAL