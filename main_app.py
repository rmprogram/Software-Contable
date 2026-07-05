import customtkinter as ctk
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from modules.widgets import COLORS, cargar_tema_guardado
from modules.dashboard    import DashboardFrame
from modules.usuarios     import UsuariosFrame
from modules.clientes     import ClientesFrame
from modules.proveedores  import ProveedoresFrame
from modules.productos    import ProductosFrame
from modules.compras      import ComprasFrame
from modules.ventas       import VentasFrame
from modules.pos          import POSFrame
from modules.codigos_barras import CodigosBarrasFrame
from modules.inventario   import InventarioFrame
from modules.kardex       import KardexFrame
from modules.empleados    import EmpleadosFrame
from modules.nomina       import NominaFrame
from modules.contabilidad import ContabilidadFrame
from modules.reportes     import ReportesFrame
from modules.alertas      import AlertasFrame, check_alertas
from modules.configuracion import ConfiguracionFrame
from modules.apariencia   import AparienciaFrame
from modules.tarjetas     import TarjetasFrame
from modules.capital      import CapitalFrame

NAV = [
    # (key, icono + label, separador_antes, roles_permitidos o None=todos)
    ("dashboard",     "🏠  Inicio",              False, None),
    ("alertas",       "🔔  Alertas",             False, None),
    ("sep_com",       None,                       True,  None),
    ("clientes",      "🧑‍💼  Clientes",         False, None),
    ("proveedores",   "🏭  Proveedores",         False, None),
    ("productos",     "📦  Productos",           False, None),
    ("sep_trans",     None,                       True,  None),
    ("compras",       "🛒  Compras",             False, None),
    ("ventas",        "💰  Ventas",              False, None),
    ("pos",           "🛒  Punto de Venta",       False, None),
    ("codigos_barras","🏷️  Códigos de Barras",     False, None),
    ("tarjetas",      "💳  Tarjetas Digitales",    False, None),
    ("sep_inv",       None,                       True,  None),
    ("inventario",    "📊  Inventario",          False, None),
    ("kardex",        "📋  Kardex",              False, None),
    ("sep_cap",       None,                       True,  None),
    ("capital",       "🏦  Capital de la Empresa", False, None),
    ("sep_rrhh",      None,                       True,  None),
    ("empleados",     "👔  Empleados",            False, ["Administrador","Contador"]),
    ("nomina",        "🧾  Nómina",               False, ["Administrador","Contador"]),
    ("sep_cont",      None,                       True,  None),
    ("contabilidad",  "📚  Contabilidad",        False, ["Administrador","Contador"]),
    ("reportes",      "📈  Reportes",            False, ["Administrador","Contador"]),
    ("sep_cfg",       None,                       True,  None),
    ("usuarios",      "👥  Usuarios",            False, ["Administrador"]),
    ("configuracion", "⚙️  Configuración",       False, ["Administrador"]),
    ("apariencia",    "🎨  Apariencia",          False, None),
]

FRAMES = {
    "dashboard":    DashboardFrame,
    "alertas":      AlertasFrame,
    "clientes":     ClientesFrame,
    "proveedores":  ProveedoresFrame,
    "productos":    ProductosFrame,
    "compras":      ComprasFrame,
    "ventas":       VentasFrame,
    "pos":          POSFrame,
    "codigos_barras": CodigosBarrasFrame,
    "inventario":   InventarioFrame,
    "kardex":       KardexFrame,
    "empleados":    EmpleadosFrame,
    "nomina":       NominaFrame,
    "contabilidad": ContabilidadFrame,
    "reportes":     ReportesFrame,
    "usuarios":     UsuariosFrame,
    "configuracion":ConfiguracionFrame,
    "apariencia":   AparienciaFrame,
    "tarjetas":     TarjetasFrame,
    "capital":      CapitalFrame,
}

