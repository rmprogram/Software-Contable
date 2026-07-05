import customtkinter as ctk
from tkinter import messagebox
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, hash_password
from modules.widgets import COLORS, cargar_tema_guardado

class LoginWindow:
    def __init__(self):
        cargar_tema_guardado()
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title("SisContab - Iniciar Sesión")
        self.root.geometry("420x520")
        self.root.resizable(False, False)
        self.root.configure(fg_color=COLORS["bg_dark"])
        self._center(420, 520)

        self.usuario_logueado = None
        self._build_ui()

    def _center(self, w, h):
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _build_ui(self):
        # Logo/título
        frame_top = ctk.CTkFrame(self.root, fg_color="transparent")
        frame_top.pack(pady=40)

        ctk.CTkLabel(frame_top, text="📊", font=ctk.CTkFont(size=56)).pack()
        ctk.CTkLabel(frame_top, text="SisContab",
                     font=ctk.CTkFont(size=28, weight="bold"),
                     text_color=COLORS["accent"]).pack()
        ctk.CTkLabel(frame_top, text="Sistema Contable",
                     font=ctk.CTkFont(size=13),
                     text_color=COLORS["text_secondary"]).pack()

        # Card de login
        card = ctk.CTkFrame(self.root, fg_color=COLORS["bg_card"], corner_radius=16)
        card.pack(padx=40, fill="x")

        ctk.CTkLabel(card, text="Usuario", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"], anchor="w").pack(padx=24, pady=(24,4), fill="x")
        self.entry_user = ctk.CTkEntry(card, placeholder_text="Ingrese su usuario",
                                       height=42, corner_radius=8,
                                       border_color=COLORS["border"], fg_color=COLORS["bg_input"])
        self.entry_user.pack(padx=24, fill="x")

        ctk.CTkLabel(card, text="Contraseña", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"], anchor="w").pack(padx=24, pady=(14,4), fill="x")
        self.entry_pass = ctk.CTkEntry(card, placeholder_text="Ingrese su contraseña",
                                       show="•", height=42, corner_radius=8,
                                       border_color=COLORS["border"], fg_color=COLORS["bg_input"])
        self.entry_pass.pack(padx=24, fill="x")
        self.entry_pass.bind("<Return>", lambda e: self._login())

        self.btn_login = ctk.CTkButton(card, text="Ingresar al Sistema",
                                       height=44, corner_radius=8,
                                       fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
                                       font=ctk.CTkFont(size=14, weight="bold"),
                                       command=self._login)
        self.btn_login.pack(padx=24, pady=24, fill="x")

        ctk.CTkLabel(self.root, text="Usuario: admin  |  Contraseña: admin123",
                     font=ctk.CTkFont(size=10),
                     text_color=COLORS["text_muted"]).pack(pady=16)

    def _login(self):
        username = self.entry_user.get().strip()
        password = self.entry_pass.get().strip()

        if not username or not password:
            messagebox.showwarning("Campos vacíos", "Ingrese usuario y contraseña.")
            return

        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM usuarios WHERE username=? AND password=? AND activo=1",
                  (username, hash_password(password)))
        user = c.fetchone()
        conn.close()

        if user:
            self.usuario_logueado = dict(user)
            self.root.destroy()
        else:
            messagebox.showerror("Error", "Usuario o contraseña incorrectos.")
            self.entry_pass.delete(0, "end")

    def run(self):
        self.root.mainloop()
        return self.usuario_logueado
