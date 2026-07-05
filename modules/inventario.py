import customtkinter as ctk
from tkinter import messagebox
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection
from modules.widgets import *

class InventarioFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._build()
        self._load_stock()

    def _build(self):
        ctk.CTkLabel(self, text="📊  Inventario",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0,12))

        # Tabs
        self.tab = ctk.CTkTabview(self, fg_color=COLORS["bg_card"],
                                   segmented_button_fg_color=COLORS["bg_dark"],
                                   segmented_button_selected_color=COLORS["primary"])
        self.tab.pack(fill="both", expand=True)
        self.tab.add("📦  Stock Actual")
        self.tab.add("📥  Entradas")
        self.tab.add("📤  Salidas")
        self.tab.add("📋  Todos los movimientos")

        self._build_stock(self.tab.tab("📦  Stock Actual"))
        self._build_mov("Entrada", self.tab.tab("📥  Entradas"))
        self._build_mov("Salida", self.tab.tab("📤  Salidas"))
        self._build_mov(None, self.tab.tab("📋  Todos los movimientos"))

    def _build_stock(self, parent):
        sf, _ = search_bar(parent, lambda t: self._load_stock(t))
        sf.pack(fill="x", pady=(8,8))

        stats = ctk.CTkFrame(parent, fg_color="transparent")
        stats.pack(fill="x", pady=(0,8))
        stats.grid_columnconfigure((0,1,2), weight=1)

        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT COUNT(*), SUM(stock), SUM(stock*precio_venta) FROM productos WHERE activo=1")
        r = c.fetchone()
        conn.close()

        for i, (label, val, color) in enumerate([
            ("Total Productos", str(r[0] or 0), COLORS["accent"]),
            ("Unidades en Stock", str(int(r[1] or 0)), "#34d399"),
            ("Valor en Inventario", f"${(r[2] or 0):.2f}", "#f59e0b"),
        ]):
            card = ctk.CTkFrame(stats, fg_color=COLORS["bg_card"], corner_radius=8)
            card.grid(row=0, column=i, padx=5, sticky="ew")
            ctk.CTkLabel(card, text=label, font=ctk.CTkFont(size=11),
                         text_color=COLORS["text_secondary"]).pack(pady=(8,0))
            ctk.CTkLabel(card, text=val, font=ctk.CTkFont(size=18, weight="bold"),
                         text_color=color).pack(pady=(0,8))

        cols = ["Código","Nombre","Stock","Stock Mín.","P.Venta","Valor","Estado"]
        widths = {"Código":90,"Nombre":200,"Stock":80,"Stock Mín.":90,"P.Venta":90,"Valor":100,"Estado":80}
        tf, self.tree_stock = styled_treeview(parent, cols, widths)
        tf.pack(fill="both", expand=True)
        self.tree_stock.tag_configure("bajo", foreground="#f87171")
        self.tree_stock.tag_configure("ok", foreground="#34d399")

    def _build_mov(self, tipo, parent):
        sf, _ = search_bar(parent, lambda t, tp=tipo: self._load_mov(tp, t))
        sf.pack(fill="x", pady=(8,8))
        cols = ["ID","Fecha","Producto","Tipo","Cantidad","Motivo","Referencia"]
        widths = {"ID":45,"Fecha":130,"Producto":180,"Tipo":90,"Cantidad":80,"Motivo":160,"Referencia":130}
        tf, tree = styled_treeview(parent, cols, widths)
        tf.pack(fill="both", expand=True)
        setattr(self, f"tree_mov_{tipo or 'all'}", tree)
        self._load_mov(tipo)

    def _load_stock(self, filtro=""):
        for i in self.tree_stock.get_children(): self.tree_stock.delete(i)
        conn = get_connection()
        c = conn.cursor()
        c.execute("""SELECT codigo,nombre,stock,stock_minimo,precio_venta,stock*precio_venta,activo
                     FROM productos WHERE nombre LIKE ? OR codigo LIKE ?
                     ORDER BY nombre""", (f"%{filtro}%",)*2)
        for r in c.fetchall():
            est = "✅ OK" if r[2] > r[3] else "⚠️ Bajo"
            tag = "ok" if r[2] > r[3] else "bajo"
            self.tree_stock.insert("", "end", tags=(tag,),
                                   values=(r[0],r[1],r[2],r[3],f"${r[4]:.2f}",f"${r[5]:.2f}",est))
        conn.close()

    def _load_mov(self, tipo=None, filtro=""):
        attr = f"tree_mov_{tipo or 'all'}"
        tree = getattr(self, attr)
        for i in tree.get_children(): tree.delete(i)
        conn = get_connection()
        c = conn.cursor()
        if tipo:
            c.execute("""SELECT m.id, m.fecha, p.nombre, m.tipo, m.cantidad, m.motivo, m.referencia
                         FROM inventario_movimientos m JOIN productos p ON m.producto_id=p.id
                         WHERE m.tipo=? AND (p.nombre LIKE ? OR m.referencia LIKE ?)
                         ORDER BY m.fecha DESC""", (tipo, f"%{filtro}%", f"%{filtro}%"))
        else:
            c.execute("""SELECT m.id, m.fecha, p.nombre, m.tipo, m.cantidad, m.motivo, m.referencia
                         FROM inventario_movimientos m JOIN productos p ON m.producto_id=p.id
                         WHERE p.nombre LIKE ? OR m.referencia LIKE ?
                         ORDER BY m.fecha DESC""", (f"%{filtro}%", f"%{filtro}%"))
        for r in c.fetchall():
            color_tag = "entrada" if r[3]=="Entrada" else "salida"
            tree.insert("", "end", tags=(color_tag,),
                        values=(r[0],r[1][:16] if r[1] else "",r[2],r[3],r[4],r[5] or "",r[6] or ""))
        conn.close()
        tree.tag_configure("entrada", foreground="#34d399")
        tree.tag_configure("salida", foreground="#f87171")
