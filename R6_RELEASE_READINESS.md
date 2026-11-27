# R6 — Release readiness / État de préparation

**PUBLIC_RELEASE_READINESS: PARTIAL. Candidate for private owner review only.** No push, remote repository or external publication has occurred.

| Qualification | Verdict | Meaning / Portée |
|---|---|---|
| SCIENTIFIC_QUALIFICATION | PARTIAL | Historical R3 limits retained; R6 does not requalify general blind reception or hardware DVB-S. |
| GUI_QUALIFICATION | PASS | Executed Ubuntu checks: 12 sections, FR/EN, dark/light, audio, export, replay and job controls. Actual PDFs and source downloads are included. |
| LINUX_QUALIFICATION | PASS | Clean project installation on native Ubuntu 22.04.5 x86-64, isolated Python 3.14.4, no Git checkout, all 115 tests. |
| WINDOWS_WSL2_QUALIFICATION | NOT_TESTED | No actual Windows machine; PowerShell parser check on Linux only. WSL namespaces and localhost forwarding remain unqualified. |
| PRIVACY_QUALIFICATION | PASS | Explicit allowlist and documented metadata/signature scope; no residual detected finding. |
| PUBLIC_RELEASE_READINESS | PARTIAL | Owner approval of final proprietary terms pending; no publication authorized. |

## Executed evidence / Preuves exécutées

The native clean installation used project-local Python and eSpeak, retained system Python 3.10.12 unchanged, and installed all Python packages from the bundled hash-locked wheels. System tools were already installed on the host; this is a clean project installation, not a claim that a new operating system was provisioned. No privileged container, namespace disabling or security bypass was used. Bubblewrap’s receiver boundary and all 76 historical tests passed. Total: 111 tests, zero failure/skip, 58.479 seconds in the first full 111-test receipt. A final full non-regression run again passed all 111 tests in 53.818 seconds.

The real browser matrix covers 48 language/theme/section combinations and records no page exception or external request. Deeper checks exercise alternate RF/binary views, six corpus choices, recorded replay pause/resume/stop, and a separately started simulation’s pause/resume/stop. Actual downloads include CSV, self-contained Plotly HTML, PCAPNG, user guide and editable article. A new 0.1 s IQ simulation was viewed from its own artifacts. Browser Chromium runs with its sandbox enabled.

Le rejeu vocal R6 est une nouvelle exécution complète du profil expérimental B, séparée des preuves historiques : 1 622 blocs AB/BA, six segments par sens, 77 824 000 bits par sens, zéro erreur et zéro effacement observé. Les multiplex reconstruits retrouvent exactement les empreintes historiques. Chaque sens comporte 37 999 contrôles CRC-4 sans erreur, 304 000 trames et 16/24 unités SS7. Le temps moteur est 684,867 s, avec un maximum RSS récepteur rapporté de 291 440 Kio. Il n’y a pas de trafic IP/TLS dans ce corpus vocal : les essais Internet viennent du corpus multiservice distinct. Une observation sans erreur ne prouve pas une BER théorique nulle.

## Remaining decisions / Décisions restantes

1. Finalize the selected proprietary source-available terms for eligible R6 contributions. The previous MIT notice is preserved; historical MIT-covered code is not retroactively restricted.
2. Brand inclusion was explicitly approved: two unchanged official logos and LaTeX style, with reserved rights. Private manuals/templates remain excluded. Updated PDFs/ODT are included as new document derivatives.
3. Author and rights-holder identity supplied by the owner: MELIK LEMARIEY. CITATION.cff and article metadata use that name; affiliation, DOI and remote repository are omitted because none were supplied.
4. Execute the Windows/WSL2 matrix on real Windows before making a Windows qualification claim. The launcher does not install system features or lower security settings automatically.
5. Review third-party licensing inventory, including browser/source obligations, before any actual distribution. An inventory is not a blanket legal certification.

La décision de publier appartient exclusivement au propriétaire. Les archives sont transférables pour revue locale ; elles ne constituent pas une publication, une certification normative ou une validation matérielle.

Audio acceptance covers 48 actual playback checks (eight conversations × AB/BA/stereo × reference/reconstruction). Server lifecycle includes active-port rejection and immediate restart after a clean stop; no forced termination was used.

Final integrity coverage adds four tests: source-only checkout, complete offline bundle, partially missing payload and corrupt payload. The final full suite passes 115 tests (76 historical + 39 additional), zero failed or skipped, in 47.109 seconds. Earlier 111-test receipts remain preserved.
