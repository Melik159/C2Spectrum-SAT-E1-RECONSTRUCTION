# Linux installation / Installation Linux

Reference / Référence : Ubuntu 22.04 x86-64. Python 3.14.4 is installed in the project; system Python is preserved. / Python 3.14.4 est installé dans le projet ; le Python système est conservé.

## System prerequisites / Prérequis système

The following command changes system packages: execute it only if you choose to install missing prerequisites. The launcher never runs sudo or apt. / Cette commande modifie les paquets système : ne l’exécuter que pour installer volontairement les prérequis manquants. Le lanceur n’utilise jamais sudo ou apt.

```bash
sudo apt-get update
sudo apt-get install python3 ca-certificates bubblewrap tshark ffmpeg cmake build-essential pkg-config
```

TShark only reads synthetic files; privileged packet capture is unnecessary. / TShark lit uniquement les fichiers synthétiques ; aucune capture privilégiée n’est nécessaire.

Extract into a user-owned Linux directory with about 3 GB free plus simulation storage. / Extraire dans un dossier Linux personnel avec environ 3 Go libres, davantage pour les simulations.

```bash
./start_gui.sh setup --offline  # Complete portable archive / archive autonome complète
./start_gui.sh doctor
./start_gui.sh verify
./start_gui.sh
```

From a source checkout without vendor payloads, use `./start_gui.sh setup` with Internet access. The installer downloads the pinned CPython and eSpeak sources and verifies SHA-256; pip checks every dependency hash. eSpeak is built locally with no optional audio-device or libsonic dependency. A documented build-only patch prevents fetching disabled libsonic. No retained voice file is regenerated. / Depuis les sources sans fichiers vendor, utiliser setup avec Internet. Les téléchargements sont verrouillés et vérifiés ; eSpeak est compilé localement. Le correctif de construction évite le téléchargement d’une dépendance désactivée. Aucun fichier vocal historique n’est régénéré.

Visit http://localhost:8501. `start --port 8502` chooses another local port. `background` starts an owned background server; `stop` stops only that server and requests cooperative stop of its jobs. `doctor` must report ISOLATION_PASS before qualification of simulations. / Le serveur écoute uniquement localhost ; stop n’arrête que le serveur de cette copie et demande l’arrêt coopératif de ses tâches.

## Browser acceptance tests / Tests navigateur

Optional dependencies, installed explicitly / Dépendances facultatives, installation volontaire :

```bash
sudo apt-get install libatomic1 libglib2.0-0 libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 libdbus-1-3 libx11-6 libxcomposite1 libxdamage1 libxext6 libxfixes3 libxrandr2 libgbm1 libxcb1 libxkbcommon0 libpango-1.0-0 libcairo2 libasound2 libcups2 libdrm2 libxshmfence1 libatspi2.0-0 libexpat1
```

The portable archive includes a pinned Chromium test browser; it is not the user's normal browser. Source-only installs can install it with `.venv-gui/bin/python -m playwright install chromium`. Set PLAYWRIGHT_BROWSERS_PATH consistently. Browser harness paths and commands are recorded in the qualification evidence. / Le navigateur de test est distinct du navigateur utilisateur ; les commandes sont conservées dans les preuves.

An isolation failure remains a failure. Do not disable kernel protections, AppArmor, Windows security, or namespace checks. The recorded-results interface can still be used without running the modem. / Ne pas contourner une défaillance d’isolation ; la consultation reste disponible sans exécution du modem.
