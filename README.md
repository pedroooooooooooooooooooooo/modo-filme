# Modo Filme 0.2.0

Assistente desktop Linux gratuito e open-source, licenciado sob MIT.
O aplicativo não reproduz vídeo: configura as instalações de MPV encontradas.
Não exige root para diagnosticar, aplicar ou restaurar. Não envia dados à rede.
Interface em português, motor determinístico local e nenhuma dependência Python
de terceiros. Linux é o alvo desta versão; o núcleo é modular para futuras portas.

## Início rápido

Instale Python 3.10+ e Tkinter, além das ferramentas opcionais de diagnóstico.

**Kubuntu / Ubuntu / Debian**
```bash
sudo apt install python3 python3-tk pciutils vainfo vulkan-tools
```

**Fedora**
```bash
sudo dnf install python3 python3-tkinter pciutils libva-utils vulkan-tools
```

**Arch / CachyOS**
```bash
sudo pacman -S --needed python tk pciutils libva-utils vulkan-tools
```

Abra a pasta extraída e rode:

```bash
python3 -m modo_filme
```

Opcional, instalar no menu do desktop apenas para seu usuário:

```bash
bash install.sh
```

Ou instalar como pacote Python em um ambiente virtual usando
`python -m pip install .` e executar `modo-filme`. O Tkinter continua sendo
fornecido pela distribuição. As ferramentas de diagnóstico não são obrigatórias;
o programa indica quando uma capacidade não pôde ser confirmada.

## Fluxo

1. Detectar hardware e MPV. A primeira detecção é automática.
2. Escolher a GPU, PCM ou HDMI e os destinos da lista. Ctrl seleciona vários.
3. Ver a aba mpv.conf: cada parâmetro tem um comentário explicativo.
4. Aplicar: confirme caminhos e permissão Flatpak, se marcada.
5. Fechar e reabrir o player para carregar as opções.
6. Restaurar backup se precisar. A restauração não apaga scripts nem reverte overrides Flatpak.

A aba Diagnóstico apresenta as saídas dos comandos locais. Em sistemas híbridos,
selecione a GPU adequada; a GPU PCI disponível não é prova de que é a GPU ativa.
A escolha altera o perfil, não força PRIME nem seleciona um dispositivo físico.

## Perfis

| GPU | VO | API | HWDEC | HDR |
| --- | --- | --- | --- | --- |
| Intel | gpu | auto | vaapi se confirmado | bt.2390 |
| AMD com Vulkan confirmado | gpu-next | vulkan | vaapi se confirmado | spline |
| NVIDIA com Vulkan confirmado | gpu-next | vulkan | nvdec | spline |
| Genérica ou compatibilidade | gpu | auto | auto-safe | bt.2390 |

Sem Vulkan, AMD e NVIDIA usam gpu/auto. Se o teste do perfil falhar por opção
incompatível, tenta-se o perfil conservador; se falhar novamente, não é escrito.
Uma falha durante a reprodução real pode requerer selecionar compatibilidade
manualmente; a aceleração e o driver dependem do codec, das permissões e da GPU.

A configuração não aplica FSR nem shaders personalizados nesta versão. A tela
Hisense 40A4N é Full HD: quando uma fonte 4K preenche a tela, a redução para 1080p
é inevitável. O arquivo original não é convertido e nenhuma resolução artificial
é solicitada. Para vídeo abaixo da resolução da tela, o escalonador bilinear é
leve, mas pode ser menos nítido que Lanczos. O perfil assume uma tela SDR
Rec.709 gamma 2.2, sem calibração; não garante fidelidade colorimétrica absoluta.
Não bloqueia a reprodução de conteúdos acima de 4K. HDR dinâmico desligado
economiza GPU mas pode perder precisão em material com metadados incorretos.

Cache de 256 MiB é um teto de memória de demuxação, não uma garantia contra stutter.
No perfil PCM, audio-spdif vazio desliga bitstream. O modo HDMI solicita AC-3,
E-AC-3, DTS, DTS-HD e TrueHD; Atmos e DTS:X dependem do fluxo codificado e da
cadeia HDMI. Uma TV que não decodifica esses formatos pode ficar sem som.
audio-exclusive depende do backend. Nenhum dispositivo HDMI específico é
selecionado automaticamente; configure a saída padrão do Linux antes de usar.
`audio-format=s32` é solicitação, não garantia de áudio bit-perfect.

