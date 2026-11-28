# C2Spectrum SAT-E1 — Guide utilisateur

**Commandes et procédures · Français · 28 novembre 2026**\
C2Spectrum · Distribution R6 · Référence scientifique `9b68a9e`.

Ce laboratoire local présente le trajet d’un signal satellite **entièrement synthétique** jusqu’à des appels, SMS et fichiers reconstruits. Les résultats enregistrés sont disponibles dès l’installation. Aucun satellite, réseau téléphonique réel ou équipement radio n’est utilisé. La qualification scientifique globale demeure **PARTIAL**.

## 1. Commencer après l’installation

Dans le gestionnaire de fichiers Ubuntu, ouvrez le dossier extrait contenant **start_gui.sh**, puis choisissez **Ouvrir dans un terminal**. Un ZIP peut contenir un second dossier : entrez dans celui où se trouve le lanceur.

Si le message « Installation locale terminée » est affiché, ne recommencez pas l’installation. Exécutez successivement :

```bash
./start_gui.sh doctor
./start_gui.sh
```

Ouvrez <http://localhost:8501> dans Firefox ou Chromium si le navigateur ne s’ouvre pas automatiquement. Gardez le terminal ouvert. Le serveur reste au premier plan : l’absence de nouvelle invite est normale. Aucun calcul long ne démarre à l’ouverture.

Choisissez **FR** dans la barre latérale. **Découverte** propose neuf étapes guidées. Pour écouter immédiatement les conversations déjà reconstruites, allez à l’étape 8 ou activez **Mode Expert → Consultation → 07 · Phonie**. Utilisez les boutons des lecteurs audio ; il n’est pas nécessaire de lancer `voice`.

**Vous avez déjà exécuté `./start_gui.sh voice` ?** Un identifiant commençant par `R5-` suivi du retour à l’invite signifie qu’une tâche a été lancée en arrière-plan. Cette commande n’ouvre ni lecteur audio ni navigateur. Ouvrez l’interface, puis **Mode Expert → Simulation → Tâche locale** et choisissez cet identifiant. Ne relancez pas `voice` pour suivre sa progression. Le préfixe `R5-` reste utilisé par le gestionnaire de tâches de la distribution R6.

## 2. Installer et vérifier Linux

Ubuntu 22.04 x86-64 est la plateforme de référence. Python **3.14.4** est installé dans le projet avec les dépendances verrouillées, sans remplacer le Python système. Prévoyez environ 3 Go disponibles, davantage pour les simulations. Voir les prérequis système dans [INSTALL_LINUX.md](INSTALL_LINUX.md).

Si ces prérequis sont absents, les commandes suivantes les installent au niveau du système. Exécutez-les uniquement si vous choisissez cette installation ; le lanceur ne lance jamais sudo lui-même. TShark n’a pas besoin de droits de capture privilégiée pour lire les fichiers synthétiques.

```bash
sudo apt-get update
sudo apt-get install python3 ca-certificates bubblewrap tshark \
  ffmpeg cmake build-essential pkg-config
```

Depuis un ZIP GitHub ou une copie source sans dépendances embarquées, avec Internet disponible :

```bash
./start_gui.sh setup
./start_gui.sh doctor
./start_gui.sh verify
./start_gui.sh
```

Depuis une archive autonome **contenant toutes les dépendances**, l’installation hors ligne est disponible :

```bash
./start_gui.sh setup --offline
```

Cette variante ne peut pas télécharger ce qui manque à un ZIP source. Après installation, la consultation fonctionne hors ligne. Les SHA-256 sont vérifiés ; eSpeak NG est compilé localement sans régénérer les conversations historiques.

Les espaces, parenthèses et accents sont acceptés dans le chemin. Avec `cd`, placez tout le chemin entre guillemets. Exemple à adapter à votre dossier :

```bash
cd -- "$HOME/Téléchargements/C2Spectrum (1)"
```

Si le ZIP a perdu le droit d’exécution du lanceur :

```bash
chmod u+x start_gui.sh
```

Après une installation interrompue, relancez `./start_gui.sh setup` dans **le même dossier**, puis `doctor`. Ne supprimez pas vos résultats pour tenter une réparation. Ne contournez jamais une erreur SHA-256.

## 3. Toutes les commandes Linux

Ces commandes se lancent dans le dossier contenant **start_gui.sh**. Les commandes de simulation créent du travail ; celles de consultation n’en créent pas.

