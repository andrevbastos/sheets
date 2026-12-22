# Roda um script do projeto sem o .venv (bloqueado pelo Controle Inteligente de Aplicativos).
# Uso: .\run.ps1 dm.py      .\run.ps1 player.py      .\run.ps1 -m pytest
# Usa o Python base em .python\ com as dependências em .deps\ (instaladas na primeira vez).
$ErrorActionPreference = "Stop"
$proj = $PSScriptRoot
$py = Get-ChildItem "$proj\.python\cpython-3.14*\python.exe" | Select-Object -Last 1 -ExpandProperty FullName
if (-not $py) { throw "Python base não encontrado em .python\" }

if (-not (Test-Path "$proj\.deps\customtkinter") -or -not (Test-Path "$proj\.deps\pypdf")) {
    & $py -m pip install -q --target "$proj\.deps" "customtkinter>=5.2.2" "pillow>=11" "pypdf>=6" "pytest>=9.2.0"
}
$env:PYTHONPATH = "$proj\.deps;$proj"
& $py @args
exit $LASTEXITCODE
