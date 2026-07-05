"""
codigos_barras.py – Generador e impresor de códigos de barras
"""
import customtkinter as ctk
from tkinter import messagebox, filedialog, ttk
import tkinter as tk
import sys, os, io, random, string, tempfile
from PIL import Image, ImageTk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection
from modules.widgets import COLORS, action_button

import barcode
from barcode.writer import ImageWriter
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors as rl_colors


def _ruta_assets() -> str:
    """Carpeta 'assets', tanto en desarrollo como empaquetado (.exe)."""
    if getattr(sys, 'frozen', False):
        base = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, 'assets')


def _ruta_fuente():
    """Ruta a la fuente empaquetada para el texto del código; None si no está."""
    ruta = os.path.join(_ruta_assets(), 'fonts', 'DejaVuSansMono.ttf')
    return ruta if os.path.isfile(ruta) else None


_FONT_PATH = _ruta_fuente()


# ── Generadores ───────────────────────────────────────────────────────────────
def _gen(tipo, codigo, con_texto=True):
    opts = {"module_width": 0.8, "module_height": 12.0, "quiet_zone": 2.5,
            "font_size": 7, "text_distance": 3.0, "write_text": con_texto,
            "background": "white", "foreground": "black"}
    if con_texto and _FONT_PATH:
        opts["font_path"] = _FONT_PATH
    buf = io.BytesIO()
    try:
        barcode.get(tipo, codigo, writer=ImageWriter()).write(buf, options=opts)
    except OSError:
        buf = io.BytesIO()
        opts["write_text"] = False
        opts.pop("font_path", None)
        barcode.get(tipo, codigo, writer=ImageWriter()).write(buf, options=opts)
    buf.seek(0)
    return Image.open(buf).convert("RGB")

def gen_code128(c): return _gen("code128", c)
def gen_ean13(c):
    d = "".join(x for x in c if x.isdigit())[:12].ljust(12, "0")
    return _gen("ean13", d)
def gen_code39(c):
    s = "".join(x for x in c.upper()
                if x in string.ascii_uppercase + string.digits + "-.$/+% ") or "CODIGO"
    return _gen("code39", s)
def gen_ean8(c):
    d = "".join(x for x in c if x.isdigit())[:7].ljust(7, "0")
    return _gen("ean8", d)

GENS = {"Code128": gen_code128, "EAN-13": gen_ean13,
        "Code39":  gen_code39,  "EAN-8":  gen_ean8}

LAYOUTS = {
    "2 × 5  (10 por hoja)": (2, 5),
    "3 × 8  (24 por hoja)": (3, 8),
    "4 × 10 (40 por hoja)": (4, 10),
}

def cod_random(tipo):
    if tipo == "EAN-13": return "".join(random.choices(string.digits, k=12))
    if tipo == "EAN-8":  return "".join(random.choices(string.digits, k=7))
    if tipo == "Code39": return "".join(random.choices(string.ascii_uppercase + string.digits, k=10))
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=10))

def exportar_pdf(items, cols, filas, ruta):
    c = rl_canvas.Canvas(ruta, pagesize=A4)
    W, H = A4
    mx, my = 10*mm, 10*mm
    ew = (W - 2*mx) / cols
    eh = (H - 2*my) / filas
    fc = fr = 0

    def new_page():
        nonlocal fc, fr
        c.showPage(); fc = fr = 0

    for item in items:
        fn = GENS.get(item.get("tipo", "Code128"), gen_code128)
        try:
            img = fn(item["codigo"])
        except Exception:
            try:
                img = gen_code128(item["codigo"])
            except Exception:
                # Último respaldo: nunca dejar de generar el PDF por un
                # código puntual con problemas (p.ej. dígitos inválidos).
                img = _gen("code128", item["codigo"], con_texto=False)
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        img.save(tmp.name); tmp.close()

        for _ in range(int(item.get("cantidad", 1))):
            x = mx + fc * ew
            y = H - my - (fr + 1) * eh
            c.setFillColor(rl_colors.white)
            c.setStrokeColor(rl_colors.HexColor("#cccccc"))
            c.setLineWidth(0.3)
            c.rect(x+1, y+1, ew-2, eh-2, fill=1, stroke=1)
            c.setFillColor(rl_colors.black)
            c.setFont("Helvetica-Bold", 6)
            nom = (item.get("nombre", "") or item["codigo"])[:30]
            c.drawCentredString(x + ew/2, y + eh - 9, nom)
            pad = 4*mm
            iw, ih = ew - 2*pad, eh - 18
            if iw > 5 and ih > 5:
                c.drawImage(tmp.name, x+pad, y+5, width=iw, height=ih,
                            preserveAspectRatio=True, anchor="c")
            fc += 1
            if fc >= cols:
                fc = 0; fr += 1
                if fr >= filas: new_page()
        os.unlink(tmp.name)
    c.save()