| Commande complète | Effet |
|---|---|
| `./start_gui.sh setup` | Installe les dépendances locales ; Internet nécessaire si les archives manquent. |
| `./start_gui.sh setup --offline` | Installe uniquement depuis les dépendances embarquées. |
| `./start_gui.sh doctor` | Vérifie l’environnement et l’isolation du récepteur. |
| `./start_gui.sh verify` | Contrôle les empreintes de la distribution et les preuves scientifiques. |
| `./start_gui.sh test` | Exécute les tests historiques et supplémentaires, sans ouvrir l’interface. |
| `./start_gui.sh` | Démarre le serveur au premier plan, port 8501. |
| `./start_gui.sh start` | Identique au lancement précédent. |
| `./start_gui.sh start --no-browser` | Démarre sans demander l’ouverture du navigateur. |
| `./start_gui.sh start --port 8502` | Utilise <http://localhost:8502> si un autre port est nécessaire. |
| `./start_gui.sh background` | Démarre le serveur en arrière-plan, affiche l’URL et rend la main. |
| `./start_gui.sh background --port 8502` | Variante en arrière-plan sur un autre port local. |
| `./start_gui.sh stop` | Arrête le serveur géré par background dans cette copie et demande l’arrêt de ses tâches. |
| `./start_gui.sh voice` | Crée une nouvelle exécution vocale de 38 s synthétiques et affiche son identifiant. |
| `./start_gui.sh simulate --seconds 1` | Crée une nouvelle simulation multiservice d’une seconde synthétique. |

La durée de `simulate` est comprise entre **0,05 et 300 s** ; dans le terminal, utilisez un point décimal, par exemple `--seconds 0.05`. Sans cette option, la durée vaut 1 s. `voice` impose 38 s : ce n’est pas une estimation du temps de calcul. Les autres paramètres du canal se règlent dans l’interface.

Pour consulter l’aide :

```bash
./start_gui.sh start --help
./start_gui.sh setup --help
./start_gui.sh background --help
```

**Arrêter correctement.** Arrêtez d’abord dans l’interface les tâches que vous ne voulez plus laisser actives. Pour un serveur lancé avec `./start_gui.sh`, pressez **Ctrl+C** dans son terminal. `stop` concerne le serveur lancé par `background`, pas celui au premier plan. Fermer l’onglet du navigateur n’arrête ni le serveur ni les calculs. Les simulations sont des processus distincts : Ctrl+C dans le terminal du serveur ne les arrête pas.

## 4. Découverte : une visite sans nouveau calcul

La barre latérale conserve **FR / EN**, **Sombre / Clair** et le commutateur **Mode Expert**. Désactivez ce dernier pour revenir à Découverte.

Utilisez **Suivant**, **Précédent**, ou **Lecture automatique** puis **Pause**. **Temps par étape** propose 8, 15 ou 25 s. Les flèches suspendent la lecture automatique, qui s’arrête à la dernière étape et ne lance jamais le son.

| Étape | Contenu |
|---|---|
| 1 · Du signal au message | Les deux corpus et le trajet signal → symboles → bits → services. |
| 2 · Voir le signal IQ | Les composantes numériques I et Q perturbées par le canal. |
| 3 · Retrouver les symboles | Les constellations avant et après synchronisation QPSK. |
| 4 · Réparer les erreurs | Viterbi, Reed–Solomon et les corrections réellement conservées. |
| 5 · Voir les motifs des bits | Comparaison des repliements à 256 et 259 bits. |
| 6 · Séparer les 32 voies E1 | Activité des intervalles temporels du multiplex. |
| 7 · Retrouver les services | SMS et fichier HTTP du corpus multiservice. |
| 8 · Écouter le corpus vocal | Choix du dialogue, écoute reconstruite AB/BA/stéréo. |
| 9 · Comprendre la portée des résultats | Limites et distinction entre preuves enregistrées et simulations. |

Le parcours suit le corpus multiservice R3 de **10 s**. L’étape 8 utilise le **corpus vocal distinct de 38 s**. Ouvrez **D’où vient cette vue ?** pour retrouver les sources et l’usage éventuel de la référence originale.

