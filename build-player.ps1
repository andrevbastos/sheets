# Gera dist\FichasJogador.exe (um arquivo só, sem console) a partir de player.py.
# Usa o Python base do projeto em vez do .venv: o Controle Inteligente de Aplicativos
# do Windows bloqueia os inicializadores de venv criados na pasta do projeto.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = Get-ChildItem ".python\cpython-3.14*\python.exe" | Select-Object -Last 1 -ExpandProperty FullName
if (-not $py) { $py = "python" }

if (-not (Test-Path "build\site\PyInstaller")) {
    & $py -m pip install -q --target build\site pyinstaller "customtkinter>=5.2.2" "pillow>=11"
}
$env:PYTHONPATH = "$PWD\build\site"
& $py -m PyInstaller --noconfirm --onefile --windowed --name FichasJogador `
    --collect-data customtkinter --workpath build\pyi --specpath build player.py
Write-Host "Pronto: $PWD\dist\FichasJogador.exe"
