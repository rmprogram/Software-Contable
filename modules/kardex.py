import customtkinter as ctk
from tkinter import ttk, messagebox
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection
from modules.widgets import *
from modules.kardex_calc import calcular_kardex
from modules.exportar_excel import exportar_kardex

METODOS = [("Promedio Ponderado", "promedio"), ("FIFO", "fifo"), ("LIFO", "lifo")]
METODO_POR_LABEL = {lbl: cod for lbl, cod in METODOS}

# Anchos en píxeles de cada columna de la tabla (deben coincidir con la
# franja de encabezado agrupado para que ENTRADAS/SALIDAS/EXISTENCIAS
# queden alineadas justo arriba de sus 3 sub-columnas).
COLS = ["Fecha","Detalle",
        "E.Cant","E.V.Unit","E.Total",
        "S.Cant","S.V.Unit","S.Total",
        "X.Cant","X.V.Unit","X.Total"]
WIDTHS = {"Fecha":105,"Detalle":190,
          "E.Cant":60,"E.V.Unit":80,"E.Total":85,
          "S.Cant":60,"S.V.Unit":80,"S.Total":85,
          "X.Cant":60,"X.V.Unit":80,"X.Total":85}
HEADS = {"Fecha":"Fecha","Detalle":"Detalle",
         "E.Cant":"Cant.","E.V.Unit":"V.Unit.","E.Total":"Total",
         "S.Cant":"Cant.","S.V.Unit":"V.Unit.","S.Total":"Total",
         "X.Cant":"Cant.","X.V.Unit":"V.Unit.","X.Total":"Total"}


class KardexFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self.metodo = "promedio"
        self._movs_cache = []
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="📋  Kardex de Inventario",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0,12))

        # Selector producto + método
        top = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=10)
        top.pack(fill="x", pady=(0,10))

        ctk.CTkLabel(top, text="Seleccione Producto:",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=0,sticky="w",padx=15,pady=(12,4))

        conn = get_connection()
        prods = conn.execute("SELECT id,codigo,nombre,stock,precio_compra FROM productos WHERE activo=1 ORDER BY nombre").fetchall()
        conn.close()

        self._prod_map = {f"{p[1]} — {p[2]}": dict(p) for p in prods}
        pnames = list(self._prod_map.keys())

        row_sel = ctk.CTkFrame(top, fg_color="transparent")
        row_sel.grid(row=1,column=0,sticky="ew",padx=15,pady=(0,4))

        self._prod_var = ctk.StringVar(value=pnames[0] if pnames else "")
        ctk.CTkOptionMenu(row_sel, variable=self._prod_var, values=pnames,
                          width=360, height=36, fg_color=COLORS["bg_input"],
                          command=lambda _: self._load()).pack(side="left", padx=(0,10))
        action_button(row_sel, "Ver Kardex", self._load, "primary", icon="🔍").pack(side="left")
        action_button(row_sel, "Exportar Excel", self._exportar_excel, "success", icon="📥", width=150).pack(side="left", padx=(10,0))

        ctk.CTkLabel(top, text="Método de valoración:",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=1,sticky="w",padx=15,pady=(12,4))

        row_met = ctk.CTkFrame(top, fg_color="transparent")
        row_met.grid(row=1,column=1,sticky="ew",padx=15,pady=(0,12))

        self._metodo_seg = ctk.CTkSegmentedButton(
            row_met, values=[lbl for lbl, _ in METODOS],
            command=self._on_metodo_change,
            fg_color=COLORS["bg_input"], selected_color=COLORS["primary"],
            selected_hover_color=COLORS["primary_hover"], unselected_color=COLORS["bg_input"],
            font=ctk.CTkFont(size=12, weight="bold"))
        self._metodo_seg.set("Promedio Ponderado")
        self._metodo_seg.pack(side="left")

        top.grid_columnconfigure((0,1), weight=1)

        # Info producto (tarjetas)
        self.info_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=10)
        self.info_frame.pack(fill="x", pady=(0,10))

        # Franja de encabezado agrupado: ENTRADAS / SALIDAS / EXISTENCIAS
        band = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=8)
        band.pack(fill="x")
        for i, col in enumerate(COLS):
            band.grid_columnconfigure(i, minsize=WIDTHS[col])
        ctk.CTkLabel(band, text="", fg_color="transparent").grid(row=0,column=0,columnspan=2,sticky="nsew")
        ctk.CTkLabel(band, text="ENTRADAS", fg_color="#16a34a", text_color="white",
                     font=ctk.CTkFont(size=11, weight="bold"), corner_radius=4
                     ).grid(row=0,column=2,columnspan=3,sticky="nsew",padx=1,pady=2)
        ctk.CTkLabel(band, text="SALIDAS", fg_color="#dc2626", text_color="white",
                     font=ctk.CTkFont(size=11, weight="bold"), corner_radius=4
                     ).grid(row=0,column=5,columnspan=3,sticky="nsew",padx=1,pady=2)
        ctk.CTkLabel(band, text="EXISTENCIAS", fg_color=COLORS["primary"], text_color="white",
                     font=ctk.CTkFont(size=11, weight="bold"), corner_radius=4
                     ).grid(row=0,column=8,columnspan=3,sticky="nsew",padx=1,pady=2)

        # Tabla kardex
        tf, self.tree = styled_treeview(self, COLS, WIDTHS, height=14)
        for col in COLS:
            self.tree.heading(col, text=HEADS[col])
            self.tree.column(col, width=WIDTHS[col], anchor="center", stretch=False)
        tf.pack(fill="both", expand=True)
        self.tree.tag_configure("entrada", foreground="#34d399")
        self.tree.tag_configure("salida",  foreground="#f87171")
        self.tree.tag_configure("ajuste",  foreground="#f59e0b")

        if pnames:
            self._load()

    def _exportar_excel(self):
        if not getattr(self, '_movs_cache', None):
            from tkinter import messagebox
            messagebox.showwarning('Aviso', 'Primero cargue el kardex de un producto.')
            return
        p = getattr(self, '_prod_actual', None)
        if not p:
            return
        from modules.kardex_calc import calcular_kardex
        filas, _ = calcular_kardex(
            self._movs_cache, self.metodo,
            costo_fallback=p['precio_compra'] or 0)
        metodo_label = self._metodo_seg.get()
        prod_nombre = p['nombre']
        exportar_kardex(prod_nombre, filas, metodo_label)

    def _on_metodo_change(self, label):
        self.metodo = METODO_POR_LABEL.get(label, "promedio")
        self._render()

    def _load(self):
        """Vuelve a leer los movimientos del producto seleccionado desde la BD."""
        pname = self._prod_var.get()
        if not pname or pname not in self._prod_map:
            return
        prod = self._prod_map[pname]

        conn = get_connection()
        p = conn.execute("SELECT * FROM productos WHERE id=?", (prod["id"],)).fetchone()
        self._movs_cache = conn.execute("""
            SELECT fecha, tipo, cantidad, costo_unitario, motivo, referencia
            FROM inventario_movimientos
            WHERE producto_id=?
            ORDER BY fecha ASC, id ASC
        """, (prod["id"],)).fetchall()
        conn.close()
        self._prod_actual = p

        self._render()

    def _render(self):
        """Recalcula y redibuja la tabla con el método actualmente seleccionado.
        No vuelve a consultar la base de datos: solo recalcula en memoria,
        por eso cambiar de método es instantáneo."""
        if not getattr(self, "_prod_actual", None):
            return
        p = self._prod_actual

        for w in self.info_frame.winfo_children(): w.destroy()
        filas, (cant_final, valor_final) = calcular_kardex(
            self._movs_cache, self.metodo, costo_fallback=p["precio_compra"] or 0)
        costo_prom_final = (valor_final / cant_final) if cant_final else 0.0

        cards = ctk.CTkFrame(self.info_frame, fg_color="transparent")
        cards.pack(padx=15, pady=12, fill="x")
        cards.grid_columnconfigure((0,1,2,3,4), weight=1)

        for i,(lbl,val,color) in enumerate([
            ("Código",            p["codigo"],                COLORS["accent"]),
            ("Stock actual",      str(p["stock"]),             "#34d399" if p["stock"]>p["stock_minimo"] else "#f87171"),
            ("Stock mínimo",      str(p["stock_minimo"]),      "#f59e0b"),
            ("Costo unit. actual",f"${costo_prom_final:.2f}",  COLORS["text_primary"]),
            ("Valor existencia",  f"${valor_final:.2f}",       COLORS["accent"]),
        ]):
            c = ctk.CTkFrame(cards, fg_color=COLORS["bg_dark"], corner_radius=8)
            c.grid(row=0,column=i,padx=4,sticky="ew")
            ctk.CTkLabel(c,text=lbl,font=ctk.CTkFont(size=10),text_color=COLORS["text_muted"]).pack(pady=(8,0))
            ctk.CTkLabel(c,text=val,font=ctk.CTkFont(size=16,weight="bold"),text_color=color).pack(pady=(0,8))

        for i in self.tree.get_children(): self.tree.delete(i)

        def fmt_cant(v): return "" if v == "" else str(v)
        def fmt_money(v): return "" if v == "" else f"${v:.2f}"

        for f in filas:
            tag = {"Entrada":"entrada","Salida":"salida","Ajuste":"ajuste"}.get(f["tipo"], "")
            self.tree.insert("", "end", tags=(tag,), values=(
                (f["fecha"] or "")[:10], f["detalle"],
                fmt_cant(f["ent_cant"]), fmt_money(f["ent_vunit"]), fmt_money(f["ent_total"]),
                fmt_cant(f["sal_cant"]), fmt_money(f["sal_vunit"]), fmt_money(f["sal_total"]),
                fmt_cant(f["exist_cant"]), fmt_money(f["exist_vunit"]), fmt_money(f["exist_total"]),
            ))