## Destinos

- MPV nativo: `$XDG_CONFIG_HOME/mpv/mpv.conf`, padrão `~/.config/mpv/mpv.conf`.
  Detecta o executável efetivo no PATH (ou /usr/bin e /usr/local/bin). Instalações
  nativas adicionais normalmente compartilham o mesmo arquivo e não são
  enumeradas individualmente.
- MPV Flatpak: `~/.var/app/io.mpv.Mpv/config/mpv/mpv.conf`. O diagnóstico consulta
  instalações Flatpak visíveis ao usuário, sem distinguir escopo system/user.
- MPV Snap: `~/snap/mpv/current/.config/mpv/mpv.conf`. Pacotes Snap podem variar;
  verifique se a revisão e o diretório realmente são utilizados pelo seu Snap.
- MPC-QT Flatpak: `~/.var/app/io.github.mpc_qt.mpc-qt/config/mpc-qt/modo-filme-options.txt`.
  **MPC-QT não lê mpv.conf**: o arquivo exportado é manual. Abra Options > Tweaks,
  cole as opções e confirme. Configure áudio e renderer na interface do MPC-QT.
  Essas opções exportadas não foram validadas contra a biblioteca do MPC-QT.

Os overrides são opt-in na confirmação de aplicação (checkbox inicialmente
marcado): `flatpak override --user --filesystem=xdg-config/mpv:ro --device=dri APP_ID`.
Cada aplicativo já tem diretório de configuração próprio, portanto esta permissão
de leitura do MPV nativo não é tecnicamente necessária para o MPV Flatpak.
Desmarque se preferir não compartilhar o diretório. Caso precise revisar overrides,
use `flatpak override --user --show APP_ID`; reset remove também outros overrides
e não é executado automaticamente.

## Backup e validação

Validação usa o executável próprio de cada instalação, passa os parâmetros
exatamente como opções de linha de comando e inclui o arquivo gerado em um
arquivo temporário. Usa `--idle=once` com fonte sintética finita para evitar
processos pendurados. Saídas null e hwdec desligado isolam a análise de
parâmetros; o teste não comprova GPU, HDMI ou desempenho real. Um player sem
suporte à fonte sintética pode ser rejeitado conservadoramente.

Após teste bem-sucedido, o aplicador preserva `mpv.conf.bak`, um marcador JSON
que registra se o original existia, e backups datados em `.modo-filme-history/`.
O novo mpv.conf é substituído atomicamente no mesmo diretório. O backup é
da configuração imediatamente anterior; cópias anteriores ficam no histórico.
Cada destino é uma operação independente; se um falhar, os demais continuam.
Não feche o programa durante uma operação e evite aplicar em duas instâncias
simultaneamente. Scripts, input.conf e overrides antigos não são apagados.
O aplicativo não altera os drivers, instala codecs nem usa sudo.