**QPSK ou 8PSK ?** Les campagnes E1 multiservices et vocales utilisent la **QPSK : quatre phases, deux bits par symbole**. La **8PSK : huit phases, trois bits par symbole** appartient à une étude de classification séparée. Une constellation tournante ou dispersée avant synchronisation ne suffit pas à identifier une 8PSK.

## 5. Expert : choisir un mode et un corpus

Activez **Mode Expert**. **Expérience historique** distingue la référence d’une seconde, les campagnes R3 de 10, 60 et 300 s, le corpus vocal de 38 s, les 576 essais Monte-Carlo et les 90 essais d’ablation.

**Consultation** charge les résultats sans relancer le modem ; certaines vues calculent seulement des transformations d’affichage. **Rejeu enregistré** suit une chronologie déjà reconstruite. **Simulation** lance une nouvelle exécution séparée, sans remplacer l’expérience historique sélectionnée.

| Rubrique | Utilisation |
|---|---|
| 01 · Vue générale | Lire bits, erreurs, effacements, CRC, services, temps, mémoire et verdict. Ouvrir « Configuration, version et intégrité ». |
| 02 · Satellite | Consulter la géométrie GEO et les hypothèses du bilan Eutelsat 10B, sans liaison réelle. |
| 03 · Signal IQ | Choisir une fenêtre du diagnostic conservé : I/Q, FFT, Welch, waterfall, constellations et œil. |
| 04 · Codage canal | Examiner les étages FEC, mesures enregistrées et provenances. |
| 05 · Hellschreiber | Comparer périodes, FAS/NFAS, CRC-4, entropie et fiabilité. |
| 06 · Multiplex E1 | Sélectionner un intervalle TS et exporter une fenêtre reconstruite. |
| 07 · Phonie | Comparer dialogues, formes d’onde, spectrogrammes et intégrité A-law. |
| 08 · Signalisation | Lire les événements ISUP, l’association CIC–TS et les unités MTP2/MTP3 et couches supérieures. |
| 09 · SMS | Distinguer segments, transactions et messages complets réassemblés. |
| 10 · Internet | Consulter PPP/IP, TCP, le fichier HTTP et le transport TLS chiffré. |
| 11 · Résultats scientifiques | Choisir Monte-Carlo, ablation, classification, entrelacement ou inter-couches. |
| 12 · Documentation | Consulter ou télécharger articles, guides et qualifications. |

Les vues historiques restent visibles sous le panneau Simulation. Pour une **nouvelle tâche**, utilisez ses propres résultats : les graphiques historiques ne deviennent pas automatiquement ceux de cette tâche.

Dans **05 · Hellschreiber → Exploration temporelle E1** ou **06 · Multiplex E1**, cliquez sur une case de la carte : la voie et le curseur commun changent, puis le rejeu se met en pause. Lecture fait défiler les bits reconstruits et les événements atteints. TS0 montre FAS/CRC-4 ; TS1–TS8 donnent le PCM et les messages du CIC ; TS16 montre SS7/SMS ; TS17–TS24 partagent PPP/IP. La couleur mesure une variation d’octets, pas des erreurs. Le corpus vocal reste distinct. Le bouton de l’étape 6 de Découverte ouvre cette vue. Pour un saut précis, réglez **Aller à (s)** puis cliquez sur **Aller à cet instant**. L’affichage se rafraîchit environ chaque seconde pendant la lecture ; le raster montre une fenêtre de 64 trames au maximum, pas toutes les trames parcourues.

## 6. Écouter et rejouer les résultats enregistrés

Pour comparer les voix, choisissez **Consultation → Phonie**, une conversation, puis **Reconstruction** ou **Référence A-law décodée**. Lancez le lecteur **AB**, **BA** ou **Stéréo** : AB est à gauche et BA à droite. **Sens du graphique** et **Spectrogrammes référence et reconstruction** permettent de comparer les voies. Le dialogue textuel et les instants de début accompagnent les mesures.

Les huit conversations sont synthétiques et multilingues ; changer la langue de l’interface ne traduit pas leur contenu. L’égalité A-law mesure l’intégrité des octets, pas la qualité perceptuelle.

Pour suivre la chronologie, sélectionnez une expérience temporelle puis **Rejeu enregistré**. Utilisez **Lecture**, **Pause**, **Reprise**, **Arrêt**, **Début** et le curseur **Navigation temporelle (s)**. **Vitesse de rejeu** va de 0,25 à 8 fois la vitesse enregistrée. Sélectionnez le sens et la voie E1 de la fenêtre de 40 ms suivant le curseur.

