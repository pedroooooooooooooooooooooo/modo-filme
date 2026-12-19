"""Diagnóstico Linux sem privilégios, sem shell e com tempo limite."""
from dataclasses import dataclass, field
from pathlib import Path
import os
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

@dataclass
class Result:
    code: int
    output: str

def in_flatpak():
    return Path("/.flatpak-info").is_file()

def run(*cmd: str, timeout: float = 8) -> Result:
    # PyInstaller modifies LD_LIBRARY_PATH; host tools must use host libraries.
    env = {**os.environ, "LC_ALL": "C"}
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
    elif getattr(__import__("sys"), "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    if in_flatpak():
        cmd = ("flatpak-spawn", "--host", "--watch-bus", "--env=LC_ALL=C", *cmd)
    try:
        p = subprocess.run(cmd, text=True, errors="replace", stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=timeout, env=env)
        return Result(p.returncode, p.stdout.strip())
    except (OSError, subprocess.TimeoutExpired) as e:
        return Result(-1, str(e))

@dataclass(frozen=True)
class Player:
    name: str
    kind: str
    config: Path
    command: tuple[str, ...]
    app_id: str = ""
    @property
    def manual(self):
        return self.kind == "mpc-qt"

@dataclass
class GPU:
    vendor: str
    name: str

@dataclass
class System:
    distro: str = "Desconhecida"
    package: str = "desconhecido"
    cpu: str = "Desconhecido"
    session: str = "desconhecida"
    gpus: list[GPU] = field(default_factory=list)
    players: list[Player] = field(default_factory=list)
    vaapi: bool = False
    vulkan: bool = False
    warnings: list[str] = field(default_factory=list)
    raw: dict[str, str] = field(default_factory=dict)

def read_text(path):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return ""

def gpu_vendor(line):
    low = line.lower()
    if "nvidia" in low or "10de" in low: return "NVIDIA"
    if "advanced micro devices" in low or "amd" in low or "radeon" in low or "1002" in low: return "AMD"
    if "intel" in low or "8086" in low: return "Intel"
    return "Genérica"

def installed(package, manager):
    cmds = {"DEB": ("dpkg-query", "-W", "-f=${Status}", package),
            "RPM": ("rpm", "-q", package), "Pacman": ("pacman", "-Q", package)}
    if manager not in cmds: return False
    r = run(*cmds[manager], timeout=3)
    return r.code == 0 and (manager != "DEB" or "install ok installed" in r.output)

def discover_players(flatpak: str, snaps: str, home: Path | None = None):
    home = home or Path.home()
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    if in_flatpak():
        result = run("printenv", "XDG_CONFIG_HOME")
        config_home = Path(result.output) if result.code == 0 and result.output.startswith("/") else home / ".config"
    found = []
    # Examine PATH and conventional native locations, excluding Snap/Flatpak wrappers.
    if in_flatpak():
        result = run("which", "mpv")
        if result.code == 0 and result.output.startswith("/") and "/snap/" not in result.output:
            resolved = run("readlink", "-f", result.output)
            if resolved.code == 0 and not resolved.output.endswith("/snap") and "/flatpak/" not in resolved.output:
                found.append(Player("MPV nativo", "native", config_home / "mpv/mpv.conf", (result.output,)))
    for directory in ([] if in_flatpak() else [*os.environ.get("PATH", "").split(os.pathsep), "/usr/bin", "/usr/local/bin"]):
        if not directory: continue
        p = Path(directory) / "mpv"
        if p.is_file() and os.access(p, os.X_OK):
            resolved = str(p.resolve())
            if "/snap/" in str(p) or "/snap/" in resolved or resolved.endswith("/snap") or "/flatpak/" in resolved:
                continue
            found.append(Player("MPV nativo", "native", config_home / "mpv/mpv.conf", (str(p),)))
            break
    apps = {line.split()[0] for line in flatpak.splitlines() if line.split()}
    for app, kind, name in [("io.mpv.Mpv", "flatpak", "MPV Flatpak"),
                            ("io.github.mpc_qt.mpc-qt", "mpc-qt", "MPC-QT Flatpak")]:
        if app in apps:
            # MPC-QT is manual: export beside its config, never claim it reads mpv.conf.
            sub = "mpc-qt/modo-filme-options.txt" if kind == "mpc-qt" else "mpv/mpv.conf"
            found.append(Player(name, kind, home / ".var/app" / app / "config" / sub,
                                (("flatpak", "run", "--command=mpv-bin", app) if kind == "flatpak" else ("flatpak", "run", app)), app))
    if any(line.split() and line.split()[0] == "mpv" for line in snaps.splitlines()):
        found.append(Player("MPV Snap", "snap", home / "snap/mpv/current/.config/mpv/mpv.conf", ("snap", "run", "mpv")))
    return found

def detect() -> System:
    s = System()
    data = {}
    os_release = run("cat", "/etc/os-release").output if in_flatpak() else read_text("/etc/os-release")
    for line in os_release.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            data[k] = v.strip().strip('"').strip("'")
    s.distro = data.get("PRETTY_NAME", "Linux")
    family = (data.get("ID", "") + " " + data.get("ID_LIKE", "")).lower()
    if any(x in family for x in ("debian", "ubuntu")): s.package = "DEB"
    elif any(x in family for x in ("fedora", "rhel", "suse")): s.package = "RPM"
    elif any(x in family for x in ("arch", "cachyos")): s.package = "Pacman"
    else:
        s.package = next((label for cmd, label in [("dpkg-query", "DEB"), ("rpm", "RPM"), ("pacman", "Pacman")] if (run("which", cmd).code == 0 if in_flatpak() else shutil.which(cmd))), "desconhecido")
    session = run("printenv", "XDG_SESSION_TYPE") if in_flatpak() else Result(0, os.environ.get("XDG_SESSION_TYPE", ""))
    s.session = (session.output if session.code == 0 else "") or ("wayland" if os.environ.get("WAYLAND_DISPLAY") else "x11" if os.environ.get("DISPLAY") else "desconhecida")
    cpu = read_text("/proc/cpuinfo")
    m = re.search(r"^model name\s*:\s*(.+)", cpu, re.M)
    if m: s.cpu = m.group(1)
    commands = {"lspci": ("lspci", "-nn"), "vainfo": ("vainfo",),
                "vulkaninfo": ("vulkaninfo", "--summary"),
                "flatpak": ("flatpak", "list", "--app", "--columns=application"),
                "snap": ("snap", "list"), "which": ("which", "mpv")}
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {k: pool.submit(run, *cmd) for k, cmd in commands.items()}
        results = {k: f.result() for k, f in futures.items()}
    s.raw = {k: v.output for k, v in results.items()}
    for line in s.raw["lspci"].splitlines():
        if re.search(r"VGA compatible controller|3D controller|Display controller", line, re.I):
            s.gpus.append(GPU(gpu_vendor(line), line.split(": ", 1)[-1]))
    if not s.gpus:
        for card in sorted(Path("/sys/class/drm").glob("card*")):
            vendor = read_text(card / "device/vendor").strip()
            if vendor in ("0x8086", "0x1002", "0x10de"):
                s.gpus.append(GPU(gpu_vendor(vendor), f"{gpu_vendor(vendor)} ({card.name})"))
    s.vaapi = results["vainfo"].code == 0 and "VAProfile" in s.raw["vainfo"]
    # Driver report must contain a hardware device; exclude software-only Vulkan.
    s.vulkan = results["vulkaninfo"].code == 0 and bool(re.search(r"PHYSICAL_DEVICE_TYPE_(?:INTEGRATED|DISCRETE)_GPU", s.raw["vulkaninfo"]))
    s.players = discover_players(s.raw["flatpak"] if results["flatpak"].code == 0 else "", s.raw["snap"] if results["snap"].code == 0 else "")
    if len(s.gpus) > 1:
        s.warnings.append("Sistema híbrido: selecione a GPU utilizada pelo MPV. A primeira placa PCI não é necessariamente a ativa.")
    vendors = {g.vendor for g in s.gpus}
    if "Intel" in vendors:
        driver_result = run("printenv", "LIBVA_DRIVER_NAME") if in_flatpak() else Result(0, os.environ.get("LIBVA_DRIVER_NAME", ""))
        driver = driver_result.output if driver_result.code == 0 and driver_result.output else "automático"
        s.warnings.append(f"Intel: LIBVA_DRIVER_NAME={driver}. iHD é recomendado apenas para gerações compatíveis; não será imposto.")
        pkgs = {"DEB": ["intel-media-va-driver-non-free", "intel-media-va-driver"],
                "RPM": ["intel-media-driver", "libva-intel-driver"], "Pacman": ["intel-media-driver", "libva-intel-driver"]}
        names = pkgs.get(s.package, [])
        if names:
            checked = [n for n in names if installed(n, s.package)]
            s.warnings.append("Intel VA-API: " + (", ".join(checked) if checked else "pacote esperado não encontrado: " + " / ".join(names)))
    if "AMD" in vendors:
        names = {"RPM": ["mesa-va-drivers-freeworld", "mesa-va-drivers"], "Pacman": ["mesa", "vulkan-radeon"], "DEB": ["mesa-va-drivers", "mesa-vulkan-drivers"]}.get(s.package, [])
        if names:
            s.warnings.append("AMD Mesa: " + "; ".join(n + (": instalado" if installed(n, s.package) else ": não detectado") for n in names))
    if not s.vaapi: s.warnings.append("VA-API não confirmado. Diagnóstico pode falhar sem ferramentas, permissões ou sessão gráfica.")
    if not s.vulkan: s.warnings.append("Vulkan de hardware não confirmado. O perfil prefere um caminho conservador.")
    if not s.players: s.warnings.append("MPV não localizado nos formatos conhecidos.")
    return s
