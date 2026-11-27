"""Derive guide TeX from the canonical Markdown without unbounded table columns."""
import re,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2]
for lang,babel in [('EN','english'),('FR','french')]:
 body=subprocess.check_output(['pandoc',str(R/f'USER_GUIDE_{lang}.md'),'-f','markdown','-t','latex','--wrap=auto','--no-highlight'],text=True)
 body=body.replace(r'\begin{longtable}[]{@{}ll@{}}',r'\begin{longtable}[]{@{}p{.23\linewidth}p{.70\linewidth}@{}}')
 body=re.sub(r'\\subsection\{(\d+\.)',lambda m:r'\subsection{\textcolor{csignal}{'+m[1]+'}',body)
 head=r'''\documentclass[10pt,a4paper]{article}
\usepackage{c2s-document,array,longtable,booktabs,microtype,xurl,fancyvrb,calc}
\usepackage[BABEL]{babel}
\setlength{\headheight}{44pt}
\setlength{\emergencystretch}{3em}
\providecommand{\tightlist}{\setlength{\itemsep}{0pt}\setlength{\parskip}{0pt}}
\renewcommand{\cstwodocid}{SAT--E1 / R6 / LANG}
\renewcommand{\cstwodoctype}{R6 CANDIDATE / LANG}
\fancyfoot[L]{{\scriptsize\color{cmuted}\cstwodocid\enspace /\enspace 27.11.2026}}
\hypersetup{pdfauthor={},pdftitle={C2Spectrum SAT-E1 R6 user guide},pdflang={LANG}}
\begin{document}
'''.replace('BABEL',babel).replace('LANG',lang)
 (R/f'USER_GUIDE_{lang}.tex').write_text(head+body+'\n\\end{document}\n')
