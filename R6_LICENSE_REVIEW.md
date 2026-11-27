# R6 — License review / Revue des licences

Status: OWNER_DIRECTION_SELECTED; FINAL_TERMS_PENDING. No publication, remote repository or new licensing grant is authorized by this report.

## Original code / Code original

The private source checkpoint contains an MIT notice limited to original project code. It explicitly excludes trademarks, privately supplied brand assets and normative texts. That notice is preserved verbatim in LICENSES/ORIGINAL_CODE_MIT.txt; R6 does not infer that its presence establishes authorship or clears every contribution.

Owner decision, 27 November 2026: **proprietary license with source available for inspection** for eligible contributions. The proposed terms are in LICENSE. This is not an open-source claim. The options considered were / Choix du propriétaire : licence propriétaire avec code consultable ; options examinées :

| Option | Consequence / Conséquence |
|---|---|
| Confirm MIT for owned original code and R6 changes | Broad reuse with retained notices; brand resources separately reserved. / Réutilisation large avec conservation des notices ; marque séparée. |
| Choose Apache-2.0 for eligible owned contributions | Explicit patent provisions and notice requirements; review existing notices and third-party compatibility. / Dispositions brevets et obligations de notices ; périmètre à vérifier. |
| Proprietary source-available terms for eligible new work | Define permitted use explicitly; not an open-source claim and cannot withdraw existing third-party MIT grants. / Définir les usages ; aucune révocation des droits MIT déjà accordés. |

Primary texts: https://opensource.org/license/mit and https://www.apache.org/licenses/LICENSE-2.0. This is a distribution inventory and decision record, not a legal certification.

## Brand resources / Ressources de marque

The official kit's license file treats logos, styles and templates as proprietary. Documentation templates, internal guides and installation details are excluded. The owner explicitly approved inclusion of two unchanged runtime SVG logos and the unchanged LaTeX style with reserved rights, excluding original private templates and guides. The actual asset hashes are recorded in evidence/r6/brand_assets.json. No font binaries are distributed as project assets.

## Third-party runtime / Dépendances tierces

See THIRD_PARTY_NOTICES.md and vendor/INVENTORY.json. eSpeak NG source and GPL notice accompany its locally built runtime. A build-only CMake change suppresses fetching libsonic when disabled; retained audio and synthesis code are unchanged. CPython and wheels retain upstream notices. License review must distinguish distributing an executable, linking code and distributing synthetic audio output. No universal rights assertion is made about speech output or standards-derived implementations.

No public release until the owner finalizes the proprietary wording, scope of eligible contributions and release authorization. Prior MIT grants remain preserved. GitHub public repositories permit platform-level viewing and forking under its terms, so source-available wording must account for that before publication: [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository). The preserved MIT permissions are described in the [MIT text](https://opensource.org/license/mit).

Owner-supplied author and rights-holder identity: MELIK LEMARIEY. No affiliation or legal entity is invented. / Identité fournie : MELIK LEMARIEY ; aucune affiliation n’est ajoutée.