Le rejeu ne recalcule ni canal ni récepteur. Les lecteurs audio gardent leurs commandes propres et ne suivent pas le curseur global. Monte-Carlo et ablation n’ont pas de chronologie de réception continue.

## 7. Lancer et suivre une nouvelle simulation

Avant de lancer le moteur, `./start_gui.sh doctor` doit indiquer **ISOLATION_PASS**. Un échec Bubblewrap ne justifie pas de désactiver les protections du système. La consultation des résultats reste indépendante.

Dans **Mode Expert → Simulation**, choisissez **Multiservice** ou **Corpus vocal de 38 s / six segments**, puis réglez les paramètres. Cliquez **Exécuter la simulation** une seule fois. Deux tâches au maximum peuvent rester actives, y compris en pause.

| Paramètre | Valeur initiale et limites |
|---|---|
| Durée multiservice | 1 s ; 0,05 à 300 s. Ignorée pour le scénario vocal fixé à 38 s. |
| Es/N0 | 12 dB ; −5 à 40 dB. |
| Bruit AWGN | Activé ; case à cocher. |
| Offset fréquentiel | 5 000 Hz ; −90 000 à 90 000 Hz. |
| Offset temporel | 3,25 échantillons ; 0 à 100. |
| Déséquilibre IQ | 0,02 ; −0,3 à 0,3. |
| Offset DC normalisé | 0,002 ; −0,3 à 0,3. |
| Graine du canal | 4 710 000 ; entier de 0 à 2 147 483 647. |

La durée indiquée est celle du signal, **pas du calcul**. Le temps réel dépend de la machine et du scénario ; aucun fonctionnement en temps réel n’est garanti. Toute nouvelle configuration reste expérimentale. La graine contrôle le canal, pas l’aléa cryptographique indépendant des nouvelles sessions TLS.

Les raccourcis terminal suivants créent également une tâche :

```bash
./start_gui.sh simulate --seconds 1
```

```bash
./start_gui.sh voice
```

Chaque commande affiche un identifiant et rend la main. Ouvrez l’interface, choisissez **Simulation**, puis cet identifiant dans **Tâche locale**. La progression indique les blocs traités. **Suspendre**, **Reprendre** et **Arrêter la tâche** prennent effet à la frontière du prochain bloc. Reprendre concerne une tâche encore en pause, pas une tâche arrêtée, échouée ou interrompue par l’extinction de la machine.

Le scénario vocal conserve six segments de **160/160/160/160/160/11 blocs par sens** : **811 par sens, 1 622 au total**. L’acquisition redémarre entre segments ; ce n’est pas une réception continue de 38 s. Les octets vocaux conservés traversent à nouveau la chaîne synthétique, sans changement de checkpoint Git.

À la fin, le panneau propose le verdict, le **Rapport en français**, le **Résultat JSON** et les **Artefacts de cette nouvelle reconstruction**. Sélectionnez le sens puis le fichier pour écouter un WAV ou télécharger un artefact. Ces résultats restent rattachés à la tâche et ne remplacent pas le corpus historique.

## 8. Retrouver l’état, les journaux et les fichiers

