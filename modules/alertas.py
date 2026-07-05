import customtkinter as ctk
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, get_config
from modules.widgets import *

def check_alertas(parent_root):
    """Muestra popup de alertas si hay stock bajo. Llamar al iniciar."""
    conn = get_connection()
    limite = int(get_config("stock_alerta", "5"))
    rows = conn.execute("""SELECT codigo,nombre,stock,stock_minimo 
                           FROM productos WHERE stock<=stock_minimo AND activo=1
                           ORDER BY stock ASC""").fetchall()
    conn.close()
    if not rows: return

    win = ctk.CTkToplevel(parent_root)
    win.title("⚠️  Alertas de Stock Bajo")
    win.geometry("520x420")
    win.configure(fg_color=COLORS["bg_dark"])
    win.attributes("-topmost", True)
    win.after(100, lambda: win.lift())

    ctk.CTkLabel(win, text="⚠️  Productos con Stock Bajo",
                 font=ctk.CTkFont(size=16, weight="bold"),
                 text_color="#f87171").pack(pady=(16,4))
    ctk.CTkLabel(win, text=f"{len(rows)} producto(s) requieren reposición",
                 font=ctk.CTkFont(size=11), text_color=COLORS["text_muted"]).pack(pady=(0,10))

    cols = ["Código","Producto","Stock Actual","Stock Mínimo"]
    widths = {"Código":80,"Producto":220,"Stock Actual":100,"Stock Mínimo":100}
    tf, tree = styled_treeview(win, cols, widths, height=8)
    tf.pack(fill="x", padx=15, pady=(0,10))
    tree.tag_configure("critico", foreground="#f87171")
    tree.tag_configure("bajo",    foreground="#f59e0b")

    for r in rows:
        tag = "critico" if r[2] == 0 else "bajo"
        tree.insert("","end", tags=(tag,), values=(r[0],r[1],r[2],r[3]))

    ctk.CTkButton(win, text="Entendido", command=win.destroy,
                  height=36, fg_color=COLORS["primary"],
                  hover_color=COLORS["primary_hover"],
                  font=ctk.CTkFont(size=12, weight="bold")).pack(pady=10, padx=15, fill="x")

class AlertasFrame(ctk.CTkFrame):
    """Panel de alertas integrado en la navegación principal."""
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="🔔  Alertas del Sistema",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0,12))

        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0,10))
        action_button(hdr, "Actualizar", self._load, "primary", icon="🔄", width=120).pack(side="right")

        self.tab = ctk.CTkTabview(self, fg_color=COLORS["bg_card"],
                                   segmented_button_fg_color=COLORS["bg_dark"],
                                   segmented_button_selected_color=COLORS["primary"])
        self.tab.pack(fill="both", expand=True)
        self.tab.add("📦  Stock Bajo")
        self.tab.add("💰  Ventas Recientes")

        self._build_stock(self.tab.tab("📦  Stock Bajo"))
        self._build_ventas(self.tab.tab("💰  Ventas Recientes"))
        self._load()

    def _build_stock(self, parent):
        self._stat_stock = ctk.CTkFrame(parent, fg_color="transparent")
        self._stat_stock.pack(fill="x", padx=10, pady=(10,8))

        cols = ["Código","Producto","Stock","Mínimo","Faltante","Valor a reponer"]
        widths = {"Código":80,"Producto":220,"Stock":80,"Mínimo":80,"Faltante":80,"Valor a reponer":120}
        tf, self.tree_st = styled_treeview(parent, cols, widths, height=14)
        tf.pack(fill="both", expand=True, padx=10, pady=(0,10))
        self.tree_st.tag_configure("critico", foreground="#f87171")
        self.tree_st.tag_configure("bajo",    foreground="#f59e0b")

    def _build_ventas(self, parent):
        cols = ["Factura","Cliente","Fecha","Total","Usuario"]
        widths = {"Factura":120,"Cliente":200,"Fecha":140,"Total":100,"Usuario":120}
        tf, self.tree_vr = styled_treeview(parent, cols, widths, height=16)
        tf.pack(fill="both", expand=True, padx=10, pady=10)

    def _load(self):
        # Stock bajo
        for i in self.tree_st.get_children(): self.tree_st.delete(i)
        for w in self._stat_stock.winfo_children(): w.destroy()
        conn = get_connection()
        rows = conn.execute("""SELECT codigo,nombre,stock,stock_minimo,precio_compra
                               FROM productos WHERE stock<=stock_minimo AND activo=1
                               ORDER BY stock ASC""").fetchall()
        n_crit = sum(1 for r in rows if r[2]==0)
        n_bajo = len(rows)-n_crit

        for lbl,val,color in [("Sin stock",str(n_crit),"#f87171"),
                               ("Stock bajo",str(n_bajo),"#f59e0b"),
                               ("Total alertas",str(len(rows)),COLORS["accent"])]:
            c=ctk.CTkFrame(self._stat_stock,fg_color=COLORS["bg_card"],corner_radius=8)
            c.pack(side="left",padx=4,expand=True,fill="x",ipady=6)
            ctk.CTkLabel(c,text=lbl,font=ctk.CTkFont(size=10),text_color=COLORS["text_muted"]).pack()
            ctk.CTkLabel(c,text=val,font=ctk.CTkFont(size=18,weight="bold"),text_color=color).pack()

        for r in rows:
            falt=max(0,r[3]-r[2]); val_rep=falt*r[4]
            tag="critico" if r[2]==0 else "bajo"
            self.tree_st.insert("","end",tags=(tag,),
                                values=(r[0],r[1],r[2],r[3],falt,f"${val_rep:.2f}"))

        # Ventas recientes
        for i in self.tree_vr.get_children(): self.tree_vr.delete(i)
        rows_v=conn.execute("""
            SELECT v.numero_factura, COALESCE(c.nombre,'Consumidor Final'),
                   v.fecha, v.total, u.nombre
            FROM ventas v
            LEFT JOIN clientes c ON v.cliente_id=c.id
            LEFT JOIN usuarios u ON v.usuario_id=u.id
            ORDER BY v.fecha DESC LIMIT 30
        """).fetchall()
        conn.close()
        for r in rows_v:
            self.tree_vr.insert("","end",values=(r[0],r[1],r[2][:16] if r[2] else "",
                                                  f"${r[3]:.2f}",r[4] or ""))
