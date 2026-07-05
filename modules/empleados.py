import customtkinter as ctk
from tkinter import messagebox
import sys, os
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, siguiente_numero
from modules.widgets import *
from modules.nomina_calc import diferencia_fecha, REGIONES_DECIMO_CUARTO

TIPOS_CONTRATO = ["Indefinido", "Plazo Fijo", "Prueba", "Ocasional", "Por obra"]
REGIONES = list(REGIONES_DECIMO_CUARTO.keys())


def _parse_fecha(txt):
    try:
        y, m, d = [int(x) for x in txt.strip().split("-")]
        return date(y, m, d)
    except Exception:
        return None


class EmpleadosFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self.sel_id = None
        self._build()
        self._load()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(hdr, text="👔  Empleados",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        action_button(hdr, "Nuevo Empleado", self._nuevo, "primary", icon="➕").pack(side="right")

        sf, _ = search_bar(self, self._search)
        sf.pack(fill="x", pady=(0,8))

        cols = ["ID","Código","Cédula","Nombres","Cargo","Ingreso","Sueldo","Antigüedad","Estado"]
        widths = {"ID":40,"Código":75,"Cédula":95,"Nombres":190,"Cargo":120,
                  "Ingreso":90,"Sueldo":80,"Antigüedad":110,"Estado":70}
        tf, self.tree = styled_treeview(self, cols, widths)
        tf.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.tag_configure("inactivo", foreground="#f87171")

        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.pack(pady=10)
        action_button(bf, "Editar", self._editar, "primary", icon="✏️").pack(side="left", padx=4)
        action_button(bf, "Activar/Desactivar", self._toggle_activo, "warning", icon="🔁", width=160).pack(side="left", padx=4)
        action_button(bf, "Eliminar", self._eliminar, "danger", icon="🗑️").pack(side="left", padx=4)

    def _load(self, filtro=""):
        for i in self.tree.get_children(): self.tree.delete(i)
        conn = get_connection()
        c = conn.cursor()
        c.execute("""SELECT id,codigo,cedula,nombres,cargo,fecha_ingreso,sueldo,activo,fecha_salida
                     FROM empleados WHERE nombres LIKE ? OR codigo LIKE ? OR cedula LIKE ?
                     ORDER BY nombres""", (f"%{filtro}%",)*3)
        hoy = date.today()
        for r in c.fetchall():
            ing = _parse_fecha(r[5])
            if ing:
                a, m, _d = diferencia_fecha(ing, hoy if r[7] else (_parse_fecha(r[8]) or hoy))
                antig = f"{a}a {m}m"
            else:
                antig = "—"
            est = "✅ Activo" if r[7] else "❌ Inactivo"
            tag = "" if r[7] else "inactivo"
            self.tree.insert("", "end", iid=r[0], tags=(tag,),
                              values=(r[0], r[1], r[2], r[3], r[4] or "", r[5], f"${r[6]:.2f}", antig, est))
        conn.close()

    def _search(self, txt): self._load(txt)
    def _on_select(self, _):
        sel = self.tree.selection()
        self.sel_id = int(sel[0]) if sel else None

    def _nuevo(self): self._open_form()

    def _editar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un empleado.")
            return
        conn = get_connection()
        data = dict(conn.execute("SELECT * FROM empleados WHERE id=?", (self.sel_id,)).fetchone())
        conn.close()
        self._open_form(data)

    def _open_form(self, data=None):
        win = ctk.CTkToplevel(self)
        win.title("Nuevo Empleado" if not data else "Editar Empleado")
        win.geometry("480x680")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])
        win.resizable(False, False)

        ctk.CTkLabel(win, text="👔  " + ("Nuevo Empleado" if not data else "Editar Empleado"),
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(20,10))

        form = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        form.pack(padx=20, fill="x")
        form.grid_columnconfigure((0,1), weight=1)

        e_cod = form_field(form, "Código *", 0, 0, "EMP001", 190)
        e_ced = form_field(form, "Cédula *", 0, 1, "0700000000", 190)
        e_nom = form_field(form, "Nombres completos *", 1, 0, "Nombres y apellidos", 190)
        e_cargo = form_field(form, "Cargo", 1, 1, "Ej: Cajero, Bodeguero", 190)
        e_ing = form_field(form, "Fecha ingreso * (YYYY-MM-DD)", 2, 0, "2026-01-15", 190)
        e_sue = form_field(form, "Sueldo mensual *", 2, 1, "482.00", 190)

        ctk.CTkLabel(form, text="Tipo de contrato", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=6,column=0,sticky="w",padx=12,pady=(8,2))
        tipo_var = ctk.StringVar(value="Indefinido")
        ctk.CTkOptionMenu(form, variable=tipo_var, values=TIPOS_CONTRATO,
                          width=190, fg_color=COLORS["bg_input"]).grid(row=7,column=0,padx=12,pady=(0,6))

        ctk.CTkLabel(form, text="Región (décimo cuarto)", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=6,column=1,sticky="w",padx=12,pady=(8,2))
        region_var = ctk.StringVar(value="Costa y Galápagos")
        ctk.CTkOptionMenu(form, variable=region_var, values=REGIONES,
                          width=190, fg_color=COLORS["bg_input"]).grid(row=7,column=1,padx=12,pady=(0,6))

        ctk.CTkLabel(form, text="Fondo de reserva", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=8,column=0,sticky="w",padx=12,pady=(8,2))
        fr_var = ctk.StringVar(value="Mensualizado (se paga en el rol)")
        ctk.CTkOptionMenu(form, variable=fr_var,
                          values=["Mensualizado (se paga en el rol)", "Acumulado en el IESS"],
                          width=190, fg_color=COLORS["bg_input"]).grid(row=9,column=0,padx=12,pady=(0,6))

        e_banco = form_field(form, "Cuenta bancaria", 8, 1, "Banco y N° de cuenta", 190)
        e_tel = form_field(form, "Teléfono", 11, 0, "09XXXXXXXX", 190)
        e_dir = form_field(form, "Dirección", 11, 1, "Dirección domicilio", 190)

        if data:
            for e, k in [(e_cod,"codigo"),(e_ced,"cedula"),(e_nom,"nombres"),(e_cargo,"cargo"),
                         (e_ing,"fecha_ingreso"),(e_sue,"sueldo"),(e_banco,"cuenta_banco"),
                         (e_tel,"telefono"),(e_dir,"direccion")]:
                e.insert(0, str(data.get(k,"") or ""))
            tipo_var.set(data.get("tipo_contrato") or "Indefinido")
            region_var.set(data.get("region_decimo") or "Costa y Galápagos")
            fr_var.set("Mensualizado (se paga en el rol)" if data.get("fondo_reserva_mensual",1) else "Acumulado en el IESS")
        else:
            e_cod.insert(0, siguiente_numero("empleados","codigo","EMP"))

        def guardar():
            cod = e_cod.get().strip(); ced = e_ced.get().strip(); nom = e_nom.get().strip()
            fing = _parse_fecha(e_ing.get())
            try:
                sue = float(e_sue.get() or 0)
            except ValueError:
                messagebox.showwarning("Error", "El sueldo debe ser un número.", parent=win)
                return
            if not cod or not ced or not nom:
                messagebox.showwarning("Error", "Código, cédula y nombres son obligatorios.", parent=win)
                return
            if not fing:
                messagebox.showwarning("Error", "Fecha de ingreso inválida. Use YYYY-MM-DD.", parent=win)
                return
            fr_mensual = 1 if fr_var.get().startswith("Mensualizado") else 0
            conn = get_connection()
            c = conn.cursor()
            try:
                if data:
                    c.execute("""UPDATE empleados SET codigo=?,cedula=?,nombres=?,cargo=?,fecha_ingreso=?,
                                 sueldo=?,tipo_contrato=?,region_decimo=?,fondo_reserva_mensual=?,
                                 cuenta_banco=?,telefono=?,direccion=? WHERE id=?""",
                              (cod,ced,nom,e_cargo.get(),e_ing.get().strip(),sue,tipo_var.get(),
                               region_var.get(),fr_mensual,e_banco.get(),e_tel.get(),e_dir.get(),data["id"]))
                else:
                    c.execute("""INSERT INTO empleados (codigo,cedula,nombres,cargo,fecha_ingreso,sueldo,
                                 tipo_contrato,region_decimo,fondo_reserva_mensual,cuenta_banco,telefono,direccion)
                                 VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                              (cod,ced,nom,e_cargo.get(),e_ing.get().strip(),sue,tipo_var.get(),
                               region_var.get(),fr_mensual,e_banco.get(),e_tel.get(),e_dir.get()))
                conn.commit()
                messagebox.showinfo("Éxito", "Empleado guardado.", parent=win)
                win.destroy()
                self._load()
            except Exception as ex:
                messagebox.showerror("Error", str(ex), parent=win)
            finally:
                conn.close()

        ctk.CTkButton(win, text="💾  Guardar", command=guardar,
                      height=40, fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13, weight="bold")).pack(pady=20, padx=20, fill="x")

    def _toggle_activo(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un empleado.")
            return
        conn = get_connection()
        c = conn.cursor()
        row = c.execute("SELECT activo, nombres FROM empleados WHERE id=?", (self.sel_id,)).fetchone()
        nuevo_estado = 0 if row[0] else 1
        if nuevo_estado == 0:
            if not confirm_dialog("Confirmar", f"¿Desactivar a {row[1]}?\n\n"
                                   "Para registrar correctamente su salida con liquidación,\n"
                                   "use la pestaña 'Liquidaciones' del módulo Nómina."):
                conn.close()
                return
            c.execute("UPDATE empleados SET activo=0 WHERE id=?", (self.sel_id,))
        else:
            c.execute("UPDATE empleados SET activo=1, fecha_salida=NULL WHERE id=?", (self.sel_id,))
        conn.commit()
        conn.close()
        self._load()

    def _eliminar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un empleado.")
            return
        if confirm_dialog("Eliminar", "¿Eliminar este empleado definitivamente?\n"
                           "(Si ya tiene roles de pago o liquidaciones, mejor desactívelo en vez de eliminarlo.)"):
            conn = get_connection()
            try:
                conn.execute("DELETE FROM empleados WHERE id=?", (self.sel_id,))
                conn.commit()
                self.sel_id = None
                self._load()
            except Exception:
                messagebox.showerror("Error", "No se puede eliminar: tiene roles de pago o liquidaciones registradas. Desactívelo en su lugar.")
            finally:
                conn.close()