## Testes

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q modo_filme
```

Os testes unitários simulam o executável mpv, verificam perfis, caminhos,
restauração, falhas, symlinks e depreciações. O ambiente de desenvolvimento
não tinha MPV nem servidor gráfico: a reprodução, os comandos Flatpak/Snap reais,
a apresentação visual e o suporte de hardware ainda precisam de teste no Linux
do usuário. Não há pacote RPM/DEB/Arch do próprio Modo Filme nesta versão;
AppImage e Flatpak são distribuídos pelo GitHub Actions.
Ollama é uma extensão opcional futura; o núcleo inteiro funciona offline.

## Estrutura

- `modo_filme/detector.py`: inventário de sistema e players.
- `modo_filme/profiles.py`: regras, explicações e exportação MPC-QT.
- `modo_filme/installer.py`: validação, permissões, backups e restauração.
- `modo_filme/ui.py`: GUI ttk, workers e feedback por destino.
- `tests/test_core.py`: testes automatizados.
- `packaging/modo-filme.desktop`: entrada no menu.
- `install.sh`: instalação no perfil do usuário.
- `pyproject.toml`: metadados e entry point Python.
- `LICENSE`: licença MIT.

## Referências

- MPV: https://mpv.io/manual/stable/ e https://github.com/mpv-player/mpv
- libplacebo: https://github.com/haasn/libplacebo
- ArchWiki: https://wiki.archlinux.org/title/Mpv
- Intel: https://github.com/intel/media-driver
- Flatpak: https://docs.flatpak.org/en/latest/flatpak-command-reference.html
- MPV Flatpak: https://github.com/flathub/io.mpv.Mpv
- MPC-QT: https://github.com/mpc-qt/mpc-qt/wiki/Questions-and-answers
- MPC-QT Flatpak: https://github.com/flathub/io.github.mpc_qt.mpc-qt
- Referência de automação Linux: https://github.com/psygreg/linuxtoys

## Distribuição em pacotes Linux x86_64

O workflow **Pacotes Linux** gera e testa os artefatos e só publica uma release
depois de ambos os builds terminarem. Consulte a aba Releases para ver versões
disponíveis. A versão inicial é de desenvolvimento e requer validação real de GPU.

### AppImage

Baixe `ModoFilme-x86_64.AppImage` da release, dê permissão de execução e abra:
```bash
chmod +x ModoFilme-x86_64.AppImage
./ModoFilme-x86_64.AppImage
```
Se FUSE não estiver disponível, use `./ModoFilme-x86_64.AppImage --appimage-extract-and-run`.

### Flatpak

Baixe `ModoFilme-x86_64.flatpak` da release e instale:
```bash
flatpak remote-add --user --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo
flatpak install --user flathub org.freedesktop.Platform//24.08
flatpak install --user ./ModoFilme-x86_64.flatpak
flatpak run io.github.pedroooooooooooooooooooooo.ModoFilme
```
A edição Flatpak usa flatpak-spawn --host para detectar e validar players nativos
e permite acesso aos diretórios específicos de configuração. A permissão D-Bus
org.freedesktop.Flatpak é poderosa e reduz o isolamento; instale somente de uma
fonte confiável. Não é uma publicação no catálogo Flathub.
No AppImage o usuário precisa instalar os players e ferramentas de diagnóstico
separadamente. Os binários não incluem MPV, drivers ou codecs.

A edição Flatpak usa X11/XWayland para Tk. Se seu XDG_CONFIG_HOME personalizado
não estiver acessível à sandbox, use AppImage ou conceda acesso específico ao
diretório de configuração. Nem AppImage nem Flatpak dependem do Python instalado
no host para executar a interface.

## Novo em 0.2.0 — Manual

A aba **Manual** oferece pesquisa por nome, categoria ou resumo, uma lista de
opções com seleção individual, edição de valores, filtro das marcadas e dicas
ao posicionar o mouse. O campo de valor permite digitar ou escolher sugestões
do MPV. Clique na coluna Ativa ou use Espaço para alternar; use Marcar / atualizar
para salvar a edição na prévia. O botão global Aplicar agora continua validando
e gerando backup antes de alterar os arquivos.

- O perfil automático pode ser mantido como base ou desmarcado para gerar
  exclusivamente as opções escolhidas. Não marcar uma opção significa deixá-la
  fora da seleção manual (ou manter o valor da base automática).
- O catálogo em português funciona offline e inclui mais de 100 opções comuns.
  Com MPV disponível, o programa consulta cada instalação com
  `--no-config --list-options` e mostra todas as opções retornadas, agrupadas.
  Valores, tipos e presença são reportados pela versão instalada. Se o manual
  local estiver disponível, tenta obter um trecho descritivo em inglês para
  opções sem resumo próprio; caso contrário apresenta metadados e categoria.
- Opções obsoletas, aliases, comandos de execução, carregamento arbitrário de
  arquivos/scripts e opções avançadas não revisadas são exibidos para consulta;
  não são ativáveis pela interface. Não há promessa de suporte a todos os
  parâmetros em todos os renderizadores.
- Seleções manuais não são descartadas em fallback automático: o destino é
  rejeitado se apresentar opção incompatível. A validação manual testa a
  interpretação das opções com `--list-options`, sem abrir um vídeo, para
  não iniciar reprodução/loops/efeitos colaterais. Isso não comprova o
  funcionamento real da GPU ou da saída de áudio.
- As escolhas ficam na sessão atual até aplicar; o mpv.conf gerado persiste.
  MPC-QT continua exportando apenas a lista limitada de opções compatíveis.
