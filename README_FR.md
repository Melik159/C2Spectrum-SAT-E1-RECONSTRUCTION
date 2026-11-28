# Laboratoire C2Spectrum SAT-E1

**R6, distribution candidate — revue propriétaire ; aucune publication.** [English](README.md).

Un laboratoire satellitaire entièrement synthétique : suivre deux multiplex E1, des services applicatifs au signal IQ perturbé, puis jusqu’aux services reconstruits. L’interface locale bilingue propose douze vues scientifiques, un rejeu enregistré, la phonie synthétique et de nouvelles simulations facultatives. Aucun SDR, satellite réel ou trafic de tiers n’intervient.

![Interface française authentique](screenshots/FR_01.png)

## Problématique scientifique

Un récepteur peut-il reconstruire un ensemble cohérent de services E1 depuis une forme d’onde synthétique perturbée, sans accéder à la vérité de génération ? Le projet associe des méthodes connues à des preuves reproductibles. Il ne revendique ni reconstruction aveugle générale, ni nouvel algorithme FEC, ni certification matérielle DVB-S.

```text
Services synthétiques → E1 AB / BA → transport → scrambling → RS → entrelacement
 → code convolutionnel → QPSK / RRC → canal synthétique
 → récepteur IQ isolé → FEC → E1 → phonie / SS7 / SMS / IP / HTTP / TLS
                              évaluateur : comparaison aux références conservées
```

## Démarrage local

Ubuntu 22.04 x86-64 est la plateforme de référence. Consulter [l’installation Linux](INSTALL_LINUX.md) pour les prérequis système. Après extraction, dans le dossier du projet :

```bash
./start_gui.sh setup
./start_gui.sh doctor
./start_gui.sh verify
./start_gui.sh
```

Ouvrir http://localhost:8501. Le mode initial **Découverte** propose neuf étapes guidées sans nouveau calcul du modem. Activez **Mode Expert** pour accéder à **Consultation**, **Rejeu enregistré** et **Simulation**. Le rejeu suit les événements et fenêtres E1 sauvegardés ; Simulation lance explicitement un processus de calcul. Après installation, Internet n’est plus nécessaire. Les archives embarquent les paquets Python verrouillés et les sources décrites dans le guide ; l’utilisateur installe volontairement les prérequis du système.

Sous Windows, consulter [le guide WSL2](INSTALL_WINDOWS.md) et utiliser `Start-C2Spectrum.ps1`. Windows WSL2 reste **NOT_TESTED** : l’analyse syntaxique du script sous Linux ne qualifie pas Windows. L’exécution Windows native n’est pas implémentée.

## Scénarios et preuves

| Corpus | Périmètre |
|---|---|
| Historique 1 s | Intégration IQ bidirectionnelle courte |
| R3 10 / 60 / 300 s | Chaîne IQ complète du profil B expérimental, deux sens |
| Phonie 38 s | Huit conversations synthétiques bidirectionnelles ; six segments par sens |
| Monte-Carlo | 576 essais au domaine symbole, sans synchronisation IQ complète |
| Ablation FEC | 90 essais, trois graines de bruit par sens et point énergétique |
| Catalogue de modulations | 40 hypothèses finies, sept échecs 8PSK conservés |

R3 a comparé 1 515 520 000 bits E1 sans erreur ni effacement observé dans sa condition spécifiée. Cette observation ne démontre pas une BER nulle. À 6 dB, l’expérience Monte-Carlo distincte observe 0 échec sur 96 essais ; la borne supérieure exacte bilatérale à 95 % est de 3,77 %. La qualification scientifique historique reste **PARTIAL**.

Le corpus vocal transporte 77 824 000 bits E1 par sens. Les seize flux A-law sont identiques aux références. Les 38 secondes comportent six segments (160/160/160/160/160/11 blocs), avec redémarrage de l’acquisition entre segments. Les captures vocales restent distinctes des captures IP/TLS multiservice historiques. TLS désigne le transport chiffré, sans accès aux secrets ni déchiffrement.

## Interface et reproductibilité

Consulter les guides [FR](USER_GUIDE_FR.md) et [EN](USER_GUIDE_EN.md), la [matrice des plateformes](R6_PLATFORM_QUALIFICATION.csv), la [préparation à la diffusion](R6_RELEASE_READINESS.md) et les articles bilingues. Les captures d’écran sont produites réellement avec Playwright.

```bash
./start_gui.sh test                 # Tests historiques et interface
./start_gui.sh voice                # Exécution IQ vocale complète segmentée, explicite
./start_gui.sh simulate --seconds 1 # Expérience courte explicite
./start_gui.sh verify               # Empreintes de distribution et des preuves
./start_gui.sh stop                 # Arrêt du serveur en arrière-plan de cette copie
```

**Pour écouter immédiatement :** Découverte, étape 8, ou Mode Expert → Consultation → Phonie. `voice` lance un nouveau calcul en arrière-plan et affiche un identifiant ; ce n’est pas une commande de lecture audio. Pour le suivre : Mode Expert → Simulation → Tâche locale. Le [guide complet des commandes (PDF)](USER_GUIDE_FR.pdf) explique aussi l’installation, l’arrêt, les journaux et les exports.

**Pour suivre le trafic E1 :** Découverte, étape 6 → **Explorer les voies dans le temps**, ou Expert → **Hellschreiber / Multiplex E1**. Cliquez sur une voie et un instant de la carte d’activité, puis lancez le rejeu. Le curseur commun relie les bits E1 reçus, FAS/CRC-4, PCM, événements ISUP/SMS et canal PPP/IP agrégé. Il s’agit de traces enregistrées, sans réception RF en direct ; une variation d’octets n’est ni un taux d’erreur ni une détection de protocole.

Les nouveaux calculs sont enregistrés dans `.private/r6/state/jobs/`. Une défaillance d’isolation bloque le récepteur : ne pas désactiver Bubblewrap pour obtenir PASS. Une graine de canal ne reproduit pas l’aléa cryptographique d’une nouvelle session TLS ; le rejeu des E1 enregistrés préserve ses octets. Modules scientifiques, tableaux numériques, captures et audio sont distingués des dérivés dont les métadonnées ont été anonymisées.

## Distribution et droits

Cette distribution provient d’une liste explicite de fichiers et ne contient pas l’historique Git privé. L’[audit de confidentialité](R6_PRIVACY_AUDIT.md) distingue préservation historique et anonymisation publique. La [revue de licences](R6_LICENSE_REVIEW.md) expose les choix réservés au propriétaire. L’archive candidate n’accorde pas de droit de publication des ressources C2Spectrum. Voir [LICENSE](LICENSE), les [notices tierces](THIRD_PARTY_NOTICES.md) et le [périmètre de sécurité](SECURITY.md). Aucun dépôt distant n’a été créé.

Le contrôle d’intégrité distingue les sources Git, sans archives de dépendances, du lot hors ligne complet. Un lot partiellement manquant ou altéré échoue. Toutes les empreintes restent dans le manifeste.
