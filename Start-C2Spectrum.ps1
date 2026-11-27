# Windows orchestration only. Scientific computation remains in Ubuntu WSL2.
[CmdletBinding()]
param(
    [ValidateSet('Start','Install','Doctor','Test','Verify','Stop')][string]$Action = 'Start',
    [string]$Distribution = '',
    [ValidateSet('FR','EN')][string]$Language = 'FR',
    [ValidateRange(1024,65535)][int]$Port = 8501,
    [switch]$NoBrowser
)
$ErrorActionPreference = 'Stop'
function Say([string]$Fr, [string]$En) { if ($Language -eq 'FR') { Write-Host $Fr } else { Write-Host $En } }
function WslRun([string[]]$Arguments) {
    & wsl.exe --distribution $Distribution --exec @Arguments
    if ($LASTEXITCODE -ne 0) { throw "WSL command failed / Commande WSL en échec ($LASTEXITCODE)" }
}
if ([Environment]::OSVersion.Platform -ne 'Win32NT') { throw 'Windows required; use ./start_gui.sh on Linux.' }
if ([int](Get-CimInstance Win32_OperatingSystem).BuildNumber -lt 19041) { throw 'Windows build 19041+ required for this candidate. Windows qualification: NOT_TESTED.' }
if ($env:PROCESSOR_ARCHITECTURE -notin @('AMD64','x86')) { throw 'This candidate contains x86-64 Linux dependencies; ARM is not qualified.' }
if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) {
    Say 'Installez WSL2 volontairement selon INSTALL_WINDOWS.md. Aucun composant système ne sera installé.' 'Install WSL2 explicitly as described in INSTALL_WINDOWS.md. No system component will be installed.'
    exit 2
}
$names = @((& wsl.exe --list --quiet) -replace "`0", '' | ForEach-Object { $_.Trim() } | Where-Object { $_ })
if (-not $Distribution) { $Distribution = $names | Where-Object { $_ -eq 'Ubuntu-22.04' } | Select-Object -First 1 }
if (-not $Distribution -or $names -notcontains $Distribution) { throw 'Ubuntu-22.04 not found. Install it explicitly, or choose -Distribution. See INSTALL_WINDOWS.md.' }
if ($Distribution -notmatch '^Ubuntu(?:[-.a-zA-Z0-9]*)$') { throw 'Choose an Ubuntu distribution.' }
$verbose = ((& wsl.exe --list --verbose) -replace "`0", '') -join "`n"
if ($verbose -notmatch ('(?m)^\s*\*?\s*'+[regex]::Escape($Distribution)+'\s+.+\s+2\s*$')) { throw 'WSL2 required. No security settings are changed by this launcher.' }
Say 'Windows/WSL2 : NOT_TESTED. Ubuntu 22.04 x86-64 est la référence Linux.' 'Windows/WSL2: NOT_TESTED. Ubuntu 22.04 x86-64 is the Linux reference.'
if ($Action -eq 'Install') {
    $answer = Read-Host $(if ($Language -eq 'FR') { 'Copier les fichiers et installer les dépendances du projet dans Ubuntu (sans sudo) ? oui/non' } else { 'Copy files and install project dependencies in Ubuntu (without sudo)? yes/no' })
    if ($answer -notin @('oui','yes')) { exit 0 }
    $sourcePath = ((& wsl.exe --distribution $Distribution --exec wslpath -a $PSScriptRoot) -replace "`0", '').Trim()
    if ($LASTEXITCODE -ne 0) { throw 'Cannot translate source path.' }
    $copy = @'
import pathlib,shutil,sys
source=pathlib.Path(sys.argv[1]);target=pathlib.Path.home()/'C2Spectrum-SAT-E1-R6'
if target.exists(): raise SystemExit('Target already exists; preserve it and choose a clean install directory manually.')
shutil.copytree(source,target,ignore=shutil.ignore_patterns('.git','.private','.venv*','__pycache__','.pytest_cache'))
(target/'start_gui.sh').chmod(0o755)
print('Project copied into the Linux filesystem.')
'@
    WslRun @('python3','-c',$copy,$sourcePath)
}
$dispatch = @'
import os,pathlib,sys
root=pathlib.Path.home()/'C2Spectrum-SAT-E1-R6'
if not root.is_dir():raise SystemExit('Install first: .\Start-C2Spectrum.ps1 -Action Install')
os.chdir(root)
os.execv('/bin/bash',['bash','./start_gui.sh']+sys.argv[1:])
'@
$command = @{Install='setup';Start='background';Stop='stop';Doctor='doctor';Verify='verify';Test='test'}[$Action]
$argsLinux = @('python3','-c',$dispatch,$command)
if ($Action -eq 'Start') { $argsLinux += @('--port',"$Port") }
WslRun $argsLinux
if ($Action -eq 'Start' -and -not $NoBrowser) { Start-Process "http://localhost:$Port" }
