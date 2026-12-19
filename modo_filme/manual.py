"""Catálogo MPV offline + descoberta das opções de cada executável."""
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
import re
from .detector import Player, run

@dataclass(frozen=True)
class Option:
    name: str
    category: str
    summary: str
    choices: tuple[str, ...] = ()
    default: str = ""
    metadata: str = ""
    editable: bool = True
    targets: tuple[str, ...] = ()

# Descrições próprias em PT-BR. O MPV local é a autoridade sobre disponibilidade.
# Campos: nome | valores sugeridos (ou vazio para texto/número) | explicação.
DATA = {
"Vídeo e renderização": """
vo|gpu-next gpu libmpv null|Seleciona o motor de saída de vídeo; gpu-next usa libplacebo.
gpu-api|auto vulkan opengl|Seleciona a API gráfica; Vulkan e OpenGL dependem do driver.
gpu-context||Escolhe o contexto gráfico ou plataforma usada pelo renderizador.
hwdec|auto-safe auto no vaapi vaapi-copy nvdec nvdec-copy vulkan|Ativa decodificação via hardware; no usa a CPU.
hwdec-codecs||Restringe os codecs permitidos na decodificação acelerada.
hwdec-software-fallback||Controla a tolerância a falhas antes de retornar à decodificação por CPU.
vd-lavc-threads||Limita as threads de decodificação por software.
vd-lavc-fast|yes no|Permite atalhos do decodificador que podem reduzir a fidelidade.
vd-lavc-dr|yes no|Permite renderização direta de buffers de vídeo quando disponível.
deinterlace|yes no auto|Remove entrelaçamento de material entrelaçado.
video-sync|audio display-resample display-vdrop display-adrop desync|Define a estratégia de sincronismo entre áudio, vídeo e tela.
framedrop|no vo decoder decoder+vo|Define quando descartar quadros atrasados.
interpolation|yes no|Suaviza diferenças entre a taxa do vídeo e a taxa da tela.
tscale|oversample linear mitchell|Define o filtro temporal da interpolação.
video-latency-hacks|yes no|Reduz latência experimentalmente; pode prejudicar a estabilidade.
opengl-swapinterval||Controla a sincronização de troca de buffers OpenGL.
vulkan-swap-mode|auto fifo fifo-relaxed mailbox immediate|Seleciona o modo de apresentação Vulkan.
""",
"Escalonamento e nitidez": """
scale|bilinear bicubic lanczos spline36 ewa_lanczos|Filtro para ampliar vídeo abaixo da resolução exibida.
dscale|bilinear bicubic lanczos spline36 mitchell|Filtro para reduzir vídeo acima da resolução exibida.
cscale|bilinear bicubic lanczos spline36|Filtro usado para reconstruir a resolução da cor.
scale-antiring||Limita halos gerados pelo filtro de ampliação.
dscale-antiring||Limita halos gerados pelo filtro de redução.
cscale-antiring||Limita halos na reconstrução da cor.
correct-downscaling|yes no|Ajusta o filtro de redução para preservar qualidade.
linear-downscaling|yes no|Faz redução em luz linear, com possível custo adicional.
linear-upscaling|yes no|Faz ampliação em luz linear.
sigmoid-upscaling|yes no|Usa curva sigmoide na ampliação para controlar halos.
deband|yes no|Suaviza faixas visíveis em gradientes de cor.
deband-iterations||Quantidade de passadas do filtro de debanding.
deband-threshold||Intensidade do limiar de suavização de faixas.
deband-range||Raio de busca do filtro de debanding.
deband-grain||Adiciona granulação fina para disfarçar bandas.
sharpen||Aumenta ou reduz a nitidez aparente; pode realçar ruído.
dither-depth|auto no 8 10|Profundidade usada para o dithering na saída.
dither|fruit ordered error-diffusion no|Método para reduzir artefatos de quantização.
temporal-dither|yes no|Varia o dithering entre quadros.
""",
"HDR, cor e imagem": """
tone-mapping|auto bt.2390 spline mobius reinhard hable clip|Converte a faixa de brilho HDR para a capacidade da tela.
hdr-compute-peak|auto yes no|Analisa o brilho dos quadros; pode aumentar o custo de GPU.
target-trc|auto gamma2.2 gamma2.4 srgb pq hlg|Define a curva de transferência de saída.
target-prim|auto bt.709 bt.2020 dci-p3|Define as primárias de cor da tela de destino.
target-peak||Pico de luminosidade de destino em nits; requer conhecimento da tela.
target-contrast||Contraste de destino usado no mapeamento da imagem.
target-colorspace-hint|auto yes no|Permite sinalizar o espaço de cor ao compositor quando disponível.
gamut-mapping-mode|auto clip perceptual relative saturation|Controla a conversão entre gamas de cor; depende do renderizador.
brightness||Ajusta o brilho da imagem.
contrast||Ajusta a diferença entre regiões claras e escuras.
saturation||Ajusta a intensidade das cores.
hue||Desloca o matiz das cores.
gamma||Ajusta a curva de tons intermediários.
video-rotate|no 0 90 180 270|Gira o vídeo em graus.
video-aspect-override||Força uma proporção de imagem; pode causar distorção.
video-zoom||Aplica zoom digital na imagem.
video-pan-x||Desloca horizontalmente a imagem.
video-pan-y||Desloca verticalmente a imagem.
icc-profile-auto|yes no|Tenta utilizar o perfil ICC fornecido pelo sistema.
""",
"Áudio e HDMI": """
ao|auto pipewire pulse alsa jack null|Escolhe o sistema de saída de áudio.
audio-device||Seleciona a saída específica de áudio; use um identificador válido do MPV.
audio-spdif||Lista de codecs enviados como bitstream; vazio desativa passthrough.
audio-exclusive|yes no|Solicita acesso exclusivo ao dispositivo, quando suportado.
audio-channels|auto-safe auto stereo 5.1 7.1|Seleciona a disposição de canais PCM.
audio-format|s16 s32 float|Solicita o formato PCM; o backend pode fazer conversões.
audio-samplerate||Solicita a frequência PCM em Hz.
audio-buffer||Tempo de buffer de áudio, em segundos.
volume||Volume inicial; mantenha em nível confortável.
volume-max||Limite de volume do controle interno.
mute|yes no|Silencia o áudio inicialmente.
audio-delay||Ajusta o sincronismo de áudio em segundos.
audio-pitch-correction|yes no|Preserva o tom quando a velocidade muda.
audio-normalize-downmix|yes no|Normaliza a mistura de canais durante o downmix.
replaygain|no track album|Usa metadados ReplayGain para nivelar volume.
replaygain-preamp||Ajusta o ganho adicional da normalização.
replaygain-clip|yes no|Permite clipping durante a aplicação do ReplayGain.
alang||Lista de idiomas preferidos para selecionar a faixa de áudio.
""",
"Cache e desempenho": """
cache|auto yes no|Ativa o cache para reduzir interrupções na leitura.
cache-secs||Alvo de duração do conteúdo armazenado no cache.
cache-pause|yes no|Pausa a reprodução quando o cache precisa se recuperar.
cache-pause-wait||Tempo de cache necessário para retomar a reprodução.
demuxer-max-bytes||Teto de memória do cache à frente da posição atual.
demuxer-max-back-bytes||Teto de memória do cache de dados já reproduzidos.
demuxer-readahead-secs||Define a antecedência de leitura do demuxer.
demuxer-seekable-cache|auto yes no|Permite buscar posições dentro dos dados armazenados.
demuxer-thread|yes no|Executa o demuxer em uma thread separada.
stream-buffer-size||Tamanho do buffer de leitura de dados.
network-timeout||Tempo máximo de espera para operações de rede.
""",
"Legendas e acessibilidade": """
sub-auto|no exact fuzzy all|Define como detectar automaticamente arquivos de legenda.
slang||Idiomas preferidos para selecionar legendas.
sid|auto no|Seleciona legenda ou desativa sua exibição.
sub-visibility|yes no|Exibe ou oculta legendas.
sub-font||Nome da família tipográfica usada nas legendas.
sub-font-size||Tamanho do texto da legenda.
sub-color||Cor do texto da legenda.
sub-back-color||Cor de fundo da legenda.
sub-border-color||Cor do contorno da legenda.
sub-border-size||Espessura do contorno das letras.
sub-shadow-offset||Distância da sombra do texto.
sub-pos||Posição vertical da legenda.
sub-scale||Multiplicador do tamanho das legendas.
sub-delay||Deslocamento de tempo das legendas em segundos.
sub-ass-override|no yes force scale strip|Controla quando substituir estilos definidos em legendas ASS.
sub-bold|yes no|Exibe legendas de texto em negrito.
sub-margin-x||Margem horizontal da legenda.
sub-margin-y||Margem vertical da legenda.
sub-align-x|left center right|Alinhamento horizontal do texto.
sub-align-y|top center bottom|Alinhamento vertical do texto.
""",
"Janela e interface": """
fullscreen|yes no|Abre o player em tela cheia.
ontop|yes no|Mantém a janela acima das demais quando permitido.
border|yes no|Exibe as bordas fornecidas pelo gerenciador de janelas.
keepaspect|yes no|Preserva a proporção do vídeo na janela.
keepaspect-window|yes no|Mantém a proporção durante redimensionamento.
geometry||Controla dimensões e posição inicial da janela.
autofit||Limita ou ajusta a janela à área especificada.
autofit-larger||Evita que janelas maiores ultrapassem o tamanho definido.
autofit-smaller||Amplia janelas menores até o limite especificado.
window-scale||Define o tamanho inicial relativo à resolução do vídeo.
osc|yes no|Exibe os controles de reprodução sobre o vídeo.
osd-level|0 1 2 3|Define a quantidade de informações sobrepostas.
osd-font-size||Define o tamanho do texto exibido na tela.
osd-duration||Duração das mensagens sobrepostas em milissegundos.
cursor-autohide||Tempo de espera para ocultar o cursor.
force-window|yes no immediate|Controla a criação de uma janela mesmo sem vídeo.
""",
"Reprodução e controles": """
pause|yes no|Inicia a reprodução pausada.
speed||Multiplicador da velocidade normal de reprodução.
loop-file|no inf|Repete o arquivo atual.
loop-playlist|no inf|Repete a lista de reprodução.
keep-open|no yes always|Mantém o player aberto no final da reprodução.
save-position-on-quit|yes no|Memoriza o ponto de reprodução ao sair.
resume-playback|yes no|Retoma posição salva anteriormente, quando disponível.
hr-seek|no absolute yes always|Define quando usar busca de posição mais precisa.
hr-seek-framedrop|yes no|Permite descarte de quadros durante busca precisa.
chapters|yes no|Controla o carregamento de capítulos.
input-default-bindings|yes no|Ativa atalhos padrão de teclado e mouse.
input-builtin-bindings|yes no|Ativa mapeamentos internos do MPV.
""",
}

