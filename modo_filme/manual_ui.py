"""Aba Manual: busca, categorias, escolhas explícitas e dicas por hover."""
import tkinter as tk
from tkinter import ttk, messagebox
from .manual import CATEGORIES, curated, check_value, merged_profile

class ManualPage(ttk.Frame):
    def __init__(self, parent, change, base_profile):
        super().__init__(parent, padding=12)
        self.change, self.base_profile = change, base_profile
        self.catalog = curated()
        self.confirmed = ()
        self.selections = {}
        self.use_base = tk.BooleanVar(value=True)
        self.search = tk.StringVar()
        self.category = tk.StringVar(value="Todas")
        self.only_selected = tk.BooleanVar(value=False)
        self.edit = tk.StringVar()
        self.count = tk.StringVar()
        self.detail = tk.StringVar(value="Selecione uma opção para ver detalhes e editar o valor.")
        self.hover_id = None
        self.hover_timer = None
        self.tip = None
        self.build()
        self.refresh()

    def build(self):
        ttk.Label(self, text="Configurações manuais", font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
        ttk.Label(self, text="Marque opções, ajuste os valores e clique em Aplicar agora.", style="Muted.TLabel", wraplength=540).pack(anchor="w", pady=(2, 8))
        filters = ttk.Frame(self)
        filters.pack(fill="x")
        ttk.Label(filters, text="Buscar").pack(side="left")
        entry = ttk.Entry(filters, textvariable=self.search)
        entry.pack(side="left", fill="x", expand=True, padx=(6, 10))
        categories = ttk.Combobox(filters, textvariable=self.category, values=("Todas", *CATEGORIES), state="readonly", width=19)
        categories.pack(side="right")
        self.search.trace_add("write", lambda *_: self.refresh())
        categories.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        choices = ttk.Frame(self)
        choices.pack(fill="x", pady=(7, 4))
        ttk.Checkbutton(choices, text="Usar perfil automático como base", variable=self.use_base, command=self.change).pack(side="left")
        ttk.Checkbutton(choices, text="Só marcadas", variable=self.only_selected, command=self.refresh).pack(side="right")
        ttk.Label(self, textvariable=self.count, style="Muted.TLabel", wraplength=540).pack(anchor="w", pady=(0, 5))
        table = ttk.Frame(self)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("checked", "value", "available"), selectmode="browse", height=9)
        self.tree.heading("#0", text="Categoria / opção MPV")
        self.tree.heading("checked", text="Ativa")
        self.tree.heading("value", text="Valor")
        self.tree.heading("available", text="Suporte")
        self.tree.column("#0", width=230, minwidth=160)
        self.tree.column("checked", width=54, minwidth=45, stretch=False, anchor="center")
        self.tree.column("value", width=110, minwidth=70)
        self.tree.column("available", width=95, minwidth=72, stretch=False)
        self.tree.tag_configure("active", foreground="#8fe0b4")
        self.tree.tag_configure("readonly", foreground="#aab8cf")
        bar = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        bar.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.show_detail)
        self.tree.bind("<ButtonRelease-1>", self.click_checkbox)
        self.tree.bind("<space>", self.toggle_keyboard)
        self.tree.bind("<Motion>", self.hover)
        self.tree.bind("<Leave>", self.hide_tip)
        self.tree.bind("<MouseWheel>", self.hide_tip)
        self.tree.bind("<Button-4>", self.hide_tip)
        self.tree.bind("<Button-5>", self.hide_tip)
        ttk.Label(self, textvariable=self.detail, wraplength=540, justify="left").pack(anchor="w", fill="x", pady=(8, 4))
        editor = ttk.Frame(self)
        editor.pack(fill="x")
        ttk.Label(editor, text="Valor").pack(side="left")
        self.combo = ttk.Combobox(editor, textvariable=self.edit, width=15)
        self.combo.pack(side="left", fill="x", expand=True, padx=6)
        self.set_button = ttk.Button(editor, text="Marcar / atualizar", command=self.save_value)
        self.set_button.pack(side="left")
        self.remove_button = ttk.Button(editor, text="Desmarcar", command=self.remove_value)
        self.remove_button.pack(side="left", padx=(5, 0))
        ttk.Button(self, text="Limpar escolhas manuais", command=self.clear).pack(anchor="e", pady=(5, 0))

    def update_catalog(self, data, confirmed):
        self.catalog, self.confirmed = data, confirmed
        removed = [name for name in self.selections if name not in data or not data[name].editable]
        for name in removed: del self.selections[name]
        self.refresh()
        if removed: messagebox.showwarning("Opções removidas", "Não disponíveis após o novo diagnóstico: " + ", ".join(removed))
        self.change()

    def profile(self, base):
        if self.use_base.get() and not self.selections: return base
        return merged_profile(base, self.selections, self.catalog, self.use_base.get())

    def selected_name(self):
        sel = self.tree.selection()
        return sel[0] if sel and sel[0] in self.catalog else None

    def refresh(self):
        self.hide_tip()
        if not hasattr(self, "tree"): return
        old = self.selected_name()
        self.tree.delete(*self.tree.get_children())
        query = self.search.get().casefold().strip()
        groups = {}
        for opt in sorted(self.catalog.values(), key=lambda o: o.name):
            if self.only_selected.get() and opt.name not in self.selections: continue
            if self.category.get() not in ("Todas", opt.category): continue
            if query and query not in f"{opt.name} {opt.summary} {opt.category}".casefold(): continue
            groups.setdefault(opt.category, []).append(opt)
        for group in CATEGORIES:
            if group not in groups: continue
            gid = "category:" + group
            self.tree.insert("", "end", iid=gid, text=f"{group} ({len(groups[group])})", open=True)
            for opt in groups[group]:
                active = opt.name in self.selections
                avail = "Sim" if opt.targets else "A confirmar" if not self.confirmed else "Não"
                if not opt.editable: avail = "Informação"
                self.tree.insert(gid, "end", iid=opt.name, text=opt.name,
                                 values=("☑" if active else "☐" if opt.editable else "—",
                                         self.selections.get(opt.name, ""), avail),
                                 tags=("active" if active else "readonly" if not opt.editable else "",))
        count = sum(len(v) for v in groups.values())
        self.count.set(f"{count} visíveis • {len(self.selections)} marcadas • " +
                       (f"{len(self.confirmed)} MPV consultado(s)" if self.confirmed else "catálogo offline (disponibilidade a confirmar)"))
        if old and self.tree.exists(old):
            self.tree.selection_set(old)
            self.tree.see(old)
        self.show_detail()

    def proposed(self, opt):
        base = self.base_profile()
        if opt.name in self.selections: return self.selections[opt.name]
        if opt.name in base.options: return base.options[opt.name][0]
        if opt.default and opt.default not in ("(none)", "none", "(null)"): return opt.default
        if opt.choices: return "yes" if "yes" in opt.choices else opt.choices[0]
        return ""

    def show_detail(self, _event=None):
        name = self.selected_name()
        if not name:
            self.detail.set("Selecione uma opção para ver detalhes e editar o valor.")
            self.combo.configure(state="disabled")
            self.set_button.configure(state="disabled")
            self.remove_button.configure(state="disabled")
            return
        opt = self.catalog[name]
        extra = " • " + ", ".join(opt.targets) if opt.targets else ""
        locked = "\nSomente informação: indisponível ou não revisada para aplicação." if not opt.editable else ""
        self.detail.set(opt.summary + extra + locked)
        self.combo.configure(values=opt.choices, state="normal" if opt.editable else "disabled")
        self.edit.set(self.proposed(opt))
        self.set_button.configure(state="normal" if opt.editable else "disabled")
        self.remove_button.configure(state="normal" if name in self.selections else "disabled")

    def save_value(self):
        name = self.selected_name()
        if not name: return
        try:
            self.selections[name] = check_value(self.catalog[name], self.edit.get())
        except ValueError as exc:
            messagebox.showwarning("Valor de opção", str(exc))
            return
        self.refresh()
        self.change()

    def remove_value(self):
        name = self.selected_name()
        if name:
            self.selections.pop(name, None)
            self.refresh()
            self.change()

    def click_checkbox(self, event):
        item = self.tree.identify_row(event.y)
        if item not in self.catalog or self.tree.identify_column(event.x) != "#1": return
        self.tree.selection_set(item)
        self.show_detail()
        self.toggle_keyboard()

    def toggle_keyboard(self, _event=None):
        name = self.selected_name()
        if not name: return "break"
        if name in self.selections: self.remove_value()
        elif self.catalog[name].editable:
            if self.edit.get() or name == "audio-spdif":
                self.save_value()
            else:
                self.combo.focus_set()
                self.detail.set(self.catalog[name].summary + " Digite um valor e clique em Marcar / atualizar.")
        return "break"

    def clear(self):
        if self.selections and messagebox.askyesno("Limpar escolhas", "Remover todas as escolhas manuais da prévia?"):
            self.selections.clear()
            self.refresh()
            self.change()

    def hide_tip(self, _event=None):
        if self.hover_timer:
            self.after_cancel(self.hover_timer)
            self.hover_timer = None
        if self.tip:
            self.tip.destroy()
            self.tip = None
        self.hover_id = None

    def hover(self, event):
        item = self.tree.identify_row(event.y)
        if item == self.hover_id: return
        self.hide_tip()
        if item not in self.catalog: return
        self.hover_id = item
        self.hover_timer = self.after(420, lambda: self.show_tip(item, event.x_root, event.y_root))

    def show_tip(self, item, x, y):
        self.hover_timer = None
        if self.hover_id != item: return
        opt = self.catalog[item]
        info = f"{opt.name}\n{opt.summary}"
        if opt.metadata: info += "\nTipo / valores: " + opt.metadata[:240]
        if opt.targets: info += "\nDetectado em: " + ", ".join(opt.targets)
        if not opt.editable: info += "\nSomente informação."
        tip = self.tip = tk.Toplevel(self)
        tip.wm_overrideredirect(True)
        tk.Label(tip, text=info, justify="left", wraplength=370, bg="#263248", fg="#e9eff9",
                 font=("TkDefaultFont", 10), relief="solid", borderwidth=1, padx=11, pady=8).pack()
        tip.update_idletasks()
        x = min(x + 16, tip.winfo_screenwidth() - tip.winfo_reqwidth() - 6)
        y = min(y + 20, tip.winfo_screenheight() - tip.winfo_reqheight() - 6)
        tip.wm_geometry(f"+{max(0,x)}+{max(0,y)}")
