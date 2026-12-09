"""Buduje raport PDF z docs/raport.md, wstawiając aktualne wyniki z docs/wyniki/*.md.

    python -m scripts.raporty           # najpierw: aktualne wyniki zapytań
    python -m scripts.explain_indeksy   #           i plany wykonania
    python -m scripts.zbuduj_raport     # -> docs/raport.pdf

Obsługiwany podzbiór Markdown: nagłówki #/##/###, akapity, listy "- ", tabele |...|,
bloki ```kodu```, **pogrubienie**, `kod`, *kursywa*, obrazy ![podpis](plik){szer=cm},
<!-- nowa_strona --> oraz wstawki:
    {{data}}  {{explain}}  {{tabela:plik.md:sekcja|kolumny=a,b|wiersze=N}}
"""
import re
import sys
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, Preformatted, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from app.config import ROOT

DOCS = ROOT / "docs"
WYNIKI = DOCS / "wyniki"
FONTY = DOCS / "fonts"

pdfmetrics.registerFont(TTFont("DV", str(FONTY / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DV-B", str(FONTY / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DV-I", str(FONTY / "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFont(TTFont("DV-M", str(FONTY / "DejaVuSansMono.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-B")

NIEBIESKI = colors.HexColor("#2f5d8a")
S = {
    "tytul": ParagraphStyle("tytul", fontName="DV-B", fontSize=19, leading=24, textColor=NIEBIESKI, spaceAfter=10),
    "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=13.5, leading=17, textColor=NIEBIESKI, spaceBefore=10, spaceAfter=5),
    "h3": ParagraphStyle("h3", fontName="DV-B", fontSize=11, leading=14, spaceBefore=6, spaceAfter=3),
    "p": ParagraphStyle("p", fontName="DV", fontSize=9.2, leading=12.6, spaceAfter=5),
    "li": ParagraphStyle("li", fontName="DV", fontSize=9.2, leading=12.4, leftIndent=12, bulletIndent=3, spaceAfter=2),
    "kod": ParagraphStyle("kod", fontName="DV-M", fontSize=7.3, leading=9, backColor=colors.HexColor("#f4f6f8"),
                          borderColor=colors.HexColor("#d0d7de"), borderWidth=0.5, borderPadding=5,
                          spaceBefore=4, spaceAfter=8),
    "tab": ParagraphStyle("tab", fontName="DV", fontSize=7.4, leading=9),
    "tab_b": ParagraphStyle("tab_b", fontName="DV-B", fontSize=7.4, leading=9, textColor=colors.white),
    "podpis": ParagraphStyle("podpis", fontName="DV-I", fontSize=8, leading=10, alignment=TA_CENTER,
                             textColor=colors.HexColor("#555555"), spaceAfter=8),
    "uwaga": ParagraphStyle("uwaga", fontName="DV-I", fontSize=8.5, leading=11, textColor=colors.HexColor("#a04000"),
                            spaceAfter=6),
}
SZER_STRONY = A4[0] - 3.6 * cm


def inline(tekst: str) -> str:
    """Markdown inline -> znaczniki ReportLab."""
    t = escape(tekst)
    t = re.sub(r"`([^`]+)`", r'<font face="DV-M" size="8.2" color="#8a2b06">\1</font>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", t)
    return t


# ---------------------------------------------------------------- tabele wyników
def sekcje_md(plik: str) -> dict[str, list[list[str]]]:
    """Zwraca {nazwa_sekcji: wiersze_tabeli} z pliku docs/wyniki/<plik>."""
    sciezka = WYNIKI / plik
    if not sciezka.exists():
        return {}
    wynik, sekcja, wiersze = {}, None, []
    for linia in sciezka.read_text(encoding="utf-8").splitlines():
        if linia.startswith("## "):
            if sekcja:
                wynik[sekcja] = wiersze
            sekcja, wiersze = linia[3:].strip(), []
        elif linia.startswith("|") and not re.match(r"^\|(\s*-+\s*\|)+\s*$", linia):
            wiersze.append([c.strip() for c in linia.strip().strip("|").split("|")])
    if sekcja:
        wynik[sekcja] = wiersze
    return wynik


def tabela(wiersze: list[list[str]], naglowek: bool = True, szerokosci=None) -> Table:
    dane = []
    for i, w in enumerate(wiersze):
        styl = S["tab_b"] if (i == 0 and naglowek) else S["tab"]
        dane.append([Paragraph(inline(c), styl) for c in w])
    n = len(wiersze[0])
    if not szerokosci:
        # szerokości proporcjonalne do długości tekstu (z ograniczeniami)
        dl = [max(8, max(min(len(w[k]) if k < len(w) else 0, 60) for w in wiersze)) + 3 for k in range(n)]
        szerokosci = [SZER_STRONY * d / sum(dl) for d in dl]
    t = Table(dane, colWidths=szerokosci, repeatRows=1 if naglowek else 0)
    styl = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c4d0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
    if naglowek:
        styl.append(("BACKGROUND", (0, 0), (-1, 0), NIEBIESKI))
        styl += [("BACKGROUND", (0, r), (-1, r), colors.HexColor("#f2f6fa")) for r in range(2, len(dane), 2)]
    t.setStyle(TableStyle(styl))
    return t


def wstawka_tabeli(spec: str) -> list:
    czesci = spec.split("|")
    plik, sekcja = czesci[0].split(":", 1)
    opcje = dict(c.split("=", 1) for c in czesci[1:])
    sekcje = sekcje_md(plik)
    if sekcja not in sekcje or not sekcje[sekcja]:
        return [Paragraph(f"[Brak wyników „{sekcja}” w docs/wyniki/{plik} – uruchom <font face='DV-M'>python -m "
                          f"scripts.raporty</font> (przy działającej bazie), a potem zbuduj raport ponownie.]", S["uwaga"])]
    wiersze = sekcje[sekcja]
    if wiersze and len(wiersze[-1]) == 1:        # dopisek "… pokazano N z M"
        wiersze = wiersze[:-1]
    if "kolumny" in opcje:
        idx = [wiersze[0].index(k) for k in opcje["kolumny"].split(",") if k in wiersze[0]]
        wiersze = [[w[i] for i in idx] for w in wiersze]
    if "wiersze" in opcje:
        wiersze = wiersze[: int(opcje["wiersze"]) + 1]
    return [tabela(wiersze), Spacer(1, 6)]


def wstawka_explain() -> list:
    plik = WYNIKI / "explain.md"
    if not plik.exists():
        return [Paragraph("[Uruchom python -m scripts.explain_indeksy]", S["uwaga"])]
    linie = [l for l in plik.read_text(encoding="utf-8").splitlines() if l.startswith("|")]
    pierwsza = []
    for l in linie:
        if re.match(r"^\|(\s*-+\s*\|)+\s*$", l):
            continue
        pierwsza.append([c.strip() for c in l.strip().strip("|").split("|")])
        if len(pierwsza) == 4:
            break
    return [tabela(pierwsza), Spacer(1, 6)]


# ---------------------------------------------------------------- parser
def zbuduj(md: str) -> list:
    elementy, linie, i = [], md.splitlines(), 0
    while i < len(linie):
        l = linie[i]
        s = l.strip()
        if not s:
            i += 1
            continue
        if s == "<!-- nowa_strona -->":
            elementy.append(PageBreak())
        elif s.startswith("```"):
            kod = []
            i += 1
            while i < len(linie) and not linie[i].strip().startswith("```"):
                kod.append(linie[i])
                i += 1
            elementy.append(Preformatted("\n".join(kod), S["kod"]))
        elif s.startswith("# "):
            elementy.append(Paragraph(inline(s[2:]), S["tytul"]))
        elif s.startswith("## "):
            elementy.append(Paragraph(inline(s[3:]), S["h2"]))
        elif s.startswith("### "):
            elementy.append(Paragraph(inline(s[4:]), S["h3"]))
        elif m := re.match(r"!\[(.*?)\]\((.*?)\)(?:\{szer=([\d.]+)\})?", s):
            sciezka = DOCS / m.group(2)
            szer = float(m.group(3) or 16) * cm
            obraz = Image(str(sciezka))
            obraz.drawHeight = szer * obraz.imageHeight / obraz.imageWidth
            obraz.drawWidth = szer
            elementy.append(KeepTogether([obraz, Paragraph(inline(m.group(1)), S["podpis"])]))
        elif m := re.fullmatch(r"\{\{tabela:(.+?)\}\}", s):
            elementy += wstawka_tabeli(m.group(1))
        elif s == "{{explain}}":
            elementy += wstawka_explain()
        elif s.startswith("|"):
            wiersze = []
            while i < len(linie) and linie[i].strip().startswith("|"):
                w = linie[i].strip()
                if not re.match(r"^\|(\s*-+\s*\|)+\s*$", w):
                    wiersze.append([c.strip() for c in w.strip("|").split("|")])
                i += 1
            elementy += [tabela(wiersze), Spacer(1, 6)]
            continue
        elif s.startswith("- "):
            while i < len(linie) and linie[i].strip().startswith("- "):
                tekst = linie[i].strip()[2:]
                i += 1
                while i < len(linie) and linie[i].startswith("  ") and not linie[i].strip().startswith("- "):
                    tekst += " " + linie[i].strip()
                    i += 1
                elementy.append(Paragraph(inline(tekst), S["li"], bulletText="•"))
            continue
        else:
            akapit = [s]
            i += 1
            while i < len(linie) and linie[i].strip() and not re.match(r"^(#|```|\||- |!\[|<!--|\{\{)", linie[i].strip()):
                akapit.append(linie[i].strip())
                i += 1
            elementy.append(Paragraph(inline(" ".join(akapit)).replace("{{data}}", date.today().strftime("%d.%m.%Y")),
                                      S["p"]))
            continue
        i += 1
    return elementy


def stopka(canvas, doc):
    canvas.saveState()
    canvas.setFont("DV", 7.5)
    canvas.setFillColor(colors.HexColor("#777777"))
    canvas.drawString(1.8 * cm, 1.1 * cm, "BiblioHub – biblioteka akademicka na trzech bazach danych")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"strona {doc.page}")
    canvas.restoreState()


def main() -> int:
    md = (DOCS / "raport.md").read_text(encoding="utf-8")
    cel = DOCS / "raport.pdf"
    doc = SimpleDocTemplate(str(cel), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=1.7 * cm, title="BiblioHub – raport",
                            author="Zespół projektowy")
    doc.build(zbuduj(md), onFirstPage=stopka, onLaterPages=stopka)
    print(f"Zapisano {cel.relative_to(ROOT)} ({doc.page} stron)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
