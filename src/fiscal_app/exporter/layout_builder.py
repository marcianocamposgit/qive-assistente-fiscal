"""
Monta as 11 colunas na ordem do layout do usuario.
Inclui Status manual do usuario (US-004 CA5).
"""

import pandas as pd
from typing import List
from fiscal_app.domain.models import NotaFiscal, StatusAlerta

COLUNAS_SAIDA = [
    "Emiss\u00e3o",
    "N\u00famero",
    "Valor",
    "Nome/Raz\u00e3o Social Emitente",
    "CNPJ Emitente",
    "CNPJ Destinat\u00e1rio",
    "UF Origem",
    "UF Destino",
    "Status",
    "Etiquetas",
    "Anota\u00e7\u00f5es",
]

ORDEM_ALERTA = {
    StatusAlerta.ATRASADA.value: 0,
    StatusAlerta.ATENCAO.value: 1,
    StatusAlerta.NORMAL.value: 2,
}

STATUS_LABELS = {
    "": "",
    "lancada": "Lancada",
    "s_pedido": "S/Pedido",
    "rejeitada": "Rejeitada",
}


def montar_dataframe(notas: List[NotaFiscal]) -> pd.DataFrame:
    registros = []
    for n in notas:
        registros.append({
            "Emiss\u00e3o": n.emissao.strftime("%d/%m/%Y %H:%M") if n.emissao else "",
            "N\u00famero": n.chave.numero,
            "Valor": n.valor,
            "Nome/Raz\u00e3o Social Emitente": n.razao_social_emitente,
            "CNPJ Emitente": _formatar_cnpj(n.chave.cnpj_emitente),
            "CNPJ Destinat\u00e1rio": _formatar_cnpj(n.chave.cnpj_destinatario),
            "UF Origem": n.uf_origem or "",
            "UF Destino": n.uf_destino or "",
            "Status": STATUS_LABELS.get(n.status_manual, n.status_manual or ""),
            "Etiquetas": n.etiqueta if n.etiqueta and str(n.etiqueta).lower() != "nan" else "",
            "Anota\u00e7\u00f5es": n.anotacao if n.anotacao and str(n.anotacao).lower() != "nan" else "",
            "_tipo": n.tipo.value,
            "_status_alerta": n.status_alerta.value,
        })

    if not registros:
        return pd.DataFrame(columns=COLUNAS_SAIDA + ["_tipo", "_status_alerta"])

    df = pd.DataFrame(registros)
    df["_ordem"] = df["_status_alerta"].map(ORDEM_ALERTA)
    df = df.sort_values(["_ordem", "Emiss\u00e3o", "Valor"], ascending=[True, False, False])
    df = df.drop(columns=["_ordem"])
    df = df.reset_index(drop=True)
    return df


def _formatar_cnpj(cnpj: str) -> str:
    if not cnpj or len(cnpj) != 14:
        return cnpj or ""
    return f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:14]}"
