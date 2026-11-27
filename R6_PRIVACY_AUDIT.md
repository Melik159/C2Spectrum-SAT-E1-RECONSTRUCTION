# R6 — Privacy audit / Audit de confidentialité

Verdict: PASS within the documented inspection scope; no external publication.

## Export boundary / Frontière d’export

All 48 files flagged by the previous audit are excluded from the candidate. `evidence/r6/anonymization_inventory.json` records anonymous IDs, source hashes and dispositions without publishing removed information. The source files and full private audit mapping remain intact in the private environment.

Les chemins personnels, noms d’hôtes et identifiants d’infrastructure ne sont pas repris dans ce rapport. Un autre enregistrement scientifique sélectionné, `ablation_initial_negative.json`, contient une substitution de localisation signalée dans `transformations.json`. Les valeurs scientifiques et l’échec initial sont conservés. Les reçus R6 publiés sont des dérivés expurgés ; leurs empreintes sources sont conservées sans divulgation des valeurs supprimées.

## Inspection / Contrôles

`tools/release/audit.py` scans all candidate project files and recursively inspects ZIP/NPZ content, gzip streams, PDF text and metadata, and PNG metadata. SVG and configuration text are included. No notebook is selected. The final scan records counts, findings and extraction failures in `evidence/r6/privacy_scan.json`. It detects personal absolute paths, private-key headers, known token shapes and TLS key logs. No TLS private key, secret log or decryption interface is distributed.

Upstream Python, Chromium, eSpeak and all 86 wheel archives are inspected separately for private-origin signatures, with hashes in `vendor_privacy.json` and `wheel_privacy.json`. Their public upstream attribution and legally required notices are retained. A first overly broad signature matched an unrelated locale-table key in upstream Python; the initial failure is retained and the reviewed correction documented. No upstream archive was rewritten to hide a finding.

Les captures contiennent exclusivement les identifiants et certificats publics synthétiques du laboratoire. Les captures de négociation TLS publiques ne contiennent pas les clés privées. Les données de référence accessibles à l’opérateur GUI sont distinctes du processus récepteur isolé, qui échoue si Bubblewrap ne peut pas imposer sa frontière.

## Interpretation / Interprétation

PASS means no residual finding in the inspected allowlisted payload, not a mathematical proof against arbitrary covert encoding or all possible secrets. Tests cover selected metadata formats and signatures. The final archive builder checks exact membership and byte equality with the candidate manifest. No Git history, hidden research environment, private template, standards PDF or raw private run log is selected.

Les droits de propriété intellectuelle restent un contrôle séparé de la confidentialité. L’absence de secret détecté ne vaut pas autorisation de publication.

The author/rights-holder name MELIK LEMARIEY was explicitly supplied by the owner for public-facing document metadata. It is intentionally retained; no affiliation or personal infrastructure identifier is inferred. / Ce nom est conservé sur instruction explicite du propriétaire.
