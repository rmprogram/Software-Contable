import customtkinter as ctk
from tkinter import messagebox
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection
from modules.widgets import *

class ClientesFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self.sel_id = None
        self._build()
        self._load()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(hdr, text="🧑‍💼  Clientes",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        action_button(hdr, "Nuevo Cliente", self._nuevo, "primary", icon="➕").pack(side="right")

        sf, _ = search_bar(self, self._search)
        sf.pack(fill="x", pady=(0,8))

        cols = ["ID","Código","Nombre","Cédula/RUC","Teléfono","Dirección","Estado"]
        widths = {"ID":45,"Código":80,"Nombre":180,"Cédula/RUC":120,"Teléfono":100,"Dirección":200,"Estado":70}
        tf, self.tree = styled_treeview(self, cols, widths)
        tf.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.pack(pady=10)
        action_button(bf, "Editar", self._editar, "primary", icon="✏️").pack(side="left", padx=4)
        action_button(bf, "Eliminar", self._eliminar, "danger", icon="🗑️").pack(side="left", padx=4)

    def _load(self, filtro=""):
        for i in self.tree.get_children(): self.tree.delete(i)
        conn = get_connection()
        c = conn.cursor()
        c.execute("""SELECT id,codigo,nombre,cedula_ruc,telefono,direccion,activo 
                     FROM clientes WHERE nombre LIKE ? OR codigo LIKE ? OR cedula_ruc LIKE ?
                     ORDER BY nombre""",
                  (f"%{filtro}%",)*3)
        for r in c.fetchall():
            est = "✅" if r[6] else "❌"
            self.tree.insert("", "end", iid=r[0], values=(r[0],r[1],r[2],r[3] or "",r[4] or "",r[5] or "",est))
        conn.close()

    def _search(self, txt): self._load(txt)
    def _on_select(self, _):
        sel = self.tree.selection()
        self.sel_id = int(sel[0]) if sel else None

    def _nuevo(self): self._open_form()

    def _editar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un cliente.")
            return
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM clientes WHERE id=?", (self.sel_id,))
        data = dict(c.fetchone())
        conn.close()
        self._open_form(data)

    def _open_form(self, data=None):
        win = ctk.CTkToplevel(self)
        win.title("Nuevo Cliente" if not data else "Editar Cliente")
        win.geometry("460x520")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])
        win.resizable(False, False)

        ctk.CTkLabel(win, text="🧑‍💼  " + ("Nuevo Cliente" if not data else "Editar Cliente"),
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(20,10))

        form = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        form.pack(padx=20, fill="x")
        form.grid_columnconfigure(0, weight=1)
        form.grid_columnconfigure(1, weight=1)

        e_cod = form_field(form, "Código *", 0, 0, "CLI001", 180)
        e_nom = form_field(form, "Nombre completo *", 0, 1, "Juan Pérez", 180)
        e_ced = form_field(form, "Cédula / RUC", 1, 0, "1712345678", 180)
        e_tel = form_field(form, "Teléfono", 1, 1, "0991234567", 180)
        e_dir = form_field(form, "Dirección", 2, 0, "Av. Principal 123", 180)
        e_email = form_field(form, "Email", 2, 1, "cliente@email.com", 180)

        if data:
            e_cod.insert(0, data.get("codigo",""))
            e_nom.insert(0, data.get("nombre",""))
            e_ced.insert(0, data.get("cedula_ruc","") or "")
            e_tel.insert(0, data.get("telefono","") or "")
            e_dir.insert(0, data.get("direccion","") or "")
            e_email.insert(0, data.get("email","") or "")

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
                    c.execute("""UPDATE clientes SET codigo=?,nombre=?,cedula_ruc=?,
                                 telefono=?,direccion=?,email=? WHERE id=?""",
                              (cod,nom,e_ced.get(),e_tel.get(),e_dir.get(),e_email.get(),data["id"]))
                else:
                    c.execute("""INSERT INTO clientes (codigo,nombre,cedula_ruc,telefono,direccion,email)
                                 VALUES (?,?,?,?,?,?)""",
                              (cod,nom,e_ced.get(),e_tel.get(),e_dir.get(),e_email.get()))
                conn.commit()
                messagebox.showinfo("Éxito", "Cliente guardado.", parent=win)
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

    def _eliminar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un cliente.")
            return
        if confirm_dialog("Eliminar", "¿Eliminar este cliente?"):
            conn = get_connection()
            try:
                conn.execute("DELETE FROM clientes WHERE id=?", (self.sel_id,))
                conn.commit()
                self.sel_id = None
                self._load()
            except:
                messagebox.showerror("Error", "No se puede eliminar, tiene ventas registradas.")
            finally:
                conn.close()
