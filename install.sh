#!/usr/bin/env bash
# Instala apenas no perfil do usuário, sem sudo.
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
python3 -c 'import sys, tkinter; assert sys.version_info >= (3,10)' || {
  echo "Instale Python 3.10+ e Tkinter antes de continuar." >&2; exit 1;
}
data="${XDG_DATA_HOME:-$HOME/.local/share}"
dest="$data/modo-filme"
mkdir -p "$dest" "$HOME/.local/bin" "$data/applications"
cp -R modo_filme "$dest/"
install -m 644 LICENSE README.md "$dest/"
# Python repr safely preserves unusual path characters in the launch script.
python3 - "$dest" "$HOME/.local/bin/modo-filme" "$data/applications/modo-filme.desktop" <<'PY'
import sys
from pathlib import Path
dest, entry, desktop = map(Path, sys.argv[1:])
entry.write_text("#!/usr/bin/env python3\nimport sys\nsys.path.insert(0, " + repr(str(dest)) + ")\nfrom modo_filme.ui import main\nmain()\n")
entry.chmod(0o755)
# Desktop Exec field uses double quotes, with escapes required by spec.
escaped = str(entry).replace("\\", "\\\\").replace('"', '\\"').replace('$', '\\$').replace('`', '\\`').replace('%', '%%')
desktop.write_text(Path("packaging/modo-filme.desktop").read_text().replace("Exec=modo-filme", 'Exec="' + escaped + '"'))
PY
echo "Modo Filme instalado. Procure no menu de aplicativos."
echo "Ou execute: $HOME/.local/bin/modo-filme"
