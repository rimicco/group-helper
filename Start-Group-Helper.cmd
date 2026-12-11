@echo off
setlocal DisableDelayedExpansion
set "GROUP_HELPER_PREVIEW=%~dp0SC-Gruppenraum.html"
if not exist "%GROUP_HELPER_PREVIEW%" (
    echo SC-Gruppenraum.html fehlt. Bitte beide Dateien in denselben Ordner entpacken.
    pause
    exit /b 1
)

powershell.exe -NoLogo -NoProfile -NonInteractive -Command "$ErrorActionPreference = 'Stop'; $preview = Get-Item -LiteralPath $env:GROUP_HELPER_PREVIEW; $edge = foreach ($root in @(${env:ProgramFiles(x86)}, $env:ProgramFiles, $env:LOCALAPPDATA)) { if ($root) { $candidate = Join-Path $root 'Microsoft\Edge\Application\msedge.exe'; if (Test-Path -LiteralPath $candidate -PathType Leaf) { $candidate; break } } }; if ($edge) { try { $url = ([uri]$preview.FullName).AbsoluteUri; Start-Process -FilePath $edge -ArgumentList ('--app=' + $url); exit 0 } catch { Write-Warning 'Das Edge-Fenster konnte nicht gestartet werden.' } }; Start-Process -FilePath $preview.FullName"
if errorlevel 1 (
    echo Gruppenfenster konnte nicht gestartet werden.
    pause
    exit /b 1
)
exit /b 0
