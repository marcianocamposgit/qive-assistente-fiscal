"""
Gera .xlsx com duas abas:
1. Painel Fiscal (operacional - 11 colunas)
2. Relatorio SLA (resumo + ranking por prestador + detalhe)
"""

import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import List
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from fiscal_app.exporter.layout_builder import COLUNAS_SAIDA
from fiscal_app.services.sla_service import SLANota, SLAResumo, RankingPrestador

# --- Estilos ---
FILL_ATRASADA = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
FONT_ATRASADA = Font(color="9C0006")
FILL_ATENCAO = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
FONT_ATENCAO = Font(color="9C6500")
FILL_LANCADA = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FONT_LANCADA = Font(color="006100")
FILL_REJEITADA = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
FONT_REJEITADA = Font(color="595959")
FILL_HEADER = PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
FONT_HEADER = Font(color="FFFFFF", bold=True, size=11)
FILL_RESUMO = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
FILL_RANKING_HEADER = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
FONT_TITULO = Font(bold=True, size=14, color="2F5496")
FONT_METRICA_LABEL = Font(bold=True, size=11, color="2F5496")
FONT_METRICA_VALOR = Font(bold=True, size=14, color="1A1A2E")
BORDER_THIN = Border(
    left=Side(style="thin", color="D9D9D9"), right=Side(style="thin", color="D9D9D9"),
    top=Side(style="thin", color="D9D9D9"), bottom=Side(style="thin", color="D9D9D9"),
)

LARGURAS_PAINEL = {
    "Emiss\u00e3o": 18, "N\u00famero": 12, "Valor": 16,
    "Nome/Raz\u00e3o Social Emitente": 42, "CNPJ Emitente": 22,
    "CNPJ Destinat\u00e1rio": 22, "UF Origem": 10, "UF Destino": 10,
    "Status": 14, "Etiquetas": 18, "Anota\u00e7\u00f5es": 30,
}

COLUNAS_SLA = [
    "Documento", "Tipo", "Fornecedor", "Valor",
    "Rota", "Regra", "Prazo",
    "Emissao", "Tratada em", "Status",
    "Situacao SLA", "Atraso",
]
LARGURAS_SLA = {
    "Documento": 14, "Tipo": 8, "Fornecedor": 38, "Valor": 16,
    "Rota": 12, "Regra": 12, "Prazo": 8,
    "Emissao": 18, "Tratada em": 18, "Status": 12,
    "Situacao SLA": 18, "Atraso": 12,
}

COLUNAS_RANKING = [
    "Prestador", "Tratadas", "No prazo", "Fora prazo",
    "% Aderencia", "Atraso medio", "Atraso max",
    "Valor total", "Valor atrasado", "Acoes",
]
LARGURAS_RANKING = {
    "Prestador": 42, "Tratadas": 10, "No prazo": 10, "Fora prazo": 10,
    "% Aderencia": 12, "Atraso medio": 12, "Atraso max": 12,
    "Valor total": 18, "Valor atrasado": 18, "Acoes": 22,
}


def exportar_excel(df: pd.DataFrame, caminho_saida: Path,
                   sla_notas: List[SLANota] = None,
                   sla_resumo: SLAResumo = None,
                   ranking: List[RankingPrestador] = None) -> Path:
    caminho_saida = Path(caminho_saida)
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)

    wb = Workbook()
    ws_painel = wb.active
    ws_painel.title = "Painel Fiscal"
    _escrever_aba_painel(ws_painel, df)

    if sla_notas is not None:
        ws_sla = wb.create_sheet("Relatorio SLA")
        _escrever_aba_sla(ws_sla, sla_notas, sla_resumo, ranking)

    wb.save(str(caminho_saida))
    print(f"[Excel Exporter] Arquivo gerado: {caminho_saida}")
    return caminho_saida


