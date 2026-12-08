"""Certificado de voluntariado em PDF (fpdf2, sem dependências de sistema)."""
from django.utils import timezone
from fpdf import FPDF

VERDE = (15, 118, 110)


def _txt(s):
    # fontes padrão do PDF usam latin-1 (cobre acentos do português)
    return str(s).encode("latin-1", "replace").decode("latin-1")


def gerar_certificado(voluntario, projeto, horas, desde):
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(False)
    pdf.add_page()
    w, h = pdf.w, pdf.h

    pdf.set_draw_color(*VERDE)
    pdf.set_line_width(2)
    pdf.rect(8, 8, w - 16, h - 16)
    pdf.set_line_width(0.4)
    pdf.rect(13, 13, w - 26, h - 26)

    pdf.set_text_color(*VERDE)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_xy(0, 28)
    pdf.cell(w, 10, "LINK COMMUNITY", align="C")

    pdf.set_text_color(30, 41, 59)
    pdf.set_font("Helvetica", "B", 34)
    pdf.set_xy(0, 48)
    pdf.cell(w, 16, "CERTIFICADO DE VOLUNTARIADO", align="C")

    pdf.set_font("Helvetica", "", 16)
    pdf.set_xy(30, 82)
    pdf.cell(w - 60, 8, "Certificamos que", align="C")

    pdf.set_font("Helvetica", "B", 28)
    pdf.set_text_color(*VERDE)
    pdf.set_xy(20, 94)
    pdf.cell(w - 40, 14, _txt(voluntario.nome_completo), align="C")

    pdf.set_text_color(30, 41, 59)
    pdf.set_font("Helvetica", "", 16)
    pdf.set_xy(30, 116)
    horas_fmt = f"{horas:g}".replace(".", ",")
    pdf.multi_cell(w - 60, 9, _txt(
        f"dedicou {horas_fmt} hora(s) de trabalho voluntario ao projeto \"{projeto.nome}\" "
        f"({projeto.cidade}), desde {desde:%d/%m/%Y}."), align="C")

    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(100, 116, 139)
    pdf.set_xy(0, h - 38)
    pdf.cell(w, 6, _txt(f"Emitido em {timezone.localdate():%d/%m/%Y} pelo LINK Community"), align="C")
    pdf.set_xy(0, h - 31)
    pdf.cell(w, 6, _txt(f"Responsavel pelo projeto: {projeto.dono.nome_completo}"), align="C")
    return bytes(pdf.output())