# ═════════════════════════════════════════════════════════════════════════════
class CodigosBarrasFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._tk_img = None
        self._items  = []
        self._prods  = []
        self._build()
        self._reload_prods()

    def _build(self):
        # ── Título ──
        ctk.CTkLabel(self, text="🏷️  Generador de Códigos de Barras",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0, 10))

        # ── Fila principal: left + right lado a lado con pack ──
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="both", expand=True)

        # Panel izquierdo (ancho fijo, scrollable)
        self._left = ctk.CTkScrollableFrame(row, fg_color=COLORS["bg_card"],
                                             corner_radius=10, width=310)
        self._left.pack(side="left", fill="y", padx=(0, 8))

        # Panel derecho (ocupa el resto)
        right = ctk.CTkFrame(row, fg_color="transparent")
        right.pack(side="left", fill="both", expand=True)

        self._build_left()
        self._build_right(right)

    # ── Panel izquierdo ───────────────────────────────────────────────────────
    def _build_left(self):
        p = self._left

        def sec(t):
            ctk.CTkLabel(p, text=t, font=ctk.CTkFont(size=12, weight="bold"),
                         text_color=COLORS["accent"]).pack(anchor="w", padx=12, pady=(12, 2))
            ctk.CTkFrame(p, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=12, pady=(0, 6))

        def lbl(t):
            ctk.CTkLabel(p, text=t, font=ctk.CTkFont(size=10, weight="bold"),
                         text_color=COLORS["text_secondary"]).pack(anchor="w", padx=12, pady=(4, 1))

        # Desde producto
        sec("📦  Desde producto del inventario")
        lbl("Buscar producto")
        self._var_busq = ctk.StringVar()
        self._var_busq.trace_add("write", self._filtrar)
        ctk.CTkEntry(p, textvariable=self._var_busq, placeholder_text="Escribir nombre…",
                     height=30, fg_color=COLORS["bg_input"],
                     border_color=COLORS["border"]).pack(padx=12, fill="x")

        lbl("Producto")
        self._var_prod = ctk.StringVar(value="— Seleccionar —")
        self._opt_prod = ctk.CTkOptionMenu(p, variable=self._var_prod,
                                           values=["— Seleccionar —"], height=30,
                                           fg_color=COLORS["bg_input"],
                                           command=self._on_prod_sel)
        self._opt_prod.pack(padx=12, fill="x")
        ctk.CTkButton(p, text="📥  Usar código del producto", height=30,
                      fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=11),
                      command=self._usar_cod_prod).pack(padx=12, fill="x", pady=(6, 0))

        # Código personalizado
        sec("✏️  Código personalizado")
        lbl("Tipo de código")
        self._var_tipo = ctk.StringVar(value="Code128")
        ctk.CTkOptionMenu(p, variable=self._var_tipo, values=list(GENS.keys()),
                          height=30, fg_color=COLORS["bg_input"],
                          command=lambda _: self._preview()).pack(padx=12, fill="x")

        lbl("Código")
        self._e_cod = ctk.CTkEntry(p, height=32, fg_color=COLORS["bg_input"],
                                    border_color=COLORS["accent"], border_width=2,
                                    font=ctk.CTkFont(size=13))
        self._e_cod.pack(padx=12, fill="x")
        self._e_cod.bind("<KeyRelease>", lambda _: self._preview())

        lbl("Nombre en etiqueta (opcional)")
        self._e_nom = ctk.CTkEntry(p, height=30, fg_color=COLORS["bg_input"],
                                    border_color=COLORS["border"],
                                    placeholder_text="Ej: Arroz 1kg")
        self._e_nom.pack(padx=12, fill="x")

        ctk.CTkButton(p, text="🎲  Generar código aleatorio", height=30,
                      fg_color=COLORS["warning"], hover_color="#b45309",
                      font=ctk.CTkFont(size=11),
                      command=self._aleatorio).pack(padx=12, fill="x", pady=(8, 0))

        lbl("Cantidad de etiquetas")
        self._e_cant = ctk.CTkEntry(p, height=30, fg_color=COLORS["bg_input"],
                                     border_color=COLORS["border"])
        self._e_cant.insert(0, "1")
        self._e_cant.pack(padx=12, fill="x")

        ctk.CTkButton(p, text="➕  Agregar a la lista", height=36,
                      fg_color=COLORS["success"], hover_color=COLORS["success_hover"],
                      font=ctk.CTkFont(size=12, weight="bold"),
                      command=self._agregar).pack(padx=12, fill="x", pady=(10, 0))

        # Asignar
        sec("🔗  Asignar código a producto")
        lbl("Producto destino")
        self._var_asig = ctk.StringVar(value="— Seleccionar —")
        self._opt_asig = ctk.CTkOptionMenu(p, variable=self._var_asig,
                                            values=["— Seleccionar —"], height=30,
                                            fg_color=COLORS["bg_input"])
        self._opt_asig.pack(padx=12, fill="x")
        ctk.CTkButton(p, text="💾  Guardar código en producto", height=30,
                      fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=11),
                      command=self._asignar).pack(padx=12, fill="x", pady=(6, 0))

        # PDF
        sec("🖨️  Exportar PDF para imprimir")
        lbl("Distribución por hoja")
        self._var_layout = ctk.StringVar(value=list(LAYOUTS.keys())[0])
        ctk.CTkOptionMenu(p, variable=self._var_layout, values=list(LAYOUTS.keys()),
                          height=30, fg_color=COLORS["bg_input"]).pack(padx=12, fill="x")
        ctk.CTkButton(p, text="📄  Exportar PDF", height=38,
                      fg_color="#7c3aed", hover_color="#6d28d9",
                      font=ctk.CTkFont(size=12, weight="bold"),
                      command=self._pdf).pack(padx=12, fill="x", pady=(10, 14))

    # ── Panel derecho ─────────────────────────────────────────────────────────
    def _build_right(self, parent):
        # Vista previa
        prev = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        prev.pack(fill="x", pady=(0, 8))

        ctk.CTkLabel(prev, text="Vista previa",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=12, pady=(8, 2))

        self._cv = tk.Canvas(prev, bg="white", highlightthickness=0, height=120)
        self._cv.pack(fill="x", padx=12, pady=(0, 10))

        # Lista
        lista = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        lista.pack(fill="both", expand=True)

        hdr = ctk.CTkFrame(lista, fg_color="transparent")
        hdr.pack(fill="x", padx=12, pady=(10, 4))
        ctk.CTkLabel(hdr, text="Lista de etiquetas a imprimir",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(side="left")
        ctk.CTkButton(hdr, text="🗑️ Vaciar todo", width=100, height=26,
                      fg_color=COLORS["danger"], hover_color=COLORS["danger_hover"],
                      font=ctk.CTkFont(size=10),
                      command=self._vaciar).pack(side="right")

        # Treeview estilizado
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("CB.Treeview",
                        background=COLORS["bg_card"], foreground=COLORS["text_primary"],
                        fieldbackground=COLORS["bg_card"], bordercolor=COLORS["border"],
                        rowheight=26)
        style.configure("CB.Treeview.Heading",
                        background=COLORS["bg_input"], foreground=COLORS["accent"])
        style.map("CB.Treeview", background=[("selected", COLORS["primary"])])

        tf = ctk.CTkFrame(lista, fg_color="transparent")
        tf.pack(fill="both", expand=True, padx=12, pady=(0, 4))

        self._tree = ttk.Treeview(tf, columns=("Código","Nombre","Tipo","Cant."),
                                   show="headings", style="CB.Treeview")
        for col, w in [("Código",140),("Nombre",220),("Tipo",85),("Cant.",55)]:
            self._tree.heading(col, text=col)
            self._tree.column(col, width=w, minwidth=40)
        sb = ttk.Scrollbar(tf, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=sb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self._tree.bind("<Delete>", self._eliminar)

        ctk.CTkButton(lista, text="❌  Eliminar seleccionado", height=28,
                      fg_color=COLORS["danger"], hover_color=COLORS["danger_hover"],
                      font=ctk.CTkFont(size=10),
                      command=self._eliminar).pack(anchor="w", padx=12, pady=(0, 10))

    # ── Datos ─────────────────────────────────────────────────────────────────
    def _reload_prods(self):
        conn = get_connection()
        self._prods = conn.cursor().execute(
            "SELECT id,nombre,codigo FROM productos WHERE activo=1 ORDER BY nombre"
        ).fetchall()
        conn.close()
        names = ["— Seleccionar —"] + [r[1] for r in self._prods]
        self._opt_prod.configure(values=names)
        self._opt_asig.configure(values=names)

    def _filtrar(self, *_):
        f = self._var_busq.get().lower()
        vals = ["— Seleccionar —"] + [
            r[1] for r in self._prods if not f or f in r[1].lower()]
        self._opt_prod.configure(values=vals)
        self._opt_asig.configure(values=vals)

    def _on_prod_sel(self, nombre):
        for _, pnom, pcod in self._prods:
            if pnom == nombre and pcod:
                self._e_cod.delete(0, "end"); self._e_cod.insert(0, pcod)
                self._e_nom.delete(0, "end"); self._e_nom.insert(0, pnom)
                self._preview()
                return

    def _usar_cod_prod(self):
        n = self._var_prod.get()
        if n == "— Seleccionar —":
            messagebox.showwarning("Aviso", "Selecciona un producto primero."); return
        self._on_prod_sel(n)

    def _aleatorio(self):
        cod = cod_random(self._var_tipo.get())
        self._e_cod.delete(0, "end"); self._e_cod.insert(0, cod)
        self._preview()

    def _preview(self):
        cod = self._e_cod.get().strip()
        if not cod:
            self._cv.delete("all"); return
        try:    img = GENS.get(self._var_tipo.get(), gen_code128)(cod)
        except:
            try:    img = gen_code128(cod)
            except: return
        cw = self._cv.winfo_width() or 500
        ch = 120
        r  = min(cw / img.width, ch / img.height)
        img = img.resize((int(img.width*r), int(img.height*r)), Image.LANCZOS)
        self._tk_img = ImageTk.PhotoImage(img)
        self._cv.config(width=cw, height=ch, bg="white")
        self._cv.delete("all")
        self._cv.create_image(cw//2, ch//2, anchor="center", image=self._tk_img)

    def _agregar(self):
        cod = self._e_cod.get().strip()
        if not cod:
            messagebox.showwarning("Aviso", "Ingresa un código primero."); return
        try: cant = max(1, int(self._e_cant.get() or 1))
        except: cant = 1
        nom  = self._e_nom.get().strip()
        tipo = self._var_tipo.get()
        self._items.append({"codigo": cod, "nombre": nom, "tipo": tipo, "cantidad": cant})
        self._tree.insert("", "end", values=(cod, nom or "—", tipo, cant))

    def _eliminar(self, event=None):
        sel = self._tree.selection()
        if not sel: return
        idx = self._tree.index(sel[0])
        self._tree.delete(sel[0])
        if 0 <= idx < len(self._items):
            self._items.pop(idx)

    def _vaciar(self):
        if self._items and not messagebox.askyesno("Vaciar", "¿Eliminar toda la lista?"): return
        for i in self._tree.get_children(): self._tree.delete(i)
        self._items.clear()

    def _asignar(self):
        cod = self._e_cod.get().strip()
        if not cod:
            messagebox.showwarning("Aviso", "Escribe o genera un código primero."); return
        nom = self._var_asig.get()
        if nom == "— Seleccionar —":
            messagebox.showwarning("Aviso", "Selecciona el producto destino."); return
        prod = next((r for r in self._prods if r[1] == nom), None)
        if not prod: return
        conn = get_connection()
        try:
            conn.cursor().execute("UPDATE productos SET codigo=? WHERE id=?", (cod, prod[0]))
            conn.commit()
            messagebox.showinfo("Listo", f"Código '{cod}' asignado a '{nom}'.")
            self._reload_prods()
        except Exception as ex:
            messagebox.showerror("Error", str(ex))
        finally:
            conn.close()

    def _pdf(self):
        if not self._items:
            messagebox.showwarning("Aviso", "La lista está vacía."); return
        cols, filas = LAYOUTS[self._var_layout.get()]
        ruta = filedialog.asksaveasfilename(
            defaultextension=".pdf", filetypes=[("PDF", "*.pdf")],
            initialfile="etiquetas.pdf", title="Guardar PDF")
        if not ruta: return
        try:
            exportar_pdf(self._items, cols, filas, ruta)
            messagebox.showinfo("PDF listo", f"Guardado en:\n{ruta}")
        except Exception as ex:
            messagebox.showerror("Error al generar PDF", str(ex))
