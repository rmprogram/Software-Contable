import customtkinter as ctk
from tkinter import messagebox
import tkinter as tk
from tkinter import ttk
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import (get_connection, siguiente_numero, get_config, set_config,
                          registrar_movimiento_capital, cobrar_con_tarjeta, buscar_tarjeta)
from modules.widgets import COLORS, styled_treeview, action_button
from modules.scanner_server import get_scanner_server

IVA_RATE = 0.15


class POSFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self.detalles       = []
        self._hid_autofocus = get_config("scanner_hid_autofocus", "0") == "1"
        self._build()
        self._cargar_clientes()
        self._actualizar_totales()
        self.after(200, lambda: self._entry_codigo.focus_set())

        # ── Conectar servidor WiFi si estaba activo ──
        srv = get_scanner_server()
        srv.set_callback(self._on_scan_wifi)
        if get_config("scanner_wifi_auto", "0") == "1" and not srv.activo:
            puerto = int(get_config("scanner_puerto", "8765"))
            srv.start(puerto=puerto)
        self._actualizar_indicador()

        # Limpieza al cerrar
        self.bind("<Destroy>", self._on_destroy)

    # ─────────────────────────────────────────────────────────────────────────
    # Construcción UI
    # ─────────────────────────────────────────────────────────────────────────
    def _build(self):
        # ── FILA 1: título + botón config + indicador ──
        fila_top = ctk.CTkFrame(self, fg_color="transparent")
        fila_top.pack(fill="x", pady=(0, 6))

        ctk.CTkLabel(
            fila_top, text="🛒  Punto de Venta",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=COLORS["text_primary"]
        ).pack(side="left")

        # Indicador de estado del scanner
        self._lbl_bt = ctk.CTkLabel(
            fila_top, text="● HID listo",
            font=ctk.CTkFont(size=11),
            text_color="#22c55e"
        )
        self._lbl_bt.pack(side="right", padx=(0, 8))

        # Botón configurar scanner
        ctk.CTkButton(
            fila_top, text="⚙️ Scanner",
            width=110, height=28,
            fg_color=COLORS.get("bg_card", "#2d2d2d"),
            hover_color=COLORS.get("sidebar_hover", "#3d3d3d"),
            border_color=COLORS.get("border", "#555"),
            border_width=1,
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_secondary"],
            command=self._config_scanner
        ).pack(side="right", padx=(0, 6))

        # ── FILA 2: barra de escaneo ──
        fila_scan = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=8)
        fila_scan.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(
            fila_scan, text="Código / Nombre:",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLORS["text_secondary"]
        ).pack(side="left", padx=(12, 6), pady=8)

        self._entry_codigo = ctk.CTkEntry(
            fila_scan,
            placeholder_text="Escanear con pistola BT / USB o desde celular…",
            height=34, fg_color=COLORS["bg_input"],
            border_color=COLORS["accent"], border_width=2,
            font=ctk.CTkFont(size=12)
        )
        self._entry_codigo.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=8)
        self._entry_codigo.bind("<Return>", self._on_enter_codigo)
        self._entry_codigo.bind("<FocusOut>", self._on_focus_out)

        ctk.CTkButton(
            fila_scan, text="➕ Agregar", width=110, height=34,
            fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
            font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_enter_codigo
        ).pack(side="left", padx=(0, 12), pady=8)

        # ── FILA 3: cuerpo principal ──
        self._paned = tk.PanedWindow(
            self, orient=tk.HORIZONTAL,
            bg=COLORS["bg_dark"], sashwidth=4,
            sashrelief="flat", bd=0
        )
        self._paned.pack(fill="both", expand=True)

        self._build_panel_carrito()
        self._build_panel_cobro()

    # ── Panel izquierdo: carrito ──────────────────────────────────────────────
    def _build_panel_carrito(self):
        frame = ctk.CTkFrame(self._paned, fg_color=COLORS["bg_card"], corner_radius=10)
        self._paned.add(frame, minsize=480, stretch="always")

        ctk.CTkLabel(
            frame, text="Carrito de compra",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=COLORS["text_secondary"]
        ).pack(anchor="w", padx=12, pady=(10, 4))

        cols   = ["#", "Código", "Producto", "Cant.", "P.Unit", "Desc.%", "Subtotal"]
        widths = {"#": 30, "Código": 90, "Producto": 200,
                  "Cant.": 55, "P.Unit": 80, "Desc.%": 60, "Subtotal": 90}
        tf, self.tree = styled_treeview(frame, cols, widths, height=14)
        tf.pack(fill="both", expand=True, padx=8, pady=(0, 6))
        self.tree.bind("<Delete>",   self._eliminar_item)
        self.tree.bind("<Double-1>", self._editar_item)

        fila_btn = ctk.CTkFrame(frame, fg_color="transparent")
        fila_btn.pack(fill="x", padx=8, pady=(0, 10))

        action_button(fila_btn, "Eliminar",    self._eliminar_item,
                      "danger",   icon="🗑️",  width=120).pack(side="left", padx=(0, 6))
        action_button(fila_btn, "Editar cant.", self._editar_item,
                      "warning",  icon="✏️",   width=130).pack(side="left")
        action_button(fila_btn, "Vaciar",       self._vaciar,
                      "danger",   icon="🔄",   width=100).pack(side="right")

    # ── Panel derecho: cobro ──────────────────────────────────────────────────
    def _build_panel_cobro(self):
        frame = ctk.CTkFrame(self._paned, fg_color=COLORS["bg_card"], corner_radius=10)
        self._paned.add(frame, minsize=280, stretch="never")

        def lbl(text):
            ctk.CTkLabel(
                frame, text=text,
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=COLORS["text_secondary"]
            ).pack(anchor="w", padx=14, pady=(8, 1))

        ctk.CTkLabel(
            frame, text="💳  Cobro",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=COLORS["accent"]
        ).pack(anchor="w", padx=14, pady=(12, 4))

        ctk.CTkFrame(frame, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=14)

        lbl("Cliente")
        self._var_cliente = ctk.StringVar(value="Consumidor Final")
        self._opt_cliente = ctk.CTkOptionMenu(
            frame, variable=self._var_cliente,
            values=["Consumidor Final"],
            height=30, fg_color=COLORS["bg_input"]
        )
        self._opt_cliente.pack(padx=14, fill="x")

        lbl("N° Factura")
        self._e_factura = ctk.CTkEntry(
            frame, height=30,
            fg_color=COLORS["bg_input"], border_color=COLORS["border"]
        )
        self._e_factura.insert(0, siguiente_numero("ventas", "numero_factura", "POS-"))
        self._e_factura.pack(padx=14, fill="x")

        lbl("Descuento global %")
        self._e_descuento = ctk.CTkEntry(
            frame, height=30,
            fg_color=COLORS["bg_input"], border_color=COLORS["border"]
        )
        self._e_descuento.insert(0, "0")
        self._e_descuento.pack(padx=14, fill="x")
        self._e_descuento.bind("<KeyRelease>", lambda _: self._actualizar_totales())

        lbl("Forma de pago")
        self._var_pago = ctk.StringVar(value="Efectivo")
        ctk.CTkOptionMenu(
            frame, variable=self._var_pago,
            values=["Efectivo", "Tarjeta Digital 💳", "Transferencia", "Crédito"],
            height=30, fg_color=COLORS["bg_input"],
            command=lambda _: self._on_pago_change()
        ).pack(padx=14, fill="x")

        # ── Bloque Efectivo ──
        self._frame_efectivo = ctk.CTkFrame(frame, fg_color="transparent")
        lbl_efectivo = ctk.CTkLabel(
            self._frame_efectivo, text="Efectivo recibido $",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLORS["text_secondary"]
        )
        lbl_efectivo.pack(anchor="w", pady=(8, 1))
        self._e_efectivo = ctk.CTkEntry(
            self._frame_efectivo, height=30,
            fg_color=COLORS["bg_input"], border_color=COLORS["border"],
            placeholder_text="0.00"
        )
        self._e_efectivo.pack(fill="x")
        self._e_efectivo.bind("<KeyRelease>", lambda _: self._actualizar_totales())
        self._frame_efectivo.pack(padx=14, fill="x")

        # ── Bloque Tarjeta Digital ──
        self._frame_tarjeta = ctk.CTkFrame(frame, fg_color="transparent")
        ctk.CTkLabel(
            self._frame_tarjeta, text="N° de Tarjeta Digital",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLORS["text_secondary"]
        ).pack(anchor="w", pady=(8, 1))
        self._e_tarjeta = ctk.CTkEntry(
            self._frame_tarjeta, height=30,
            fg_color=COLORS["bg_input"], border_color=COLORS["accent"], border_width=2,
            placeholder_text="Escanee o escriba el número de tarjeta"
        )
        self._e_tarjeta.pack(fill="x")
        self._e_tarjeta.bind("<KeyRelease>", lambda _: self._verificar_tarjeta())
        self._lbl_tarjeta_info = ctk.CTkLabel(
            self._frame_tarjeta, text="",
            font=ctk.CTkFont(size=10), text_color=COLORS["text_muted"], anchor="w"
        )
        self._lbl_tarjeta_info.pack(fill="x", pady=(2, 0))
        # (no se empaqueta todavía; se muestra solo si se elige esta forma de pago)

        ctk.CTkFrame(frame, height=1, fg_color=COLORS["border"]).pack(
            fill="x", padx=14, pady=10)

        # Totales
        tot = ctk.CTkFrame(frame, fg_color="transparent")
        tot.pack(fill="x", padx=14)
        tot.columnconfigure(1, weight=1)

        self._vars_tot = {}

        def fila_total(label, key, color=COLORS["text_secondary"], size=12, bold=False):
            f = ctk.CTkFont(size=size, weight="bold" if bold else "normal")
            ctk.CTkLabel(tot, text=label, font=f, text_color=color).grid(
                row=fila_total.n, column=0, sticky="w", pady=2)
            var = ctk.StringVar(value="$0.00")
            ctk.CTkLabel(tot, textvariable=var, font=f,
                         text_color=color, anchor="e").grid(
                row=fila_total.n, column=1, sticky="e")
            self._vars_tot[key] = var
            fila_total.n += 1
        fila_total.n = 0

        fila_total("Subtotal:",  "sub")
        fila_total("Descuento:", "desc", "#f59e0b")
        fila_total(f"IVA {int(IVA_RATE*100)}%:", "iva")
        fila_total("TOTAL:",     "total", COLORS["accent"], 16, True)
        fila_total("Cambio:",    "cambio", "#4ade80")

        ctk.CTkFrame(frame, height=1, fg_color=COLORS["border"]).pack(
            fill="x", padx=14, pady=10)

        ctk.CTkButton(
            frame, text="💰  COBRAR", height=50,
            fg_color=COLORS["success"], hover_color=COLORS["success_hover"],
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._cobrar
        ).pack(padx=14, fill="x", pady=(0, 6))

        ctk.CTkButton(
            frame, text="📋  Historial POS", height=30,
            fg_color="transparent", border_color=COLORS["border"],
            border_width=1, hover_color=COLORS["sidebar_hover"],
            font=ctk.CTkFont(size=10), text_color=COLORS["text_secondary"],
            command=self._ver_historial
        ).pack(padx=14, fill="x", pady=(0, 14))

    # ─────────────────────────────────────────────────────────────────────────
    # Scanner — configuración
    # ─────────────────────────────────────────────────────────────────────────
    def _config_scanner(self):
        """Abre el diálogo de configuración del scanner."""
        win = ctk.CTkToplevel(self)
        win.title("Configuración de Scanner")
        win.geometry("500x520")
        win.resizable(False, False)
        win.configure(fg_color=COLORS["bg_dark"])
        win.grab_set()

        ctk.CTkLabel(
            win, text="⚙️  Configuración de Scanner",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=COLORS["accent"]
        ).pack(pady=(16, 6), padx=20, anchor="w")

        tab = ctk.CTkTabview(
            win, fg_color=COLORS["bg_card"],
            segmented_button_fg_color=COLORS["bg_dark"],
            segmented_button_selected_color=COLORS["primary"]
        )
        tab.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        tab.add("🔌  Pistola BT / USB")
        tab.add("📱  Celular WiFi")

        self._build_tab_hid(tab.tab("🔌  Pistola BT / USB"))
        self._build_tab_wifi(tab.tab("📱  Celular WiFi"), win)

    # ── Tab 1: Pistola HID ────────────────────────────────────────────────────
    def _build_tab_hid(self, parent):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.pack(fill="both", expand=True, padx=16, pady=12)

        info = (
            "✅  Las pistolas de código de barras Bluetooth y USB funcionan\n"
            "    automáticamente sin ninguna configuración adicional.\n\n"
            "    Al escanear, el código aparece en el campo de búsqueda\n"
            "    y se agrega al carrito de forma instantánea.\n\n"
            "📌  Cómo conectar:\n"
            "    • USB: enchufar y listo (Plug & Play)\n"
            "    • Bluetooth: emparejar en Windows → Configuración\n"
            "      → Bluetooth y dispositivos → Agregar dispositivo\n\n"
            "⚠️  Si la pistola escribe en otro campo, habilite el\n"
            "    auto-foco para mantener el cursor en el campo código."
        )
        ctk.CTkLabel(
            f, text=info,
            font=ctk.CTkFont(size=12),
            text_color=COLORS["text_secondary"],
            justify="left", anchor="w"
        ).pack(fill="x", pady=(0, 16))

        ctk.CTkFrame(f, height=1, fg_color=COLORS["border"]).pack(fill="x", pady=(0, 14))

        # Toggle auto-foco
        self._af_var = ctk.BooleanVar(value=self._hid_autofocus)
        row = ctk.CTkFrame(f, fg_color=COLORS["bg_card"], corner_radius=8)
        row.pack(fill="x", pady=4)
        ctk.CTkLabel(
            row,
            text="🎯  Auto-foco en campo código\n"
                 "       (mantiene el cursor listo para la pistola)",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_secondary"],
            justify="left"
        ).pack(side="left", padx=12, pady=10)
        ctk.CTkSwitch(
            row, text="", variable=self._af_var,
            command=self._guardar_hid_config,
            width=46
        ).pack(side="right", padx=12)

        # Info estado
        self._hid_status = ctk.CTkLabel(
            f,
            text="● Pistola HID: activa y lista" if True else "",
            font=ctk.CTkFont(size=11),
            text_color="#22c55e"
        )
        self._hid_status.pack(pady=(12, 0))

    def _guardar_hid_config(self):
        self._hid_autofocus = self._af_var.get()
        set_config("scanner_hid_autofocus", "1" if self._hid_autofocus else "0")

    # ── Tab 2: Celular WiFi ───────────────────────────────────────────────────
    def _build_tab_wifi(self, parent, win):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.pack(fill="both", expand=True, padx=16, pady=12)

        # Puerto
        row_p = ctk.CTkFrame(f, fg_color=COLORS["bg_card"], corner_radius=8)
        row_p.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(
            row_p, text="Puerto:",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=COLORS["text_secondary"]
        ).pack(side="left", padx=(12, 6), pady=10)
        self._e_puerto = ctk.CTkEntry(
            row_p, width=90, height=30,
            fg_color=COLORS["bg_input"], border_color=COLORS["border"]
        )
        self._e_puerto.insert(0, get_config("scanner_puerto", "8765"))
        self._e_puerto.pack(side="left", pady=10)

        # Auto-iniciar
        self._wifi_auto_var = ctk.BooleanVar(
            value=get_config("scanner_wifi_auto", "0") == "1")
        ctk.CTkLabel(
            row_p, text="Auto-iniciar al abrir POS:",
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_secondary"]
        ).pack(side="left", padx=(20, 4), pady=10)
        ctk.CTkSwitch(
            row_p, text="", variable=self._wifi_auto_var,
            command=self._guardar_wifi_auto, width=46
        ).pack(side="left", padx=4, pady=10)

        # Indicador URL
        url_frame = ctk.CTkFrame(f, fg_color=COLORS["bg_card"], corner_radius=10)
        url_frame.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(
            url_frame,
            text="📡  Dirección para abrir en el celular:",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=COLORS["text_secondary"]
        ).pack(anchor="w", padx=12, pady=(10, 2))

        self._lbl_url = ctk.CTkLabel(
            url_frame,
            text="(servidor detenido)",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=COLORS.get("text_muted", "#888")
        )
        self._lbl_url.pack(padx=12, pady=(0, 4))

        self._lbl_instruccion = ctk.CTkLabel(
            url_frame,
            text="Inicie el servidor y abra esta URL en el navegador del celular\n"
                 "(ambos deben estar en la misma red WiFi)",
            font=ctk.CTkFont(size=10),
            text_color=COLORS.get("text_muted", "#888"),
            justify="center"
        )
        self._lbl_instruccion.pack(padx=12, pady=(0, 4))

        ctk.CTkLabel(
            url_frame,
            text="⚠️ El celular mostrará un aviso de \"conexión no privada\" la\n"
                 "primera vez: toque Avanzado → Continuar. Es necesario para que\n"
                 "el navegador permita usar la cámara.",
            font=ctk.CTkFont(size=9),
            text_color="#f59e0b",
            justify="center"
        ).pack(padx=12, pady=(0, 10))

        # Status
        self._lbl_wifi_st = ctk.CTkLabel(
            f, text="⏹  Servidor WiFi detenido",
            font=ctk.CTkFont(size=12),
            text_color="#f59e0b"
        )
        self._lbl_wifi_st.pack(pady=(0, 8))

        # Botones iniciar / detener
        btn_row = ctk.CTkFrame(f, fg_color="transparent")
        btn_row.pack(fill="x", pady=4)

        self._btn_srv_start = ctk.CTkButton(
            btn_row, text="▶  Iniciar Servidor WiFi",
            height=38,
            fg_color=COLORS["success"], hover_color=COLORS.get("success_hover", "#16a34a"),
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda: self._toggle_wifi_server(True)
        )
        self._btn_srv_start.pack(side="left", fill="x", expand=True, padx=(0, 4))

        self._btn_srv_stop = ctk.CTkButton(
            btn_row, text="⏹  Detener",
            height=38,
            fg_color="#ef4444", hover_color="#dc2626",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda: self._toggle_wifi_server(False)
        )
        self._btn_srv_stop.pack(side="left", width=110)

        # Copiar URL
        ctk.CTkButton(
            f, text="📋  Copiar URL al portapapeles",
            height=32,
            fg_color="transparent",
            border_color=COLORS["border"], border_width=1,
            hover_color=COLORS.get("sidebar_hover", "#333"),
            font=ctk.CTkFont(size=11),
            text_color=COLORS["text_secondary"],
            command=lambda: self._copiar_url(win)
        ).pack(fill="x", pady=(6, 0))

        # Actualizar estado inicial
        self._refresh_wifi_ui()

    def _toggle_wifi_server(self, iniciar):
        srv = get_scanner_server()
        if iniciar:
            try:
                puerto = int(self._e_puerto.get() or "8765")
            except ValueError:
                puerto = 8765
            set_config("scanner_puerto", str(puerto))
            srv.set_callback(self._on_scan_wifi)
            ok, msg = srv.start(puerto=puerto)
            if not ok:
                messagebox.showerror(
                    "Error", f"No se pudo iniciar el servidor:\n{msg}\n\n"
                    "Pruebe con otro puerto (ej: 8766, 9000).",
                    parent=self.winfo_toplevel())
        else:
            srv.stop()
        self._refresh_wifi_ui()
        self._actualizar_indicador()

    def _refresh_wifi_ui(self):
        srv = get_scanner_server()
        if srv.activo:
            url = srv.get_url()
            self._lbl_url.configure(text=url, text_color="#4ade80")
            self._lbl_wifi_st.configure(
                text=f"▶  Servidor WiFi activo · Puerto {srv.puerto}",
                text_color="#22c55e")
            self._btn_srv_start.configure(state="disabled")
            self._btn_srv_stop.configure(state="normal")
        else:
            self._lbl_url.configure(
                text="(servidor detenido)",
                text_color=COLORS.get("text_muted", "#888"))
            self._lbl_wifi_st.configure(
                text="⏹  Servidor WiFi detenido",
                text_color="#f59e0b")
            self._btn_srv_start.configure(state="normal")
            self._btn_srv_stop.configure(state="disabled")

    def _guardar_wifi_auto(self):
        set_config("scanner_wifi_auto", "1" if self._wifi_auto_var.get() else "0")

    def _copiar_url(self, win):
        srv = get_scanner_server()
        if not srv.activo:
            messagebox.showwarning("Aviso", "Primero inicie el servidor WiFi.", parent=win)
            return
        win.clipboard_clear()
        win.clipboard_append(srv.get_url())
        messagebox.showinfo("Copiado", f"URL copiada:\n{srv.get_url()}", parent=win)

    # ─────────────────────────────────────────────────────────────────────────
    # Scanner callbacks
    # ─────────────────────────────────────────────────────────────────────────
    def _on_scan_wifi(self, codigo, modo="producto", result_queue=None):
        """Callback del servidor HTTP — corre en hilo secundario.
        `modo` distingue si el celular está escaneando productos o
        cobrando con una tarjeta digital. `result_queue`, si se pasa
        (modo=='tarjeta'), se usa para devolver (ok, mensaje) al hilo
        HTTP y que el celular vea si el cobro se realizó."""
        try:
            self.after(0, lambda: self._procesar_scan_wifi(codigo, modo, result_queue))
        except Exception:
            if result_queue is not None:
                result_queue.put((False, "El POS no está disponible en este momento."))

    def _procesar_scan_wifi(self, codigo, modo="producto", result_queue=None):
        """Procesa el código recibido por WiFi en el hilo principal."""
        if modo == "tarjeta":
            ok, msg = self._cobrar_con_tarjeta_wifi(codigo)
            if result_queue is not None:
                result_queue.put((ok, msg))
            self._lbl_bt.configure(
                text=("💳 Cobrado" if ok else "💳 Rechazado"),
                text_color=("#4ade80" if ok else "#f87171"))
            self.after(1500, self._actualizar_indicador)
            return

        self._entry_codigo.delete(0, "end")
        self._entry_codigo.insert(0, codigo)
        self._on_enter_codigo()
        # Feedback visual en el indicador
        self._lbl_bt.configure(text=f"📱 {codigo[:14]}", text_color="#818cf8")
        self.after(1200, self._actualizar_indicador)

    def _cobrar_con_tarjeta_wifi(self, codigo):
        """Cobra automáticamente el carrito actual con la tarjeta digital
        cuyo código llegó desde la sección 'Tarjeta Digital' del scanner
        del celular. Reutiliza toda la lógica de _cobrar()."""
        if not self.detalles:
            messagebox.showwarning(
                "POS", "El carrito está vacío. Escanee los productos antes de cobrar con tarjeta.",
                parent=self.winfo_toplevel())
            return False, "El carrito está vacío."
        self._var_pago.set("Tarjeta Digital 💳")
        self._on_pago_change()
        self._e_tarjeta.delete(0, "end")
        self._e_tarjeta.insert(0, codigo)
        self._verificar_tarjeta()
        return self._cobrar()

    def _on_focus_out(self, event=None):
        """Auto-foco para pistola HID."""
        if self._hid_autofocus:
            self.after(80, self._try_refocus)

    def _try_refocus(self):
        """Devuelve el foco al campo de código si el auto-foco está activo."""
        if not self._hid_autofocus:
            return
        try:
            focused = self.focus_get()
            # No robar foco a diálogos ni a otros campos de formulario
            if focused and (focused is self._entry_codigo or
                            isinstance(focused, (ctk.CTkToplevel, tk.Toplevel))):
                return
            if focused and focused.winfo_class() in ("Entry", "CTkEntry", "Combobox"):
                return
            self._entry_codigo.focus_set()
        except Exception:
            pass

    def _actualizar_indicador(self):
        """Actualiza el label del indicador en la barra superior."""
        srv = get_scanner_server()
        if srv.activo:
            self._lbl_bt.configure(
                text=f"📱 WiFi :{srv.puerto}",
                text_color="#818cf8")
        else:
            self._lbl_bt.configure(
                text="● HID listo",
                text_color="#22c55e")

    def _on_destroy(self, event=None):
        """Al cerrar el frame, desregistrar el callback del servidor WiFi."""
        try:
            srv = get_scanner_server()
            if srv.callback == self._on_scan_wifi:
                srv.set_callback(None)
        except Exception:
            pass

    # ─────────────────────────────────────────────────────────────────────────
    # Lógica de negocio (igual que antes)
    # ─────────────────────────────────────────────────────────────────────────
    def _cargar_clientes(self):
        conn = get_connection()
        rows = conn.cursor().execute(
            "SELECT nombre FROM clientes WHERE activo=1 ORDER BY nombre"
        ).fetchall()
        conn.close()
        self._opt_cliente.configure(
            values=["Consumidor Final"] + [r[0] for r in rows]
        )

    def _buscar_producto(self, codigo):
        conn = get_connection()
        c = conn.cursor()
        row = c.execute(
            "SELECT id,codigo,nombre,precio_venta,stock FROM productos WHERE activo=1 AND codigo=? LIMIT 1",
            (codigo,)
        ).fetchone()
        if not row:
            row = c.execute(
                "SELECT id,codigo,nombre,precio_venta,stock FROM productos WHERE activo=1 AND nombre LIKE ? LIMIT 1",
                (f"%{codigo}%",)
            ).fetchone()
        conn.close()
        return row

    def _on_enter_codigo(self, event=None):
        codigo = self._entry_codigo.get().strip()
        if not codigo:
            return
        self._entry_codigo.delete(0, "end")
        self._lbl_bt.configure(text="● Escaneando…", text_color="#f59e0b")
        self.after(500, self._actualizar_indicador)
        prod = self._buscar_producto(codigo)
        if not prod:
            messagebox.showwarning("POS", f"Producto no encontrado:\n{codigo}",
                                   parent=self.winfo_toplevel())
            self._entry_codigo.focus_set()
            return
        pid, pcodigo, pnombre, pventa, stock = prod
        for d in self.detalles:
            if d["prod_id"] == pid:
                if d["cantidad"] + 1 > stock:
                    messagebox.showwarning("Stock",
                        f"Stock máximo alcanzado: {stock}",
                        parent=self.winfo_toplevel())
                    self._entry_codigo.focus_set()
                    return
                d["cantidad"] += 1
                self._recalc(d)
                self._refrescar_tree()
                self._actualizar_totales()
                self._entry_codigo.focus_set()
                return
        if stock < 1:
            messagebox.showwarning("Stock", "Sin stock disponible.",
                                   parent=self.winfo_toplevel())
            self._entry_codigo.focus_set()
            return
        self.detalles.append({
            "prod_id": pid, "codigo": pcodigo, "nombre": pnombre,
            "cantidad": 1, "precio": pventa, "desc_pct": 0,
            "subtotal_bruto": pventa, "descuento_val": 0, "subtotal": pventa,
        })
        self._refrescar_tree()
        self._actualizar_totales()
        self._entry_codigo.focus_set()

    def _recalc(self, d):
        d["subtotal_bruto"] = d["cantidad"] * d["precio"]
        d["descuento_val"]  = d["subtotal_bruto"] * d["desc_pct"] / 100
        d["subtotal"]       = d["subtotal_bruto"] - d["descuento_val"]

    def _refrescar_tree(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        for n, d in enumerate(self.detalles, 1):
            self.tree.insert("", "end", iid=str(n), values=(
                n, d["codigo"], d["nombre"], d["cantidad"],
                f"${d['precio']:.2f}", f"{d['desc_pct']:.1f}%",
                f"${d['subtotal']:.2f}"
            ))

    def _actualizar_totales(self):
        sub_b = sum(d["subtotal_bruto"] for d in self.detalles)
        d_it  = sum(d["descuento_val"]  for d in self.detalles)
        try:    dg = float(self._e_descuento.get() or 0) / 100
        except: dg = 0
        neto  = (sub_b - d_it) * (1 - dg)
        iva   = neto * IVA_RATE
        total = neto + iva
        try:    cash = float(self._e_efectivo.get() or 0)
        except: cash = 0
        cambio = max(0, cash - total)
        self._vars_tot["sub"].set(f"${sub_b:.2f}")
        self._vars_tot["desc"].set(f"-${d_it + (sub_b - d_it)*dg:.2f}")
        self._vars_tot["iva"].set(f"${iva:.2f}")
        self._vars_tot["total"].set(f"${total:.2f}")
        self._vars_tot["cambio"].set(f"${cambio:.2f}")
        return sub_b, d_it + (sub_b - d_it)*dg, iva, total

    def _on_pago_change(self):
        """Muestra el campo de efectivo o el de tarjeta digital según la
        forma de pago seleccionada."""
        forma = self._var_pago.get()
        self._frame_efectivo.pack_forget()
        self._frame_tarjeta.pack_forget()
        if forma == "Tarjeta Digital 💳":
            self._frame_tarjeta.pack(padx=14, fill="x")
            self.after(50, lambda: self._e_tarjeta.focus_set())
        else:
            self._frame_efectivo.pack(padx=14, fill="x")
        self._actualizar_totales()

    def _verificar_tarjeta(self):
        """Consulta en vivo el saldo de la tarjeta digital ingresada."""
        numero = self._e_tarjeta.get().strip()
        if not numero:
            self._lbl_tarjeta_info.configure(text="")
            return
        tarjeta = buscar_tarjeta(numero)
        if not tarjeta:
            self._lbl_tarjeta_info.configure(
                text="⚠️  Tarjeta no encontrada o inactiva.", text_color="#f87171")
            return
        sub, desc, iva, total = self._actualizar_totales()
        color = "#4ade80" if tarjeta["saldo"] >= total else "#f87171"
        titular = f" — {tarjeta['titular']}" if tarjeta["titular"] else ""
        self._lbl_tarjeta_info.configure(
            text=f"✅  Saldo disponible: ${tarjeta['saldo']:.2f}{titular}", text_color=color)

    def _eliminar_item(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(sel[0]) - 1
        if 0 <= idx < len(self.detalles):
            self.detalles.pop(idx)
        self._refrescar_tree()
        self._actualizar_totales()
        self._entry_codigo.focus_set()

    def _editar_item(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(sel[0]) - 1
        if not (0 <= idx < len(self.detalles)):
            return
        d = self.detalles[idx]

        dlg = ctk.CTkToplevel(self)
        dlg.title("Editar ítem")
        dlg.geometry("300x210")
        dlg.grab_set()
        dlg.configure(fg_color=COLORS["bg_dark"])
        dlg.resizable(False, False)

        ctk.CTkLabel(dlg, text=f"✏️  {d['nombre'][:30]}",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(14, 4))

        ctk.CTkLabel(dlg, text="Cantidad", text_color=COLORS["text_secondary"]).pack()
        e_cant = ctk.CTkEntry(dlg, height=32, fg_color=COLORS["bg_input"])
        e_cant.insert(0, str(d["cantidad"]))
        e_cant.pack(padx=20, fill="x", pady=4)

        ctk.CTkLabel(dlg, text="Descuento %", text_color=COLORS["text_secondary"]).pack()
        e_desc = ctk.CTkEntry(dlg, height=32, fg_color=COLORS["bg_input"])
        e_desc.insert(0, str(d["desc_pct"]))
        e_desc.pack(padx=20, fill="x", pady=4)

        def aplicar():
            try:
                cant = int(e_cant.get())
                desc = float(e_desc.get())
            except ValueError:
                messagebox.showwarning("Error", "Valores inválidos.", parent=dlg)
                return
            conn = get_connection()
            row  = conn.cursor().execute(
                "SELECT stock FROM productos WHERE id=?", (d["prod_id"],)
            ).fetchone()
            conn.close()
            if row and cant > row[0]:
                messagebox.showwarning("Stock", f"Stock disponible: {row[0]}", parent=dlg)
                return
            d["cantidad"] = cant
            d["desc_pct"] = desc
            self._recalc(d)
            dlg.destroy()
            self._refrescar_tree()
            self._actualizar_totales()
            self._entry_codigo.focus_set()

        ctk.CTkButton(dlg, text="✅  Aplicar", command=aplicar, height=34,
                      fg_color=COLORS["primary"],
                      font=ctk.CTkFont(size=12, weight="bold")).pack(
                      padx=20, pady=12, fill="x")

    def _vaciar(self):
        if self.detalles and not messagebox.askyesno(
                "Vaciar POS", "¿Vaciar todos los ítems?",
                parent=self.winfo_toplevel()):
            return
        self.detalles.clear()
        self._refrescar_tree()
        self._actualizar_totales()
        self._e_factura.delete(0, "end")
        self._e_factura.insert(0, siguiente_numero("ventas", "numero_factura", "POS-"))
        self._entry_codigo.focus_set()

    def _cobrar(self):
        if not self.detalles:
            messagebox.showwarning("POS", "No hay productos en el carrito.")
            return False, "No hay productos en el carrito."
        nfac = self._e_factura.get().strip()
        if not nfac:
            messagebox.showwarning("POS", "Ingrese número de factura.")
            return False, "Falta el número de factura."
        sub, desc, iva, total = self._actualizar_totales()
        try:    cash = float(self._e_efectivo.get() or 0)
        except: cash = 0
        forma = self._var_pago.get()

        if forma == "Efectivo" and cash < total:
            messagebox.showwarning("POS",
                f"Efectivo insuficiente.\nTotal: ${total:.2f}  Recibido: ${cash:.2f}")
            return False, "Efectivo insuficiente."

        numero_tarjeta = None
        if forma == "Tarjeta Digital 💳":
            numero_tarjeta = self._e_tarjeta.get().strip()
            if not numero_tarjeta:
                messagebox.showwarning("POS", "Ingrese el número de la tarjeta digital.")
                return False, "Falta el número de la tarjeta."
            tarjeta = buscar_tarjeta(numero_tarjeta)
            if not tarjeta:
                messagebox.showwarning("POS", "Tarjeta no encontrada o inactiva.")
                return False, "Tarjeta no encontrada o inactiva."
            if tarjeta["saldo"] < total:
                messagebox.showwarning("POS",
                    f"Saldo insuficiente en la tarjeta.\nTotal: ${total:.2f}  Disponible: ${tarjeta['saldo']:.2f}")
                return False, f"Saldo insuficiente. Disponible: ${tarjeta['saldo']:.2f}, total: ${total:.2f}."

        conn = get_connection()
        c    = conn.cursor()
        cli_id  = None
        cli_nom = self._var_cliente.get()
        if cli_nom != "Consumidor Final":
            row = c.execute(
                "SELECT id FROM clientes WHERE nombre=? AND activo=1", (cli_nom,)
            ).fetchone()
            if row:
                cli_id = row[0]
        try:
            obs = f"POS | Pago: {forma}"
            if forma == "Efectivo":
                obs += f" | Efectivo: ${cash:.2f} | Cambio: ${max(0,cash-total):.2f}"
            elif forma == "Tarjeta Digital 💳":
                obs += f" | Tarjeta: {numero_tarjeta}"
            c.execute(
                """INSERT INTO ventas
                   (numero_factura,cliente_id,subtotal,descuento,iva,total,observaciones,usuario_id)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (nfac, cli_id, sub, desc, iva, total, obs, self.usuario_actual["id"])
            )
            vid = c.lastrowid
            for d in self.detalles:
                c.execute(
                    """INSERT INTO venta_detalles
                       (venta_id,producto_id,cantidad,precio_unitario,descuento,subtotal)
                       VALUES (?,?,?,?,?,?)""",
                    (vid, d["prod_id"], d["cantidad"],
                     d["precio"], d["descuento_val"], d["subtotal"])
                )
                c.execute("UPDATE productos SET stock=stock-? WHERE id=?",
                          (d["cantidad"], d["prod_id"]))
                c.execute(
                    """INSERT INTO inventario_movimientos
                       (producto_id,tipo,cantidad,motivo,referencia,usuario_id)
                       VALUES (?,?,?,?,?,?)""",
                    (d["prod_id"], "Salida", d["cantidad"],
                     "Venta POS", nfac, self.usuario_actual["id"])
                )

            # Cobro con tarjeta digital: se descuenta el saldo una vez que la
            # venta está confirmada en esta misma transacción.
            if forma == "Tarjeta Digital 💳":
                ok, resultado = cobrar_con_tarjeta(
                    numero_tarjeta, total, referencia=f"Venta POS {nfac}",
                    usuario_id=self.usuario_actual["id"], conn=conn)
                if not ok:
                    messagebox.showerror("POS", f"No se pudo cobrar con la tarjeta: {resultado}")
                    return False, f"No se pudo cobrar con la tarjeta: {resultado}"
                    # conn se cierra sin commit → no queda venta a medias

            # Capital de la empresa: sube con cada venta, sin importar la forma de pago.
            registrar_movimiento_capital(
                "Venta", total, f"Venta POS {nfac}", self.usuario_actual["id"], conn=conn)

            conn.commit()
            self._mostrar_ticket(vid, max(0, cash - total) if forma == "Efectivo" else 0)
            self._vaciar()
            return True, f"Venta {nfac} cobrada. Total: ${total:.2f}"
        except Exception as ex:
            messagebox.showerror("Error", str(ex))
            return False, str(ex)
        finally:
            conn.close()

    def _mostrar_ticket(self, venta_id, cambio=0):
        conn = get_connection()
        c    = conn.cursor()
        v = c.execute(
            """SELECT v.numero_factura, COALESCE(cl.nombre,'Consumidor Final'),
                      v.fecha, v.subtotal, v.descuento, v.iva, v.total
               FROM ventas v LEFT JOIN clientes cl ON v.cliente_id=cl.id
               WHERE v.id=?""", (venta_id,)
        ).fetchone()
        items = c.execute(
            """SELECT pr.nombre, d.cantidad, d.precio_unitario, d.subtotal
               FROM venta_detalles d JOIN productos pr ON d.producto_id=pr.id
               WHERE d.venta_id=?""", (venta_id,)
        ).fetchall()
        conn.close()

        win = ctk.CTkToplevel(self)
        win.title(f"Ticket {v[0]}")
        win.geometry("380x520")
        win.configure(fg_color=COLORS["bg_dark"])
        win.grab_set()

        f = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        f.pack(padx=12, pady=12, fill="both", expand=True)

        def lbl(text, size=11, color=COLORS["text_primary"], bold=False, anchor="center"):
            ctk.CTkLabel(f, text=text,
                         font=ctk.CTkFont(size=size, weight="bold" if bold else "normal"),
                         text_color=color, anchor=anchor).pack(fill="x", padx=12)

        lbl("━━━━━━━━━━━━━━━━━━━━━━━━━━", 9, COLORS["border"])
        lbl("🛒  PUNTO DE VENTA", 15, COLORS["accent"], True)
        lbl("SisContab", 10, COLORS.get("text_muted", "#666"))
        lbl("━━━━━━━━━━━━━━━━━━━━━━━━━━", 9, COLORS["border"])
        lbl(f"N° {v[0]}", 12, COLORS["accent"], True)
        lbl(f"Fecha: {v[2][:16]}", 10)
        lbl(f"Cliente: {v[1]}", 10, anchor="w")
        lbl("──────────────────────────", 9, COLORS["border"])
        for it in items:
            lbl(f"{it[0][:22]:22s} x{it[1]}  ${it[3]:.2f}", 10, anchor="w")
        lbl("──────────────────────────", 9, COLORS["border"])
        lbl(f"Subtotal:  ${v[3]:.2f}", 11, anchor="e")
        if v[4] > 0:
            lbl(f"Descuento: -${v[4]:.2f}", 11, "#f59e0b", anchor="e")
        lbl(f"IVA {int(IVA_RATE*100)}%:    ${v[5]:.2f}", 11, anchor="e")
        lbl("━━━━━━━━━━━━━━━━━━━━━━━━━━", 9, COLORS["border"])
        lbl(f"TOTAL: ${v[6]:.2f}", 15, COLORS["accent"], True, "e")
        if cambio > 0:
            lbl(f"CAMBIO: ${cambio:.2f}", 13, "#4ade80", True, "e")
        lbl("━━━━━━━━━━━━━━━━━━━━━━━━━━", 9, COLORS["border"])
        lbl("¡Gracias por su compra!", 11, COLORS["text_secondary"])

        ctk.CTkButton(win, text="Cerrar", command=win.destroy, height=34,
                      fg_color=COLORS["primary"],
                      font=ctk.CTkFont(size=12, weight="bold")).pack(
                      pady=8, padx=12, fill="x")

    def _ver_historial(self):
        win = ctk.CTkToplevel(self)
        win.title("Historial POS")
        win.geometry("740x460")
        win.configure(fg_color=COLORS["bg_dark"])

        ctk.CTkLabel(win, text="📋  Ventas POS",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(12, 4))

        cols   = ["ID", "Factura", "Cliente", "Fecha", "Total", "Pago"]
        widths = {"ID": 45, "Factura": 110, "Cliente": 160,
                  "Fecha": 120, "Total": 85, "Pago": 140}
        tf, tree = styled_treeview(win, cols, widths, height=12)
        tf.pack(fill="both", expand=True, padx=12, pady=8)

        conn = get_connection()
        for r in conn.cursor().execute(
            """SELECT v.id, v.numero_factura, COALESCE(cl.nombre,'Consumidor Final'),
                      v.fecha, v.total, v.observaciones
               FROM ventas v LEFT JOIN clientes cl ON v.cliente_id=cl.id
               WHERE v.numero_factura LIKE 'POS-%'
               ORDER BY v.fecha DESC LIMIT 200"""
        ).fetchall():
            obs  = r[5] or ""
            pago = obs.split("Pago:")[1].split("|")[0].strip() if "Pago:" in obs else ""
            tree.insert("", "end", values=(r[0], r[1], r[2], r[3][:16], f"${r[4]:.2f}", pago))
        conn.close()
