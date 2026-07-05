import customtkinter as ctk
from tkinter import messagebox
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection
from modules.widgets import *

class ProductosFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self.sel_id = None
        self._build()
        self._load()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(hdr, text="📦  Productos",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        action_button(hdr, "Nuevo Producto", self._nuevo, "primary", icon="➕").pack(side="right")

        sf, _ = search_bar(self, self._search)
        sf.pack(fill="x", pady=(0,8))

        cols = ["ID","Código","Nombre","P.Compra","P.Venta","Stock","Stock Mín.","Estado"]
        widths = {"ID":40,"Código":80,"Nombre":200,"P.Compra":90,"P.Venta":90,"Stock":70,"Stock Mín.":80,"Estado":70}
        tf, self.tree = styled_treeview(self, cols, widths)
        tf.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.tag_configure("bajo_stock", foreground="#f87171")

        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.pack(pady=10)
        action_button(bf, "Editar", self._editar, "primary", icon="✏️").pack(side="left", padx=4)
        action_button(bf, "Ajuste Stock", self._ajuste_stock, "warning", icon="📊", width=130).pack(side="left", padx=4)
        action_button(bf, "Eliminar", self._eliminar, "danger", icon="🗑️").pack(side="left", padx=4)

    def _load(self, filtro=""):
        for i in self.tree.get_children(): self.tree.delete(i)
        conn = get_connection()
        c = conn.cursor()
        c.execute("""SELECT id,codigo,nombre,precio_compra,precio_venta,stock,stock_minimo,activo
                     FROM productos WHERE nombre LIKE ? OR codigo LIKE ?
                     ORDER BY nombre""", (f"%{filtro}%",)*2)
        for r in c.fetchall():
            est = "✅" if r[7] else "❌"
            tag = "bajo_stock" if r[5] <= r[6] else ""
            self.tree.insert("", "end", iid=r[0], tags=(tag,),
                             values=(r[0],r[1],r[2],f"${r[3]:.2f}",f"${r[4]:.2f}",r[5],r[6],est))
        conn.close()

    def _search(self, txt): self._load(txt)
    def _on_select(self, _):
        sel = self.tree.selection()
        self.sel_id = int(sel[0]) if sel else None

    def _nuevo(self): self._open_form()

    def _editar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un producto.")
            return
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM productos WHERE id=?", (self.sel_id,))
        data = dict(c.fetchone())
        conn.close()
        self._open_form(data)

    def _open_form(self, data=None):
        win = ctk.CTkToplevel(self)
        win.title("Nuevo Producto" if not data else "Editar Producto")
        win.geometry("460x560")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])
        win.resizable(False, False)

        ctk.CTkLabel(win, text="📦  " + ("Nuevo Producto" if not data else "Editar Producto"),
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(20,10))

        form = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        form.pack(padx=20, fill="x")
        form.grid_columnconfigure((0,1), weight=1)

        e_cod = form_field(form, "Código *", 0, 0, "PROD001", 180)
        e_nom = form_field(form, "Nombre *", 0, 1, "Nombre del producto", 180)
        e_desc = form_field(form, "Descripción", 1, 0, "Descripción opcional", 180)
        e_pcom = form_field(form, "Precio Compra *", 1, 1, "0.00", 180)
        e_pven = form_field(form, "Precio Venta *", 2, 0, "0.00", 180)
        e_stock = form_field(form, "Stock inicial", 2, 1, "0", 180)
        e_smin = form_field(form, "Stock mínimo", 3, 0, "5", 180)

        if data:
            for e, k in [(e_cod,"codigo"),(e_nom,"nombre"),(e_desc,"descripcion"),
                         (e_pcom,"precio_compra"),(e_pven,"precio_venta"),
                         (e_stock,"stock"),(e_smin,"stock_minimo")]:
                e.insert(0, str(data.get(k,"") or ""))

        def guardar():
            cod = e_cod.get().strip()
            nom = e_nom.get().strip()
            try:
                pcom = float(e_pcom.get() or 0)
                pven = float(e_pven.get() or 0)
                stock = int(e_stock.get() or 0)
                smin = int(e_smin.get() or 5)
            except ValueError:
                messagebox.showwarning("Error", "Precios y stock deben ser números.", parent=win)
                return
            if not cod or not nom:
                messagebox.showwarning("Error", "Código y nombre son obligatorios.", parent=win)
                return
            conn = get_connection()
            c = conn.cursor()
            try:
                if data:
                    c.execute("""UPDATE productos SET codigo=?,nombre=?,descripcion=?,
                                 precio_compra=?,precio_venta=?,stock=?,stock_minimo=? WHERE id=?""",
                              (cod,nom,e_desc.get(),pcom,pven,stock,smin,data["id"]))
                    stock_anterior = data.get("stock") or 0
                    if stock != stock_anterior:
                        c.execute("""INSERT INTO inventario_movimientos
                                     (producto_id,tipo,cantidad,costo_unitario,motivo)
                                     VALUES (?,?,?,?,?)""",
                                  (data["id"], "Ajuste", stock, pcom, "Ajuste por edición de producto"))
                else:
                    c.execute("""INSERT INTO productos (codigo,nombre,descripcion,precio_compra,precio_venta,stock,stock_minimo)
                                 VALUES (?,?,?,?,?,?,?)""",
                              (cod,nom,e_desc.get(),pcom,pven,stock,smin))
                    if stock > 0:
                        c.execute("""INSERT INTO inventario_movimientos
                                     (producto_id,tipo,cantidad,costo_unitario,motivo)
                                     VALUES (?,?,?,?,?)""",
                                  (c.lastrowid, "Entrada", stock, pcom, "Saldo inicial"))
                conn.commit()
                messagebox.showinfo("Éxito", "Producto guardado.", parent=win)
                win.destroy()
                self._load()
            except Exception as ex:
                messagebox.showerror("Error", str(ex), parent=win)
            finally:
                conn.close()

        ctk.CTkButton(win, text="💾  Guardar", command=guardar,
                      height=40, fg_color=COLORS["primary"],
                      hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13, weight="bold")).pack(pady=20, padx=20, fill="x")

    def _ajuste_stock(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un producto.")
            return
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT nombre, stock, precio_compra FROM productos WHERE id=?", (self.sel_id,))
        prod = c.fetchone()
        conn.close()

        win = ctk.CTkToplevel(self)
        win.title("Ajuste de Stock")
        win.geometry("360x380")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])
        win.resizable(False, False)

        ctk.CTkLabel(win, text=f"📊  {prod[0]}",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=15)
        ctk.CTkLabel(win, text=f"Stock actual: {prod[1]}",
                     text_color=COLORS["text_secondary"]).pack()

        form = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        form.pack(padx=20, fill="x", pady=10)
        form.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(form, text="Tipo de ajuste", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=0,sticky="w",padx=15,pady=(10,2))
        tipo_var = ctk.StringVar(value="Entrada")
        ctk.CTkOptionMenu(form, variable=tipo_var, values=["Entrada","Salida","Ajuste"],
                          width=280, fg_color=COLORS["bg_input"],
                          command=lambda _: actualizar_costo_visible()).grid(row=1,column=0,padx=15,pady=(0,4))

        e_cant = form_field(form, "Cantidad", 1, placeholder="Ej: 10")

        lbl_costo = ctk.CTkLabel(form, text="Costo unitario (para el Kardex)",
                                  font=ctk.CTkFont(size=12, weight="bold"),
                                  text_color=COLORS["text_secondary"])
        lbl_costo.grid(row=4,column=0,sticky="w",padx=15,pady=(8,2))
        e_costo = ctk.CTkEntry(form, width=280, height=36, corner_radius=6,
                               border_color=COLORS["border"], fg_color=COLORS["bg_input"],
                               font=ctk.CTkFont(size=12))
        e_costo.insert(0, f"{prod[2]:.2f}")
        e_costo.grid(row=5,column=0,padx=15,pady=(0,4))

        def actualizar_costo_visible():
            if tipo_var.get() in ("Entrada", "Ajuste"):
                lbl_costo.grid(row=4,column=0,sticky="w",padx=15,pady=(8,2))
                e_costo.grid(row=5,column=0,padx=15,pady=(0,4))
            else:
                lbl_costo.grid_remove()
                e_costo.grid_remove()

        actualizar_costo_visible()

        e_motivo = form_field(form, "Motivo", 3, placeholder="Ej: Compra, Daño, etc.")

        def guardar():
            try:
                cant = int(e_cant.get())
            except:
                messagebox.showwarning("Error", "Cantidad inválida.", parent=win)
                return
            tipo = tipo_var.get()
            costo = prod[2]
            if tipo in ("Entrada", "Ajuste"):
                try:
                    costo = float(e_costo.get())
                except:
                    messagebox.showwarning("Error", "Costo unitario inválido.", parent=win)
                    return
            conn2 = get_connection()
            c2 = conn2.cursor()
            if tipo == "Entrada":
                c2.execute("UPDATE productos SET stock=stock+? WHERE id=?", (cant, self.sel_id))
            elif tipo == "Salida":
                c2.execute("SELECT stock FROM productos WHERE id=?", (self.sel_id,))
                st = c2.fetchone()[0]
                if cant > st:
                    messagebox.showwarning("Error", "Stock insuficiente.", parent=win)
                    conn2.close()
                    return
                c2.execute("UPDATE productos SET stock=stock-? WHERE id=?", (cant, self.sel_id))
            else:
                c2.execute("UPDATE productos SET stock=? WHERE id=?", (cant, self.sel_id))
            c2.execute("""INSERT INTO inventario_movimientos (producto_id,tipo,cantidad,costo_unitario,motivo)
                          VALUES (?,?,?,?,?)""", (self.sel_id, tipo, cant, costo, e_motivo.get()))
            conn2.commit()
            conn2.close()
            messagebox.showinfo("Éxito", "Ajuste realizado.", parent=win)
            win.destroy()
            self._load()

        ctk.CTkButton(win, text="✅  Aplicar Ajuste", command=guardar,
                      height=38, fg_color=COLORS["success"],
                      hover_color=COLORS["success_hover"],
                      font=ctk.CTkFont(size=12, weight="bold")).pack(pady=15, padx=20, fill="x")

    def _eliminar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un producto.")
            return
        if confirm_dialog("Eliminar", "¿Eliminar este producto?"):
            conn = get_connection()
            try:
                conn.execute("DELETE FROM productos WHERE id=?", (self.sel_id,))
                conn.commit()
                self.sel_id = None
                self._load()
            except:
                messagebox.showerror("Error", "No se puede eliminar, tiene movimientos registrados.")
            finally:
                conn.close()
