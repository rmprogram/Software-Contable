import customtkinter as ctk
from tkinter import messagebox
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, siguiente_numero, hash_password, registrar_movimiento_capital
from modules.widgets import *

IVA_RATE = 0.15

class VentasFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self.sel_id = None
        self._build()
        self._load()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(hdr, text="💰  Ventas",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        action_button(hdr, "Nueva Venta", self._nueva, "success", icon="➕").pack(side="right")

        sf, _ = search_bar(self, self._search)
        sf.pack(fill="x", pady=(0,8))

        cols = ["ID","Factura","Cliente","Fecha","Subtotal","Desc.","IVA","Total","Estado"]
        widths = {"ID":40,"Factura":110,"Cliente":170,"Fecha":130,"Subtotal":80,"Desc.":70,"IVA":70,"Total":80,"Estado":75}
        tf, self.tree = styled_treeview(self, cols, widths)
        tf.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.pack(pady=10)
        action_button(bf, "Ver/Imprimir", self._ver_detalle, "warning", icon="🖨️", width=140).pack(side="left", padx=4)

    def _load(self, filtro=""):
        for i in self.tree.get_children(): self.tree.delete(i)
        conn = get_connection()
        c = conn.cursor()
        c.execute("""SELECT v.id, v.numero_factura, COALESCE(cl.nombre,'Consumidor Final'), 
                            v.fecha, v.subtotal, v.descuento, v.iva, v.total, v.estado
                     FROM ventas v LEFT JOIN clientes cl ON v.cliente_id=cl.id
                     WHERE v.numero_factura LIKE ? OR COALESCE(cl.nombre,'') LIKE ?
                     ORDER BY v.fecha DESC""", (f"%{filtro}%",)*2)
        for r in c.fetchall():
            self.tree.insert("", "end", iid=r[0],
                             values=(r[0],r[1],r[2],r[3][:16],
                                     f"${r[4]:.2f}",f"${r[5]:.2f}",f"${r[6]:.2f}",f"${r[7]:.2f}",r[8]))
        conn.close()

    def _search(self, txt): self._load(txt)
    def _on_select(self, _):
        sel = self.tree.selection()
        self.sel_id = int(sel[0]) if sel else None

    def _pedir_autorizacion_admin(self, parent, on_unlock):
        dlg = ctk.CTkToplevel(parent)
        dlg.title("Autorización requerida")
        dlg.geometry("320x280")
        dlg.grab_set()
        dlg.configure(fg_color=COLORS["bg_dark"])
        dlg.resizable(False, False)

        ctk.CTkLabel(dlg, text="🔐  Autorización de Administrador",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(20,8))
        ctk.CTkLabel(dlg, text="Solo un Administrador puede\ndesbloquear el precio de venta.",
                     font=ctk.CTkFont(size=11), text_color=COLORS["text_secondary"]).pack(pady=(0,12))

        e_user = ctk.CTkEntry(dlg, placeholder_text="Usuario administrador",
                              height=34, fg_color=COLORS["bg_input"], border_color=COLORS["border"])
        e_user.pack(padx=20, fill="x", pady=4)
        e_pass = ctk.CTkEntry(dlg, placeholder_text="Contraseña", show="*",
                              height=34, fg_color=COLORS["bg_input"], border_color=COLORS["border"])
        e_pass.pack(padx=20, fill="x", pady=4)
        e_user.focus()

        def validar():
            u = e_user.get().strip()
            p = e_pass.get().strip()
            if not u or not p:
                messagebox.showwarning("Aviso", "Ingrese usuario y contraseña.", parent=dlg)
                return
            conn3 = get_connection()
            c3 = conn3.cursor()
            c3.execute("""SELECT * FROM usuarios WHERE username=? AND password=?
                          AND rol='Administrador' AND activo=1""", (u, hash_password(p)))
            admin = c3.fetchone()
            conn3.close()
            if admin:
                dlg.destroy()
                on_unlock(False)
            else:
                messagebox.showerror("Error", "Usuario o contraseña de administrador incorrectos.", parent=dlg)
                e_pass.delete(0, "end")

        e_pass.bind("<Return>", lambda _: validar())
        ctk.CTkButton(dlg, text="🔓  Desbloquear", command=validar,
                      height=36, fg_color=COLORS["warning"],
                      font=ctk.CTkFont(size=12, weight="bold")).pack(padx=20, pady=18, fill="x")

    def _nueva(self):
        win = ctk.CTkToplevel(self)
        win.title("Nueva Venta")
        win.geometry("860x720")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])

        ctk.CTkLabel(win, text="💰  Facturación / Nueva Venta",
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(15,5))

        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT id, nombre FROM clientes WHERE activo=1 ORDER BY nombre")
        clientes = c.fetchall()
        c.execute("SELECT id, codigo, nombre, precio_venta, stock FROM productos WHERE activo=1 ORDER BY nombre")
        prods = c.fetchall()
        conn.close()

        cli_dict = {"Consumidor Final": None}
        cli_dict.update({cl[1]: cl[0] for cl in clientes})
        cli_names = list(cli_dict.keys())
        prod_dict = {f"{p[1]} - {p[2]}": {"id":p[0],"pv":p[3],"stock":p[4]} for p in prods}
        prod_names = list(prod_dict.keys())

        top = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        top.pack(padx=15, fill="x", pady=5)
        top.grid_columnconfigure((0,1,2,3), weight=1)

        ctk.CTkLabel(top, text="Cliente", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=0,sticky="w",padx=8,pady=(8,2))
        cli_var = ctk.StringVar(value=cli_names[0])
        ctk.CTkOptionMenu(top, variable=cli_var, values=cli_names,
                          width=200, height=32, fg_color=COLORS["bg_input"]).grid(row=1,column=0,sticky="ew",padx=8,pady=(0,8))

        ctk.CTkLabel(top, text="N° Factura *", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=1,sticky="w",padx=8,pady=(8,2))
        nfac = siguiente_numero("ventas", "numero_factura", "FAC-V-")
        e_fac = ctk.CTkEntry(top, height=32, fg_color=COLORS["bg_input"], border_color=COLORS["border"])
        e_fac.insert(0, nfac)
        e_fac.grid(row=1,column=1,sticky="ew",padx=8,pady=(0,8))

        ctk.CTkLabel(top, text="Descuento global %", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=2,sticky="w",padx=8,pady=(8,2))
        e_desc_global = ctk.CTkEntry(top, height=32, fg_color=COLORS["bg_input"],
                                     border_color=COLORS["border"])
        e_desc_global.insert(0,"0")
        e_desc_global.grid(row=1,column=2,sticky="ew",padx=8,pady=(0,8))

        ctk.CTkLabel(top, text="Observaciones", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=3,sticky="w",padx=8,pady=(8,2))
        e_obs = ctk.CTkEntry(top, height=32, fg_color=COLORS["bg_input"], border_color=COLORS["border"])
        e_obs.grid(row=1,column=3,sticky="ew",padx=8,pady=(0,8))

        # Agregar ítems
        add_frame = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        add_frame.pack(padx=15, fill="x", pady=5)

        ctk.CTkLabel(add_frame, text="➕  Agregar Ítem",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=0,columnspan=4,sticky="w",padx=8,pady=(8,4))

        prod_var = ctk.StringVar(value=prod_names[0] if prod_names else "")
        ctk.CTkOptionMenu(add_frame, variable=prod_var, values=prod_names,
                          width=280, height=32, fg_color=COLORS["bg_input"]).grid(row=1,column=0,padx=8,pady=4)

        e_cant = ctk.CTkEntry(add_frame, placeholder_text="Cant.",
                              width=80, height=32, fg_color=COLORS["bg_input"],
                              border_color=COLORS["border"])
        e_cant.grid(row=1,column=1,padx=4)

        precio_frame = ctk.CTkFrame(add_frame, fg_color="transparent")
        precio_frame.grid(row=1,column=2,padx=4)

        e_precio = ctk.CTkEntry(precio_frame, placeholder_text="P.Unit",
                                width=88, height=32, fg_color=COLORS["bg_input"],
                                border_color=COLORS["border"], state="disabled")
        e_precio.pack(side="left")

        # --- Control de bloqueo de precio (solo Administrador puede desbloquear) ---
        estado_precio = {"bloqueado": True}

        def set_lock(bloq):
            estado_precio["bloqueado"] = bloq
            if bloq:
                e_precio.configure(state="disabled")
                btn_lock.configure(text="🔒", fg_color=COLORS["bg_input"], hover_color=COLORS["border"])
            else:
                e_precio.configure(state="normal")
                btn_lock.configure(text="🔓", fg_color=COLORS["warning"], hover_color=COLORS["warning"])

        def toggle_lock():
            if not estado_precio["bloqueado"]:
                set_lock(True)
                return
            if self.usuario_actual.get("rol") == "Administrador":
                set_lock(False)
                return
            self._pedir_autorizacion_admin(win, set_lock)

        btn_lock = ctk.CTkButton(precio_frame, text="🔒", width=32, height=32,
                                 fg_color=COLORS["bg_input"], hover_color=COLORS["border"],
                                 text_color=COLORS["text_primary"], command=toggle_lock)
        btn_lock.pack(side="left", padx=(4,0))

        e_desc_item = ctk.CTkEntry(add_frame, placeholder_text="Desc.%",
                                   width=80, height=32, fg_color=COLORS["bg_input"],
                                   border_color=COLORS["border"])
        e_desc_item.insert(0,"0")
        e_desc_item.grid(row=1,column=3,padx=4)

        detalles = []

        cols2 = ["Producto","Cant.","P.Unit","Desc.%","Subtotal"]
        widths2 = {"Producto":260,"Cant.":70,"P.Unit":100,"Desc.%":70,"Subtotal":100}
        tf2, tree2 = styled_treeview(win, cols2, widths2, height=7)
        tf2.pack(padx=15, fill="x", pady=5)

        tot_frame = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        tot_frame.pack(padx=15, fill="x", pady=5)
        lbl_sub = ctk.CTkLabel(tot_frame, text="Subtotal: $0.00",
                               font=ctk.CTkFont(size=12), text_color=COLORS["text_secondary"])
        lbl_sub.pack(side="left", padx=15, pady=8)
        lbl_desc = ctk.CTkLabel(tot_frame, text="Descuento: $0.00",
                                font=ctk.CTkFont(size=12), text_color="#f59e0b")
        lbl_desc.pack(side="left", padx=10)
        lbl_iva = ctk.CTkLabel(tot_frame, text=f"IVA ({int(IVA_RATE*100)}%): $0.00",
                               font=ctk.CTkFont(size=12), text_color=COLORS["text_secondary"])
        lbl_iva.pack(side="left", padx=10)
        lbl_tot = ctk.CTkLabel(tot_frame, text="TOTAL: $0.00",
                               font=ctk.CTkFont(size=15, weight="bold"), text_color=COLORS["accent"])
        lbl_tot.pack(side="right", padx=20)

        def update_totals():
            sub_items = sum(d["subtotal_bruto"] for d in detalles)
            desc_items = sum(d["descuento_val"] for d in detalles)
            try:
                desc_g_pct = float(e_desc_global.get() or 0) / 100
            except:
                desc_g_pct = 0
            sub_neto = (sub_items - desc_items) * (1 - desc_g_pct)
            iva = sub_neto * IVA_RATE
            tot = sub_neto + iva
            lbl_sub.configure(text=f"Subtotal: ${sub_items:.2f}")
            lbl_desc.configure(text=f"Descuento: ${desc_items + (sub_items-desc_items)*desc_g_pct:.2f}")
            lbl_iva.configure(text=f"IVA ({int(IVA_RATE*100)}%): ${iva:.2f}")
            lbl_tot.configure(text=f"TOTAL: ${tot:.2f}")
            return sub_items, desc_items + (sub_items-desc_items)*desc_g_pct, iva, tot

        def _autocompletar_precio(*_):
            e_precio.configure(state="normal")
            e_precio.delete(0,"end")
            e_precio.insert(0, str(prod_dict.get(prod_var.get(),{}).get("pv","")))
            if estado_precio["bloqueado"]:
                e_precio.configure(state="disabled")

        prod_var.trace_add("write", _autocompletar_precio)
        _autocompletar_precio()

        def agregar():
            pn = prod_var.get()
            if not pn or pn not in prod_dict:
                messagebox.showwarning("Error", "Seleccione un producto.", parent=win)
                return
            prod_info = prod_dict[pn]
            try:
                cant = int(e_cant.get())
                precio = float(e_precio.get())
                desc_pct = float(e_desc_item.get() or 0) / 100
            except:
                messagebox.showwarning("Error", "Datos inválidos.", parent=win)
                return
            if cant <= 0:
                messagebox.showwarning("Error", "Cantidad debe ser > 0.", parent=win)
                return
            if cant > prod_info["stock"]:
                messagebox.showwarning("Error", f"Stock insuficiente. Disponible: {prod_info['stock']}", parent=win)
                return
            sub_bruto = cant * precio
            desc_val = sub_bruto * desc_pct
            sub_neto = sub_bruto - desc_val
            detalles.append({
                "prod_id": prod_info["id"], "nombre": pn, "cantidad": cant,
                "precio": precio, "desc_pct": desc_pct * 100,
                "subtotal_bruto": sub_bruto, "descuento_val": desc_val, "subtotal": sub_neto
            })
            tree2.insert("", "end", values=(pn, cant, f"${precio:.2f}", f"{desc_pct*100:.1f}%", f"${sub_neto:.2f}"))
            e_cant.delete(0,"end")
            update_totals()
            set_lock(True)
            _autocompletar_precio()

        ctk.CTkButton(add_frame, text="➕  Agregar", command=agregar,
                      width=110, height=32, fg_color=COLORS["success"],
                      hover_color=COLORS["success_hover"],
                      font=ctk.CTkFont(size=11, weight="bold")).grid(row=1,column=4,padx=8,pady=4)

        e_desc_global.bind("<KeyRelease>", lambda _: update_totals())

        def guardar():
            if not detalles:
                messagebox.showwarning("Error", "Agregue productos.", parent=win)
                return
            nfac_val = e_fac.get().strip()
            if not nfac_val:
                messagebox.showwarning("Error", "Ingrese número de factura.", parent=win)
                return
            cli_nom = cli_var.get()
            cli_id = cli_dict.get(cli_nom)
            sub, desc, iva, tot = update_totals()
            conn2 = get_connection()
            c2 = conn2.cursor()
            try:
                c2.execute("""INSERT INTO ventas (numero_factura,cliente_id,subtotal,descuento,iva,total,observaciones,usuario_id)
                              VALUES (?,?,?,?,?,?,?,?)""",
                           (nfac_val, cli_id, sub, desc, iva, tot, e_obs.get(), self.usuario_actual["id"]))
                venta_id = c2.lastrowid
                for d in detalles:
                    c2.execute("""INSERT INTO venta_detalles (venta_id,producto_id,cantidad,precio_unitario,descuento,subtotal)
                                  VALUES (?,?,?,?,?,?)""",
                               (venta_id, d["prod_id"], d["cantidad"], d["precio"], d["descuento_val"], d["subtotal"]))
                    c2.execute("UPDATE productos SET stock=stock-? WHERE id=?", (d["cantidad"], d["prod_id"]))
                    c2.execute("""INSERT INTO inventario_movimientos (producto_id,tipo,cantidad,motivo,referencia,usuario_id)
                                  VALUES (?,?,?,?,?,?)""",
                               (d["prod_id"], "Salida", d["cantidad"], "Venta", nfac_val, self.usuario_actual["id"]))
                registrar_movimiento_capital(
                    "Venta", tot, f"Venta {nfac_val}", self.usuario_actual["id"], conn=conn2)
                conn2.commit()
                win.destroy()
                self._load()
                self._imprimir_comprobante(venta_id)
            except Exception as ex:
                messagebox.showerror("Error", str(ex), parent=win)
            finally:
                conn2.close()

        ctk.CTkButton(win, text="💾  Guardar y Emitir Comprobante", command=guardar,
                      height=42, fg_color=COLORS["primary"],
                      hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13, weight="bold")).pack(pady=10, padx=15, fill="x")

    def _imprimir_comprobante(self, venta_id=None):
        vid = venta_id or self.sel_id
        if not vid:
            messagebox.showwarning("Aviso", "Seleccione una venta.")
            return
        conn = get_connection()
        c = conn.cursor()
        c.execute("""SELECT v.numero_factura, COALESCE(cl.nombre,'Consumidor Final'),
                            COALESCE(cl.cedula_ruc,''), COALESCE(cl.telefono,''),
                            v.fecha, v.subtotal, v.descuento, v.iva, v.total, v.observaciones
                     FROM ventas v LEFT JOIN clientes cl ON v.cliente_id=cl.id WHERE v.id=?""", (vid,))
        v = c.fetchone()
        c.execute("""SELECT pr.nombre, d.cantidad, d.precio_unitario, d.descuento, d.subtotal
                     FROM venta_detalles d JOIN productos pr ON d.producto_id=pr.id
                     WHERE d.venta_id=?""", (vid,))
        items = c.fetchall()
        conn.close()

        win = ctk.CTkToplevel(self)
        win.title(f"Comprobante {v[0]}")
        win.geometry("500x640")
        win.configure(fg_color=COLORS["bg_dark"])

        frame = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        frame.pack(padx=15, pady=15, fill="both", expand=True)

        def lbl(text, size=11, color=COLORS["text_primary"], bold=False, anchor="center"):
            ctk.CTkLabel(frame, text=text,
                         font=ctk.CTkFont(size=size, weight="bold" if bold else "normal"),
                         text_color=color, anchor=anchor).pack(fill="x", padx=15)

        lbl("═══════════════════════════════════", 10, COLORS["border"])
        lbl("📊  SISCONTAB", 18, COLORS["accent"], True)
        lbl("Sistema Contable", 11, COLORS["text_secondary"])
        lbl("COMPROBANTE DE VENTA", 13, COLORS["text_primary"], True)
        lbl("═══════════════════════════════════", 10, COLORS["border"])
        lbl(f"Factura N°: {v[0]}", 12, COLORS["accent"], True)
        lbl(f"Fecha: {v[4][:16]}", 11)
        lbl("───────────────────────────────────", 10, COLORS["border"])
        lbl(f"Cliente: {v[1]}", 11, anchor="w")
        if v[2]: lbl(f"Cédula/RUC: {v[2]}", 11, anchor="w")
        if v[3]: lbl(f"Teléfono: {v[3]}", 11, anchor="w")
        lbl("───────────────────────────────────", 10, COLORS["border"])
        lbl("  PRODUCTO           CANT  P.UNIT    SUB", 10, COLORS["text_secondary"], anchor="w")
        lbl("───────────────────────────────────", 10, COLORS["border"])
        for it in items:
            nom = it[0][:20].ljust(20)
            line = f"  {nom} {it[1]:3}  ${it[2]:7.2f}  ${it[4]:7.2f}"
            lbl(line, 10, anchor="w")
        lbl("───────────────────────────────────", 10, COLORS["border"])
        lbl(f"Subtotal:         ${v[5]:>10.2f}", 11, anchor="e")
        if v[6] > 0:
            lbl(f"Descuento:       -${v[6]:>10.2f}", 11, "#f59e0b", anchor="e")
        lbl(f"IVA ({int(IVA_RATE*100)}%):         ${v[7]:>10.2f}", 11, anchor="e")
        lbl("═══════════════════════════════════", 10, COLORS["border"])
        lbl(f"TOTAL:            ${v[8]:>10.2f}", 15, COLORS["accent"], True, "e")
        lbl("═══════════════════════════════════", 10, COLORS["border"])
        lbl("¡Gracias por su compra!", 11, COLORS["text_secondary"])
        if v[9]: lbl(f"Obs: {v[9]}", 10, COLORS["text_muted"])

        ctk.CTkButton(win, text="🖨️  Cerrar", command=win.destroy,
                      height=36, fg_color=COLORS["primary"],
                      font=ctk.CTkFont(size=12, weight="bold")).pack(pady=10, padx=15, fill="x")

    def _ver_detalle(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione una venta.")
            return
        self._imprimir_comprobante()