def curated():
    items = {}
    for category, lines in DATA.items():
        for line in lines.strip().splitlines():
            name, values, summary = line.split("|", 2)
            items[name] = Option(name, category, summary, tuple(values.split()))
    return items

CATEGORIES = tuple(DATA) + ("Filtros e shaders", "Rede e formatos", "Avançado / outros", "Apenas informação")
# Options that control invocation, execute commands, change files, load arbitrary
# scripts or affect the validation runner are visible but not editable here.
LOCKED = {"help", "h", "version", "list-options", "list-properties", "list-protocols",
          "show-profile", "profile", "include", "config", "config-dir", "no-config",
          "idle", "frames", "length", "start", "end", "playlist", "shuffle",
          "load-scripts", "scripts", "script", "script-opts", "log-file", "dump-stats",
          "o", "of", "ovc", "oac", "input-ipc-server", "input-commands", "input-conf",
          "input-terminal", "terminal", "msg-level", "stream-record", "record-file",
          "ytdl-raw-options", "ytdl", "af", "vf", "glsl-shaders", "glsl-shader",
          "audio-file", "sub-file", "external-file", "screenshot-template",
          "screenshot-directory", "watch-later-directory"}

def category_for(name):
    for prefixes, category in [
        (("hdr-", "tone-", "target-", "gamut-", "icc-", "color-"), "HDR, cor e imagem"),
        (("scale", "dscale", "cscale", "tscale", "deband", "dither", "sigmoid-", "linear-"), "Escalonamento e nitidez"),
        (("audio-", "ao-", "replaygain", "ad-", "volume", "af-"), "Áudio e HDMI"),
        (("sub-", "sub", "osd-"), "Legendas e acessibilidade"),
        (("cache", "demuxer-", "stream-buffer"), "Cache e desempenho"),
        (("gpu-", "hwdec", "vo-", "video-", "vd-", "vulkan-", "opengl-", "d3d11-", "wayland-"), "Vídeo e renderização"),
        (("window-", "autofit", "screen-", "cursor-", "osc-", "display-", "fs-"), "Janela e interface"),
        (("glsl-", "vf-", "af-", "lavfi-"), "Filtros e shaders"),
        (("http-", "tls-", "network-", "stream-", "demuxer-lavf-", "ytdl-"), "Rede e formatos"),
        (("input-", "loop-", "seek", "hr-seek", "chapter"), "Reprodução e controles"),
    ]:
        if name.startswith(prefixes): return category
    return "Avançado / outros"

