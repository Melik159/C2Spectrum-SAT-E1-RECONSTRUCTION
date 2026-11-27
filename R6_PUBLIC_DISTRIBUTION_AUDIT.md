# R6 — Public distribution audit / Audit de distribution

Candidate, 27 November 2026. Base: ea302db. No publication or remote creation.

## Separation / Séparation

The candidate is a new directory assembled from `evidence/r6/source_allowlist.json`, followed by explicit R6 additions in `release_allowlist.json`. No private Git object or history is imported. Scientific code and retained payloads are compared against their source hashes; changes to GUI, portability and editorial sources are separately classified in `SOURCE_PROVENANCE.csv`. The private repository and its earlier manifests remain intact.

La candidate est distincte du dépôt scientifique. Les originaux privés ne sont ni anonymisés sur place, ni remplacés. La liste finale autorise chaque fichier exporté ; les caches, environnements, clés, secrets TLS, journaux bruts privés et textes normatifs protégés sont exclus. Les 48 éléments de l’audit antérieur sont exclus, avec suivi anonyme A001–A048.

## Payload / Contenu

* Existing scientific modules, 76 historical tests, GUI and local launchers.
* Selected R3 numeric results, negatives, E1 receiver records, protocol captures and R4 derived figure arrays.
* Eight synthetic voice conversations: original/reference/reconstructed audio, A-law bytes, dialogues, timing, integrity and spectrograms.
* R6 Linux receipts, authentic browser screenshots and separately labeled new voice execution.
* Python 3.14.4, 86 hashed upstream wheels, eSpeak NG 1.52.0 source and optional Chromium test runtime in archives. No executable built on the research machine is copied.

The two platform archives intentionally contain the same Linux engine and payload. Windows adds orchestration through WSL2, not a native Windows modem. Both Bash and PowerShell launchers are present. Archive member hashes are verified after construction; owner/host archive metadata are normalized.

Les gros IQ historiques, les anciens environnements et les archives de travail privées sont exclus. Les tableaux de résultats restent consultables sans relancer les campagnes R3. Les notebooks privés ne font pas partie de cette distribution applicative ; leur reproduction intégrale reste dans le dépôt de recherche.

## Limits / Limites

The owner approved inclusion of two unchanged official logos and the LaTeX style under reserved brand rights. Their hashes and scope are recorded separately; no original private template or guide is included. New article and user-guide PDFs, TeX and ODT derivatives are included. The selected proprietary source-available direction for eligible R6 contributions is drafted in LICENSE; prior MIT grants remain preserved. Final legal wording and public-release approval remain pending.

Les archives sont des candidates de revue, pas une autorisation de diffusion. La licence, les auteurs de la citation et les droits de marque doivent être finalisés par le propriétaire. `R6_RELEASE_READINESS.md` gives distinct qualification verdicts.
