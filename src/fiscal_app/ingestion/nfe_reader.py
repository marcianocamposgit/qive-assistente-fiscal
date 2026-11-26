"""Leitura do export NF-e do Qive (32 colunas) e extracao dos campos necessarios."""

import pandas as pd
from pathlib import Path
from typing import List
from fiscal_app.domain.models import NotaFiscal, TipoDocumento, ChaveMerge
from fiscal_app.domain.normalizers import normalizar_cnpj, normalizar_etiqueta, parse_data_emissao


def ler_nfe(caminho: Path) -> List[NotaFiscal]:
    """Le arquivo Excel de NF-e e retorna lista de NotaFiscal."""
    df = pd.read_excel(caminho, engine="openpyxl")

    notas = []
    for idx, row in df.iterrows():
        try:
            chave = ChaveMerge(
                numero=str(row.get("N\u00famero", "")).strip(),
                cnpj_emitente=normalizar_cnpj(row.get("CNPJ Emitente")),
                cnpj_destinatario=normalizar_cnpj(row.get("CNPJ Destinat\u00e1rio")),
            )
            nota = NotaFiscal(
                tipo=TipoDocumento.NFE,
                chave=chave,
                emissao=parse_data_emissao(row.get("Emiss\u00e3o")),
                valor=float(row.get("Valor", 0) or 0),
                razao_social_emitente=str(
                    row.get("Nome/Raz\u00e3o Social Emitente", "")
                ).strip(),
                etiqueta=normalizar_etiqueta(row.get("Etiquetas")),
                anotacao=_safe_str(row.get("Anota\u00e7\u00f5es")),
                manifestacao=_safe_str(row.get("Manifesta\u00e7\u00e3o")),
                uf_origem=_safe_str(row.get("UF Origem")),
                uf_destino=_safe_str(row.get("UF Destino")),
            )
            notas.append(nota)
        except Exception as e:
            print(f"[NF-e Reader] Erro na linha {idx + 2}: {e}")
            continue

    print(f"[NF-e Reader] {len(notas)} notas lidas de {caminho.name}")
    return notas


def _safe_str(valor) -> str:
    """Converte para string limpa ou None."""
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return None
    val = str(valor).strip()
    return val if val else None
