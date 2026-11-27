# Laboratoire interactif SAT-E1 — R6

Candidat de distribution C2Spectrum · 27 novembre 2026 · référence scientifique `9b68a9e`.

## 1. Installation

Voir [Linux](INSTALL_LINUX.md) et [Windows WSL2 — NOT_TESTED](INSTALL_WINDOWS.md). Après installation : `./start_gui.sh`. Aucun calcul long ne démarre automatiquement.

## 2. Choisir un mode et un corpus

La langue FR/EN et l’apparence sombre/claire restent accessibles dans la barre latérale. Le sélecteur d’expérience distingue la référence historique de 1 seconde, les campagnes R3 de 10, 60 et 300 secondes, le corpus vocal de 38 secondes, les 576 essais Monte-Carlo et les 90 essais d’ablation.

**Consultation** charge les preuves existantes et leurs représentations, sans relancer les campagnes. Les graphiques peuvent calculer des transformations d’affichage sur les données conservées. **Rejeu enregistré** suit la chronologie des événements déjà reconstruits. Lecture, pause, reprise, arrêt, retour au début, navigation temporelle et vitesse ne relancent pas le modem. L’écoute utilise les lecteurs audio distincts ; leur horloge n’est pas asservie au curseur global des événements.

**Simulation** lance le moteur dans un processus séparé. La configuration permet Es/N0, activation AWGN, offset fréquentiel, retard en échantillons, déséquilibre IQ, offset DC, durée et graine. Toute nouvelle configuration est expérimentale. La graine pilote le canal, pas l’aléa cryptographique des nouvelles sessions TLS ; leurs octets ne sont pas identiques entre deux générations. Les commandes de suspension, reprise et arrêt prennent effet à la frontière du prochain bloc ; l’interface reste navigable. Deux tâches au maximum sont autorisées. Une tâche interrompue n’obtient jamais PASS.

Le lancement vocal autonome est également disponible :

```bash
./start_gui.sh voice
```

Ce scénario conserve six segments de 160/160/160/160/160/11 blocs par sens. L’acquisition redémarre entre segments ; il ne s’agit pas d’une acquisition continue de 38 secondes. Aucun changement de checkpoint Git n’est nécessaire. Le résultat de chaque tâche se trouve dans `.private/r6/state/jobs/`, avec configuration, version, journaux, résultats et manifeste. Les secrets de génération TLS restent hors des exports de l’interface.

## 3. Parcourir les douze rubriques

| Rubrique | Contenu et portée |
|---|---|
| Vue générale | Bits, erreurs, effacements, CRC, services, temps, mémoire et verdict de l’expérience ; qualification globale PARTIAL distincte. |
| Satellite | Référence GEO Eutelsat 10B ; géométrie et hypothèses du bilan de liaison. Aucune liaison réelle. |
| Signal IQ | Fenêtre du diagnostic R4 conservé, I/Q, enveloppe, FFT, Welch, waterfall, constellations, œil et synchronisation. |
| Codage canal | Tailles enregistrées des étages, paramètres FEC, cartes de correction RS explicitement séparées. |
| Hellschreiber | Rasters, périodes 256/259, FAS/NFAS/CRC-4, entropie et fiabilité. Un raster n’identifie pas seul un protocole. |
| Multiplex E1 | Activité des 32 TS, sélection d’une voie et export d’une fenêtre reconstruite. |
| Phonie | Huit dialogues synthétiques, huit langues, AB/BA/stéréo, référence A-law, reconstruction et spectrogrammes. |
| Signalisation | MTP2/MTP3, ISUP, SCCP/TCAP/MAP et événements CIC–TS issus des multiplex reconstruits. |
| SMS | Segments TPDU, transactions et messages complets réassemblés comptés séparément. |
| Internet | Captures PPP/IP, séquences TCP, fichier HTTP et transport TLS chiffré. |
| Résultats scientifiques | BER/SER/EVM, intervalles, ablation, confusion, entrelacement et résultats inter-couches. |
| Documentation | Articles R6 FR/EN actualisés, guides et documents de qualification. |

Les graphiques permettent le zoom, l’agrandissement et l’export SVG depuis leur barre d’outils. L’expandeur d’export fournit les données CSV effectivement affichées et une page HTML interactive autonome. Les axes et infobulles suivent la langue choisie. Les sorties natives TShark et les clés des reçus JSON restent des sources techniques non réécrites.

Les captures PCAPNG peuvent être téléchargées ou ouvertes dans Wireshark sur le bureau du serveur local si celui-ci existe. L’interface n’écoute aucune interface réseau et ne capture aucun trafic réel.

## 4. Lire les résultats sans ambiguïté

Le diagnostic IQ R4 correspond exclusivement au premier bloc AB de la campagne R3 de 10 secondes : 46,875 ms à 8 Méch/s. Il est explicitement présenté comme référence lorsque l’expérience sélectionnée est différente. Les captures IQ intégrales des longues campagnes ne sont pas réinventées. Les données propres et les cartes d’erreur utilisant la vérité terrain sont signalées.

La phonie dispose de son propre corpus ; elle ne remplace pas les captures de signalisation R3. Les sources audio proviennent d’eSpeak NG, sans enregistrement de personnes. La stéréo place AB à gauche et BA à droite. L’égalité A-law ne mesure pas la qualité perceptuelle.

Les études Monte-Carlo et d’ablation au domaine symbole ne traversent pas toute la synchronisation IQ. Le seuil observé à 6 dB signifie 0 échec sur 96 essais, avec une borne supérieure exacte à 95 % de 3,77 % ; il ne démontre pas un risque inférieur à 1 %. Les sept échecs 8PSK originaux sont conservés. Le profil B reste expérimental ; aucune certification DVB-S ou RF matérielle n’est revendiquée.

Zéro erreur observée ne signifie pas BER théorique nulle. Après effacement, les exports d’une nouvelle simulation suivent les octets survivants : leur chronologie n’est plus celle du flux original. Aucune donnée source ne remplace une perte. TLS signifie identification et intégrité du transport chiffré, sans déchiffrement ni accès aux secrets.

## 5. Vérification et droits

`./start_gui.sh test` exécute les 76 tests historiques et les tests supplémentaires. Le lanceur portable remplace la dépendance au chemin `.venv` du test d’isolation ; aucun test historique n’est exclu intentionnellement. Consulter la matrice R6 pour les résultats réellement obtenus. `verify` contrôle les manifestes publics et les preuves numériques conservées. Les sources privées, résultats et manifestes historiques ne sont jamais modifiés. Les métadonnées anonymisées sont des dérivés identifiés.

[License review / Revue des licences](R6_LICENSE_REVIEW.md). Inter / Noto Sans / Arial; IBM Plex Mono / DejaVu Sans Mono.
