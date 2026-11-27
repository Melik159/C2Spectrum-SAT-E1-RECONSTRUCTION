# Document sources / Sources documentaires

Canonical article sources: ARTICLE_EN.tex and ARTICLE_FR.tex. User-guide Markdown is canonical; the provided TeX and ODT are editable derivatives. The owner approved the unchanged official style and logos under the reserved-rights notice. Original private templates and brand guides are excluded.

Install a TeX distribution explicitly if desired (XeLaTeX, BibTeX, babel French/English, latex-extra, fonts). The application setup does not install system TeX packages. Compile from the candidate root:

```bash
python3 tools/release/build_guides.py  # Only when Markdown guides changed; Pandoc required
python3 tools/release/build_documents.py
```

Build logs go to `.private/r6/docbuild`; generated PDFs replace only the R6 derived PDFs in this candidate. Rebuild MANIFEST_SHA256.txt for an intentionally changed edition; never overwrite the scientific source evidence. The official style is byte-identical to its approved release. Inter is preferred, Noto Sans is its actual LaTeX fallback; IBM Plex Mono falls back to DejaVu Sans Mono. Those fonts must be available locally. No brand font binary is included. The GUI uses the browser's documented font fallback. The bundled siunitx support retains its upstream license.

Les PDF ont été effectivement compilés avec XeLaTeX et les pages ont été rendues pour revue. Les ODT sont des dérivés de bureau modifiables, sans identité de pagination attendue avec LaTeX. Le contrôle des articles compare les mots du corps, les objets MathML, les références, les figures et l’absence de débordement de page. Le modèle ODT privé d’origine n’est pas distribué ; les ODT livrés peuvent être édités directement. La qualification documentaire est distincte des mesures du moteur et de l’interface.
