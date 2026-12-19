"""Motor de regras determinístico. Nenhum modelo remoto, nenhuma telemetria."""
from dataclasses import dataclass
from .detector import System

def config_value(value):
    # MPV config escaping: fixed byte-length quotes keep #, leading quotes and
    # whitespace literal. Prevent injected config lines.
    if any(c in value for c in ("\n", "\r", "\x00")):
        raise ValueError("Valor deve ter uma única linha")
    if "#" in value or value.startswith(('"', "'", "%")) or value != value.strip():
        return f"%{len(value.encode('utf-8'))}%{value}"
    return value

@dataclass
class Profile:
    name: str
    options: dict[str, tuple[str, str]]
    manual: bool = False
    def config(self):
        return "# Modo Filme — perfil " + self.name + "\n# Arquivo gerado; backup antes da aplicação.\n\n" + "\n".join(
            f"# {why}\n{k}={config_value(v)}" for k, (v, why) in self.options.items()) + "\n"
    def tweaks(self):
        # MPC-QT embeds libmpv; renderer and audio are configured in its UI.
        allowed = {"tone-mapping", "hdr-compute-peak", "target-trc", "target-prim", "cache", "demuxer-max-bytes", "video-sync"}
        return " ".join(f"{k}={v}" for k, (v, _) in self.options.items() if k in allowed and not any(c.isspace() for c in v)) + "\n"

def generate(s: System, vendor: str, audio="pcm", conservative=False) -> Profile:
    o = {}
    def add(k, v, why): o[k] = (v, why)
    modern = vendor in ("AMD", "NVIDIA") and s.vulkan and not conservative
    add("vo", "gpu-next" if modern else "gpu", "Renderizador libplacebo moderno ou caminho GPU compatível.")
    add("gpu-api", "vulkan" if modern else "auto", "Vulkan somente quando detectado; auto permite negociar a API.")
    hw = "auto-safe"
    if not conservative:
        if vendor in ("Intel", "AMD") and s.vaapi: hw = "vaapi"
        elif vendor == "NVIDIA": hw = "nvdec"
    add("hwdec", hw, "Decodificação por hardware; auto-safe evita métodos considerados inseguros.")
    # No shaders or forced output resolution. Scaling is inevitable when source and screen differ.
    for key, why in [("scale", "Ampliação básica quando necessária."), ("dscale", "Redução de resolução quando necessária."), ("cscale", "Reconstrução de crominância.")]:
        add(key, "bilinear", why)
    add("tone-mapping", "spline" if modern else "bt.2390", "Mapeia a faixa HDR para SDR.")
    add("hdr-compute-peak", "no", "Evita medir o pico HDR continuamente na GPU; usa metadados.")
    add("target-trc", "gamma2.2", "Curva SDR de saída.")
    add("target-prim", "bt.709", "Primárias SDR Rec.709 para a tela Full HD.")
    if audio == "hdmi":
        add("audio-spdif", "ac3,eac3,dts,dts-hd,truehd", "Bitstream; exige suporte de toda a cadeia HDMI.")
        add("audio-exclusive", "yes", "Solicita saída exclusiva quando o backend oferece suporte.")
    elif audio == "pcm":
        add("audio-spdif", "", "Desativa explicitamente o passthrough de codecs comprimidos.")
        add("audio-channels", "auto-safe", "Negociação conservadora dos canais de áudio.")
        add("audio-format", "s32", "Solicita PCM inteiro de 32 bits.")
        add("audio-exclusive", "no", "Preserva o uso compartilhado do áudio.")
    else:
        raise ValueError("Modo de áudio desconhecido")
    add("cache", "yes", "Habilita cache de demuxação.")
    add("demuxer-max-bytes", "256MiB", "Limite de cache avançado; não pré-aloca 256 MiB.")
    add("video-sync", "audio", "Sincroniza vídeo ao relógio de áudio.")
    return Profile(f"{vendor} / {'HDMI' if audio == 'hdmi' else 'PCM'}" + (" / compatibilidade" if conservative else ""), o)
