import customtkinter as ctk
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from modules.widgets import COLORS, THEMES, get_tema_actual, aplicar_tema, info_dialog


class AparienciaFrame(ctk.CTkFrame):
    """Pantalla para elegir la apariencia/diseño visual del sistema.

    Muestra una tarjeta por cada tema disponible con una pequeña vista
    previa de su paleta de colores. Al aplicar un tema se guarda en la
    configuración y se reinicia la ventana principal para que el cambio
    se refleje en toda la aplicación.
    """

    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._seleccionado = get_tema_actual()
        self._tarjetas = {}
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="🎨  Apariencia del Sistema",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0, 4))
        ctk.CTkLabel(self,
                     text="Elige el diseño visual con el que quieres trabajar. "
                          "El cambio se aplicará a todo el sistema.",
                     font=ctk.CTkFont(size=12),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", pady=(0, 18))

        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.pack(fill="both", expand=True)

        cards_wrap = ctk.CTkFrame(scroll, fg_color="transparent")
        cards_wrap.pack(fill="x")
        cards_wrap.grid_columnconfigure((0, 1, 2), weight=1, uniform="tema")

        for i, (key, tema) in enumerate(THEMES.items()):
            self._tarjeta_tema(cards_wrap, key, tema).grid(
                row=0, column=i, padx=10, pady=4, sticky="nsew")

        # Barra de acción
        barra = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=12)
        barra.pack(fill="x", pady=(20, 0))
        ctk.CTkLabel(barra,
                     text="ℹ️  Al aplicar un nuevo tema, la ventana se reiniciará "
                          "automáticamente. No se cerrará tu sesión.",
                     font=ctk.CTkFont(size=11),
                     text_color=COLORS["text_muted"],
                     anchor="w").pack(side="left", padx=18, pady=14)
        self.btn_aplicar = ctk.CTkButton(
            barra, text="✅  Aplicar tema seleccionado",
            command=self._aplicar, height=42, corner_radius=8,
            fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
            font=ctk.CTkFont(size=13, weight="bold"))
        self.btn_aplicar.pack(side="right", padx=18, pady=12)

        self._actualizar_seleccion_visual()

    # ── Tarjeta de un tema ──────────────────────────────────────────────
    def _tarjeta_tema(self, parent, key, tema):
        c = tema["colores"]
        es_actual = (key == get_tema_actual())

        card = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=14,
                             border_width=2, border_color=COLORS["border"])

        # Vista previa en miniatura de la paleta del tema
        preview = ctk.CTkFrame(card, fg_color=c["bg_dark"], corner_radius=10,
                                height=110)
        preview.pack(fill="x", padx=14, pady=(14, 10))
        preview.pack_propagate(False)

        mini_sidebar = ctk.CTkFrame(preview, fg_color=c["sidebar"],
                                     width=34, corner_radius=6)
        mini_sidebar.pack(side="left", fill="y", padx=(8, 6), pady=8)
        ctk.CTkFrame(mini_sidebar, fg_color=c["sidebar_active"],
                     height=8, corner_radius=3).pack(fill="x", padx=4, pady=(8, 3))
        ctk.CTkFrame(mini_sidebar, fg_color=c["sidebar_hover"],
                     height=8, corner_radius=3).pack(fill="x", padx=4, pady=3)

        mini_content = ctk.CTkFrame(preview, fg_color=c["bg_card"], corner_radius=6)
        mini_content.pack(side="left", fill="both", expand=True, padx=(0, 8), pady=8)
        swatch_row = ctk.CTkFrame(mini_content, fg_color="transparent")
        swatch_row.pack(pady=(10, 4))
        for color_key in ("primary", "success", "danger", "warning", "accent"):
            ctk.CTkFrame(swatch_row, fg_color=c[color_key], width=16, height=16,
                         corner_radius=4).pack(side="left", padx=2)
        ctk.CTkLabel(mini_content, text="Aa", font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=c["text_primary"]).pack()

        # Etiqueta y descripción
        ctk.CTkLabel(card, text=tema["label"], font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", padx=16)
        ctk.CTkLabel(card, text=tema["descripcion"], font=ctk.CTkFont(size=11),
                     text_color=COLORS["text_secondary"], anchor="w",
                     wraplength=230, justify="left").pack(anchor="w", padx=16, pady=(2, 4))

        estado_lbl = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=11, weight="bold"))
        estado_lbl.pack(anchor="w", padx=16, pady=(0, 8))

        btn = ctk.CTkButton(card, text="Seleccionar", height=34, corner_radius=8,
                             command=lambda k=key: self._seleccionar(k))
        btn.pack(fill="x", padx=16, pady=(0, 16))

        self._tarjetas[key] = {"card": card, "btn": btn, "estado": estado_lbl}
        return card

    # ── Interacción ───────────────────────────────────────────────────
    def _seleccionar(self, key):
        self._seleccionado = key
        self._actualizar_seleccion_visual()

    def _actualizar_seleccion_visual(self):
        for key, w in self._tarjetas.items():
            es_sel = (key == self._seleccionado)
            es_actual = (key == get_tema_actual())
            w["card"].configure(
                border_color=COLORS["primary"] if es_sel else COLORS["border"],
                border_width=3 if es_sel else 2)
            if es_sel:
                w["btn"].configure(text="✔  Seleccionado",
                                    fg_color=COLORS["success"],
                                    hover_color=COLORS["success_hover"])
            else:
                w["btn"].configure(text="Seleccionar",
                                    fg_color=COLORS["primary"],
                                    hover_color=COLORS["primary_hover"])
            if es_actual:
                w["estado"].configure(text="● Tema actual", text_color=COLORS["success"])
            else:
                w["estado"].configure(text="")

    def _aplicar(self):
        if self._seleccionado == get_tema_actual():
            info_dialog("Apariencia", "Este ya es el tema actual.")
            return
        aplicar_tema(self._seleccionado)
        # Reiniciar la ventana principal para que el nuevo tema se aplique
        # en todos los módulos. Se busca la instancia de MainApp desde la
        # raíz de Tk (guardada como atributo _main_app_ref).
        app_ref = getattr(self.winfo_toplevel(), "_main_app_ref", None)
        if app_ref is not None:
            app_ref.reiniciar_por_tema()
        else:
            info_dialog("Apariencia",
                        "Tema aplicado. Reinicia SisContab para verlo reflejado.")