def parse_list(text):
    """MPV emits one --option per line with type, choices and sometimes default."""
    result = {}
    for line in text.splitlines():
        match = re.match(r"^\s*--([A-Za-z0-9][A-Za-z0-9_-]*)\s+(.+?)\s*$", line)
        if not match: continue
        name, meta = match.groups()
        result[name] = meta
    return result

def details(meta):
    default = re.search(r"\(default:\s*(.*?)\)", meta, re.I)
    choice = re.search(r"Choices:\s*(.*?)(?:\s+\(|$)", meta, re.I)
    choices = tuple(choice.group(1).split()) if choice else ()
    if re.match(r"Flag\b", meta, re.I): choices = ("yes", "no")
    return choices, default.group(1).strip() if default else ""

def safe_dynamic(name, meta):
    # Restrict unreviewed options to clearly typed video/audio/appearance
    # controls, not arbitrary paths/commands or creation of files.
    if name in LOCKED or name.startswith(("no-", "list-", "script", "input-", "encode-", "o-", "dump-", "ytdl-")):
        return False
    if re.search(r"alias|deprecated|removed|cli.only|command.line|action", meta, re.I):
        return False
    if any(x in name for x in ("file", "path", "directory", "command", "record", "dump", "script", "socket", "device", "url", "hook", "profile", "shader", "lavfi", "log", "save", "write", "load")):
        return False
    safe_prefix = ("audio-", "video-", "gpu-", "vulkan-", "opengl-", "hwdec-", "sub-", "osd-",
                   "scale-", "dscale-", "cscale-", "deband-", "dither-", "target-", "hdr-",
                   "cache-", "demuxer-", "window-", "vd-lavc-", "ad-lavc-")
    return name.startswith(safe_prefix) and bool(re.match(r"(?:Flag\b|Choices:|Integer\b|Int64\b|Float\b|Double\b|Time\b|Byte size\b)", meta, re.I))

