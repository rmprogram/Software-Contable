import customtkinter as ctk
from tkinter import ttk
import tkinter as tk

# ══════════════════════════════════════════════════════════════════════════
# SISTEMA DE TEMAS / APARIENCIA
# ══════════════════════════════════════════════════════════════════════════
# Cada tema define una paleta completa. COLORS es SIEMPRE el mismo objeto
# dict (nunca se reasigna), por lo que todos los módulos que hicieron
# `from modules.widgets import COLORS` o `from modules.widgets import *`
# ven los cambios apenas se llama a aplicar_tema(), ya que están apuntando
# al mismo objeto en memoria — solo se mutan sus valores internos.
# ══════════════════════════════════════════════════════════════════════════

THEMES = {
    "oscuro_moderno": {
        "label": "🌙 Oscuro Moderno",
        "descripcion": "Fondo oscuro azulado, elegante y actual (tema original).",
        "modo": "dark",
        "colores": {
            "bg_dark": "#0f172a",
            "bg_card": "#1e293b",
            "bg_input": "#0f172a",
            "border": "#334155",
            "primary": "#2563eb",
            "primary_hover": "#1d4ed8",
            "success": "#16a34a",
            "success_hover": "#15803d",
            "danger": "#dc2626",
            "danger_hover": "#b91c1c",
            "warning": "#d97706",
            "text_primary": "#f1f5f9",
            "text_secondary": "#94a3b8",
            "text_muted": "#475569",
            "accent": "#60a5fa",
            "sidebar": "#0f172a",
            "sidebar_hover": "#1e293b",
            "sidebar_active": "#2563eb",
        },
    },
    "excel_oficina": {
        "label": "📗 Excel / Oficina",
        "descripcion": "Claro, blanco y verde, estilo hoja de cálculo de oficina.",
        "modo": "light",
        "colores": {
            "bg_dark": "#f3f2f1",
            "bg_card": "#ffffff",
            "bg_input": "#ffffff",
            "border": "#c8c6c4",
            "primary": "#217346",
            "primary_hover": "#185c37",
            "success": "#107c41",
            "success_hover": "#0b5c30",
            "danger": "#c43e1c",
            "danger_hover": "#a3341a",
            "warning": "#ca5010",
            "text_primary": "#201f1e",
            "text_secondary": "#484644",
            "text_muted": "#8a8886",
            "accent": "#217346",
            "sidebar": "#eaf3ec",
            "sidebar_hover": "#d9ece0",
            "sidebar_active": "#217346",
        },
    },
    "vivo_pastel": {
        "label": "🌸 Vivo / Pastel",
        "descripcion": "Claro, colorido y fresco, con acentos vivos en tonos pastel.",
        "modo": "light",
        "colores": {
            "bg_dark": "#fdf6f0",
            "bg_card": "#ffffff",
            "bg_input": "#fff9f5",
            "border": "#f2d9e8",
            "primary": "#8b5cf6",
            "primary_hover": "#7c3aed",
            "success": "#10b981",
            "success_hover": "#059669",
            "danger": "#f43f5e",
            "danger_hover": "#e11d48",
            "warning": "#f59e0b",
            "text_primary": "#3f3151",
            "text_secondary": "#7c6f8a",
            "text_muted": "#b3a7c4",
            "accent": "#ec4899",
            "sidebar": "#f3e8ff",
            "sidebar_hover": "#e9d5ff",
            "sidebar_active": "#a855f7",
        },
    },
}

TEMA_DEFAULT = "oscuro_moderno"

# COLORS empieza con el tema por defecto; nunca se reasigna, solo se muta.
COLORS = {}
COLORS.update(THEMES[TEMA_DEFAULT]["colores"])

_tema_actual = {"key": TEMA_DEFAULT}


def get_tema_actual():
    """Devuelve la clave del tema actualmente activo."""
    return _tema_actual["key"]


def es_tema_claro():
    """True si el tema activo es de modo claro."""
    return THEMES.get(_tema_actual["key"], THEMES[TEMA_DEFAULT])["modo"] == "light"


def aplicar_tema(theme_key, guardar=True):
    """Aplica un tema: actualiza COLORS in-place (mismo objeto en memoria,
    por lo que todos los módulos ven el cambio de inmediato) y ajusta el
    modo claro/oscuro de CustomTkinter. Opcionalmente persiste la elección
    en la configuración de la base de datos."""
    if theme_key not in THEMES:
        theme_key = TEMA_DEFAULT
    tema = THEMES[theme_key]

    COLORS.clear()
    COLORS.update(tema["colores"])
    ctk.set_appearance_mode(tema["modo"])
    _tema_actual["key"] = theme_key

    if guardar:
        try:
            from db.database import set_config
            set_config("tema_apariencia", theme_key)
        except Exception:
            pass


