# Windows / WSL2 — NOT_TESTED

FR : aucune machine Windows réelle n’a été qualifiée. Le script préparé conserve le moteur Linux. L’analyse syntaxique PowerShell éventuelle ne valide ni WSL2, ni Bubblewrap, ni l’audio Windows. EN: no actual Windows machine has been qualified. The launcher keeps the Linux engine. PowerShell syntax checking does not validate WSL2, Bubblewrap or Windows audio.

Microsoft documents the simplified WSL installation for Windows 10 build 19041+ and Windows 11. This is a technical installation prerequisite, not a statement about the security-support lifecycle of a particular Windows edition. / Il s’agit d’un prérequis technique, pas d’une attestation de support de sécurité de chaque édition Windows.

- [Install WSL / Installer WSL](https://learn.microsoft.com/windows/wsl/install)
- [Windows browser and localhost / Navigateur Windows et localhost](https://learn.microsoft.com/windows/wsl/networking)
- [Linux filesystem recommendations / Stockage des fichiers](https://learn.microsoft.com/windows/wsl/filesystems)

## Voluntary system setup / Installation système volontaire

In an administrator PowerShell, only if you choose to install WSL and Ubuntu / Dans PowerShell administrateur, uniquement si vous choisissez cette installation :

```powershell
wsl --list --online
wsl --install -d Ubuntu-22.04
wsl --list --verbose
```

Restart if requested, create the Ubuntu user, and ensure the distribution uses version 2. The launcher never installs Windows components, changes execution policy or disables protections. / Redémarrer si demandé, créer le compte Ubuntu et vérifier WSL2. Le lanceur ne change ni composants Windows, ni politique PowerShell, ni protections.

Install the Linux prerequisites inside Ubuntu as described in INSTALL_LINUX.md. On Windows x86-64, extract the candidate ZIP then run / Installer les prérequis Linux dans Ubuntu, puis extraire le ZIP et exécuter :

```powershell
.\Start-C2Spectrum.ps1 -Action Install
.\Start-C2Spectrum.ps1 -Action Doctor
.\Start-C2Spectrum.ps1 -Action Verify
.\Start-C2Spectrum.ps1
.\Start-C2Spectrum.ps1 -Action Stop
```

`-Language EN` selects English launcher messages. `-Distribution Ubuntu-22.04` selects an installed distribution explicitly. Install asks confirmation before copying to `~/C2Spectrum-SAT-E1-R6` inside Ubuntu and installing project-local dependencies. An existing destination is never overwritten. Start opens http://localhost:8501 in the Windows browser. / Install demande confirmation et n’écrase jamais une destination existante ; Start ouvre le navigateur Windows.

If script execution is blocked by your organization's policy, follow that policy or run the Linux commands manually; this project does not prescribe bypass flags. If Bubblewrap fails, keep simulation unqualified. Recorded consultation and replay are separate from simulation. Windows qualification requires real browser/audio/export/replay, process lifecycle and receiver-isolation evidence; these remain NOT_TESTED. ARM64 and native Windows Python are outside this candidate's scope.
