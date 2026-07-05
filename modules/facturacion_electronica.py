"""
facturacion_electronica.py - Modulo UI principal de Facturacion Electronica SRI
"""
import customtkinter as ctk
from tkinter import messagebox, filedialog
import os, sys, threading
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, get_config, set_config
from modules.widgets import *
from modules.sri_xml  import generar_xml_factura
from modules.sri_ws   import enviar_comprobante, consultar_autorizacion
from modules.sri_ride import generar_ride_texto

def _get_app_dir():
    if getattr(sys,'frozen',False): return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

XML_DIR = os.path.join(_get_app_dir(), "sri_xml")
os.makedirs(XML_DIR, exist_ok=True)


class FacturacionElectronicaFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._build()

    def _build(self):
        try:
            self._build_contenido()
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            ctk.CTkLabel(self,
                text=f"Error al cargar Facturacion Electronica:\n{e}\n\nDetalle:\n{err[:600]}",
                font=ctk.CTkFont(size=11),
                text_color="#f87171",
                wraplength=700, justify="left"
            ).pack(padx=20, pady=20, anchor="w")

    def _build_contenido(self):
        ctk.CTkLabel(self, text="Facturacion Electronica SRI",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0,12))

        self.tab = ctk.CTkTabview(self, fg_color=COLORS["bg_card"],
                                   segmented_button_fg_color=COLORS["bg_dark"],
                                   segmented_button_selected_color=COLORS["primary"])
        self.tab.pack(fill="both", expand=True)
        self.tab.add("Facturas")
        self.tab.add("Configuracion SRI")
        self.tab.add("Guia de uso")

        self._build_facturas(self.tab.tab("Facturas"))
        self._build_config(self.tab.tab("Configuracion SRI"))
        self._build_guia(self.tab.tab("Guia de uso"))

    # ══════════════════════════════════════════════════════════════
    #  TAB 1 — Lista de facturas y acciones
    # ══════════════════════════════════════════════════════════════
    def _build_facturas(self, parent):
        # Filtros y búsqueda
        top = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        top.pack(fill="x", padx=10, pady=(10,6))

        ctk.CTkLabel(top, text="Estado:",
                     font=ctk.CTkFont(size=11), text_color=COLORS["text_secondary"]
                     ).pack(side="left", padx=(12,4), pady=8)
        self._filtro_estado = ctk.StringVar(value="TODOS")
        ctk.CTkOptionMenu(top, variable=self._filtro_estado,
                          values=["TODOS","NO_ENVIADA","ENVIADA","AUTORIZADA","RECHAZADA"],
                          width=140, height=30, fg_color=COLORS["bg_input"],
                          command=lambda _: self._load_facturas()
                          ).pack(side="left", padx=4)

        sf, _ = search_bar(top, lambda t: self._load_facturas(t))
        sf.pack(side="left", padx=10, fill="x", expand=True)

        action_button(top, "Actualizar", self._load_facturas,
                      "primary", icon="", width=110).pack(side="right", padx=10)

        # Tabla
        cols = ["ID","N. Factura","Cliente","Fecha","Total",
                "Estado SRI","Clave Acceso","N. Autorizacion"]
        widths = {"ID":40,"N. Factura":120,"Cliente":160,"Fecha":110,
                  "Total":80,"Estado SRI":110,"Clave Acceso":140,"N. Autorizacion":140}
        tf, self.tree = styled_treeview(parent, cols, widths, height=11)
        tf.pack(fill="both", expand=True, padx=10, pady=(0,6))
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.tag_configure("AUTORIZADA",  foreground="#34d399")
        self.tree.tag_configure("ENVIADA",     foreground="#60a5fa")
        self.tree.tag_configure("RECHAZADA",   foreground="#f87171")
        self.tree.tag_configure("NO_ENVIADA",  foreground="#94a3b8")
        self._sel_id = None

        # Botones de acción
        bf = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=8)
        bf.pack(fill="x", padx=10, pady=(0,10))
        bf.grid_columnconfigure((0,1,2,3,4), weight=1)

        acciones = [
            ("1. Generar XML",    self._generar_xml,    "primary",  ""),
            ("2. Firmar XML",     self._firmar_xml,     "warning",  ""),
            ("3. Enviar al SRI",  self._enviar_sri,     "success",  ""),
            ("4. Consultar Auth.",self._consultar_auth, "primary",  ""),
            ("Ver RIDE",          self._ver_ride,       "warning",  ""),
        ]
        for i, (txt, cmd, color, icon) in enumerate(acciones):
            action_button(bf, txt, cmd, color, icon=icon, width=145
                          ).grid(row=0, column=i, padx=6, pady=8)

        # Barra de estado
        self._status_var = ctk.StringVar(value="Seleccione una factura para operar.")
        ctk.CTkLabel(parent, textvariable=self._status_var,
                     font=ctk.CTkFont(size=11),
                     text_color=COLORS["text_muted"]).pack(padx=15, anchor="w")

        self._load_facturas()

    def _load_facturas(self, filtro=""):
        for i in self.tree.get_children(): self.tree.delete(i)
        conn = get_connection()
        estado_f = self._filtro_estado.get()
        q = """SELECT v.id, v.numero_factura,
                      COALESCE(c.nombre,'Consumidor Final'),
                      v.fecha, v.total,
                      COALESCE(v.sri_estado,'NO_ENVIADA'),
                      COALESCE(v.sri_clave_acceso,'N/A'),
                      COALESCE(v.sri_numero_autorizacion,'N/A')
               FROM ventas v LEFT JOIN clientes c ON v.cliente_id=c.id
               WHERE (v.numero_factura LIKE ? OR COALESCE(c.nombre,'') LIKE ?)"""
        params = [f"%{filtro}%", f"%{filtro}%"]
        if estado_f != "TODOS":
            q += " AND COALESCE(v.sri_estado,'NO_ENVIADA')=?"
            params.append(estado_f)
        q += " ORDER BY v.fecha DESC"
        for r in conn.execute(q, params).fetchall():
            tag = r[5]
            self.tree.insert("", "end", iid=r[0], tags=(tag,),
                             values=(r[0], r[1], r[2],
                                     (r[3] or "")[:10],
                                     f"${r[4]:.2f}", r[5],
                                     r[6][:20] if r[6] != "N/A" else "N/A",
                                     r[7][:20] if r[7] != "N/A" else "N/A"))
        conn.close()

    def _on_select(self, _):
        sel = self.tree.selection()
        self._sel_id = int(sel[0]) if sel else None
        if self._sel_id:
            vals = self.tree.item(self._sel_id)["values"]
            self._status_var.set(
                f"Seleccionado: {vals[1]}  |  Estado: {vals[5]}  |  Total: {vals[4]}")

    def _check_sel(self):
        if not self._sel_id:
            messagebox.showwarning("Aviso", "Seleccione una factura de la lista.")
            return False
        return True

    # ── 1. Generar XML ────────────────────────────────────────────
    def _generar_xml(self):
        if not self._check_sel(): return
        try:
            xml_bytes, clave, numero = generar_xml_factura(self._sel_id)
        except Exception as e:
            return messagebox.showerror("Error al generar XML", str(e))

        # Guardar XML en disco
        xml_path = os.path.join(XML_DIR, f"{clave}.xml")
        with open(xml_path, "wb") as f:
            f.write(xml_bytes)

        # Actualizar BD
        conn = get_connection()
        conn.execute("""UPDATE ventas SET sri_clave_acceso=?,
                        sri_estado='XML_GENERADO', sri_xml_path=?
                        WHERE id=?""",
                     (clave, xml_path, self._sel_id))
        # Incrementar secuencial
        conn.execute("UPDATE sri_config SET secuencial_actual=secuencial_actual+1")
        conn.commit(); conn.close()

        self._status_var.set(f"XML generado: {xml_path}")
        self._load_facturas()
        messagebox.showinfo("XML Generado",
            f"Archivo XML creado correctamente.\n\n"
            f"Clave de acceso:\n{clave}\n\n"
            f"Archivo guardado en:\n{xml_path}")

    # ── 2. Firmar XML ─────────────────────────────────────────────
    def _firmar_xml(self):
        if not self._check_sel(): return
        conn = get_connection()
        v = conn.execute("SELECT sri_xml_path, sri_clave_acceso FROM ventas WHERE id=?",
                         (self._sel_id,)).fetchone()
        cfg = conn.execute("SELECT p12_path, p12_password FROM sri_config LIMIT 1").fetchone()
        conn.close()

        if not v or not v[0]:
            return messagebox.showwarning("Aviso",
                "Primero genere el XML (paso 1).")
        if not os.path.exists(v[0]):
            return messagebox.showerror("Error",
                f"Archivo XML no encontrado:\n{v[0]}")
        if not cfg or not cfg[0]:
            return messagebox.showwarning("Aviso",
                "Configure el certificado .p12 en la pestaña 'Configuración SRI'.")
        if not os.path.exists(cfg[0]):
            return messagebox.showerror("Error",
                f"Certificado .p12 no encontrado:\n{cfg[0]}")

        try:
            from modules.sri_firma import firmar_xml
            with open(v[0], "rb") as f:
                xml_original = f.read()
            xml_firmado = firmar_xml(xml_original, cfg[0], cfg[1] or "")

            # Guardar XML firmado
            ruta_firmado = v[0].replace(".xml", "_firmado.xml")
            with open(ruta_firmado, "wb") as f:
                f.write(xml_firmado)

            conn2 = get_connection()
            conn2.execute("UPDATE ventas SET sri_xml_path=?, sri_estado='FIRMADO' WHERE id=?",
                          (ruta_firmado, self._sel_id))
            conn2.commit(); conn2.close()

            self._load_facturas()
            self._status_var.set(f"XML firmado: {ruta_firmado}")
            messagebox.showinfo("Firmado", "XML firmado digitalmente.\nListo para enviar al SRI.")
        except Exception as e:
            messagebox.showerror("Error al firmar", str(e))

    # ── 3. Enviar al SRI ──────────────────────────────────────────
    def _enviar_sri(self):
        if not self._check_sel(): return
        conn = get_connection()
        v   = conn.execute("SELECT sri_xml_path, sri_clave_acceso, sri_ambiente FROM ventas WHERE id=?",
                           (self._sel_id,)).fetchone()
        conn.close()

        if not v or not v[0]:
            return messagebox.showwarning("Aviso","Primero genere y firme el XML.")

        xml_path = v[0]
        if not os.path.exists(xml_path):
            return messagebox.showerror("Error", f"XML no encontrado:\n{xml_path}")

        ambiente = v[2] or "PRUEBAS"
        self._status_var.set("Enviando al SRI... espere...")
        self.update()

        def _enviar():
            try:
                with open(xml_path, "rb") as f:
                    xml_bytes = f.read()
                resultado = enviar_comprobante(xml_bytes, ambiente)
                estado_sri = resultado.get("estado","ERROR")
                nuevo_estado = "ENVIADA" if estado_sri == "RECIBIDA" else "RECHAZADA"

                conn2 = get_connection()
                conn2.execute("UPDATE ventas SET sri_estado=? WHERE id=?",
                              (nuevo_estado, self._sel_id))
                conn2.commit(); conn2.close()

                self.after(0, self._load_facturas)
                if nuevo_estado == "ENVIADA":
                    self.after(0, lambda: self._status_var.set(
                        "Enviado correctamente. Ahora consulte la autorización (paso 4)."))
                    self.after(0, lambda: messagebox.showinfo("Enviado al SRI",
                        f"Estado: {estado_sri}\n{resultado.get('mensaje','')}"))
                else:
                    errores = "\n".join(resultado.get("errores",[]))
                    self.after(0, lambda: messagebox.showerror("Rechazado por SRI",
                        f"Estado: {estado_sri}\n{resultado.get('mensaje','')}\n\n{errores}"))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error de envío", str(e)))

        threading.Thread(target=_enviar, daemon=True).start()

    # ── 4. Consultar autorización ─────────────────────────────────
    def _consultar_auth(self):
        if not self._check_sel(): return
        conn = get_connection()
        v = conn.execute("SELECT sri_clave_acceso, sri_ambiente FROM ventas WHERE id=?",
                         (self._sel_id,)).fetchone()
        conn.close()

        if not v or not v[0]:
            return messagebox.showwarning("Aviso","Esta factura no tiene clave de acceso.")

        self._status_var.set("Consultando autorización en SRI...")
        self.update()

        def _consultar():
            try:
                res = consultar_autorizacion(v[0], v[1] or "PRUEBAS")
                conn2 = get_connection()
                if res["autorizado"]:
                    conn2.execute("""UPDATE ventas SET
                        sri_estado='AUTORIZADA',
                        sri_numero_autorizacion=?,
                        sri_fecha_autorizacion=?
                        WHERE id=?""",
                        (res["numero_autorizacion"],
                         res["fecha_autorizacion"],
                         self._sel_id))
                    conn2.commit(); conn2.close()
                    self.after(0, self._load_facturas)
                    self.after(0, lambda: self._status_var.set(
                        f"AUTORIZADA - N.: {res['numero_autorizacion']}"))
                    self.after(0, lambda: messagebox.showinfo("AUTORIZADA",
                        f"La factura fue AUTORIZADA por el SRI.\n\n"
                        f"N. Autorizacion: {res['numero_autorizacion']}\n"
                        f"Fecha: {res['fecha_autorizacion']}"))
                else:
                    conn2.close()
                    self.after(0, lambda: messagebox.showwarning("No autorizada",
                        f"Estado: {res.get('estado','N/A')}\n{res.get('mensaje','')}"))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("Error consulta", str(e)))

        threading.Thread(target=_consultar, daemon=True).start()

    # ── Ver RIDE ──────────────────────────────────────────────────
    def _ver_ride(self):
        if not self._check_sel(): return
        try:
            ride_txt = generar_ride_texto(self._sel_id)
        except Exception as e:
            return messagebox.showerror("Error", str(e))

        win = ctk.CTkToplevel(self)
        win.title("RIDE - Comprobante Electronico")
        win.geometry("640px" if False else "680x680")
        win.configure(fg_color=COLORS["bg_dark"])
        win.grab_set()

        ctk.CTkLabel(win, text="RIDE - Representacion Impresa",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(14,6))

        txt_frame = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=8)
        txt_frame.pack(fill="both", expand=True, padx=15, pady=(0,10))

        import tkinter as tk
        txt = tk.Text(txt_frame, bg=COLORS["bg_card"], fg=COLORS["text_primary"],
                      font=("Courier New", 9), wrap="none",
                      relief="flat", bd=0,
                      selectbackground=COLORS["primary"])
        sb_y = tk.Scrollbar(txt_frame, orient="vertical",   command=txt.yview)
        sb_x = tk.Scrollbar(txt_frame, orient="horizontal", command=txt.xview)
        txt.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)
        sb_y.pack(side="right",  fill="y")
        sb_x.pack(side="bottom", fill="x")
        txt.pack(fill="both", expand=True, padx=6, pady=6)
        txt.insert("1.0", ride_txt)
        txt.configure(state="disabled")

        bf = ctk.CTkFrame(win, fg_color="transparent")
        bf.pack(fill="x", padx=15, pady=(0,12))

        def guardar_txt():
            ruta = filedialog.asksaveasfilename(
                title="Guardar RIDE",
                defaultextension=".txt",
                initialfile=f"RIDE_{self._sel_id}.txt",
                filetypes=[("Texto","*.txt"),("Todos","*.*")])
            if ruta:
                with open(ruta,"w",encoding="utf-8") as f:
                    f.write(ride_txt)
                messagebox.showinfo("Guardado", f"RIDE guardado:\n{ruta}")

        action_button(bf, "Guardar .txt", guardar_txt, "success", icon="", width=140
                      ).pack(side="left", padx=4)
        action_button(bf, "Cerrar", win.destroy, "primary", width=100
                      ).pack(side="right", padx=4)

    # ══════════════════════════════════════════════════════════════
    #  TAB 2 — Configuración SRI
    # ══════════════════════════════════════════════════════════════
    def _build_config(self, parent):
        scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=10, pady=10)

        # Indicador de ambiente
        amb_frame = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=10)
        amb_frame.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(amb_frame, text="Ambiente de facturación",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=15, pady=(12,4))

        conn = get_connection()
        cfg_row = conn.execute("SELECT * FROM sri_config LIMIT 1").fetchone()
        conn.close()
        cfg = dict(cfg_row) if cfg_row else {}

        self._amb_var = ctk.StringVar(value=cfg.get("ambiente","PRUEBAS"))
        amb_row = ctk.CTkFrame(amb_frame, fg_color="transparent")
        amb_row.pack(fill="x", padx=15, pady=(0,12))

        for lbl, val, color in [("PRUEBAS","PRUEBAS","#f59e0b"),
                                  ("PRODUCCION","PRODUCCION","#34d399")]:
            rb = ctk.CTkRadioButton(amb_row, text=lbl, variable=self._amb_var,
                                    value=val, text_color=color,
                                    font=ctk.CTkFont(size=12, weight="bold"))
            rb.pack(side="left", padx=12)

        ctk.CTkLabel(amb_frame,
                     text="Use PRUEBAS hasta validar con el SRI. Cambie a PRODUCCION solo cuando le autoricen.",
                     font=ctk.CTkFont(size=10), text_color=COLORS["text_muted"]
                     ).pack(anchor="w", padx=15, pady=(0,8))

        # Datos del emisor
        em_frame = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=10)
        em_frame.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(em_frame, text="Datos del Emisor",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", padx=15, pady=(12,6))

        form = ctk.CTkFrame(em_frame, fg_color="transparent")
        form.pack(fill="x", padx=15, pady=(0,12))
        form.grid_columnconfigure((0,1), weight=1)

        campos = [
            ("ruc_emisor",                "RUC Emisor *",              0, 0),
            ("razon_social",              "Razón Social *",             0, 1),
            ("nombre_comercial",          "Nombre Comercial",           1, 0),
            ("direccion_matriz",          "Dirección Matriz",           1, 1),
            ("direccion_establecimiento", "Dirección Establecimiento",  2, 0),
            ("codigo_establecimiento",    "Código Establecimiento",     2, 1),
            ("codigo_punto_emision",      "Código Punto Emisión",       3, 0),
            ("secuencial_actual",         "Secuencial actual",          3, 1),
        ]
        self._cfg_entries = {}
        for key, label, row, col in campos:
            ctk.CTkLabel(form, text=label,
                         font=ctk.CTkFont(size=11, weight="bold"),
                         text_color=COLORS["text_secondary"]
                         ).grid(row=row*2, column=col, sticky="w", padx=8, pady=(6,2))
            e = ctk.CTkEntry(form, height=34, corner_radius=6,
                             fg_color=COLORS["bg_input"], border_color=COLORS["border"])
            e.insert(0, str(cfg.get(key, "")))
            e.grid(row=row*2+1, column=col, sticky="ew", padx=8, pady=(0,4))
            self._cfg_entries[key] = e

        # Certificado .p12
        cert_frame = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=10)
        cert_frame.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(cert_frame, text="Certificado de Firma Digital (.p12)",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", padx=15, pady=(12,6))

        ctk.CTkLabel(cert_frame,
                     text="Obtenga su certificado en: BCE (Banco Central), Security Data o ANF Ecuador",
                     font=ctk.CTkFont(size=10), text_color=COLORS["text_muted"]
                     ).pack(anchor="w", padx=15, pady=(0,8))

        p12_row = ctk.CTkFrame(cert_frame, fg_color="transparent")
        p12_row.pack(fill="x", padx=15, pady=(0,4))

        self._p12_path_var = ctk.StringVar(value=cfg.get("p12_path",""))
        p12_entry = ctk.CTkEntry(p12_row, textvariable=self._p12_path_var,
                                  height=34, fg_color=COLORS["bg_input"],
                                  border_color=COLORS["border"],
                                  placeholder_text="Ruta al archivo .p12")
        p12_entry.pack(side="left", fill="x", expand=True, padx=(0,8))

        def seleccionar_p12():
            f = filedialog.askopenfilename(
                title="Seleccionar certificado .p12",
                filetypes=[("Certificado P12","*.p12 *.pfx"),("Todos","*.*")])
            if f: self._p12_path_var.set(f)

        action_button(p12_row, "Buscar...", seleccionar_p12,
                      "primary", icon="", width=110).pack(side="right")

        ctk.CTkLabel(cert_frame, text="Contraseña del certificado:",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]
                     ).pack(anchor="w", padx=15, pady=(8,2))
        self._p12_pwd = ctk.CTkEntry(cert_frame, show="*", height=34,
                                      fg_color=COLORS["bg_input"],
                                      border_color=COLORS["border"])
        self._p12_pwd.insert(0, cfg.get("p12_password",""))
        self._p12_pwd.pack(fill="x", padx=15, pady=(0,12))

        # Botón guardar
        ctk.CTkButton(scroll, text="Guardar Configuracion SRI",
                      command=self._guardar_config,
                      height=42, fg_color=COLORS["primary"],
                      hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13, weight="bold")
                      ).pack(fill="x", pady=8)

    def _guardar_config(self):
        conn = get_connection()
        cfg_row = conn.execute("SELECT id FROM sri_config LIMIT 1").fetchone()
        vals = {k: e.get() for k, e in self._cfg_entries.items()}
        vals["ambiente"]    = self._amb_var.get()
        vals["p12_path"]    = self._p12_path_var.get()
        vals["p12_password"]= self._p12_pwd.get()

        if cfg_row:
            sets = ", ".join(f"{k}=?" for k in vals)
            conn.execute(f"UPDATE sri_config SET {sets} WHERE id=?",
                         list(vals.values()) + [cfg_row[0]])
        else:
            conn.execute("""INSERT INTO sri_config
                (ruc_emisor,razon_social,nombre_comercial,
                 direccion_matriz,direccion_establecimiento,
                 codigo_establecimiento,codigo_punto_emision,
                 secuencial_actual,ambiente,p12_path,p12_password)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                [vals.get(k,"") for k in [
                 "ruc_emisor","razon_social","nombre_comercial",
                 "direccion_matriz","direccion_establecimiento",
                 "codigo_establecimiento","codigo_punto_emision",
                 "secuencial_actual","ambiente","p12_path","p12_password"]])
        conn.commit(); conn.close()
        messagebox.showinfo("Guardado", "Configuración SRI guardada correctamente.")

    # ══════════════════════════════════════════════════════════════
    #  TAB 3 — Guía de uso
    # ══════════════════════════════════════════════════════════════
    def _build_guia(self, parent):
        scroll = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=15, pady=10)

        guia = [
            ("PROCESO COMPLETO - 4 PASOS", None, "titulo"),
            ("Paso 1 - Generar XML", "Seleccione una factura de la lista y haga clic en 'Generar XML'. Esto crea el archivo XML con la estructura requerida por el SRI y calcula la clave de acceso de 49 digitos.", "paso"),
            ("Paso 2 - Firmar XML", "Firma el XML con su certificado digital .p12. Obtenga su certificado en el BCE (Banco Central del Ecuador), Security Data o ANF. Configure la ruta en la pestana Configuracion SRI.", "paso"),
            ("Paso 3 - Enviar al SRI", "Envia el XML firmado al webservice del SRI. En ambiente PRUEBAS puede enviar sin datos reales. El SRI responde RECIBIDA o DEVUELTA.", "paso"),
            ("Paso 4 - Consultar Autorizacion", "Despues de enviar, consulte la autorizacion. El SRI devuelve el numero de autorizacion de 49 digitos y la fecha.", "paso"),
            ("REQUISITOS PREVIOS", None, "titulo"),
            ("Certificado .p12", "Emitido por: BCE, Security Data o ANF Ecuador. Vigencia: 2 años. Costo: aproximadamente $25-50 USD.", "req"),
            ("Registro en SRI", "Regístrese como emisor en: https://sri.gob.ec > Servicios en línea > Comprobantes electrónicos.", "req"),
            ("Ambiente de pruebas", "El SRI provee un ambiente de PRUEBAS gratuito. Use datos reales de su empresa pero facturas ficticias para validar.", "req"),
            ("NOTAS IMPORTANTES", None, "titulo"),
            ("Numeracion", "El numero de factura electronica sigue el formato: 001-001-000000001 (establecimiento-emision-secuencial).", "nota"),
            ("RIDE", "La Representacion Impresa (RIDE) es el comprobante que entrega al cliente. Contiene la clave de acceso en texto.", "nota"),
            ("Archivos XML", f"Los XML se guardan en la carpeta 'sri_xml' junto al ejecutable.", "nota"),
        ]

        for texto, detalle, tipo in guia:
            if tipo == "titulo":
                ctk.CTkLabel(scroll, text=texto,
                             font=ctk.CTkFont(size=14, weight="bold"),
                             text_color=COLORS["accent"]).pack(anchor="w", pady=(16,4))
                ctk.CTkFrame(scroll, height=1, fg_color=COLORS["primary"]).pack(fill="x", pady=(0,8))
            else:
                card = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=8)
                card.pack(fill="x", pady=4)
                colors_tipo = {"paso":"#60a5fa","req":"#f59e0b","nota":"#94a3b8"}
                ctk.CTkLabel(card, text=texto,
                             font=ctk.CTkFont(size=12, weight="bold"),
                             text_color=colors_tipo.get(tipo, COLORS["text_primary"])
                             ).pack(anchor="w", padx=14, pady=(10,2))
                if detalle:
                    ctk.CTkLabel(card, text=detalle,
                                 font=ctk.CTkFont(size=11),
                                 text_color=COLORS["text_secondary"],
                                 wraplength=680, anchor="w", justify="left"
                                 ).pack(anchor="w", padx=14, pady=(0,10))