def parse_man(text):
    """Extract brief installed-manual paragraphs; fallback to metadata if absent."""
    clean = re.sub(r".\x08", "", text)
    clean = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", clean)
    summaries = {}
    lines = clean.splitlines()
    for i, line in enumerate(lines):
        heading = re.match(r"^\s{0,14}--([a-zA-Z0-9_-]+)(?:[=,<\s]|$)", line)
        if not heading: continue
        parts = []
        for following in lines[i+1:i+15]:
            stripped = following.strip()
            if not stripped:
                if parts: break
                continue
            if stripped.startswith("--"): break
            if len(following) - len(following.lstrip()) < 7: break
            parts.append(stripped)
            if sum(map(len, parts)) >= 270: break
        if parts:
            summaries[heading.group(1)] = " ".join(parts)[:300]
    return summaries

def discover_options(players):
    """Union of installed player options; preserve per-player availability."""
    runnable = [p for p in players if not p.manual]
    def query(player):
        result = run(*player.command, "--no-config", "--list-options", timeout=15)
        return player.name, parse_list(result.output) if result.code == 0 else {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        inventories = dict(pool.map(query, runnable))
    items = curated()
    local = run("man", "-P", "cat", "mpv", timeout=12) if any(p.kind == "native" for p in runnable) else None
    manual_summaries = parse_man(local.output) if local and local.code == 0 else {}
    successful = {name: opts for name, opts in inventories.items() if opts}
    names = set(items).union(*(v.keys() for v in successful.values()))
    for name in sorted(names):
        supported = tuple(p for p, options in successful.items() if name in options)
        metas = [options[name] for options in successful.values() if name in options]
        meta = metas[0] if metas else ""
        choices, default = details(meta)
        old = items.get(name)
        if old:
            # Actual installed choices override static suggestions.
            editable = name not in LOCKED and (bool(supported) or not successful)
            items[name] = Option(name, old.category, old.summary, choices or old.choices,
                                 default, meta, editable, supported)
        else:
            editable = safe_dynamic(name, meta)
            category = category_for(name) if editable else ("Apenas informação" if name in LOCKED or "alias" in meta.lower() else category_for(name))
            summary = ("Manual local (EN): " + manual_summaries[name] if name in manual_summaries else
                       "Parâmetro de " + category.lower() + ". Consulte o manual para a descrição específica; tipo e valores vêm do MPV instalado.")
            items[name] = Option(name, category, summary, choices, default, meta, editable, supported)
    return items, tuple(successful)

def check_value(option, value):
    if not option.editable: raise ValueError("Esta opção é somente informativa nesta interface.")
    if any(c in value for c in ("\r", "\n", "\x00")): raise ValueError("Use um valor em uma única linha.")
    if len(value) > 4096: raise ValueError("Valor muito longo.")
    if value.strip() == "help": raise ValueError("O valor help exibe ajuda e não é uma configuração.")
    if option.choices and value not in option.choices and not option.metadata:
        # Static examples are suggestions, e.g. loop-file also accepts a number.
        return value
    if option.metadata.startswith("Flag") and value not in ("yes", "no"):
        raise ValueError("Use yes ou no.")
    return value

def merged_profile(base, selections, catalog, use_base=True):
    from .profiles import Profile
    options = dict(base.options) if use_base else {}
    for name, value in selections.items():
        if name not in catalog: raise ValueError(f"Opção não encontrada: {name}")
        opt = catalog[name]
        check_value(opt, value)
        options[name] = (value, opt.summary)
    return Profile(base.name + " + Manual" if use_base else "Manual", options, manual=True)
