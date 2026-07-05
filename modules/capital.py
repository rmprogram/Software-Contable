import customtkinter as ctk
from tkinter import messagebox
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, get_capital, registrar_movimiento_capital, verificar_password_admin
from modules.widgets import *


class CapitalFrame(ctk.CTkFrame):
    """Muestra el capital actual de la empresa y su historial de movimientos.
    El capital sube automáticamente con cada venta y baja con cada compra a
    proveedores. Un ajuste manual siempre requiere la contraseña de un
    usuario Administrador, sin importar el rol de quien esté conectado."""

    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._build()
        self._load()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(hdr, text="🏦  Capital de la Empresa",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        action_button(hdr, "Ajustar Capital", self._ajustar, "warning", icon="🔐").pack(side="right")

        # Tarjeta de saldo actual
        self._card_saldo = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], corner_radius=12)
        self._card_saldo.pack(fill="x", pady=(0, 14))
        ctk.CTkLabel(self._card_saldo, text="Capital disponible",
                     font=ctk.CTkFont(size=12), text_color=COLORS["text_secondary"]
                     ).pack(pady=(16, 2))
        self._lbl_saldo = ctk.CTkLabel(self._card_saldo, text="$0.00",
                                        font=ctk.CTkFont(size=34, weight="bold"),
                                        text_color=COLORS["accent"])
        self._lbl_saldo.pack(pady=(0, 6))
        ctk.CTkLabel(self._card_saldo,
                     text="Sube automáticamente con cada venta y baja con cada compra a proveedores.",
                     font=ctk.CTkFont(size=10), text_color=COLORS["text_muted"]
                     ).pack(pady=(0, 14))

        ctk.CTkLabel(self, text="📋  Historial de Movimientos",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", pady=(0, 6))

        cols = ["Tipo", "Monto", "Saldo Resultante", "Referencia", "Usuario", "Fecha"]
        widths = {"Tipo": 110, "Monto": 100, "Saldo Resultante": 130,
                  "Referencia": 180, "Usuario": 120, "Fecha": 140}
        tf, self.tree = styled_treeview(self, cols, widths)
        tf.pack(fill="both", expand=True)

    def _load(self):
        self._lbl_saldo.configure(text=f"${get_capital():,.2f}")
        for i in self.tree.get_children():
            self.tree.delete(i)
        conn = get_connection()
        rows = conn.execute("""
            SELECT cm.tipo, cm.monto, cm.saldo_resultante, cm.referencia, cm.fecha,
                   COALESCE(u.nombre,'—') as usuario
            FROM capital_movimientos cm
            LEFT JOIN usuarios u ON cm.usuario_id = u.id
            ORDER BY cm.fecha DESC, cm.id DESC LIMIT 300
        """).fetchall()
        conn.close()
        for r in rows:
            self.tree.insert("", "end", values=(
                r["tipo"], f"${r['monto']:+,.2f}", f"${r['saldo_resultante']:,.2f}",
                r["referencia"] or "", r["usuario"], r["fecha"][:16]
            ))

    def _ajustar(self):
        win = ctk.CTkToplevel(self)
        win.title("Ajustar Capital — Requiere Autorización")
        win.geometry("420x420")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])

        ctk.CTkLabel(win, text="🔐  Ajuste Manual de Capital",
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(18, 4))
        ctk.CTkLabel(win, text=f"Capital actual: ${get_capital():,.2f}",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(pady=(0, 12))

        card = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        card.pack(fill="x", padx=20)

        ctk.CTkLabel(card, text="Tipo de ajuste",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=12, pady=(12, 2))
        var_tipo = ctk.StringVar(value="Establecer nuevo valor")
        ctk.CTkOptionMenu(card, variable=var_tipo,
                           values=["Establecer nuevo valor", "Sumar", "Restar"],
                           height=32, fg_color=COLORS["bg_input"]).pack(fill="x", padx=12)

        ctk.CTkLabel(card, text="Monto $",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=12, pady=(10, 2))
        e_monto = ctk.CTkEntry(card, height=34, fg_color=COLORS["bg_input"],
                                border_color=COLORS["border"], placeholder_text="0.00")
        e_monto.pack(fill="x", padx=12)

        ctk.CTkLabel(card, text="Motivo (opcional)",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=12, pady=(10, 2))
        e_motivo = ctk.CTkEntry(card, height=34, fg_color=COLORS["bg_input"],
                                 border_color=COLORS["border"])
        e_motivo.pack(fill="x", padx=12, pady=(0, 12))

        ctk.CTkFrame(win, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=20, pady=(14, 10))

        ctk.CTkLabel(win, text="🔑  Contraseña de Administrador",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=20)
        e_pass = ctk.CTkEntry(win, height=36, fg_color=COLORS["bg_input"],
                               border_color=COLORS["accent"], border_width=2,
                               show="*", placeholder_text="Requerida para cualquier ajuste")
        e_pass.pack(fill="x", padx=20, pady=(4, 16))

        def confirmar():
            admin = verificar_password_admin(e_pass.get())
            if not admin:
                messagebox.showerror("Acceso denegado",
                                      "Contraseña de administrador incorrecta.", parent=win)
                return
            try:
                monto = float(e_monto.get())
            except ValueError:
                messagebox.showwarning("Error", "Ingrese un monto válido.", parent=win)
                return

            tipo_sel = var_tipo.get()
            actual = get_capital()
            if tipo_sel == "Establecer nuevo valor":
                delta = monto - actual
            elif tipo_sel == "Sumar":
                delta = monto
            else:
                delta = -monto

            motivo = e_motivo.get().strip() or f"Ajuste manual autorizado por {admin['nombre']}"
            nuevo = registrar_movimiento_capital(
                "Ajuste Manual", delta, motivo,
                usuario_id=self.usuario_actual["id"]
            )
            messagebox.showinfo("Capital actualizado",
                                 f"Nuevo capital: ${nuevo:,.2f}", parent=win)
            win.destroy()
            self._load()

        ctk.CTkButton(win, text="✅  Autorizar y Aplicar", command=confirmar, height=40,
                      fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13, weight="bold")).pack(padx=20, fill="x")
