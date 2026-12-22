#!/bin/bash
# Gera dist/FichasJogador (Linux, um arquivo só) a partir de player.py.
# No Windows, rode pelo WSL:  wsl -d archlinux -e bash build-player-linux.sh
# Obs.: o executável só abre em distros com glibc igual ou mais nova que a da máquina que gerou.
set -euo pipefail
cd "$(dirname "$0")"
PROJ="$PWD"
WORK="$HOME/.cache/fichas-build"
VENV="$WORK/venv"

python3 -c "import tkinter" || { echo "Falta o tkinter (Arch: sudo pacman -S tk; Debian/Ubuntu: sudo apt install python3-tk)"; exit 1; }
if [ ! -x "$VENV/bin/python" ]; then
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install -q pyinstaller "customtkinter>=5.2.2" "pillow>=11"
fi

# Compila a partir de uma cópia no disco do Linux (bem mais rápido que /mnt/c)
rm -rf "$WORK/src-copy"
mkdir -p "$WORK/src-copy"
cp -r "$PROJ/player.py" "$PROJ/src" "$WORK/src-copy/"
find "$WORK/src-copy" -name __pycache__ -prune -exec rm -rf {} +
cd "$WORK/src-copy"
"$VENV/bin/python" -m PyInstaller --noconfirm --onefile --windowed --name FichasJogador \
    --collect-data customtkinter --workpath "$WORK/pyi" --specpath "$WORK" \
    --distpath "$PROJ/dist" player.py
chmod +x "$PROJ/dist/FichasJogador"
echo "Pronto: $PROJ/dist/FichasJogador"
