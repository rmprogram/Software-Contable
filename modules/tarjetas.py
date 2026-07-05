import customtkinter as ctk
from tkinter import messagebox, filedialog
import sys, os, tempfile
from PIL import Image, ImageTk
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, generar_numero_tarjeta
from modules.widgets import *
from modules.codigos_barras import gen_code128

from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors as rl_colors


def exportar_pdf_tarjeta(numero, titular, saldo, ruta):
    """Genera una hoja A4 con una 'tarjeta' imprimible (tamaño similar a una
    tarjeta bancaria) con el número en texto y en código de barras, lista
    para recortar y usar como forma de pago simulada en el POS."""
    c = rl_canvas.Canvas(ruta, pagesize=A4)
    W, H = A4

    cw, ch = 90*mm, 56*mm           # tamaño tipo tarjeta bancaria + margen
    x = (W - cw) / 2
    y = H - 60*mm - ch

    # Marco de la tarjeta con esquinas redondeadas
    c.setFillColor(rl_colors.HexColor("#1e293b"))
    c.roundRect(x, y, cw, ch, 6*mm, fill=1, stroke=0)

    c.setFillColor(rl_colors.HexColor("#818cf8"))
    c.setFont("Helvetica-Bold", 15)
    c.drawString(x + 8*mm, y + ch - 12*mm, "SisContab")
    c.setFillColor(rl_colors.white)
    c.setFont("Helvetica", 8)
    c.drawString(x + 8*mm, y + ch - 17*mm, "TARJETA DIGITAL INTERNA")

    # Código de barras
    img = gen_code128(numero)
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    img.save(tmp.name); tmp.close()
    bw, bh = cw - 16*mm, 18*mm
    c.drawImage(tmp.name, x + 8*mm, y + 15*mm, width=bw, height=bh,
                preserveAspectRatio=True, anchor="c")
    os.unlink(tmp.name)

    c.setFillColor(rl_colors.white)
    c.setFont("Courier-Bold", 13)
    c.drawString(x + 8*mm, y + 9*mm, " ".join(numero[i:i+4] for i in range(0, len(numero), 4)))

    c.setFillColor(rl_colors.HexColor("#94a3b8"))
    c.setFont("Helvetica", 7.5)
    c.drawString(x + 8*mm, y + 4.5*mm, (titular or "Sin titular asignado")[:36])
    c.drawRightString(x + cw - 8*mm, y + 4.5*mm, f"Saldo al imprimir: ${saldo:.2f}")

    c.setFillColor(rl_colors.HexColor("#64748b"))
    c.setFont("Helvetica-Oblique", 7)
    c.drawCentredString(W/2, y - 6*mm,
        "Tarjeta interna de SisContab — no representa dinero real ni es una tarjeta bancaria.")
    c.drawCentredString(W/2, y - 10*mm,
        "Úsela escaneando este código en la sección 'Cobrar con Tarjeta' del scanner del Punto de Venta.")

    c.save()


