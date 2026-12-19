"""Interface desktop sem dependências Python externas. Trabalho pesado fora da UI."""
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from .detector import detect, System
from .profiles import generate
from .manual import discover_options
from .manual_ui import ManualPage
from .installer import apply, restore, ensure_flatpak, atomic_write, InstallError

BG = "#10141d"
PANEL = "#191f2b"
FG = "#e9eff9"
MUTED = "#aab8cf"
ACCENT = "#82b1ff"
GREEN = "#8fe0b4"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Modo Filme")
        self.geometry("1080x760")
        self.minsize(850, 640)
        self.configure(bg=BG)
        self.system = System()
        self.audio = tk.StringVar(value="pcm")
        self.gpu = tk.StringVar(value="Genérica")
        self.permissions = tk.BooleanVar(value=True)
        self.fallback = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Pronto para diagnosticar")
        self.events = queue.Queue()
        self.busy = False
        self.configure_style()
        self.build()
        self.after(80, self.poll)
        self.after(250, self.start_detect)

    def configure_style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", font=("TkDefaultFont", 11), background=PANEL, foreground=FG, bordercolor="#344156")
        st.configure("TFrame", background=PANEL)
        st.configure("TLabel", background=PANEL, foreground=FG)
        st.configure("Muted.TLabel", foreground=MUTED)
        st.configure("TButton", padding=(12, 9), background="#2b3649", foreground=FG)
        st.map("TButton", background=[("active", "#394963"), ("disabled", "#222938")], foreground=[("disabled", "#8491a5")])
        st.configure("Primary.TButton", background="#4278d4", foreground="#ffffff", font=("TkDefaultFont", 11, "bold"))
        st.map("Primary.TButton", background=[("active", "#548ce6"), ("disabled", "#34425c")])
        st.configure("TCheckbutton", foreground=FG, background=PANEL)
        st.configure("TRadiobutton", foreground=FG, background=PANEL)
        st.configure("TCombobox", fieldbackground="#2a3446", background="#2a3446", foreground=FG, arrowcolor=FG)
        st.map("TCombobox", fieldbackground=[("readonly", "#2a3446")], foreground=[("readonly", FG)])
        st.configure("TNotebook", background=BG, borderwidth=0)
        st.configure("TNotebook.Tab", background="#222c3d", foreground=MUTED, padding=(16, 10))
        st.map("TNotebook.Tab", background=[("selected", PANEL)], foreground=[("selected", FG)])
        st.configure("Treeview", background="#151b26", fieldbackground="#151b26", foreground=FG, rowheight=30)
        st.configure("Treeview.Heading", background="#263248", foreground=FG, padding=7)
        st.map("Treeview", background=[("selected", "#375c99")])
        st.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=PANEL)

    def build(self):
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=24, pady=(18, 12))
        tk.Label(header, text="▶  MODO FILME", bg=BG, fg=ACCENT, font=("TkDefaultFont", 21, "bold")).pack(side="left")
        tk.Label(header, text="OTIMIZAÇÃO MULTIMÍDIA LOCAL", bg=BG, fg=MUTED, font=("TkDefaultFont", 10)).pack(side="right")
        main = tk.Frame(self, bg=BG)
        main.pack(fill="both", expand=True, padx=24)
        main.columnconfigure(0, weight=0, minsize=300)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(0, weight=1)
        side = ttk.Frame(main, padding=18)
        side.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(side, text="Configuração", font=("TkDefaultFont", 15, "bold")).pack(anchor="w", pady=(0, 16))
        ttk.Label(side, text="GPU selecionada", style="Muted.TLabel").pack(anchor="w")
        self.gpu_box = ttk.Combobox(side, state="readonly", textvariable=self.gpu, values=["Genérica"], width=26)
        self.gpu_box.pack(fill="x", pady=(5, 16))
        self.gpu_box.bind("<<ComboboxSelected>>", self.refresh_preview)
        ttk.Label(side, text="Saída de áudio", style="Muted.TLabel").pack(anchor="w")
        ttk.Radiobutton(side, text="PCM estável (padrão)", variable=self.audio, value="pcm", command=self.refresh_preview).pack(anchor="w", pady=(5, 3))
        ttk.Radiobutton(side, text="TV / HDMI Passthrough", variable=self.audio, value="hdmi", command=self.refresh_preview).pack(anchor="w", pady=(3, 8))
        ttk.Label(side, text="HDMI exige suporte da TV/receiver.\nA troca vale após aplicar e reabrir o MPV.", style="Muted.TLabel", wraplength=256).pack(anchor="w")
        ttk.Separator(side).pack(fill="x", pady=16)
        ttk.Label(side, text="Modo de compatibilidade", style="Muted.TLabel").pack(anchor="w")
        ttk.Checkbutton(side, text="Forçar perfil conservador", variable=self.fallback, command=self.refresh_preview).pack(anchor="w", pady=5)
        ttk.Checkbutton(side, text="Ajustar permissões Flatpak", variable=self.permissions).pack(anchor="w", pady=5)
        ttk.Label(side, text="Opcional: GPU DRI e leitura do mpv\nnativo. Mudança global por aplicativo.", style="Muted.TLabel", wraplength=256).pack(anchor="w")
        ttk.Separator(side).pack(fill="x", pady=16)
        self.detect_btn = ttk.Button(side, text="Detectar hardware e MPV", command=self.start_detect, style="Primary.TButton")
        self.detect_btn.pack(fill="x", pady=4)
        self.apply_btn = ttk.Button(side, text="Aplicar agora (com backup)", command=self.start_apply)
        self.apply_btn.pack(fill="x", pady=4)
        self.restore_btn = ttk.Button(side, text="Restaurar backup", command=self.start_restore)
        self.restore_btn.pack(fill="x", pady=4)
        self.copy_btn = ttk.Button(side, text="Copiar configuração", command=self.copy_config)
        self.copy_btn.pack(fill="x", pady=4)
        self.progress = ttk.Progressbar(side, mode="indeterminate")
        self.progress.pack(fill="x", pady=(18, 6))
        self.note = ttk.Label(side, text="Nenhuma alteração automática durante a detecção.", wraplength=250, style="Muted.TLabel")
        self.note.pack(anchor="w")
        book = ttk.Notebook(main)
        book.grid(row=0, column=1, sticky="nsew")
        dashboard = ttk.Frame(book, padding=16)
        preview = ttk.Frame(book, padding=16)
        diagnostics = ttk.Frame(book, padding=16)
        book.add(dashboard, text="Visão geral")
        self.manual_page = ManualPage(book, self.refresh_preview, self.base_profile)
        book.add(self.manual_page, text="Manual")
        book.add(preview, text="mpv.conf")
        book.add(diagnostics, text="Diagnóstico")
        self.summary = ttk.Label(dashboard, text="Aguardando diagnóstico…", justify="left", wraplength=505, font=("TkDefaultFont", 12))
        self.summary.pack(anchor="w", fill="x", pady=(0, 14))
        ttk.Label(dashboard, text="Instalações detectadas", font=("TkDefaultFont", 13, "bold")).pack(anchor="w")
        ttk.Label(dashboard, text="Selecione os destinos (Ctrl para selecionar vários).", style="Muted.TLabel").pack(anchor="w", pady=(3, 8))
        self.tree = ttk.Treeview(dashboard, columns=("type",), show="tree headings", selectmode="extended", height=5)
        self.tree.heading("#0", text="Player")
        self.tree.heading("type", text="Método")
        self.tree.column("#0", width=220)
        self.tree.column("type", width=125)
        self.tree.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self.refresh_preview)
        self.plan = ttk.Label(dashboard, text="", wraplength=505, justify="left", foreground=GREEN)
        self.plan.pack(anchor="w", fill="x", pady=12)
        ttk.Label(dashboard, text="Avisos e recomendações", font=("TkDefaultFont", 13, "bold")).pack(anchor="w")
        self.warnings = self.text_area(dashboard, height=8)
        self.preview = self.text_area(preview)
        self.diag = self.text_area(diagnostics)
        self.status_label = tk.Label(self, textvariable=self.status, bg=BG, fg=ACCENT, anchor="w", padx=24, pady=12)
        self.status_label.pack(fill="x")
        self.set_busy(False)

    def text_area(self, parent, height=12):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, pady=(5, 0))
        text = tk.Text(frame, height=height, wrap="word", font=("TkFixedFont", 11), bg="#111722", fg=FG,
                       insertbackground=FG, relief="flat", padx=12, pady=12, state="disabled")
        bar = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=bar.set)
        text.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        return text

    @staticmethod
    def write(widget, content):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", content)
        widget.configure(state="disabled")

    def selected(self):
        return [self.system.players[int(i)] for i in self.tree.selection()]

    def base_profile(self):
        return generate(self.system, self.gpu.get().split(" · ")[0], self.audio.get(), self.fallback.get())

    def profile(self):
        return self.manual_page.profile(self.base_profile())

    def refresh_preview(self, _event=None):
        profile = self.profile()
        selected = self.selected()
        content = profile.config()
        if any(p.manual for p in selected):
            content += "\n# MPC-QT — exportação manual em Options > Tweaks:\n" + profile.tweaks()
        self.write(self.preview, content)
        self.plan.configure(text=f"Perfil: {profile.name}\nDestinos: " + (", ".join(p.name for p in selected) or "nenhum") +
                            ("\nOpções manuais marcadas: " + str(len(self.manual_page.selections)) if profile.manual else "\nSem shaders de upscale • HDR→SDR • cache controlado"))
        if not self.busy:
            self.apply_btn.configure(state="normal" if selected else "disabled")
            self.restore_btn.configure(state="normal" if any(not p.manual for p in selected) else "disabled")

    def set_busy(self, value):
        self.busy = value
        self.detect_btn.configure(state="disabled" if value else "normal")
        self.apply_btn.configure(state="disabled" if value or not self.selected() else "normal")
        self.restore_btn.configure(state="disabled" if value or not any(not p.manual for p in self.selected()) else "normal")
        if value: self.progress.start(12)
        else: self.progress.stop()

    def task(self, label, fn, callback):
        if self.busy: return
        self.status.set(label)
        self.set_busy(True)
        def worker():
            try: self.events.put((callback, fn(), None))
            except Exception as e: self.events.put((callback, None, str(e)))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            while True:
                cb, result, err = self.events.get_nowait()
                self.set_busy(False)
                if err:
                    self.status.set("Operação interrompida")
                    messagebox.showerror("Modo Filme", err)
                else:
                    cb(result)
        except queue.Empty:
            pass
        self.after(80, self.poll)

    def start_detect(self):
        def work():
            system = detect()
            catalog, confirmed = discover_options(system.players)
            return system, catalog, confirmed
        def ready(data):
            system, catalog, confirmed = data
            self.show_system(system)
            self.manual_page.update_catalog(catalog, confirmed)
        self.task("Inspecionando o sistema e as opções do MPV…", work, ready)

    def show_system(self, s):
        self.system = s
        values = [f"{g.vendor} · {g.name[:55]}" for g in s.gpus] or ["Genérica"]
        self.gpu_box.configure(values=values, width=28)
        self.gpu.set(values[0])
        self.summary.configure(text=f"{s.distro} · {s.package}\nCPU: {s.cpu}\nSessão: {s.session}  |  GPU: {len(s.gpus)} detectada(s)\nVA-API: {'confirmado' if s.vaapi else 'não confirmado'}  |  Vulkan: {'confirmado' if s.vulkan else 'não confirmado'}")
        self.tree.delete(*self.tree.get_children())
        for i, p in enumerate(s.players):
            self.tree.insert("", "end", iid=str(i), text=p.name, values=("Exportação manual" if p.manual else p.kind,))
        if s.players: self.tree.selection_set(*self.tree.get_children())
        self.write(self.warnings, "\n\n".join(s.warnings) or "Nenhum aviso.")
        self.write(self.diag, "\n\n".join(f"=== {k} ===\n{v}" for k, v in s.raw.items()))
        self.status.set(f"Diagnóstico concluído · {len(s.players)} player(s)")
        self.refresh_preview()

    def start_apply(self):
        targets, profile, perms = self.selected(), self.profile(), self.permissions.get()
        safe = generate(self.system, self.gpu.get().split(" · ")[0], self.audio.get(), True)
        if not targets: return
        if profile.manual and not profile.options:
            if not messagebox.askyesno("Configuração vazia", "Você removeu a base automática e não marcou opções. Gerar um arquivo vazio?"):
                return
        selections = dict(self.manual_page.selections)
        catalog = dict(self.manual_page.catalog)
        confirmed = self.manual_page.confirmed
        info = "\n".join(str(p.config) for p in targets)
        if profile.manual:
            info += "\n\nModo manual: as escolhas serão mantidas; não haverá fallback automático que as descarte."
        if profile.options.get("audio-spdif", ("", ""))[0]:
            info += "\n\nAVISO: bitstream pode ficar sem som se o equipamento não oferecer suporte ao codec."
        if perms:
            info += "\n\nSerá alterado o override Flatpak por aplicativo; a restauração de mpv.conf não desfaz permissões."
        if not messagebox.askyesno("Confirmar alterações", "Validar e aplicar nos destinos?\n\n" + info): return
        def work():
            messages = []
            for p in targets:
                try:
                    if not p.manual and p.name in confirmed:
                        missing = [name for name in selections if p.name not in catalog[name].targets]
                        if missing:
                            raise InstallError("Opções não disponíveis neste MPV: " + ", ".join(missing))
                    if p.manual:
                        if perms: ensure_flatpak(p)
                        atomic_write(p.config, profile.tweaks().encode())
                        messages.append(f"{p.name}: opções compatíveis exportadas para {p.config}. Cole em Options > Tweaks. Não aplicado ao player. Opções fora da lista compatível não foram exportadas.")
                    else:
                        try:
                            messages.append(apply(p, profile, perms))
                        except InstallError as exc:
                            # Retry only parser/test failures, never failed file writes or overrides.
                            if not profile.manual and str(exc).startswith("Teste do MPV falhou") and profile.options != safe.options:
                                messages.append(apply(p, safe, perms) + "\nPerfil conservador usado após falha do perfil inicial.")
                            else:
                                raise
                except Exception as exc:
                    messages.append(f"{p.name}: NÃO aplicado — {exc}")
            return "\n\n".join(messages)
        self.task("Validando e aplicando os perfis…", work, self.operation_result)

    def start_restore(self):
        targets = [p for p in self.selected() if not p.manual]
        if not targets or not messagebox.askyesno("Restaurar", "Restaurar a versão anterior dos destinos selecionados?"): return
        def work():
            notes = []
            for p in targets:
                try: notes.append(f"{p.name}: {restore(p)}")
                except Exception as exc: notes.append(f"{p.name}: {exc}")
            return "\n".join(notes)
        self.task("Restaurando backups…", work, self.operation_result)

    def operation_result(self, result):
        self.status.set("Operação concluída — confira os resultados por player")
        messagebox.showinfo("Resultado", result)

    def copy_config(self):
        profile = self.profile()
        selected = self.selected()
        text = profile.tweaks() if selected and all(p.manual for p in selected) else profile.config()
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status.set("Configuração copiada.")

def main():
    App().mainloop()