# ===================================================
# ABA 1: PAINEL FISCAL
# ===================================================
def _escrever_aba_painel(ws, df):
    for col_idx, col_name in enumerate(COLUNAS_SAIDA, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.fill = FILL_HEADER
        cell.font = FONT_HEADER
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER_THIN

    for row_idx, (_, row) in enumerate(df.iterrows(), start=2):
        status_alerta = row.get("_status_alerta", "normal")
        status_manual = row.get("Status", "")
        for col_idx, col_name in enumerate(COLUNAS_SAIDA, start=1):
            valor = row.get(col_name, "")
            cell = ws.cell(row=row_idx, column=col_idx, value=valor)
            cell.border = BORDER_THIN
            cell.alignment = Alignment(vertical="center")
            if col_name == "Valor" and isinstance(valor, (int, float)):
                cell.number_format = '#,##0.00'
                cell.alignment = Alignment(horizontal="right", vertical="center")
            if col_name in ("UF Origem", "UF Destino", "Status"):
                cell.alignment = Alignment(horizontal="center", vertical="center")

        if status_manual == "Lancada":
            _aplicar_estilo_linha(ws, row_idx, len(COLUNAS_SAIDA), FILL_LANCADA, FONT_LANCADA)
        elif status_manual == "Rejeitada":
            _aplicar_estilo_linha(ws, row_idx, len(COLUNAS_SAIDA), FILL_REJEITADA, FONT_REJEITADA)
        elif status_alerta == "atrasada":
            _aplicar_estilo_linha(ws, row_idx, len(COLUNAS_SAIDA), FILL_ATRASADA, FONT_ATRASADA)
        elif status_alerta == "atencao":
            _aplicar_estilo_linha(ws, row_idx, len(COLUNAS_SAIDA), FILL_ATENCAO, FONT_ATENCAO)

    for col_idx, col_name in enumerate(COLUNAS_SAIDA, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = LARGURAS_PAINEL.get(col_name, 15)

    ultima_linha = len(df) + 1
    ultima_col = get_column_letter(len(COLUNAS_SAIDA))
    ws.auto_filter.ref = f"A1:{ultima_col}{ultima_linha}"
    ws.freeze_panes = "A2"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_margins.left = 0.4
    ws.page_margins.right = 0.4
    agora = datetime.now().strftime("%d/%m/%Y %H:%M")
    ws.oddHeader.center.text = f"Painel Fiscal - Gerado em {agora}"
    ws.oddFooter.right.text = "Pagina &P de &N"
    ws.print_area = f"A1:{ultima_col}{ultima_linha}"
    ws.print_title_rows = "1:1"


# ===================================================
# ABA 2: RELATORIO SLA
# ===================================================
def _escrever_aba_sla(ws, sla_notas, resumo, ranking):
    row = 1

    # --- BLOCO 1: Resumo geral ---
    if resumo and resumo.total_calculaveis > 0:
        for c in range(1, len(COLUNAS_SLA) + 1):
            for r in range(1, 4):
                ws.cell(row=r, column=c).fill = FILL_RESUMO

        ws.cell(row=1, column=1, value="Resumo de SLA").font = FONT_TITULO
        metricas = [
            ("Total tratadas", str(resumo.total_tratadas)),
            ("No prazo", f"{resumo.no_prazo} ({resumo.pct_no_prazo}%)"),
            ("Fora do prazo", f"{resumo.fora_prazo} ({resumo.pct_fora_prazo}%)"),
            ("Atraso medio", f"{resumo.tempo_medio_atraso}d"),
            ("Atraso maximo", f"{resumo.tempo_maximo_atraso}d"),
            ("Valor atrasadas", f"R$ {resumo.valor_total_atrasadas:,.2f}"),
        ]
        for i, (label, valor) in enumerate(metricas):
            col = (i * 2) + 1
            if col <= len(COLUNAS_SLA):
                ws.cell(row=2, column=col, value=label).font = FONT_METRICA_LABEL
                ws.cell(row=3, column=col, value=valor).font = FONT_METRICA_VALOR
        row = 5

    # --- BLOCO 2: Ranking por prestador ---
    if ranking:
        ws.cell(row=row, column=1, value="Ranking por Prestador (maior gargalo primeiro)").font = FONT_TITULO
        row += 1

        # Header do ranking
        for col_idx, col_name in enumerate(COLUNAS_RANKING, start=1):
            cell = ws.cell(row=row, column=col_idx, value=col_name)
            cell.fill = FILL_RANKING_HEADER
            cell.font = FONT_HEADER
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = BORDER_THIN
        row += 1

        # Dados do ranking
        for rk in ranking:
            valores = [
                rk.prestador, rk.total_tratadas, rk.no_prazo, rk.fora_prazo,
                f"{rk.pct_aderencia}%", f"{rk.atraso_medio}d", f"{rk.atraso_maximo}d",
                rk.valor_total, rk.valor_atrasado, rk.acoes,
            ]
            for col_idx, val in enumerate(valores, start=1):
                cell = ws.cell(row=row, column=col_idx, value=val)
                cell.border = BORDER_THIN
                cell.alignment = Alignment(vertical="center")
                if COLUNAS_RANKING[col_idx - 1] in ("Valor total", "Valor atrasado") and isinstance(val, (int, float)):
                    cell.number_format = '#,##0.00'
                    cell.alignment = Alignment(horizontal="right", vertical="center")

            # Cor por aderencia
            if rk.pct_aderencia >= 80:
                _aplicar_estilo_linha(ws, row, len(COLUNAS_RANKING), FILL_LANCADA, FONT_LANCADA)
            elif rk.fora_prazo > 0:
                _aplicar_estilo_linha(ws, row, len(COLUNAS_RANKING), FILL_ATRASADA, FONT_ATRASADA)
            row += 1

        row += 1  # Espaco antes do detalhe

    # Larguras do ranking (aplicar nas colunas existentes)
    for col_idx, col_name in enumerate(COLUNAS_RANKING, start=1):
        largura_atual = ws.column_dimensions[get_column_letter(col_idx)].width or 0
        nova = LARGURAS_RANKING.get(col_name, 15)
        ws.column_dimensions[get_column_letter(col_idx)].width = max(largura_atual, nova)

    # --- BLOCO 3: Detalhe por nota ---
    ws.cell(row=row, column=1, value="Detalhe por Nota").font = FONT_TITULO
    row += 1

    # Header
    for col_idx, col_name in enumerate(COLUNAS_SLA, start=1):
        cell = ws.cell(row=row, column=col_idx, value=col_name)
        cell.fill = FILL_HEADER
        cell.font = FONT_HEADER
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = BORDER_THIN
    header_row = row
    row += 1

    # Dados
    for s in sla_notas:
        valores = [
            s.numero, s.tipo, s.razao_social_emitente, s.valor,
            s.rota, s.regra, f"{s.prazo_dias}d",
            s.emissao, s.tratada_em, s.status,
            s.situacao_sla, s.atraso_formatado,
        ]
        for col_idx, val in enumerate(valores, start=1):
            cell = ws.cell(row=row, column=col_idx, value=val)
            cell.border = BORDER_THIN
            cell.alignment = Alignment(vertical="center")
            if COLUNAS_SLA[col_idx - 1] == "Valor" and isinstance(val, (int, float)):
                cell.number_format = '#,##0.00'
                cell.alignment = Alignment(horizontal="right", vertical="center")

        if s.situacao_sla == "Atrasado":
            _aplicar_estilo_linha(ws, row, len(COLUNAS_SLA), FILL_ATRASADA, FONT_ATRASADA)
        elif s.situacao_sla == "OK":
            _aplicar_estilo_linha(ws, row, len(COLUNAS_SLA), FILL_LANCADA, FONT_LANCADA)
        row += 1

    # Larguras do detalhe
    for col_idx, col_name in enumerate(COLUNAS_SLA, start=1):
        largura_atual = ws.column_dimensions[get_column_letter(col_idx)].width or 0
        nova = LARGURAS_SLA.get(col_name, 15)
        ws.column_dimensions[get_column_letter(col_idx)].width = max(largura_atual, nova)

    # Filtro no detalhe
    ultima_col = get_column_letter(len(COLUNAS_SLA))
    ws.auto_filter.ref = f"A{header_row}:{ultima_col}{row - 1}"
    ws.freeze_panes = f"A{header_row + 1}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def _aplicar_estilo_linha(ws, row_idx, num_cols, fill, font):
    for c in range(1, num_cols + 1):
        ws.cell(row=row_idx, column=c).fill = fill
        ws.cell(row=row_idx, column=c).font = font
