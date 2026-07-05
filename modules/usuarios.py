import customtkinter as ctk
from tkinter import messagebox
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, hash_password
from modules.widgets import *

ROLES = ["Administrador", "Contador", "Cajero"]

class UsuariosFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self.sel_id = None
        self._build()
        self._load()

    def _build(self):
        # Header
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0,12))
        ctk.CTkLabel(hdr, text="👥  Gestión de Usuarios",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")

        if self.usuario_actual["rol"] == "Administrador":
            action_button(hdr, "Nuevo Usuario", self._nuevo, "primary", icon="➕").pack(side="right")

        # Search
        sf, _ = search_bar(self, self._search)
        sf.pack(fill="x", pady=(0,8))

        # Tabla
        cols = ["ID","Nombre","Usuario","Rol","Estado","Creado"]
        widths = {"ID":50,"Nombre":200,"Usuario":130,"Rol":120,"Estado":80,"Creado":150}
        tf, self.tree = styled_treeview(self, cols, widths)
        tf.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        if self.usuario_actual["rol"] == "Administrador":
            bf = ctk.CTkFrame(self, fg_color="transparent")
            bf.pack(pady=10)
            action_button(bf, "Editar", self._editar, "primary", icon="✏️").pack(side="left", padx=4)
            action_button(bf, "Activar/Desactivar", self._toggle, "warning", icon="🔄", width=160).pack(side="left", padx=4)
            action_button(bf, "Eliminar", self._eliminar, "danger", icon="🗑️").pack(side="left", padx=4)

    def _load(self, filtro=""):
        for i in self.tree.get_children():
            self.tree.delete(i)
        conn = get_connection()
        c = conn.cursor()
        q = "SELECT id,nombre,username,rol,activo,creado FROM usuarios WHERE nombre LIKE ? OR username LIKE ? ORDER BY id"
        c.execute(q, (f"%{filtro}%", f"%{filtro}%"))
        for r in c.fetchall():
            estado = "✅ Activo" if r[4] else "❌ Inactivo"
            self.tree.insert("", "end", iid=r[0], values=(r[0],r[1],r[2],r[3],estado,r[5][:16]))
        conn.close()

    def _search(self, txt): self._load(txt)
    def _on_select(self, _):
        sel = self.tree.selection()
        self.sel_id = int(sel[0]) if sel else None

    def _nuevo(self):
        self._open_form()

    def _editar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un usuario.")
            return
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM usuarios WHERE id=?", (self.sel_id,))
        u = dict(c.fetchone())
        conn.close()
        self._open_form(u)

    def _open_form(self, data=None):
        win = ctk.CTkToplevel(self)
        win.title("Nuevo Usuario" if not data else "Editar Usuario")
        win.geometry("400x480")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])
        win.resizable(False, False)

        ctk.CTkLabel(win, text="Usuario" if not data else "Editar Usuario",
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(20,10))

        form = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        form.pack(padx=20, fill="x")

        e_nombre = form_field(form, "Nombre completo", 0, placeholder="Ej: Juan Pérez")
        e_user = form_field(form, "Nombre de usuario", 1, placeholder="Ej: jperez")
        e_pass = form_field(form, "Contraseña", 2, placeholder="Mínimo 6 caracteres", show="•")
        ctk.CTkLabel(form, text="Rol", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=6, column=0, sticky="w", padx=8, pady=(8,2))
        rol_var = ctk.StringVar(value=data["rol"] if data else "Cajero")
        ctk.CTkOptionMenu(form, variable=rol_var, values=ROLES,
                          width=220, height=36, fg_color=COLORS["bg_input"]).grid(row=7, column=0, sticky="ew", padx=8)

        if data:
            e_nombre.insert(0, data["nombre"])
            e_user.insert(0, data["username"])
            e_pass.configure(placeholder_text="Dejar vacío para no cambiar")

        def guardar():
            nom = e_nombre.get().strip()
            usr = e_user.get().strip()
            pwd = e_pass.get().strip()
            rol = rol_var.get()
            if not nom or not usr:
                messagebox.showwarning("Error", "Nombre y usuario son obligatorios.", parent=win)
                return
            if not data and not pwd:
                messagebox.showwarning("Error", "Ingrese una contraseña.", parent=win)
                return
            conn = get_connection()
            c = conn.cursor()
            try:
                if data:
                    if pwd:
                        c.execute("UPDATE usuarios SET nombre=?,username=?,password=?,rol=? WHERE id=?",
                                  (nom, usr, hash_password(pwd), rol, data["id"]))
                    else:
                        c.execute("UPDATE usuarios SET nombre=?,username=?,rol=? WHERE id=?",
                                  (nom, usr, rol, data["id"]))
                else:
                    c.execute("INSERT INTO usuarios (nombre,username,password,rol) VALUES (?,?,?,?)",
                              (nom, usr, hash_password(pwd), rol))
                conn.commit()
                messagebox.showinfo("Éxito", "Usuario guardado.", parent=win)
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

    def _toggle(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un usuario.")
            return
        if self.sel_id == self.usuario_actual["id"]:
            messagebox.showwarning("Aviso", "No puede desactivar su propia cuenta.")
            return
        conn = get_connection()
        c = conn.cursor()
        c.execute("UPDATE usuarios SET activo = CASE WHEN activo=1 THEN 0 ELSE 1 END WHERE id=?", (self.sel_id,))
        conn.commit()
        conn.close()
        self._load()

    def _eliminar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione un usuario.")
            return
        if self.sel_id == self.usuario_actual["id"]:
            messagebox.showwarning("Aviso", "No puede eliminar su propia cuenta.")
            return
        if confirm_dialog("Eliminar", "¿Eliminar este usuario?"):
            conn = get_connection()
            conn.execute("DELETE FROM usuarios WHERE id=?", (self.sel_id,))
            conn.commit()
            conn.close()
            self.sel_id = None
            self._load()