def cargar_tema_guardado():
    """Se debe llamar al inicio de la app (antes de crear cualquier ventana)
    para cargar el tema guardado por el usuario en conversaciones anteriores."""
    theme_key = TEMA_DEFAULT
    try:
        from db.database import get_config
        theme_key = get_config("tema_apariencia", TEMA_DEFAULT) or TEMA_DEFAULT
    except Exception:
        pass
    aplicar_tema(theme_key, guardar=False)

def styled_treeview(parent, columns, column_widths=None, height=15):
    """Crea un Treeview estilizado con scrollbar"""
    frame = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=8)

    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Custom.Treeview",
                    background=COLORS["bg_card"],
                    foreground=COLORS["text_primary"],
                    fieldbackground=COLORS["bg_card"],
                    bordercolor=COLORS["border"],
                    darkcolor=COLORS["bg_card"],
                    lightcolor=COLORS["bg_card"],
                    rowheight=32,
                    font=("Segoe UI", 11))
    style.configure("Custom.Treeview.Heading",
                    background=COLORS["bg_input"],
                    foreground=COLORS["accent"],
                    font=("Segoe UI", 11, "bold"),
                    relief="flat",
                    borderwidth=0)
    style.map("Custom.Treeview",
              background=[("selected", COLORS["primary"])],
              foreground=[("selected", "#ffffff")])
    style.map("Custom.Treeview.Heading",
              background=[("active", COLORS["border"])])

    tree = ttk.Treeview(frame, columns=columns, show="headings",
                        style="Custom.Treeview", height=height)

    scroll_y = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    scroll_x = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

    for col in columns:
        tree.heading(col, text=col)
        w = (column_widths or {}).get(col, 120)
        tree.column(col, width=w, anchor="center")

    scroll_y.pack(side="right", fill="y")
    scroll_x.pack(side="bottom", fill="x")
    tree.pack(fill="both", expand=True, padx=2, pady=2)

    return frame, tree

def section_label(parent, text):
    ctk.CTkLabel(parent, text=text,
                 font=ctk.CTkFont(size=18, weight="bold"),
                 text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0, 16))

def form_field(parent, label, row, col=0, placeholder="", width=220, show=None):
    """Campo de formulario con label"""
    ctk.CTkLabel(parent, text=label, font=ctk.CTkFont(size=12, weight="bold"),
                 text_color=COLORS["text_secondary"]).grid(row=row*2, column=col,
                 sticky="w", padx=8, pady=(8,2))
    kwargs = dict(width=width, height=36, corner_radius=6,
                  border_color=COLORS["border"], fg_color=COLORS["bg_input"],
                  placeholder_text=placeholder,
                  font=ctk.CTkFont(size=12))
    if show:
        kwargs["show"] = show
    entry = ctk.CTkEntry(parent, **kwargs)
    entry.grid(row=row*2+1, column=col, sticky="ew", padx=8, pady=(0,4))
    return entry

def action_button(parent, text, command, color="primary", width=130, icon=""):
    color_map = {
        "primary": (COLORS["primary"], COLORS["primary_hover"]),
        "success": (COLORS["success"], COLORS["success_hover"]),
        "danger": (COLORS["danger"], COLORS["danger_hover"]),
        "warning": (COLORS["warning"], "#b45309"),
    }
    fg, hover = color_map.get(color, (COLORS["primary"], COLORS["primary_hover"]))
    label = f"{icon} {text}".strip() if icon else text
    return ctk.CTkButton(parent, text=label, command=command,
                         width=width, height=36, corner_radius=6,
                         fg_color=fg, hover_color=hover,
                         font=ctk.CTkFont(size=12, weight="bold"))

def search_bar(parent, on_change, placeholder="🔍  Buscar..."):
    frame = ctk.CTkFrame(parent, fg_color="transparent")
    var = ctk.StringVar()
    var.trace_add("write", lambda *_: on_change(var.get()))
    entry = ctk.CTkEntry(frame, textvariable=var, placeholder_text=placeholder,
                         height=38, width=280, corner_radius=8,
                         border_color=COLORS["border"], fg_color=COLORS["bg_card"],
                         font=ctk.CTkFont(size=12))
    entry.pack(fill="x")
    return frame, entry

def confirm_dialog(title, message):
    import tkinter.messagebox as mb
    return mb.askyesno(title, message)

def info_dialog(title, message):
    import tkinter.messagebox as mb
    mb.showinfo(title, message)

def error_dialog(title, message):
    import tkinter.messagebox as mb
    mb.showerror(title, message)
