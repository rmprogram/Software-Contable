import customtkinter as ctk
from tkinter import messagebox
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, siguiente_numero, registrar_movimiento_capital
from modules.widgets import *

IVA_RATE = 0.15

class ComprasFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self.sel_id = None
        self._build()
        self._load()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(hdr, text="🛒  Compras",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")

        if self.usuario_actual["rol"] in ("Administrador", "Contador"):
            action_button(hdr, "Nueva Compra", self._nueva, "primary", icon="➕").pack(side="right")

        sf, _ = search_bar(self, self._search)
        sf.pack(fill="x", pady=(0,8))

        cols = ["ID","Factura","Proveedor","Fecha","Subtotal","IVA","Total","Estado"]
        widths = {"ID":40,"Factura":120,"Proveedor":180,"Fecha":140,"Subtotal":90,"IVA":80,"Total":90,"Estado":80}
        tf, self.tree = styled_treeview(self, cols, widths)
        tf.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.pack(pady=10)
        action_button(bf, "Ver Detalle", self._ver_detalle, "warning", icon="🔍", width=130).pack(side="left", padx=4)

    def _load(self, filtro=""):
        for i in self.tree.get_children(): self.tree.delete(i)
        conn = get_connection()
        c = conn.cursor()
        c.execute("""SELECT c.id, c.numero_factura, p.nombre, c.fecha,
                            c.subtotal, c.iva, c.total, c.estado
                     FROM compras c JOIN proveedores p ON c.proveedor_id=p.id
                     WHERE c.numero_factura LIKE ? OR p.nombre LIKE ?
                     ORDER BY c.fecha DESC""", (f"%{filtro}%",)*2)
        for r in c.fetchall():
            self.tree.insert("", "end", iid=r[0],
                             values=(r[0],r[1],r[2],r[3][:16],
                                     f"${r[4]:.2f}",f"${r[5]:.2f}",f"${r[6]:.2f}",r[7]))
        conn.close()

    def _search(self, txt): self._load(txt)
    def _on_select(self, _):
        sel = self.tree.selection()
        self.sel_id = int(sel[0]) if sel else None

    def _nueva(self):
        win = ctk.CTkToplevel(self)
        win.title("Nueva Compra")
        win.geometry("820x680")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])

        ctk.CTkLabel(win, text="🛒  Registro de Compra",
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(15,5))

        # Datos generales
        top = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        top.pack(padx=15, fill="x", pady=5)
        top.grid_columnconfigure((0,1,2), weight=1)

        # Proveedor
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT id, nombre FROM proveedores WHERE activo=1 ORDER BY nombre")
        provs = c.fetchall()
        c.execute("SELECT id, codigo, nombre, precio_compra, stock FROM productos WHERE activo=1 ORDER BY nombre")
        prods = c.fetchall()
        conn.close()

        prov_dict = {p[1]: p[0] for p in provs}
        prov_names = [p[1] for p in provs]
        prod_dict = {f"{p[1]} - {p[2]}": {"id":p[0],"pc":p[3],"stock":p[4]} for p in prods}
        prod_names = list(prod_dict.keys())

        ctk.CTkLabel(top, text="Proveedor *", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=0,sticky="w",padx=8,pady=(8,2))
        prov_var = ctk.StringVar(value=prov_names[0] if prov_names else "")
        prov_menu = ctk.CTkOptionMenu(top, variable=prov_var, values=prov_names,
                                      width=220, height=34, fg_color=COLORS["bg_input"])
        prov_menu.grid(row=1,column=0,sticky="ew",padx=8,pady=(0,8))

        ctk.CTkLabel(top, text="N° Factura *", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=1,sticky="w",padx=8,pady=(8,2))
        nfac = siguiente_numero("compras", "numero_factura", "FAC-C-")
        e_fac = ctk.CTkEntry(top, height=34, fg_color=COLORS["bg_input"],
                             border_color=COLORS["border"])
        e_fac.insert(0, nfac)
        e_fac.grid(row=1,column=1,sticky="ew",padx=8,pady=(0,8))

        ctk.CTkLabel(top, text="Observaciones", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=2,sticky="w",padx=8,pady=(8,2))
        e_obs = ctk.CTkEntry(top, height=34, fg_color=COLORS["bg_input"],
                             border_color=COLORS["border"])
        e_obs.grid(row=1,column=2,sticky="ew",padx=8,pady=(0,8))

        # Agregar productos
        add_frame = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        add_frame.pack(padx=15, fill="x", pady=5)
        add_frame.grid_columnconfigure((0,1,2), weight=1)

        ctk.CTkLabel(add_frame, text="➕  Agregar Producto",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=0,columnspan=3,sticky="w",padx=8,pady=(8,4))

        prod_var = ctk.StringVar(value=prod_names[0] if prod_names else "")
        ctk.CTkOptionMenu(add_frame, variable=prod_var, values=prod_names,
                          width=280, height=32, fg_color=COLORS["bg_input"]).grid(row=1,column=0,padx=8,pady=4)

        e_cant = ctk.CTkEntry(add_frame, placeholder_text="Cantidad",
                              width=100, height=32, fg_color=COLORS["bg_input"],
                              border_color=COLORS["border"])
        e_cant.grid(row=1,column=1,padx=4,pady=4)

        e_precio = ctk.CTkEntry(add_frame, placeholder_text="Precio unit.",
                                width=120, height=32, fg_color=COLORS["bg_input"],
                                border_color=COLORS["border"])
        e_precio.grid(row=1,column=2,padx=4,pady=4)

        detalles = []

        # Tabla de ítems
        cols2 = ["Producto","Cantidad","P.Unit","Subtotal"]
        widths2 = {"Producto":280,"Cantidad":90,"P.Unit":110,"Subtotal":110}
        tf2, tree2 = styled_treeview(win, cols2, widths2, height=8)
        tf2.pack(padx=15, fill="x", pady=5)

        # Totales
        tot_frame = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        tot_frame.pack(padx=15, fill="x", pady=5)
        lbl_sub = ctk.CTkLabel(tot_frame, text="Subtotal: $0.00",
                               font=ctk.CTkFont(size=13), text_color=COLORS["text_secondary"])
        lbl_sub.pack(side="left", padx=20, pady=8)
        lbl_iva = ctk.CTkLabel(tot_frame, text=f"IVA ({int(IVA_RATE*100)}%): $0.00",
                               font=ctk.CTkFont(size=13), text_color=COLORS["text_secondary"])
        lbl_iva.pack(side="left", padx=20)
        lbl_tot = ctk.CTkLabel(tot_frame, text="TOTAL: $0.00",
                               font=ctk.CTkFont(size=15, weight="bold"), text_color=COLORS["accent"])
        lbl_tot.pack(side="right", padx=20)

        def update_totals():
            sub = sum(d["subtotal"] for d in detalles)
            iva = sub * IVA_RATE
            tot = sub + iva
            lbl_sub.configure(text=f"Subtotal: ${sub:.2f}")
            lbl_iva.configure(text=f"IVA ({int(IVA_RATE*100)}%): ${iva:.2f}")
            lbl_tot.configure(text=f"TOTAL: ${tot:.2f}")

        def agregar():
            pn = prod_var.get()
            if not pn or pn not in prod_dict:
                messagebox.showwarning("Error", "Seleccione un producto.", parent=win)
                return
            try:
                cant = int(e_cant.get())
                precio = float(e_precio.get())
            except:
                messagebox.showwarning("Error", "Cantidad y precio deben ser números.", parent=win)
                return
            if cant <= 0 or precio <= 0:
                messagebox.showwarning("Error", "Cantidad y precio deben ser mayores a 0.", parent=win)
                return
            sub = cant * precio
            detalles.append({"prod_id": prod_dict[pn]["id"], "nombre": pn,
                              "cantidad": cant, "precio": precio, "subtotal": sub})
            tree2.insert("", "end", values=(pn, cant, f"${precio:.2f}", f"${sub:.2f}"))
            e_cant.delete(0,"end")
            update_totals()
            # Auto-fill precio from DB
            psel = prod_var.get()
            if psel in prod_dict:
                e_precio.delete(0,"end")
                e_precio.insert(0, str(prod_dict[psel]["pc"]))

        prod_var.trace_add("write", lambda *_: (e_precio.delete(0,"end"),
                           e_precio.insert(0, str(prod_dict.get(prod_var.get(),{}).get("pc","")))))

        ctk.CTkButton(add_frame, text="➕  Agregar", command=agregar,
                      width=110, height=32, fg_color=COLORS["success"],
                      hover_color=COLORS["success_hover"],
                      font=ctk.CTkFont(size=11, weight="bold")).grid(row=1,column=3,padx=8,pady=4)

        def guardar():
            if not detalles:
                messagebox.showwarning("Error", "Agregue al menos un producto.", parent=win)
                return
            prov_nom = prov_var.get()
            prov_id = prov_dict.get(prov_nom)
            if not prov_id:
                messagebox.showwarning("Error", "Seleccione un proveedor.", parent=win)
                return
            nfac_val = e_fac.get().strip()
            if not nfac_val:
                messagebox.showwarning("Error", "Ingrese número de factura.", parent=win)
                return
            sub = sum(d["subtotal"] for d in detalles)
            iva = sub * IVA_RATE
            tot = sub + iva
            conn2 = get_connection()
            c2 = conn2.cursor()
            try:
                c2.execute("""INSERT INTO compras (numero_factura,proveedor_id,subtotal,iva,total,observaciones,usuario_id)
                              VALUES (?,?,?,?,?,?,?)""",
                           (nfac_val, prov_id, sub, iva, tot, e_obs.get(), self.usuario_actual["id"]))
                comp_id = c2.lastrowid
                for d in detalles:
                    c2.execute("""INSERT INTO compra_detalles (compra_id,producto_id,cantidad,precio_unitario,subtotal)
                                  VALUES (?,?,?,?,?)""",
                               (comp_id, d["prod_id"], d["cantidad"], d["precio"], d["subtotal"]))
                    c2.execute("UPDATE productos SET stock=stock+? WHERE id=?", (d["cantidad"], d["prod_id"]))
                    c2.execute("""INSERT INTO inventario_movimientos (producto_id,tipo,cantidad,costo_unitario,motivo,referencia,usuario_id)
                                  VALUES (?,?,?,?,?,?,?)""",
                               (d["prod_id"], "Entrada", d["cantidad"], d["precio"], "Compra", nfac_val, self.usuario_actual["id"]))
                nuevo_capital = registrar_movimiento_capital(
                    "Compra", -tot, f"Compra {nfac_val}", self.usuario_actual["id"], conn=conn2)
                conn2.commit()
                messagebox.showinfo("Éxito",
                    f"Compra registrada.\nFactura: {nfac_val}\nTotal: ${tot:.2f}\n"
                    f"Capital de la empresa: ${nuevo_capital:,.2f}", parent=win)
                win.destroy()
                self._load()
            except Exception as ex:
                messagebox.showerror("Error", str(ex), parent=win)
            finally:
                conn2.close()

        ctk.CTkButton(win, text="💾  Guardar Compra", command=guardar,
                      height=40, fg_color=COLORS["primary"],
                      hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13, weight="bold")).pack(pady=10, padx=15, fill="x")

    def _ver_detalle(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione una compra.")
            return
        conn = get_connection()
        c = conn.cursor()
        c.execute("""SELECT c.numero_factura, p.nombre, c.fecha, c.subtotal, c.iva, c.total, c.observaciones
                     FROM compras c JOIN proveedores p ON c.proveedor_id=p.id WHERE c.id=?""", (self.sel_id,))
        comp = c.fetchone()
        c.execute("""SELECT pr.nombre, d.cantidad, d.precio_unitario, d.subtotal
                     FROM compra_detalles d JOIN productos pr ON d.producto_id=pr.id
                     WHERE d.compra_id=?""", (self.sel_id,))
        items = c.fetchall()
        conn.close()

        win = ctk.CTkToplevel(self)
        win.title(f"Compra: {comp[0]}")
        win.geometry("560x480")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])

        ctk.CTkLabel(win, text=f"📋  Factura: {comp[0]}",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=10)
        ctk.CTkLabel(win, text=f"Proveedor: {comp[1]}  |  Fecha: {comp[2][:16]}",
                     text_color=COLORS["text_secondary"]).pack()

        cols = ["Producto","Cantidad","P.Unit","Subtotal"]
        widths = {"Producto":240,"Cantidad":80,"P.Unit":100,"Subtotal":100}
        tf, tree = styled_treeview(win, cols, widths, height=10)
        tf.pack(fill="x", padx=15, pady=10)
        for r in items:
            tree.insert("", "end", values=(r[0],r[1],f"${r[2]:.2f}",f"${r[3]:.2f}"))

        tf2 = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=8)
        tf2.pack(fill="x", padx=15, pady=5)
        ctk.CTkLabel(tf2, text=f"Subtotal: ${comp[3]:.2f}  |  IVA: ${comp[4]:.2f}  |  TOTAL: ${comp[5]:.2f}",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=10)
        if comp[6]:
            ctk.CTkLabel(win, text=f"Obs: {comp[6]}", text_color=COLORS["text_muted"]).pack()