class MainApp:
    def __init__(self, usuario):
        self.usuario = usuario
        self.restart_requested = False

        cargar_tema_guardado()          # aplica el tema guardado (ajusta COLORS y modo claro/oscuro)
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root._main_app_ref = self   # permite que otras pantallas (p. ej. Apariencia) accedan a MainApp
        self.root.title(f"SisContab  —  {usuario['nombre']}  [{usuario['rol']}]")
        self._center()
        self.root.configure(fg_color=COLORS["bg_dark"])

        self.nav_buttons = {}
        self.current_frame = None
        self._build_ui()
        self._navigate("dashboard")

        # Mostrar alertas de stock al iniciar (tras 800ms)
        self.root.after(800, lambda: check_alertas(self.root))

    def _center(self):
        """Calcula un tamaño de ventana que se ajuste a la pantalla del
        usuario (para notebooks con pantallas pequeñas, p.ej. 1366x768),
        en vez de forzar siempre 1280x780."""
        self.root.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        # Deja un margen para la barra de tareas / dock del sistema operativo
        w = min(1280, int(sw * 0.94))
        h = min(780, int(sh * 0.88))
        # Tamaño mínimo también adaptado, para no exigir más que la pantalla real
        min_w = min(1000, w)
        min_h = min(600, h)
        self.root.minsize(min_w, min_h)
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _build_ui(self):
        # ── Sidebar ────────────────────────────────────────────
        self.sidebar = ctk.CTkFrame(self.root, width=230,
                                     fg_color=COLORS["sidebar"], corner_radius=0)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # Logo
        logo = ctk.CTkFrame(self.sidebar, fg_color=COLORS["sidebar_active"], corner_radius=0)
        logo.pack(fill="x")
        ctk.CTkLabel(logo, text="📊  SisContab",
                     font=ctk.CTkFont(size=18, weight="bold"),
                     text_color="#ffffff").pack(pady=(18,2), padx=15)
        ctk.CTkLabel(logo, text=f"👤  {self.usuario['nombre'][:20]}",
                     font=ctk.CTkFont(size=11),
                     text_color="#ffffff").pack(pady=(0,2))
        ctk.CTkLabel(logo, text=f"🔑  {self.usuario['rol']}",
                     font=ctk.CTkFont(size=10),
                     text_color="#e5e7eb").pack(pady=(0,14))
        ctk.CTkFrame(self.sidebar, height=1, fg_color=COLORS["border"]).pack(fill="x")

        # Nav scroll area
        nav_scroll = ctk.CTkScrollableFrame(self.sidebar, fg_color="transparent",
                                             scrollbar_button_color=COLORS["border"])
        nav_scroll.pack(fill="both", expand=True, pady=6)

        rol = self.usuario["rol"]
        for key, label, sep_before, roles in NAV:
            if roles and rol not in roles:
                continue
            if sep_before:
                ctk.CTkFrame(nav_scroll, height=1,
                             fg_color=COLORS["border"]).pack(fill="x", pady=4, padx=12)
                continue
            btn = ctk.CTkButton(
                nav_scroll, text=label, anchor="w",
                height=38, corner_radius=8,
                fg_color="transparent", hover_color=COLORS["sidebar_hover"],
                text_color=COLORS["text_secondary"],
                font=ctk.CTkFont(size=12),
                command=lambda k=key: self._navigate(k)
            )
            btn.pack(fill="x", padx=8, pady=2)
            self.nav_buttons[key] = btn

        # Logout
        ctk.CTkFrame(self.sidebar, height=1,
                     fg_color=COLORS["border"]).pack(fill="x", padx=12, pady=4)
        ctk.CTkButton(
            self.sidebar, text="🚪  Cerrar Sesión",
            anchor="w", height=36, corner_radius=8,
            fg_color="transparent", hover_color="#7f1d1d",
            text_color=COLORS["text_muted"],
            font=ctk.CTkFont(size=11),
            command=self._logout
        ).pack(fill="x", padx=8, pady=(0,12))

        # ── Content ────────────────────────────────────────────
        # CTkScrollableFrame en vez de CTkFrame: si el módulo cargado no
        # cabe completo en la pantalla, se puede bajar con la rueda del
        # mouse (o arrastrando la barra) para ver el resto del contenido.
        self.content = ctk.CTkFrame(self.root, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.content.pack(side="right", fill="both", expand=True)

    def _navigate(self, key):
        for w in self.content.winfo_children():
            w.destroy()

        for k, btn in self.nav_buttons.items():
            if k == key:
                btn.configure(fg_color=COLORS["sidebar_active"], text_color="#ffffff")
            else:
                btn.configure(fg_color="transparent", text_color=COLORS["text_secondary"])

        inner = ctk.CTkScrollableFrame(
            self.content, fg_color="transparent",
            scrollbar_button_color=COLORS["border"],
            scrollbar_button_hover_color=COLORS.get("sidebar_hover", COLORS["border"])
        )
        inner.pack(fill="both", expand=True, padx=24, pady=20)

        cls = FRAMES.get(key)
        if cls:
            self.current_frame = cls(inner, self.usuario)
            self.current_frame.pack(fill="both", expand=True)

    def _logout(self):
        self.root.destroy()

    def reiniciar_por_tema(self):
        """Llamado desde la pantalla de Apariencia luego de aplicar un tema
        nuevo: cierra la ventana actual y señala que hay que reconstruir
        la aplicación (con el mismo usuario, sin pedir login de nuevo)."""
        self.restart_requested = True
        self.root.destroy()

    def run(self):
        self.root.mainloop()
        return self.restart_requested
