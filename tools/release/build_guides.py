"""Derive editable guides from Markdown, using the previously released brand styles.

This command updates guide TeX/ODT only. PDF compilation is separate; no engine,
GUI, article or retained experiment is run or modified.
"""
import os
import copy
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[2]
PREVIOUS = ROOT / "evidence/r6_guide_commands/previous"
DATE = "28.11.2026"
NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0",
    "dc": "http://purl.org/dc/elements/1.1/",
    "meta": "urn:oasis:names:tc:opendocument:xmlns:meta:1.0",
    "manifest": "urn:oasis:names:tc:opendocument:xmlns:manifest:1.0",
    "xlink": "http://www.w3.org/1999/xlink",
    "draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
    "svg": "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0",
}
for prefix, uri in NS.items():
    ET.register_namespace(prefix, uri)


def q(name):
    prefix, local = name.split(":")
    return "{" + NS[prefix] + "}" + local


def xml(root):
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def build_odt(lang, env):
    # The earlier public guide supplies existing styles and the unmodified logo.
    reference = PREVIOUS / f"USER_GUIDE_{lang}.odt"
    with tempfile.TemporaryDirectory(prefix="c2s-guide-") as temp:
        draft = Path(temp) / "draft.odt"
        subprocess.run([
            "pandoc", str(ROOT / f"USER_GUIDE_{lang}.md"),
            "--from=markdown", "--to=odt", "--no-highlight",
            "--reference-doc=" + str(reference), "--output=" + str(draft),
        ], check=True, env=env)
        with ZipFile(draft) as z:
            data = {name: z.read(name) for name in z.namelist()}
    with ZipFile(reference) as z:
        styles = ET.fromstring(z.read("styles.xml"))
        data["Pictures/c2-logo-white.svg"] = z.read("Pictures/c2-logo-white.svg")
    for node in styles.iter():
        if node.text:
            node.text = node.text.replace("27.11.2026", DATE)
    style_list = styles.find("office:styles", NS)
    inline = ET.SubElement(style_list, q("style:style"), {
        q("style:name"): "R6InlineCode", q("style:family"): "text"})
    ET.SubElement(inline, q("style:text-properties"), {
        q("fo:font-family"): "DejaVu Sans Mono", q("fo:font-size"): "8.5pt",
        q("fo:color"): "#080C0D"})
    content = ET.fromstring(data["content.xml"])
    code_styles = {"Preformatted_20_Text", "Source_20_Code"}
    code_styles.update(e.get(q("style:name")) for e in content.iter(q("style:style"))
                       if e.get(q("style:parent-style-name")) in code_styles)
    row_style = next(e for e in styles.iter(q("style:style"))
                     if e.get(q("style:name")) == "R5Row")
    row_style.find("style:table-row-properties", NS).set(q("style:keep-together"), "always")
    # Table-row formatting belongs to automatic styles in the content document.
    content.find("office:automatic-styles", NS).append(copy.deepcopy(row_style))
    style_list.remove(row_style)
    for name, parent in (("R6CodeContinue", "R5Code"), ("R6CodeLead", "R5Body")):
        keep = ET.SubElement(style_list, q("style:style"), {
            q("style:name"): name, q("style:family"): "paragraph",
            q("style:parent-style-name"): parent})
        ET.SubElement(keep, q("style:paragraph-properties"), {
            q("fo:keep-with-next"): "always"})
    for node in content.iter():
        if node.tag == q("text:h"):
            node.set(q("text:style-name"),
                     "R5Start" if node.get(q("text:outline-level")) == "1"
                     else "R5Heading")
            # Pandoc places heading text after its bookmark-start child.
            anchor = next((child for child in node if child.tail), None)
            heading = node.text or (anchor.tail if anchor is not None else "")
            if re.match(r"^\d+\.", heading):
                number, rest = heading.split(".", 1)
                if node.text:
                    node.text = None
                    index = 0
                else:
                    anchor.tail = None
                    index = list(node).index(anchor) + 1
                span = ET.Element(q("text:span"), {q("text:style-name"): "R5Red"})
                span.text = number + "."
                span.tail = rest
                node.insert(index, span)
        elif node.tag == q("text:p"):
            old = node.get(q("text:style-name"), "")
            node.set(q("text:style-name"),
                     "R5Code" if old in code_styles
                     else "R5Body")
        elif node.tag == q("text:span") and node.get(q("text:style-name")) in ("Source_20_Text", "Source_Text"):
            node.set(q("text:style-name"), "R6InlineCode")
        elif node.tag == q("text:a"):
            node.set(q("text:style-name"), "R5Link")
        elif node.tag == q("table:table-row"):
            node.set(q("table:style-name"), "R5Row")
    paragraphs = list(content.find("office:body/office:text", NS))
    for node, following in zip(paragraphs, paragraphs[1:]):
        if following.get(q("text:style-name")) == "R5Code":
            if node.get(q("text:style-name")) == "R5Code":
                node.set(q("text:style-name"), "R6CodeContinue")
            elif node.tag == q("text:p") and "".join(node.itertext()).rstrip().endswith(":"):
                node.set(q("text:style-name"), "R6CodeLead")
    meta = ET.Element(q("office:document-meta"), {q("office:version"): "1.3"})
    fields = ET.SubElement(meta, q("office:meta"))
    for name, value in (
        ("dc:title", f"C2Spectrum SAT-E1 — {'Guide utilisateur' if lang == 'FR' else 'User Guide'}"),
        ("dc:creator", "MELIK LEMARIEY"), ("dc:language", lang.lower()),
        ("dc:date", "2026-11-28T00:00:00Z"),
        ("meta:generator", "Pandoc; C2Spectrum guide builder")):
        ET.SubElement(fields, q(name)).text = value
    data.update({"styles.xml": xml(styles), "content.xml": xml(content), "meta.xml": xml(meta)})
    manifest = ET.fromstring(data["META-INF/manifest.xml"])
    if not any(e.get(q("manifest:full-path")) == "Pictures/c2-logo-white.svg" for e in manifest):
        ET.SubElement(manifest, q("manifest:file-entry"), {
            q("manifest:full-path"): "Pictures/c2-logo-white.svg",
            q("manifest:media-type"): "image/svg+xml"})
    data["META-INF/manifest.xml"] = xml(manifest)
    with ZipFile(ROOT / f"USER_GUIDE_{lang}.odt", "w") as z:
        for name in ["mimetype"] + sorted(n for n in data if n != "mimetype"):
            info = ZipInfo(name, (2026, 11, 28, 0, 0, 0))
            info.compress_type = ZIP_STORED if name == "mimetype" else ZIP_DEFLATED
            z.writestr(info, data[name])


