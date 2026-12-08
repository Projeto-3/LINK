"""Gera o "Pix copia e cola" (BR Code estático, padrão EMV do Banco Central) e o QR Code.

Não usa gateway: o dinheiro vai direto para a chave Pix do projeto.
"""
import re
import unicodedata
from decimal import Decimal

import segno


def _ascii(texto, limite):
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9 ]", "", sem_acento).strip()[:limite] or "NA"


def _campo(id_, valor):
    return f"{id_}{len(valor):02d}{valor}"


def crc16(payload):
    """CRC16/CCITT-FALSE exigido pelo BR Code."""
    crc = 0xFFFF
    for byte in payload.encode("utf-8"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return f"{crc:04X}"


def payload_pix(chave, nome, cidade, valor=None, txid="***"):
    """Monta o código 'copia e cola'. `valor` opcional (Decimal/float)."""
    conta = _campo("00", "br.gov.bcb.pix") + _campo("01", chave.strip())
    txid = re.sub(r"[^A-Za-z0-9]", "", txid)[:25] or "***"
    partes = [
        _campo("00", "01"),
        _campo("26", conta),
        _campo("52", "0000"),
        _campo("53", "986"),
    ]
    if valor:
        partes.append(_campo("54", f"{Decimal(valor):.2f}"))
    partes += [
        _campo("58", "BR"),
        _campo("59", _ascii(nome, 25)),
        _campo("60", _ascii(cidade, 15)),
        _campo("62", _campo("05", txid)),
    ]
    corpo = "".join(partes) + "6304"
    return corpo + crc16(corpo)


def qr_svg(payload):
    """QR Code como string SVG (pronta para inserir no HTML)."""
    qr = segno.make(payload, error="m")
    import io

    buf = io.BytesIO()
    qr.save(buf, kind="svg", xmldecl=False, svgns=True, scale=5, border=2, nl=False,
            title="QR Code Pix", desc="Aponte a câmera do app do seu banco")
    return buf.getvalue().decode()
