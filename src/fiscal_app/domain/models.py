"""Estruturas da nota fiscal, chave de merge e status."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class TipoDocumento(Enum):
    NFE = "NF-e"
    NFSE = "NFS-e"


class StatusAlerta(Enum):
    NORMAL = "normal"
    ATENCAO = "atencao"
    ATRASADA = "atrasada"


class StatusManual(Enum):
    VAZIO = ""
    LANCADA = "lancada"
    S_PEDIDO = "s_pedido"
    REJEITADA = "rejeitada"

    @property
    def label(self) -> str:
        labels = {"": "", "lancada": "Lancada", "s_pedido": "S/Pedido", "rejeitada": "Rejeitada"}
        return labels.get(self.value, self.value)


@dataclass
class ChaveMerge:
    numero: str
    cnpj_emitente: str
    cnpj_destinatario: str
    def as_tuple(self) -> tuple:
        return (self.numero, self.cnpj_emitente, self.cnpj_destinatario)


@dataclass
class NotaFiscal:
    tipo: TipoDocumento
    chave: ChaveMerge
    emissao: datetime
    valor: float
    razao_social_emitente: str
    etiqueta: Optional[str] = None
    anotacao: Optional[str] = None
    manifestacao: Optional[str] = None
    uf_origem: Optional[str] = None
    uf_destino: Optional[str] = None
    status_alerta: StatusAlerta = StatusAlerta.NORMAL
    status_manual: str = ""
    tratada_em: Optional[datetime] = None
