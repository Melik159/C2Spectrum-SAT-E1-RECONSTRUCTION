# Document sources / Sources documentaires

Canonical article sources: ARTICLE_EN.tex and ARTICLE_FR.tex. User-guide Markdown is canonical; the provided TeX and ODT are editable derivatives. The owner approved the unchanged official style and logos under the reserved-rights notice. Original private templates and brand guides are excluded.

Install a TeX distribution explicitly if desired (XeLaTeX, BibTeX, babel French/English, latex-extra, fonts). The application setup does not install system TeX packages. Compile from the candidate root:

```bash
python3 tools/release/build_guides.py  # Guide TeX and ODT from canonical Markdown
python3 tools/release/build_documents.py --kind USER_GUIDE
# Articles only, when explicitly editing their canonical TeX:
# python3 tools/release/build_documents.py --kind ARTICLE
```

Build logs go to `.private/r6/docbuild`; generated PDFs replace only the R6 derived PDFs in this candidate. Rebuild MANIFEST_SHA256.txt for an intentionally changed edition; never overwrite the scientific source evidence. The official style is byte-identical to its approved release. Inter is preferred, Noto Sans is its actual LaTeX fallback; IBM Plex Mono falls back to DejaVu Sans Mono. Those fonts must be available locally. No brand font binary is included. The GUI uses the browser's documented font fallback. The bundled siunitx support retains its upstream license.

Les PDF ont été effectivement compilés avec XeLaTeX et les pages ont été rendues pour revue. Les ODT sont des dérivés de bureau modifiables, sans identité de pagination attendue avec LaTeX. Le contrôle des articles compare les mots du corps, les objets MathML, les références, les figures et l’absence de débordement de page. Le modèle ODT privé d’origine n’est pas distribué ; les ODT livrés peuvent être édités directement. La qualification documentaire est distincte des mesures du moteur et de l’interface.

## R6 editorial figures / Figures éditoriales R6

The French article selects `figures/r6_fr/`; the original R4 plots and numerical data are untouched. To rebuild these editorial derivatives, with the project Python environment and `rsvg-convert` available:

```bash
.venv-gui/bin/python tools/editorial/figures_fr.py
```

`tools/editorial/labels_fr.tsv` contains the translations. Structural checks reject changes to R4 plot geometry or embedded image data. Literal TShark dissections, HTTP bytes and SMS texts are retained. The voice view is drawn from the retained reference/reconstructed decoded WAVs with the original Hann-window spectrogram parameters. It runs no modem or scientific campaign. `evidence/r6_editorial/` records the derivative hashes and separate editorial review; `evidence/r6/` retains the earlier R6 qualification receipts. Archive checksums identify each delivery separately.

La version française sélectionne les dérivés `figures/r6_fr/`. Le script ci-dessus traduit uniquement les libellés des SVG R4, contrôle la conservation des tracés et redessine le spectrogramme vocal depuis les WAV décodés conservés. Il ne relance aucune campagne. Les extraits TShark, HTTP et SMS restent littéraux. Les contrôles éditoriaux et empreintes de la nouvelle livraison sont séparés des preuves R6 antérieures.

## Guide commands edition / Édition commandes des guides — 28 November 2026

The targeted USER_GUIDE build does not rebuild articles. Pandoc derives both TeX and ODT from the FR/EN Markdown. The previously distributed ODTs in `evidence/r6_guide_commands/previous/` supply the existing approved styles and unmodified logo; no private template is added. `build_documents.py` without `--kind` retains its earlier all-document behavior.

La compilation ciblée USER_GUIDE ne reconstruit pas les articles. Les anciens guides et leur manifeste sont conservés ; les nouveaux reçus, contrôles de contenu et rendus sont dans `evidence/r6_guide_commands/`. La revue ODT utilise LibreOffice avec un profil temporaire isolé, puis rend chaque page du PDF obtenu, indépendamment du rendu XeLaTeX. Les commandes système sudo et WSL documentées ne sont pas exécutées par cette construction. Aucun moteur ou résultat scientifique n’est modifié.
