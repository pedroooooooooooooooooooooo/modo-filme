"""Validação isolada, backups e escrita atômica. Sem sudo."""
from pathlib import Path
import json
import os
import tempfile
import time
import re
from .detector import Player, run
from .profiles import Profile

class InstallError(RuntimeError): pass

def atomic_write(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink(): raise InstallError(f"Link simbólico não será sobrescrito: {path}")
    fd, temp = tempfile.mkstemp(prefix=".modo-filme-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            if path.exists():
                os.fchmod(f.fileno(), path.stat().st_mode & 0o777)
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp): os.unlink(temp)

def backup_paths(path):
    return path.with_name(path.name + ".bak"), path.with_name(path.name + ".modo-filme-backup.json")

def backup(path):
    bak, marker = backup_paths(path)
    if path.is_symlink() or bak.is_symlink() or marker.is_symlink():
        raise InstallError("Backup recusado: link simbólico encontrado.")
    existed = path.exists()
    original = path.read_bytes() if existed else None
    # Preserve each previous version in addition to the requested .bak.
    if existed:
        history = path.parent / ".modo-filme-history" / f"{path.name}.{time.time_ns()}.bak"
        atomic_write(history, original)
        atomic_write(bak, original)
    else:
        # A marker distinguishes an absent original from an empty file.
        atomic_write(bak, b"")
    atomic_write(marker, json.dumps({"existed": existed}).encode())
    return original

def restore(player: Player):
    path = player.config
    bak, marker = backup_paths(path)
    if any(p.is_symlink() for p in (path, bak, marker)):
        raise InstallError("Restauração recusada: link simbólico.")
    if not bak.exists(): raise InstallError("Nenhum backup encontrado.")
    existed = json.loads(marker.read_text())["existed"] if marker.exists() else True
    if existed: atomic_write(path, bak.read_bytes())
    elif path.exists(): path.unlink()
    return "Backup restaurado" if existed else "Configuração removida (originalmente inexistente)"

def validate(player: Player, profile: Profile):
    if player.manual: raise InstallError("MPC-QT não usa mpv.conf; exporte as opções manualmente.")
    # Passing each option as an argument yields a nonzero exit code for invalid choices.
    # A finite synthetic source ensures --idle=once exits on its own.
    # Null outputs deliberately isolate parser/decoder validation from HDMI and compositor.
    args = [f"--{k}={v}" for k, (v, _) in profile.options.items()]
    player.config.parent.mkdir(parents=True, exist_ok=True)
    fd, staged = tempfile.mkstemp(prefix="modo-filme-test-", suffix=".conf", dir=player.config.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(profile.config().encode())
        if profile.manual:
            # Parser-only: do not start media with manually chosen settings
            # (pause, looping, display, etc.). Do not silently discard options.
            r = run(*player.command, "--no-config", f"--include={staged}", *args,
                    "--list-options", timeout=18)
        else:
            r = run(*player.command, "--no-config", f"--include={staged}", *args,
                "--idle=once", "--load-scripts=no", "--force-window=no", "--input-terminal=no",
                "--terminal=yes", "--msg-level=all=warn", "--vo=null", "--ao=null",
                "--hwdec=no", "--frames=1", "av://lavfi:color=c=black:s=32x32:r=1:d=1", timeout=18)
    finally:
        Path(staged).unlink(missing_ok=True)
    output = "\n".join(line for line in r.output.splitlines() if not re.match(r"^\s*--[\w-]+\s+", line)) if profile.manual else r.output
    error = re.search(r"error parsing|option .*not found|unknown option|invalid value|error setting option|deprecated|removed option|error loading config|could not open.*conf|failed to open.*conf|error parsing config", output, re.I)
    if r.code != 0 or error:
        raise InstallError("Teste do MPV falhou; nenhum mpv.conf foi alterado.\n" + r.output[-3500:])
    return r.output or "Teste de opções concluído."

def ensure_flatpak(player):
    # Check/apply only explicit per-app user override; no broad home permission.
    if not player.app_id: return
    r = run("flatpak", "override", "--user", "--filesystem=xdg-config/mpv:ro", "--device=dri", player.app_id)
    if r.code != 0: raise InstallError("Flatpak: não foi possível configurar permissões.\n" + r.output)

def apply(player: Player, profile: Profile, permissions=False):
    validate(player, profile)
    # Permission change is opt-in in UI; not a prerequisite for app's own config.
    if permissions and player.app_id: ensure_flatpak(player)
    original = backup(player.config)
    try:
        atomic_write(player.config, profile.config().encode())
    except Exception:
        if original is not None: atomic_write(player.config, original)
        elif player.config.exists(): player.config.unlink()
        raise
    return f"Aplicado: {player.config}"
