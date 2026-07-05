import customtkinter as ctk
from tkinter import messagebox
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection
from modules.widgets import *

class ProveedoresFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self.sel_id = None
        self._build()
        self._load()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(hdr, text="🏭  Proveedores",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        action_button(hdr, "Nuevo Proveedor", self._nuevo, "primary", icon="➕").pack(side="right")

        sf, _ = search_bar(self, self._search)
        sf.pack(fill="x", pady=(0,8))

        cols = ["ID","Código","Nombre","RUC","Teléfono","Email","Contacto"]
        widths = {"ID":45,"Código":80,"Nombre":180,"RUC":120,"Teléfono":100,"Email":160,"Contacto":120}
        tf, self.tree = styled_treeview(self, cols, widths)
        tf.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.pack(pady=10)
        action_button(bf, "Ver Historial", self._historial, "warning", icon="📋", width=140).pack(side="left", padx=4)
        action_button(bf, "Editar", self._editar, "primary", icon="✏️").pack(side="left", padx=4)
        action_button(bf, "Eliminar", self._eliminar, "danger", icon="🗑️").pack(side="left", padx=4)

    def _load(self, filtro=""):
        for i in self.tree.get_children(): self.tree.delete(i)
        conn = get_connection()
        c = conn.cursor()
        c.execute("""SELECT id,codigo,nombre,cedula_ruc,telefono,email,contacto 
                     FROM proveedores WHERE nombre LIKE ? OR codigo LIKE ?
                     ORDER BY nombre""", (f"%{filtro}%", f"%{filtro}%"))
        for r in c.fetchall():
            self.tree.insert("", "end", iid=r[0],
                             values=(r[0],r[1],r[2],r[3] or "",r[4] or "",r[5] or "",r[6] or ""))
        conn.close()

    def _search(self, txt): self._load(txt)
    def _on_select(self, _):
        sel = self.tree.selection()
        self.sel_id = int(sel[0]) if sel else None

    def _nuevo(self): self._open_form()

    def _editar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un proveedor.")
            return
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM proveedores WHERE id=?", (self.sel_id,))
        data = dict(c.fetchone())
        conn.close()
        self._open_form(data)

    def _open_form(self, data=None):
        win = ctk.CTkToplevel(self)
        win.title("Nuevo Proveedor" if not data else "Editar Proveedor")
        win.geometry("460x560")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])
        win.resizable(False, False)

        ctk.CTkLabel(win, text="🏭  " + ("Nuevo Proveedor" if not data else "Editar Proveedor"),
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(20,10))

        form = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        form.pack(padx=20, fill="x")
        form.grid_columnconfigure((0,1), weight=1)

        e_cod = form_field(form, "Código *", 0, 0, "PROV001", 180)
        e_nom = form_field(form, "Nombre *", 0, 1, "Distribuidora ABC", 180)
        e_ruc = form_field(form, "RUC / Cédula", 1, 0, "1791234567001", 180)
        e_tel = form_field(form, "Teléfono", 1, 1, "022345678", 180)
        e_email = form_field(form, "Email", 2, 0, "proveedor@email.com", 180)
        e_contacto = form_field(form, "Persona contacto", 2, 1, "Sr. García", 180)
        e_dir = form_field(form, "Dirección", 3, 0, "Zona Industrial", 180)

        if data:
            for e, k in [(e_cod,"codigo"),(e_nom,"nombre"),(e_ruc,"cedula_ruc"),
                         (e_tel,"telefono"),(e_email,"email"),(e_contacto,"contacto"),(e_dir,"direccion")]:
                e.insert(0, data.get(k,"") or "")

        def guardar():
            cod = e_cod.get().strip()
            nom = e_nom.get().strip()
            if not cod or not nom:
                messagebox.showwarning("Error", "Código y nombre son obligatorios.", parent=win)
                return
            conn = get_connection()
            c = conn.cursor()
            try:
                if data:
                    c.execute("""UPDATE proveedores SET codigo=?,nombre=?,cedula_ruc=?,
                                 telefono=?,email=?,contacto=?,direccion=? WHERE id=?""",
                              (cod,nom,e_ruc.get(),e_tel.get(),e_email.get(),e_contacto.get(),e_dir.get(),data["id"]))
                else:
                    c.execute("""INSERT INTO proveedores (codigo,nombre,cedula_ruc,telefono,email,contacto,direccion)
                                 VALUES (?,?,?,?,?,?,?)""",
                              (cod,nom,e_ruc.get(),e_tel.get(),e_email.get(),e_contacto.get(),e_dir.get()))
                conn.commit()
                messagebox.showinfo("Éxito", "Proveedor guardado.", parent=win)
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

    def _historial(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un proveedor.")
            return
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT nombre FROM proveedores WHERE id=?", (self.sel_id,))
        prov_nom = c.fetchone()[0]
        c.execute("""SELECT c.numero_factura, c.fecha, c.total, c.estado
                     FROM compras c WHERE c.proveedor_id=? ORDER BY c.fecha DESC""", (self.sel_id,))
        rows = c.fetchall()
        conn.close()

        win = ctk.CTkToplevel(self)
        win.title(f"Historial: {prov_nom}")
        win.geometry("560x400")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])

        ctk.CTkLabel(win, text=f"📋  Historial de Compras — {prov_nom}",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=15)

        cols = ["Factura","Fecha","Total","Estado"]
        widths = {"Factura":140,"Fecha":140,"Total":100,"Estado":100}
        tf, tree = styled_treeview(win, cols, widths, height=10)
        tf.pack(fill="both", expand=True, padx=15, pady=(0,15))

        total_general = 0
        for r in rows:
            tree.insert("", "end", values=(r[0], r[1][:16], f"${r[2]:.2f}", r[3]))
            total_general += r[2]

        ctk.CTkLabel(win, text=f"Total compras: ${total_general:.2f}",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=5)

    def _eliminar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un proveedor.")
            return
        if confirm_dialog("Eliminar", "¿Eliminar este proveedor?"):
            conn = get_connection()
            try:
                conn.execute("DELETE FROM proveedores WHERE id=?", (self.sel_id,))
                conn.commit()
                self.sel_id = None
                self._load()
            except:
                messagebox.showerror("Error", "No se puede eliminar, tiene compras registradas.")
            finally:
                conn.close()