class TarjetasFrame(ctk.CTkFrame):
    """Gestión de tarjetas digitales internas (sin ningún valor bancario real).
    Sirven para simular pagos con tarjeta en el Punto de Venta: se les asigna
    un saldo manualmente y ese saldo se descuenta cuando se usan para pagar."""

    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self.sel_id = None
        self.puede_gestionar = usuario_actual["rol"] in ("Administrador", "Contador")
        self._build()
        self._load()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(hdr, text="💳  Tarjetas Digitales",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")

        if self.puede_gestionar:
            action_button(hdr, "Nueva Tarjeta", self._nueva, "primary", icon="➕").pack(side="right")

        aviso = ctk.CTkLabel(
            self,
            text="ℹ️  Tarjetas internas de SisContab — no representan dinero ni tarjetas bancarias reales. "
                 "Sirven únicamente para simular pagos con tarjeta en el Punto de Venta.",
            font=ctk.CTkFont(size=11), text_color=COLORS["text_muted"],
            wraplength=900, justify="left", anchor="w"
        )
        aviso.pack(fill="x", pady=(0, 8))

        sf, _ = search_bar(self, self._search)
        sf.pack(fill="x", pady=(0, 8))

        cols = ["ID", "Número", "Titular", "Saldo", "Estado", "Creada"]
        widths = {"ID": 40, "Número": 160, "Titular": 200, "Saldo": 100, "Estado": 80, "Creada": 140}
        tf, self.tree = styled_treeview(self, cols, widths)
        tf.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        bf = ctk.CTkFrame(self, fg_color="transparent")
        bf.pack(pady=10)
        action_button(bf, "Ver Movimientos", self._ver_movimientos, "warning", icon="🔍", width=150).pack(side="left", padx=4)
        action_button(bf, "Imprimir Código", self._imprimir_codigo, "primary", icon="🖨️", width=160).pack(side="left", padx=4)
        if self.puede_gestionar:
            action_button(bf, "Recargar Saldo", self._recargar, "primary", icon="💰", width=150).pack(side="left", padx=4)
            action_button(bf, "Activar/Desactivar", self._toggle_activa, "danger", icon="🔒", width=170).pack(side="left", padx=4)

    def _load(self, filtro=""):
        for i in self.tree.get_children():
            self.tree.delete(i)
        conn = get_connection()
        c = conn.cursor()
        c.execute("""SELECT id, numero, COALESCE(titular,'—'), saldo, activa, creado
                     FROM tarjetas_digitales
                     WHERE numero LIKE ? OR COALESCE(titular,'') LIKE ?
                     ORDER BY creado DESC""", (f"%{filtro}%",) * 2)
        for r in c.fetchall():
            self.tree.insert("", "end", iid=r[0],
                              values=(r[0], r[1], r[2], f"${r[3]:.2f}",
                                      "✅ Activa" if r[4] else "🚫 Inactiva", r[5][:16]))
        conn.close()

    def _search(self, txt):
        self._load(txt)

    def _on_select(self, _):
        sel = self.tree.selection()
        self.sel_id = int(sel[0]) if sel else None

    def _nueva(self):
        win = ctk.CTkToplevel(self)
        win.title("Nueva Tarjeta Digital")
        win.geometry("420x360")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])

        ctk.CTkLabel(win, text="💳  Nueva Tarjeta Digital",
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(18, 10))

        card = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        card.pack(padx=20, fill="x")

        ctk.CTkLabel(card, text="N° de Tarjeta (autogenerado)",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=12, pady=(12, 2))
        numero_var = ctk.StringVar(value=generar_numero_tarjeta())
        fila_num = ctk.CTkFrame(card, fg_color="transparent")
        fila_num.pack(fill="x", padx=12)
        e_num = ctk.CTkEntry(fila_num, textvariable=numero_var, height=34,
                              fg_color=COLORS["bg_input"], border_color=COLORS["border"])
        e_num.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(fila_num, text="🔄", width=36, height=34,
                      fg_color=COLORS["bg_card"], border_color=COLORS["border"], border_width=1,
                      command=lambda: numero_var.set(generar_numero_tarjeta())).pack(side="left", padx=(6, 0))

        ctk.CTkLabel(card, text="Titular (opcional)",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=12, pady=(10, 2))
        e_titular = ctk.CTkEntry(card, height=34, fg_color=COLORS["bg_input"],
                                  border_color=COLORS["border"], placeholder_text="Ej: Empleado, Cliente frecuente...")
        e_titular.pack(fill="x", padx=12)

        ctk.CTkLabel(card, text="Saldo inicial $",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=12, pady=(10, 2))
        e_saldo = ctk.CTkEntry(card, height=34, fg_color=COLORS["bg_input"],
                                border_color=COLORS["border"], placeholder_text="0.00")
        e_saldo.insert(0, "0")
        e_saldo.pack(fill="x", padx=12, pady=(0, 14))

        def guardar():
            numero = numero_var.get().strip()
            if not numero:
                messagebox.showwarning("Error", "Ingrese un número de tarjeta.", parent=win)
                return
            try:
                saldo = float(e_saldo.get() or 0)
            except ValueError:
                messagebox.showwarning("Error", "Saldo inválido.", parent=win)
                return
            conn = get_connection()
            try:
                conn.execute(
                    "INSERT INTO tarjetas_digitales (numero,titular,saldo) VALUES (?,?,?)",
                    (numero, e_titular.get().strip() or None, saldo)
                )
                tid = conn.execute("SELECT id FROM tarjetas_digitales WHERE numero=?", (numero,)).fetchone()[0]
                if saldo > 0:
                    conn.execute("""INSERT INTO tarjeta_movimientos
                                     (tarjeta_id,tipo,monto,saldo_resultante,referencia,usuario_id)
                                     VALUES (?,?,?,?,?,?)""",
                                 (tid, "Recarga", saldo, saldo, "Saldo inicial", self.usuario_actual["id"]))
                conn.commit()
                messagebox.showinfo("Éxito", f"Tarjeta {numero} creada.", parent=win)
                win.destroy()
                self._load()
            except Exception as ex:
                messagebox.showerror("Error", str(ex), parent=win)
            finally:
                conn.close()

        ctk.CTkButton(win, text="💾  Crear Tarjeta", command=guardar, height=38,
                      fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13, weight="bold")).pack(padx=20, pady=14, fill="x")

    def _recargar(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione una tarjeta.")
            return
        conn = get_connection()
        row = conn.execute("SELECT numero, saldo, activa FROM tarjetas_digitales WHERE id=?",
                            (self.sel_id,)).fetchone()
        conn.close()
        if not row:
            return
        if not row["activa"]:
            messagebox.showwarning("Aviso", "Esta tarjeta está inactiva. Actívela antes de recargarla.")
            return

        win = ctk.CTkToplevel(self)
        win.title("Recargar Saldo")
        win.geometry("380x260")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])

        ctk.CTkLabel(win, text="💰  Recargar Saldo",
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(18, 4))
        ctk.CTkLabel(win, text=f"Tarjeta: {row['numero']}",
                     text_color=COLORS["text_secondary"]).pack()
        ctk.CTkLabel(win, text=f"Saldo actual: ${row['saldo']:.2f}",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(pady=(2, 14))

        ctk.CTkLabel(win, text="Monto a recargar $",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=24)
        e_monto = ctk.CTkEntry(win, height=36, fg_color=COLORS["bg_input"],
                                border_color=COLORS["accent"], border_width=2,
                                placeholder_text="0.00")
        e_monto.pack(fill="x", padx=24, pady=(2, 16))

        def aplicar():
            try:
                monto = float(e_monto.get())
                if monto <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("Error", "Ingrese un monto válido mayor a 0.", parent=win)
                return
            conn2 = get_connection()
            try:
                nuevo = row["saldo"] + monto
                conn2.execute("UPDATE tarjetas_digitales SET saldo=? WHERE id=?", (nuevo, self.sel_id))
                conn2.execute("""INSERT INTO tarjeta_movimientos
                                 (tarjeta_id,tipo,monto,saldo_resultante,referencia,usuario_id)
                                 VALUES (?,?,?,?,?,?)""",
                              (self.sel_id, "Recarga", monto, nuevo, "Recarga manual", self.usuario_actual["id"]))
                conn2.commit()
                messagebox.showinfo("Éxito", f"Nuevo saldo: ${nuevo:.2f}", parent=win)
                win.destroy()
                self._load()
            except Exception as ex:
                messagebox.showerror("Error", str(ex), parent=win)
            finally:
                conn2.close()

        ctk.CTkButton(win, text="✅  Confirmar Recarga", command=aplicar, height=38,
                      fg_color=COLORS["success"], hover_color=COLORS["success_hover"],
                      font=ctk.CTkFont(size=13, weight="bold")).pack(padx=24, fill="x")

    def _toggle_activa(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione una tarjeta.")
            return
        conn = get_connection()
        row = conn.execute("SELECT numero, activa FROM tarjetas_digitales WHERE id=?", (self.sel_id,)).fetchone()
        nuevo_estado = 0 if row["activa"] else 1
        accion = "desactivar" if row["activa"] else "activar"
        if messagebox.askyesno("Confirmar", f"¿Desea {accion} la tarjeta {row['numero']}?"):
            conn.execute("UPDATE tarjetas_digitales SET activa=? WHERE id=?", (nuevo_estado, self.sel_id))
            conn.commit()
            self._load()
        conn.close()

    def _imprimir_codigo(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione una tarjeta.")
            return
        conn = get_connection()
        card = conn.execute("SELECT numero, titular, saldo, activa FROM tarjetas_digitales WHERE id=?",
                             (self.sel_id,)).fetchone()
        conn.close()
        if not card:
            return
        if not card["activa"]:
            messagebox.showwarning(
                "Aviso", "Esta tarjeta está inactiva. Actívela antes de imprimir su código.")
            return

        numero, titular, saldo = card["numero"], card["titular"], card["saldo"]

        win = ctk.CTkToplevel(self)
        win.title(f"Código para imprimir — {numero}")
        win.geometry("440x520")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])

        ctk.CTkLabel(win, text="🖨️  Código para Pagar con esta Tarjeta",
                     font=ctk.CTkFont(size=15, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(18, 4))
        ctk.CTkLabel(win,
                     text="Imprima esta tarjeta y escanéela en la sección\n"
                          "'💳 Cobrar con Tarjeta' del scanner del Punto de Venta.",
                     font=ctk.CTkFont(size=11), text_color=COLORS["text_secondary"],
                     justify="center").pack(pady=(0, 12))

        # Vista previa del código de barras
        try:
            img = gen_code128(numero)
            r = min(360 / img.width, 110 / img.height)
            img_r = img.resize((int(img.width*r), int(img.height*r)), Image.LANCZOS)
            tk_img = ImageTk.PhotoImage(img_r)
        except Exception:
            tk_img = None

        preview = ctk.CTkFrame(win, fg_color="white", corner_radius=10)
        preview.pack(padx=20, fill="x")
        if tk_img is not None:
            lbl_img = ctk.CTkLabel(preview, image=tk_img, text="")
            lbl_img.image = tk_img  # evitar garbage collection
            lbl_img.pack(pady=14)
        ctk.CTkLabel(preview, text=numero, font=ctk.CTkFont(family="Courier", size=15, weight="bold"),
                     text_color="#0f172a").pack(pady=(0, 4))
        ctk.CTkLabel(preview, text=(titular or "Sin titular asignado"),
                     font=ctk.CTkFont(size=11), text_color="#475569").pack(pady=(0, 14))

        ctk.CTkLabel(win, text=f"Saldo actual: ${saldo:.2f}",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(pady=(12, 4))

        ctk.CTkLabel(win,
                     text="ℹ️  Cualquier persona que tenga este código puede pagar con el\n"
                          "saldo de esta tarjeta — trátelo como si fuera una tarjeta real.",
                     font=ctk.CTkFont(size=10), text_color=COLORS["text_muted"],
                     justify="center", wraplength=380).pack(pady=(4, 14))

        def guardar_pdf():
            ruta = filedialog.asksaveasfilename(
                defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
                initialfile=f"tarjeta_{numero}.pdf", title="Guardar tarjeta como PDF",
                parent=win)
            if not ruta:
                return
            try:
                exportar_pdf_tarjeta(numero, titular, saldo, ruta)
                messagebox.showinfo("PDF listo", f"Guardado en:\n{ruta}", parent=win)
            except Exception as ex:
                messagebox.showerror("Error al generar PDF", str(ex), parent=win)

        ctk.CTkButton(win, text="🖨️  Guardar como PDF para Imprimir", command=guardar_pdf,
                      height=40, fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13, weight="bold")).pack(padx=20, fill="x")

    def _ver_movimientos(self):
        if not self.sel_id:
            messagebox.showwarning("Aviso", "Seleccione una tarjeta.")
            return
        conn = get_connection()
        c = conn.cursor()
        card = c.execute("SELECT numero, titular, saldo FROM tarjetas_digitales WHERE id=?",
                          (self.sel_id,)).fetchone()
        movs = c.execute("""SELECT tipo, monto, saldo_resultante, referencia, fecha
                             FROM tarjeta_movimientos WHERE tarjeta_id=? ORDER BY fecha DESC""",
                          (self.sel_id,)).fetchall()
        conn.close()

        win = ctk.CTkToplevel(self)
        win.title(f"Movimientos — {card['numero']}")
        win.geometry("620x460")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])

        ctk.CTkLabel(win, text=f"📋  Movimientos de {card['numero']}",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(12, 2))
        ctk.CTkLabel(win, text=f"Titular: {card['titular'] or '—'}  |  Saldo actual: ${card['saldo']:.2f}",
                     text_color=COLORS["text_secondary"]).pack(pady=(0, 8))

        cols = ["Tipo", "Monto", "Saldo Resultante", "Referencia", "Fecha"]
        widths = {"Tipo": 90, "Monto": 90, "Saldo Resultante": 120, "Referencia": 150, "Fecha": 140}
        tf, tree = styled_treeview(win, cols, widths, height=13)
        tf.pack(fill="both", expand=True, padx=12, pady=8)
        for m in movs:
            color_tag = "pos" if m["monto"] >= 0 else "neg"
            tree.insert("", "end", values=(
                m["tipo"], f"${m['monto']:+.2f}", f"${m['saldo_resultante']:.2f}",
                m["referencia"] or "", m["fecha"][:16]
            ))
