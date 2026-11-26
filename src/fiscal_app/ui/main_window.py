"""
Tela principal do Assistente Fiscal - US-001 + US-002 + US-004.
Dashboard desktop com gestao de status manual pelo usuario.
"""

import customtkinter as ctk
from tkinter import filedialog, messagebox
import threading
from pathlib import Path
from datetime import datetime

from fiscal_app.config import load_config, BASE_DIR
from fiscal_app.storage.database import get_connection, criar_tabelas
from fiscal_app.storage.repository import atualizar_status_manual
from fiscal_app.domain.models import ChaveMerge
from fiscal_app.services.sla_service import calcular_sla_notas, calcular_resumo_sla, calcular_ranking_prestador
from fiscal_app.services.dashboard_service import (
    calcular_kpis,
    listar_pendencias_prioritarias,
    KPIs,
    PendenciaPrioritaria,
)


CORES = {
    "bg_principal": "#1A1A2E",
    "bg_card": "#16213E",
    "bg_card_hover": "#1B2A4A",
    "texto_primario": "#FFFFFF",
    "texto_secundario": "#8D99AE",
    "texto_valor": "#E0E0E0",
    "azul_accent": "#0F3460",
    "azul_claro": "#00A8E8",
    "verde": "#2ECC71",
    "amarelo": "#F0AD4E",
    "laranja": "#E67E22",
    "vermelho": "#DC3545",
    "cinza_borda": "#2C3E50",
    "bg_badge_atrasada": "#3D1F28",
    "bg_badge_transito": "#3D2F1F",
    "bg_badge_pedido": "#3D3A1F",
}

# Opcoes de status manual (valor_interno -> label_exibicao)
STATUS_OPCOES = {
    "": "-- Status --",
    "lancada": "Lancada",
    "s_pedido": "S/Pedido",
    "rejeitada": "Rejeitada",
}
STATUS_LABELS = list(STATUS_OPCOES.values())
STATUS_VALUES = list(STATUS_OPCOES.keys())


class QiveFiscalApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("Qive Assistente Fiscal")
        self.geometry("1100x750")
        self.minsize(900, 600)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.configure(fg_color=CORES["bg_principal"])

        self.config = load_config()
        db_path = BASE_DIR / self.config["caminhos"]["database"]
        self.conn = get_connection(db_path)
        criar_tabelas(self.conn)
        self.incoming_dir = BASE_DIR / self.config["caminhos"]["incoming"]
        self.outgoing_dir = BASE_DIR / self.config["caminhos"]["outgoing"]
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        self.outgoing_dir.mkdir(parents=True, exist_ok=True)

        self._criar_header()
        self._criar_kpi_cards()
        self._criar_sla_resumo()
        self._criar_area_pendencias()
        self._criar_status_bar()
        self._atualizar_dashboard()

    # -------------------------------------------
    # HEADER
    # -------------------------------------------
    def _criar_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 8))

        titulo_frame = ctk.CTkFrame(header, fg_color="transparent")
        titulo_frame.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            titulo_frame, text="Painel de Recebimento Fiscal",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=CORES["texto_primario"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            titulo_frame, text="Visao diaria de documentos recebidos e pendentes",
            font=ctk.CTkFont(size=13), text_color=CORES["texto_secundario"],
        ).pack(anchor="w", pady=(2, 0))

        btn_frame = ctk.CTkFrame(header, fg_color="transparent")
        btn_frame.pack(side="right")

        self.btn_importar = ctk.CTkButton(
            btn_frame, text="Importar Qive",
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=CORES["azul_claro"], hover_color="#0088C0",
            height=38, width=140, corner_radius=8,
            command=self._importar_arquivos,
        )
        self.btn_importar.pack(side="left", padx=(0, 8))

        self.btn_exportar = ctk.CTkButton(
            btn_frame, text="Exportar Excel",
            font=ctk.CTkFont(size=13),
            fg_color=CORES["azul_accent"], hover_color="#0A2540",
            height=38, width=130, corner_radius=8,
            command=self._exportar_excel,
        )
        self.btn_exportar.pack(side="left")

    # -------------------------------------------
    # KPI CARDS
    # -------------------------------------------
    def _criar_kpi_cards(self):
        self.kpi_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.kpi_frame.pack(fill="x", padx=24, pady=(12, 8))

        self.kpi_cards = {}
        kpis_config = [
            ("documentos_identificados", "Documentos identificados", CORES["azul_claro"]),
            ("lancados_tratados", "Lancados / tratados", CORES["verde"]),
            ("aguardando_em_prazo", "Aguardando / em prazo", CORES["amarelo"]),
            ("pendencias_alertas", "Pendencias / alertas", CORES["vermelho"]),
        ]

        for i, (key, label, cor_accent) in enumerate(kpis_config):
            self.kpi_frame.grid_columnconfigure(i, weight=1)
            card = self._criar_kpi_card(self.kpi_frame, label, "0", cor_accent)
            card.grid(row=0, column=i, padx=6, pady=4, sticky="nsew")
            self.kpi_cards[key] = card

    def _criar_kpi_card(self, parent, titulo, valor, cor_accent):
        card = ctk.CTkFrame(parent, fg_color=CORES["bg_card"], corner_radius=10,
                            border_width=1, border_color=CORES["cinza_borda"])
        accent = ctk.CTkFrame(card, fg_color=cor_accent, height=3, corner_radius=0)
        accent.pack(fill="x", padx=1, pady=(1, 0))
        ctk.CTkLabel(card, text=titulo, font=ctk.CTkFont(size=11),
                     text_color=CORES["texto_secundario"]).pack(anchor="w", padx=16, pady=(12, 0))
        lbl_valor = ctk.CTkLabel(card, text=valor, font=ctk.CTkFont(size=32, weight="bold"),
                                 text_color=CORES["texto_primario"])
        lbl_valor.pack(anchor="w", padx=16, pady=(2, 16))
        card._lbl_valor = lbl_valor
        return card

    def _atualizar_kpis(self, kpis: KPIs):
        self.kpi_cards["documentos_identificados"]._lbl_valor.configure(text=str(kpis.documentos_identificados))
        self.kpi_cards["lancados_tratados"]._lbl_valor.configure(text=str(kpis.lancados_tratados))
        self.kpi_cards["aguardando_em_prazo"]._lbl_valor.configure(text=str(kpis.aguardando_em_prazo))
        self.kpi_cards["pendencias_alertas"]._lbl_valor.configure(text=str(kpis.pendencias_alertas))

    # -------------------------------------------
    # SLA RESUMO COM BARRAS
    # -------------------------------------------
    def _criar_sla_resumo(self):
        self.sla_frame = ctk.CTkFrame(self, fg_color=CORES["bg_card"],
                                       corner_radius=10, border_width=1,
                                       border_color=CORES["cinza_borda"])
        self.sla_frame.pack(fill="x", padx=24, pady=(8, 4))

        # Titulo
        header = ctk.CTkFrame(self.sla_frame, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(12, 4))
        ctk.CTkLabel(header, text="Controle de SLA",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=CORES["texto_primario"]).pack(side="left")
        self.lbl_sla_total = ctk.CTkLabel(header, text="0 tratadas",
                                           font=ctk.CTkFont(size=11),
                                           text_color=CORES["texto_secundario"])
        self.lbl_sla_total.pack(side="right")

        # Barra e dados
        barra_frame = ctk.CTkFrame(self.sla_frame, fg_color="transparent")
        barra_frame.pack(fill="x", padx=16, pady=(4, 12))

        # Coluna esquerda: barra de progresso
        left = ctk.CTkFrame(barra_frame, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True, padx=(0, 16))

        self.sla_progress = ctk.CTkProgressBar(left, width=400, height=20,
                                                 corner_radius=10,
                                                 fg_color=CORES["vermelho"],
                                                 progress_color=CORES["verde"])
        self.sla_progress.pack(fill="x", pady=(4, 2))
        self.sla_progress.set(0)

        labels_frame = ctk.CTkFrame(left, fg_color="transparent")
        labels_frame.pack(fill="x")
        self.lbl_sla_prazo = ctk.CTkLabel(labels_frame, text="No prazo: 0 (0%)",
                                           font=ctk.CTkFont(size=11),
                                           text_color=CORES["verde"])
        self.lbl_sla_prazo.pack(side="left")
        self.lbl_sla_fora = ctk.CTkLabel(labels_frame, text="Fora: 0 (0%)",
                                          font=ctk.CTkFont(size=11),
                                          text_color=CORES["vermelho"])
        self.lbl_sla_fora.pack(side="right")

        # Coluna direita: metricas de atraso
        right = ctk.CTkFrame(barra_frame, fg_color="transparent")
        right.pack(side="right")

        self.lbl_sla_medio = ctk.CTkLabel(right, text="Atraso medio: 0.0d",
                                           font=ctk.CTkFont(size=12, weight="bold"),
                                           text_color=CORES["texto_valor"])
        self.lbl_sla_medio.pack(anchor="e")
        self.lbl_sla_max = ctk.CTkLabel(right, text="Maximo: 0.0d",
                                         font=ctk.CTkFont(size=11),
                                         text_color=CORES["texto_secundario"])
        self.lbl_sla_max.pack(anchor="e")

        # Top ofensores
        self.ofensores_frame = ctk.CTkFrame(self.sla_frame, fg_color="transparent")
        self.ofensores_frame.pack(fill="x", padx=16, pady=(4, 12))

        ctk.CTkLabel(self.ofensores_frame, text="Top prestadores com maior atraso",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=CORES["texto_secundario"]).pack(anchor="w", pady=(4, 2))

        self.ofensores_list = ctk.CTkFrame(self.ofensores_frame, fg_color="transparent")
        self.ofensores_list.pack(fill="x")

    def _atualizar_sla_resumo(self):
        from fiscal_app.storage.repository import listar_todas
        from fiscal_app.services.sla_service import calcular_sla_notas, calcular_resumo_sla, calcular_ranking_prestador

        try:
            notas = listar_todas(self.conn)
            sla_notas = calcular_sla_notas(notas, self.config)
            resumo = calcular_resumo_sla(sla_notas)

            self.lbl_sla_total.configure(text=f"{resumo.total_tratadas} tratadas")

            if resumo.total_calculaveis > 0:
                self.sla_progress.set(resumo.pct_no_prazo / 100)
            else:
                self.sla_progress.set(0)

            self.lbl_sla_prazo.configure(
                text=f"No prazo: {resumo.no_prazo} ({resumo.pct_no_prazo}%)")
            self.lbl_sla_fora.configure(
                text=f"Fora: {resumo.fora_prazo} ({resumo.pct_fora_prazo}%)")
            self.lbl_sla_medio.configure(
                text=f"Atraso medio: {resumo.tempo_medio_atraso}d")
            self.lbl_sla_max.configure(
                text=f"Maximo: {resumo.tempo_maximo_atraso}d")

            # Top ofensores
            ranking = calcular_ranking_prestador(sla_notas)
            for w in self.ofensores_list.winfo_children():
                w.destroy()

            top5 = [r for r in ranking if r.fora_prazo > 0][:5]
            if top5:
                for rk in top5:
                    nome_curto = rk.prestador[:35]
                    if len(rk.prestador) > 35:
                        nome_curto += "..."
                    valor_fmt = f"R$ {rk.valor_atrasado:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                    texto = f"{nome_curto}  |  {rk.fora_prazo} fora  |  {rk.atraso_medio}d medio  |  {valor_fmt}  |  {rk.acoes}"

                    lbl = ctk.CTkLabel(self.ofensores_list, text=texto,
                                       font=ctk.CTkFont(size=11),
                                       text_color=CORES["vermelho"],
                                       anchor="w")
                    lbl.pack(anchor="w", pady=1)
            else:
                ctk.CTkLabel(self.ofensores_list, text="Nenhum prestador com atraso",
                             font=ctk.CTkFont(size=11),
                             text_color=CORES["verde"]).pack(anchor="w")

        except Exception as e:
            print(f"[SLA] Erro ao atualizar resumo: {e}")

    # -------------------------------------------
    # LISTA DE PENDENCIAS
    # -------------------------------------------
    def _criar_area_pendencias(self):
        secao_header = ctk.CTkFrame(self, fg_color="transparent")
        secao_header.pack(fill="x", padx=24, pady=(12, 4))

        ctk.CTkLabel(secao_header, text="Pendencias prioritarias",
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=CORES["texto_primario"]).pack(side="left")

        self.lbl_count_pendencias = ctk.CTkLabel(
            secao_header, text="0 itens", font=ctk.CTkFont(size=12),
            text_color=CORES["texto_secundario"])
        self.lbl_count_pendencias.pack(side="right")

        self.scroll_pendencias = ctk.CTkScrollableFrame(
            self, fg_color="transparent", corner_radius=0)
        self.scroll_pendencias.pack(fill="both", expand=True, padx=24, pady=(0, 8))

    def _atualizar_pendencias(self, pendencias: list):
        for widget in self.scroll_pendencias.winfo_children():
            widget.destroy()

        self.lbl_count_pendencias.configure(text=f"{len(pendencias)} itens")

        if not pendencias:
            ctk.CTkLabel(self.scroll_pendencias,
                         text="Nenhuma pendencia encontrada. Tudo em dia!",
                         font=ctk.CTkFont(size=14),
                         text_color=CORES["verde"]).pack(pady=40)
            return

        for p in pendencias:
            self._criar_item_pendencia(p)

    def _criar_item_pendencia(self, p: PendenciaPrioritaria):
        item = ctk.CTkFrame(self.scroll_pendencias, fg_color=CORES["bg_card"],
                            corner_radius=8, border_width=1, border_color=CORES["cinza_borda"])
        item.pack(fill="x", pady=3)

        content = ctk.CTkFrame(item, fg_color="transparent")
        content.pack(fill="x", padx=12, pady=10)

        # Badge
        badge_bg = {
            "#DC3545": CORES["bg_badge_atrasada"],
            "#E67E22": CORES["bg_badge_transito"],
            "#F0AD4E": CORES["bg_badge_pedido"],
        }.get(p.badge_cor, CORES["bg_card"])

        badge_frame = ctk.CTkFrame(content, fg_color=badge_bg, corner_radius=6, width=120)
        badge_frame.pack(side="left", padx=(0, 12))
        badge_frame.pack_propagate(False)
        badge_frame.configure(width=120, height=32)
        ctk.CTkLabel(badge_frame, text=p.badge, font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=p.badge_cor).place(relx=0.5, rely=0.5, anchor="center")

        # Info
        info_frame = ctk.CTkFrame(content, fg_color="transparent")
        info_frame.pack(side="left", fill="x", expand=True)

        razao_curta = p.razao_social_emitente[:45]
        if len(p.razao_social_emitente) > 45:
            razao_curta += "..."

        ctk.CTkLabel(info_frame, text=f"{p.tipo} {p.numero}  -  {razao_curta}",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=CORES["texto_primario"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(info_frame, text=p.contexto, font=ctk.CTkFont(size=11),
                     text_color=CORES["texto_secundario"], anchor="w").pack(anchor="w", pady=(2, 0))

        # Valor
        valor_fmt = f"R$ {p.valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        ctk.CTkLabel(content, text=valor_fmt, font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=CORES["texto_valor"]).pack(side="right", padx=(12, 0))

        # --- SELETOR DE STATUS (US-004) ---
        status_atual_label = STATUS_OPCOES.get(p.status_manual, "-- Status --")

        combo = ctk.CTkOptionMenu(
            content,
            values=STATUS_LABELS,
            width=120,
            height=30,
            font=ctk.CTkFont(size=11),
            fg_color=CORES["azul_accent"],
            button_color=CORES["azul_accent"],
            button_hover_color="#0A2540",
            dropdown_fg_color=CORES["bg_card"],
            dropdown_hover_color=CORES["bg_card_hover"],
            command=lambda escolha, pend=p: self._on_status_change(pend, escolha),
        )
        combo.set(status_atual_label)
        combo.pack(side="right", padx=(8, 0))

    def _on_status_change(self, pendencia: PendenciaPrioritaria, label_escolhido: str):
        """Callback: usuario alterou status de uma nota."""
        # Converter label de volta pra valor interno
        idx = STATUS_LABELS.index(label_escolhido) if label_escolhido in STATUS_LABELS else 0
        valor_interno = STATUS_VALUES[idx]

        # Gravar no banco
        chave = ChaveMerge(
            numero=pendencia.numero,
            cnpj_emitente=pendencia.cnpj_emitente,
            cnpj_destinatario=pendencia.cnpj_destinatario,
        )
        atualizar_status_manual(self.conn, chave, valor_interno)

        # Reaplicar alertas na nota afetada
        self._reaplicar_alertas_nota(chave)

        # Atualizar dashboard inteiro
        self._atualizar_dashboard()
        self._set_status(
            f"Status atualizado: {pendencia.tipo} {pendencia.numero} -> {label_escolhido}"
        )

    def _reaplicar_alertas_nota(self, chave: ChaveMerge):
        """Reaplicar regras de alerta apos mudanca de status manual."""
        from fiscal_app.storage.repository import listar_todas, atualizar_status_alerta
        from fiscal_app.domain.alert_rules import aplicar_alertas

        agora = datetime.now()
        notas = listar_todas(self.conn)
        for nota in notas:
            if nota.chave.as_tuple() == chave.as_tuple():
                aplicar_alertas(nota, agora, self.config)
                atualizar_status_alerta(self.conn, nota)
                break

    # -------------------------------------------
    # STATUS BAR
    # -------------------------------------------
    def _criar_status_bar(self):
        self.status_bar = ctk.CTkFrame(self, fg_color=CORES["bg_card"], height=30, corner_radius=0)
        self.status_bar.pack(fill="x", side="bottom")
        self.lbl_status = ctk.CTkLabel(self.status_bar, text="Pronto",
                                       font=ctk.CTkFont(size=11), text_color=CORES["texto_secundario"])
        self.lbl_status.pack(side="left", padx=16, pady=4)
        self.lbl_ultima_atualizacao = ctk.CTkLabel(self.status_bar, text="",
                                                    font=ctk.CTkFont(size=11), text_color=CORES["texto_secundario"])
        self.lbl_ultima_atualizacao.pack(side="right", padx=16, pady=4)

    def _set_status(self, texto: str):
        self.lbl_status.configure(text=texto)
        self.update_idletasks()

    # -------------------------------------------
    # ACOES
    # -------------------------------------------
    def _atualizar_dashboard(self):
        try:
            kpis = calcular_kpis(self.conn)
            self._atualizar_kpis(kpis)
            pendencias = listar_pendencias_prioritarias(self.conn)
            self._atualizar_pendencias(pendencias)
            self._atualizar_sla_resumo()

            agora = datetime.now().strftime("%d/%m/%Y %H:%M")
            self.lbl_ultima_atualizacao.configure(text=f"Atualizado: {agora}")
        except Exception as e:
            self._set_status(f"Erro ao carregar dashboard: {e}")

    def _importar_arquivos(self):
        arquivos = filedialog.askopenfilenames(
            title="Selecionar exports do Qive",
            initialdir=str(self.incoming_dir),
            filetypes=[("Excel", "*.xlsx"), ("Todos", "*.*")])
        if not arquivos:
            return

        from shutil import copy2
        for arq in arquivos:
            arq_path = Path(arq)
            destino = self.incoming_dir / arq_path.name
            if arq_path.parent != self.incoming_dir:
                copy2(str(arq_path), str(destino))

        self.btn_importar.configure(state="disabled", text="Importando...")
        self._set_status("Importando arquivos...")
        thread = threading.Thread(target=self._executar_pipeline, daemon=True)
        thread.start()

    def _executar_pipeline(self):
        try:
            from fiscal_app.ingestion.nfe_reader import ler_nfe
            from fiscal_app.ingestion.nfse_reader import ler_nfse
            from fiscal_app.storage.repository import upsert_notas, listar_todas, atualizar_status_alerta
            from fiscal_app.domain.alert_rules import aplicar_alertas
            from fiscal_app.exporter.layout_builder import montar_dataframe
            from fiscal_app.exporter.excel_exporter import exportar_excel

            todas_notas = []
            for arq in self.incoming_dir.glob("NF-e*.xlsx"):
                self.after(0, self._set_status, f"Lendo NF-e: {arq.name}...")
                todas_notas.extend(ler_nfe(arq))
            for arq in self.incoming_dir.glob("NFS-e*.xlsx"):
                self.after(0, self._set_status, f"Lendo NFS-e: {arq.name}...")
                todas_notas.extend(ler_nfse(arq))

            self.after(0, self._set_status, "Merge incremental...")
            stats = upsert_notas(self.conn, todas_notas)

            self.after(0, self._set_status, "Aplicando regras de alerta...")
            agora = datetime.now()
            notas_db = listar_todas(self.conn)
            for nota in notas_db:
                aplicar_alertas(nota, agora, self.config)
                atualizar_status_alerta(self.conn, nota)

            self.after(0, self._set_status, "Gerando Excel e Relatorio SLA...")
            notas_final = listar_todas(self.conn)
            df = montar_dataframe(notas_final)
            sla_notas = calcular_sla_notas(notas_final, self.config)
            sla_resumo = calcular_resumo_sla(sla_notas)
            ranking = calcular_ranking_prestador(sla_notas)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            caminho_saida = self.outgoing_dir / f"painel_fiscal_{timestamp}.xlsx"
            exportar_excel(df, caminho_saida, sla_notas=sla_notas, sla_resumo=sla_resumo, ranking=ranking)

            resumo = (f"Concluido! {len(todas_notas)} lidas | "
                      f"Inseridas: {stats['inseridas']} | "
                      f"Atualizadas: {stats['atualizadas']} | "
                      f"Excel: {caminho_saida.name}")
            self.after(0, self._pos_importacao, resumo)

        except Exception as e:
            self.after(0, self._set_status, f"Erro: {e}")
            self.after(0, lambda: self.btn_importar.configure(state="normal", text="Importar Qive"))

    def _pos_importacao(self, resumo: str):
        self.btn_importar.configure(state="normal", text="Importar Qive")
        self._set_status(resumo)
        self._atualizar_dashboard()
        messagebox.showinfo("Importacao concluida", resumo)

    def _exportar_excel(self):
        try:
            from fiscal_app.storage.repository import listar_todas
            from fiscal_app.exporter.layout_builder import montar_dataframe
            from fiscal_app.exporter.excel_exporter import exportar_excel

            self._set_status("Exportando Excel...")
            notas = listar_todas(self.conn)
            df = montar_dataframe(notas)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            caminho = self.outgoing_dir / f"painel_fiscal_{timestamp}.xlsx"
            sla_notas = calcular_sla_notas(notas, self.config)
            sla_resumo = calcular_resumo_sla(sla_notas)
            ranking = calcular_ranking_prestador(sla_notas)
            exportar_excel(df, caminho, sla_notas=sla_notas, sla_resumo=sla_resumo, ranking=ranking)
            self._set_status(f"Excel gerado: {caminho.name} | SLA: {sla_resumo.pct_no_prazo}% no prazo")
            messagebox.showinfo("Exportado", f"Arquivo salvo em:\n{caminho}")
        except Exception as e:
            self._set_status(f"Erro ao exportar: {e}")


def abrir_dashboard():
    app = QiveFiscalApp()
    app.mainloop()