Les tâches résident par défaut dans **.private/r6/state/jobs/**. Conservez ce dossier avec le projet pour garder vos expériences. Chaque sous-dossier `R5-…` contient notamment :

| Fichier | Rôle |
|---|---|
| `config.json` / `engine.json` | Configuration et version utilisées. |
| `status.json` | État, progression et compte des blocs. |
| `worker.log` | Diagnostic natif ; il peut être vide pendant un calcul normal. |
| `result.json` | Résultat final lorsqu’il est produit ; son absence pendant le calcul est normale. |
| Autres artefacts | Reconstructions et preuves de cette exécution ; les exports de l’interface excluent les secrets TLS. |

Depuis un second terminal, **remplacez** `R5-...` par l’identifiant affiché au lancement :

```bash
JOB_ID='R5-...'
cat ".private/r6/state/jobs/$JOB_ID/status.json"
tail -n 60 ".private/r6/state/jobs/$JOB_ID/worker.log"
```

Ces commandes lisent les fichiers sans relancer ni arrêter la tâche. Ne modifiez pas les reçus. Le panneau **Configuration et journal technique** donne aussi accès aux informations utiles.

États : `queued` (en attente), `running` (en cours), `paused` (suspendu), `stopping` (arrêt demandé), `stopped` (arrêté), `completed` (terminé), `failed` (échec). **completed n’est pas un verdict scientifique PASS** : lisez le résultat. Une tâche interrompue ne reçoit jamais PASS.

## 9. Exporter et vérifier

Dans Expert, la barre Plotly permet le zoom, le retour à la vue initiale et l’export SVG ; le bouton d’agrandissement ouvre une vue plus large. **Exporter le graphique et ses données** propose le **Graphique interactif hors ligne** en HTML et les **Données CSV** affichées.

Dans Signalisation ou Internet, utilisez **Télécharger la capture PCAPNG**. **Ouvrir dans Wireshark local** nécessite Wireshark graphique et un bureau sur la machine hébergeant le serveur. Sinon, ouvrez le fichier téléchargé sur votre PC. **Sortie TShark authentique** affiche le diagnostic conservé. Aucun trafic réel n’est capturé.

Dans Internet, **Contenu HTTP** télécharge le fichier reconstruit ; son SHA-256 est affiché. TLS signifie identification et restitution du transport chiffré, sans déchiffrement ni accès aux secrets. Dans Documentation, choisissez le document puis **Télécharger le PDF**.

Pour vérifier les fichiers installés et exécuter les tests :

```bash
./start_gui.sh verify
./start_gui.sh test
```

`verify` doit annoncer **PASS** sans fichier en échec. Une copie source sans dépendances embarquées peut annoncer **SOURCE_ONLY** avec les seuls fichiers amont autorisés omis ; les preuves scientifiques ne sont pas omises. `test` exécute les **76 tests historiques** et les tests supplémentaires de la version installée. Le reçu JUnit est **.private/r6/state/test-results.xml**. Ces tests ne qualifient pas toutes les configurations simulables.

## 10. Windows avec WSL2

**Windows/WSL2 : NOT_TESTED.** Aucune machine Windows réelle n’a été qualifiée. Le moteur reste sous Linux. Voir [INSTALL_WINDOWS.md](INSTALL_WINDOWS.md) pour les prérequis et limites. Le lanceur ne modifie automatiquement ni les composants Windows, ni la politique PowerShell, ni les protections Linux.

Dans PowerShell, vérifiez les distributions disponibles et installées. La colonne VERSION de la liste installée doit indiquer 2 pour Ubuntu :

```powershell
wsl --list --online
wsl --list --verbose
```

Si WSL2 et Ubuntu sont absents, leur installation système est une action volontaire, dans PowerShell administrateur :

```powershell
wsl --install -d Ubuntu-22.04
```

Redémarrez si demandé, créez le compte Ubuntu, puis installez les prérequis Linux de la section 2 dans Ubuntu. Ce scénario Windows reste non qualifié sur une machine réelle.

Une fois WSL2, Ubuntu et les prérequis Linux installés volontairement, ouvrez PowerShell dans le dossier extrait contenant **Start-C2Spectrum.ps1**. Première installation :

```powershell
.\Start-C2Spectrum.ps1 -Action Install
.\Start-C2Spectrum.ps1 -Action Doctor
.\Start-C2Spectrum.ps1 -Action Verify
.\Start-C2Spectrum.ps1
```

`Install` demande confirmation avant de copier et installer dans Ubuntu ; une destination existante n’est pas écrasée. Au lancement suivant, seule la dernière commande est nécessaire. Le navigateur Windows utilise <http://localhost:8501>.

| Commande ou option | Effet |
|---|---|
| `.\Start-C2Spectrum.ps1 -Action Start` | Identique au lancement sans action : serveur Linux en arrière-plan. |
| `.\Start-C2Spectrum.ps1 -Action Test` | Exécute les tests dans Ubuntu. |
| `.\Start-C2Spectrum.ps1 -Action Stop` | Arrête le serveur géré et demande l’arrêt de ses tâches. |
| `-Language FR` ou `-Language EN` | Langue des messages du lanceur, distincte de celle de l’interface. |
| `-Distribution Ubuntu-22.04` | Choisit la distribution Ubuntu WSL2. |
| `-Port 8502` | Au démarrage, utilise <http://localhost:8502>. |
| `-NoBrowser` | N’ouvre pas automatiquement le navigateur Windows. |

Exemple avec messages anglais et un autre port :

```powershell
.\Start-C2Spectrum.ps1 -Action Start -Language EN -Port 8502
```

Il n’existe pas d’action PowerShell `Voice`. Utilisez le scénario de l’interface ou les commandes Linux dans un terminal Ubuntu depuis **~/C2Spectrum-SAT-E1-R6**. Respectez toute politique de sécurité bloquant le script : aucun contournement n’est prescrit.

## 11. Dépannage

| Symptôme | Action |
|---|---|
| Fichier ou dossier introuvable | Ouvrir le terminal dans le dossier contenant le lanceur, pas le parent du ZIP. |
| Permission refusée au lancement | Vérifier le fichier puis utiliser `chmod u+x start_gui.sh`. |
| Installation requise | Exécuter `./start_gui.sh setup` dans cette copie. |
| Erreur téléchargement / SHA-256 | Lire le diagnostic FR/EN, rétablir l’accès aux sources autorisées puis relancer setup. Ne pas désactiver les contrôles. |
| Aucun navigateur | Ouvrir l’URL affichée ; vérifier que le serveur reste actif. |
| Port 8501 déjà utilisé | Consulter le serveur existant s’il convient, ou lancer `./start_gui.sh start --port 8502`. |
| voice affiche seulement R5-… | Suivre la tâche dans Simulation → Tâche locale, sans la relancer. |
| Progression momentanément fixe | Les commandes attendent la prochaine frontière de bloc ; consulter état et journal. |
| Deux tâches actives | Une pause ne libère pas de place ; attendre la fin ou demander l’arrêt d’une tâche. |
| Aucun son | Appuyer sur le lecteur voulu, vérifier volume et onglet. L’autoplay du parcours ne lance pas l’audio. |
| Capture indisponible | Vérifier le corpus ; une capture manquante n’est pas remplacée par une autre campagne. |
| Échec Bubblewrap | Conserver le diagnostic sans désactiver l’isolation ; la consultation reste possible. |
| verify indique FAIL | Conserver les fichiers et le rapport ; comparer avec une copie intacte du même checkpoint. Ne pas réécrire le manifeste pour masquer l’écart. |

Pour signaler un problème, fournir la commande exacte, la version, l’identifiant de tâche et le diagnostic pertinent. Retirer les chemins personnels ; ne transmettre ni secrets TLS ni clés privées.

## 12. Portée scientifique et sources

Le diagnostic IQ R4 est le premier bloc AB de R3 10 s : **46,875 ms à 8 Méch/s**. Il est annoncé comme référence lorsque la sélection diffère. Les IQ intégraux des longues campagnes ne sont pas réinventés. Les vues utilisant la vérité terrain sont identifiées.

Le corpus vocal, issu d’eSpeak NG sans enregistrement de personnes, est distinct de la signalisation R3. Ses six segments et redémarrages sont conservés. Une reconstruction avec profil connu ou choisi dans un ensemble fini n’est pas une reconstruction aveugle générale.

Les **576 essais Monte-Carlo** et **90 essais d’ablation** au domaine symbole ne traversent pas toute la synchronisation IQ. À **6 dB**, **0 échec sur 96 essais** donne une borne supérieure exacte à **95 % de 3,77 %**, sans démontrer un risque inférieur à 1 %. Les **sept échecs 8PSK** originaux sont conservés. Le profil B demeure expérimental, sans certification DVB-S ni validation RF matérielle. Un raster n’identifie pas seul un protocole.

Zéro erreur observée ne signifie pas BER théorique nulle. Après effacement, les exports suivent les octets survivants et leur chronologie peut différer de l’original. Aucune donnée source ne comble les pertes. Identifier TLS n’est pas déchiffrer son contenu.

Licence propriétaire avec code consultable pour les contributions concernées, droits MIT antérieurs conservés : voir [LICENSE](LICENSE), [R6_LICENSE_REVIEW.md](R6_LICENSE_REVIEW.md) et [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Aucune de ces commandes ne publie de contenu à l’extérieur.

Source de contenu : ce Markdown. Dérivés éditables : TeX et ODT ; PDF compilé inclus. Charte officielle C2Spectrum v1.1, fondation v1.0 inchangée. Polices et replis : Inter → Noto Sans → Arial ; IBM Plex Mono → DejaVu Sans Mono → Liberation Mono. Traçabilité et éditions précédentes : **evidence/r6_guide_commands/**.
