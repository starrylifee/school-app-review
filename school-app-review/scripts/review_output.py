"""HWPX and PDF backends. Neither backend starts an office application."""
from pathlib import Path
import os
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZipFile

P = "{http://www.hancom.co.kr/hwpml/2011/paragraph}"
OPF = "{http://www.idpf.org/2007/opf/}"
STYLES = {"title": 7, "section": 8, "label": 9, "body": 10, "note": 11, "space": 11}


def write_hwpx(path, pages):
    template = Path(__file__).resolve().parent.parent / "assets" / "empty.hwpx"
    with ZipFile(template) as base, ZipFile(path, "w") as out:
        # Keep namespace prefixes used as values in the Hangul document vocabulary.
        import io
        raw = base.read("Contents/section0.xml")
        for _, item in ET.iterparse(io.BytesIO(raw), events=("start-ns",)):
            ET.register_namespace(*item)
        section = ET.fromstring(raw)
        first = section[0]
        original_text = first.find(f"{P}run/{P}t")
        first.remove(next(run for run in first.findall(f"{P}run") if original_text in list(run)))
        full_text = []
        for page_no, page in enumerate(pages):
            for offset, (style, text) in enumerate(page):
                for sub, line in enumerate(text.splitlines() or [""]):
                    number = len(full_text)
                    full_text.append(line)
                    if number == 0:
                        paragraph = first
                    else:
                        attrs = dict(first.attrib, id=str(number), pageBreak=str(int(page_no > 0 and offset == 0 and sub == 0)))
                        paragraph = ET.SubElement(section, P + "p", attrs)
                    run = ET.SubElement(paragraph, P + "run", {"charPrIDRef": str(STYLES[style])})
                    ET.SubElement(run, P + "t").text = line
        metadata_raw = base.read("Contents/content.hpf")
        for _, item in ET.iterparse(io.BytesIO(metadata_raw), events=("start-ns",)):
            ET.register_namespace(*item)
        metadata = ET.fromstring(metadata_raw)
        title = metadata.find(f".//{OPF}title")
        if title is not None:
            title.text = pages[0][1][1] + " 선정 검토서"
        replace = {
            "Contents/section0.xml": ET.tostring(section, encoding="utf-8", xml_declaration=True),
            "Contents/content.hpf": ET.tostring(metadata, encoding="utf-8", xml_declaration=True),
            "Preview/PrvText.txt": "\r\n".join(full_text).encode("utf-8"),
        }
        for entry in base.infolist():
            out.writestr(entry, replace.get(entry.filename, base.read(entry.filename)))


def font_paths():
    """Look in ordinary font locations without bundling a font."""
    windir = Path(os.environ.get("WINDIR", "C:/Windows"))
    roots = [windir / "Fonts", Path("/usr/share/fonts"), Path("/usr/local/share/fonts"),
             Path.home() / ".local/share/fonts", Path.home() / ".fonts",
             Path("/Library/Fonts"), Path("/System/Library/Fonts"), Path.home() / "Library/Fonts"]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        roots.append(Path(local) / "Microsoft/Windows/Fonts")
    preferred = ("nanumgothic.ttf", "nanumgothic-regular.ttf", "notosanskr-regular.ttf",
                 "malgun.ttf", "applesdgothicneo.ttc", "applegothic.ttf", "undotum.ttf", "d2coding.ttf")
    candidates = {}
    for root in roots:
        if root.is_dir():
            for path in root.rglob("*"):
                name = path.name.lower()
                if name in preferred and path.is_file():
                    candidates.setdefault(name, path)
    for name in preferred:
        if name in candidates:
            yield candidates[name]


def pdf_font(selected, content):
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFError, TTFont
    chars = {ord(ch) for ch in content if not ch.isspace()}
    for path in ([selected] if selected else font_paths()):
        if not path.is_file():
            continue
        try:
            face = TTFont("ReviewBody", str(path))
        except (TTFError, OSError, ValueError):
            continue
        if any(not face.face.charToGlyph.get(glyph) for glyph in chars):
            continue
        pdfmetrics.registerFont(face)
        return face.fontName
    raise ValueError("문서에 쓰인 글자를 모두 표시할 수 있는 한글 TrueType 글꼴이 필요합니다. "
                     "나눔고딕 TTF 등을 설치하거나 --font 경로로 지정하세요.")


def write_pdf(path, pages, selected_font):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

    font = pdf_font(selected_font, "".join(text for page in pages for _, text in page) + "학교 검토 기록0123456789")
    palette = {"title": (24, 34, 11, "#163E42"), "section": (18, 26, 11, "#155A50"),
               "label": (12.3, 18, 4, "#225850"), "body": (10, 15, 3, "#213438"), "note": (9, 14, 5, "#4D6060")}
    styles = {}
    for name, (size, leading, after, color) in palette.items():
        styles[name] = ParagraphStyle(name, fontName=font, fontSize=size, leading=leading,
                                      spaceBefore=9 if name == "label" else 0, spaceAfter=after,
                                      textColor=colors.HexColor(color), wordWrap="CJK", alignment=TA_LEFT,
                                      keepWithNext=name in ("title", "section", "label"))
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=20*mm, rightMargin=20*mm,
                            topMargin=24*mm, bottomMargin=19*mm, title=pages[0][1][1] + " 선정 검토서",
                            author="school-app-review")
    story = []
    for index, page in enumerate(pages):
        if index:
            story.append(PageBreak())
        for style, text in page:
            if style == "space":
                story.append(Spacer(1, 13))
            else:
                lines = escape(text).replace("\n", "<br/>").replace("    ", "&#160;&#160;·&#160;&#160;")
                story.append(Paragraph(lines, styles[style]))

    def footer(canvas, document):
        height = A4[1]
        canvas.setFont(font, 8)
        canvas.setFillColor(colors.HexColor("#536865"))
        canvas.drawString(21*mm, height - 15*mm, "학교 검토 기록")
        canvas.setStrokeColor(colors.HexColor("#A9BAB5"))
        canvas.line(21*mm, height - 17*mm, A4[0] - 21*mm, height - 17*mm)
        canvas.drawRightString(A4[0] - 21*mm, 11*mm, str(document.page))

    doc.build(story, onFirstPage=footer, onLaterPages=footer)