def main():
    env = dict(os.environ, SOURCE_DATE_EPOCH="1795824000")
    for lang, babel in (("EN", "english"), ("FR", "french")):
        body = subprocess.check_output([
            "pandoc", str(ROOT / f"USER_GUIDE_{lang}.md"), "-f", "markdown",
            "-t", "latex", "--wrap=auto", "--no-highlight"], text=True, env=env)
        body = re.sub(r"\\subsection\{(\d+\.)",
                      lambda m: r"\subsection{\textcolor{csignal}{" + m[1] + "}", body)
        body = body.replace(r"\subsection{", r"\Needspace{7\baselineskip}" + "\n" + r"\subsection{")
        # Editorial provenance is a compact colophon, not a body-text chapter.
        colophon = "Source de contenu" if lang == "FR" else "Canonical content"
        start = body.index(colophon)
        body = body[:start] + r"\begingroup\small " + body[start:] + r"\par\endgroup" + "\n"
        head = r"""\documentclass[10pt,a4paper]{article}
\usepackage{c2s-document,array,longtable,booktabs,microtype,xurl,fancyvrb,calc,needspace}
\usepackage[BABEL]{babel}
\setlength{\headheight}{44pt}
\setlength{\emergencystretch}{3em}
\setlength{\parskip}{4pt}
\providecommand{\tightlist}{\setlength{\itemsep}{0pt}\setlength{\parskip}{0pt}}
\DefineVerbatimEnvironment{verbatim}{Verbatim}{fontsize=\small}
\renewcommand{\cstwodocid}{SAT--E1 / R6 / GUIDE / LANG}
\renewcommand{\cstwodoctype}{USER GUIDE / LANG}
\fancyfoot[L]{{\scriptsize\color{cmuted}\cstwodocid\enspace /\enspace DATE}}
\hypersetup{pdfauthor={MELIK LEMARIEY},pdftitle={C2Spectrum SAT-E1 USER_TITLE},pdflang={LANG}}
\begin{document}
"""
        head = head.replace("BABEL", babel).replace("LANG", lang).replace("DATE", DATE)
        head = head.replace("USER_TITLE", "Guide utilisateur" if lang == "FR" else "User Guide")
        if lang == "FR":
            head = head.replace("USER GUIDE / FR", "GUIDE UTILISATEUR / FR")
        (ROOT / f"USER_GUIDE_{lang}.tex").write_text(head + body + "\n\\end{document}\n")
        build_odt(lang, env)
        print(f"USER_GUIDE_{lang}.tex / .odt")


if __name__ == "__main__":
    main()
