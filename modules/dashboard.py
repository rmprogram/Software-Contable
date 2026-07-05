import customtkinter as ctk
import tkinter as tk
import sys, os
from datetime import datetime, date, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, get_capital
from modules.widgets import COLORS

# matplotlib embebido en tkinter
import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

# ── Paleta de gráficos: se recalcula según el tema activo ─────────────────────
# Estos valores por defecto corresponden al tema "Oscuro Moderno"; se
# actualizan dinámicamente con _actualizar_paleta_dashboard() cada vez que
# se construye el dashboard, para reflejar el tema elegido en Apariencia.
BG       = "#0f1929"   # fondo figura
BG_CARD  = "#1e293b"   # fondo axes
FG       = "#f1f5f9"   # texto
FG_MUT   = "#94a3b8"   # texto secundario
GRID_C   = "#334155"   # líneas de cuadrícula
C_VERDE  = "#34d399"
C_AZUL   = "#60a5fa"
C_NARANJ = "#f59e0b"
C_ROJO   = "#f87171"
C_VIOLET = "#a78bfa"


def _actualizar_paleta_dashboard():
    """Recalcula los colores usados en los gráficos matplotlib del dashboard
    a partir del tema activo en COLORS, para que combinen tanto con temas
    oscuros como claros."""
    global BG, BG_CARD, FG, FG_MUT, GRID_C, C_VERDE, C_AZUL, C_NARANJ, C_ROJO, C_VIOLET

    BG      = COLORS["bg_dark"]
    BG_CARD = COLORS["bg_card"]
    FG      = COLORS["text_primary"]
    FG_MUT  = COLORS["text_secondary"]
    GRID_C  = COLORS["border"]

    hexc = COLORS["bg_dark"].lstrip("#")
    r, g, b = int(hexc[0:2], 16), int(hexc[2:4], 16), int(hexc[4:6], 16)
    fondo_claro = (0.299*r + 0.587*g + 0.114*b) > 150

    if fondo_claro:
        C_VERDE, C_AZUL, C_NARANJ, C_ROJO, C_VIOLET = \
            "#0e9f6e", "#2563eb", "#c2650c", "#dc2626", "#7c3aed"
    else:
        C_VERDE, C_AZUL, C_NARANJ, C_ROJO, C_VIOLET = \
            "#34d399", "#60a5fa", "#f59e0b", "#f87171", "#a78bfa"


def _apply_dark(ax, fig):
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG_CARD)
    ax.tick_params(colors=FG_MUT, labelsize=8)
    ax.xaxis.label.set_color(FG_MUT)
    ax.yaxis.label.set_color(FG_MUT)
    ax.title.set_color(FG)
    for spine in ax.spines.values():
        spine.set_edgecolor(GRID_C)
    ax.grid(color=GRID_C, linewidth=0.5, linestyle="--", alpha=0.6)


def _embed(fig, parent, fill="both", expand=True, pady=0):
    canvas = FigureCanvasTkAgg(fig, master=parent)
    canvas.draw()
    canvas.get_tk_widget().pack(fill=fill, expand=expand, pady=pady)
    return canvas


# ══════════════════════════════════════════════════════════════════════════════
class DashboardFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._canvases = []   # guardar referencias para no perder GC
        self._build()

    # ── Layout principal ──────────────────────────────────────────────────────
    def _build(self):
        _actualizar_paleta_dashboard()

        # Encabezado
        ctk.CTkLabel(self,
                     text=f"👋  Bienvenido, {self.usuario_actual['nombre']}",
                     font=ctk.CTkFont(size=22, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0,2))
        ctk.CTkLabel(self,
                     text=f"Rol: {self.usuario_actual['rol']}  |  "
                          f"Sistema Contable SisContab  |  "
                          f"{date.today().strftime('%d/%m/%Y')}",
                     font=ctk.CTkFont(size=11),
                     text_color=COLORS["text_secondary"]).pack(anchor="w", pady=(0,12))

        # Datos BD
        d = self._fetch_data()

        # Fila 1 — KPI cards
        self._kpi_row(d)

        # Área scrollable para los gráficos
        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent",
                                         scrollbar_button_color=COLORS["border"])
        scroll.pack(fill="both", expand=True)

        # Fila 2 — Gráfico barras ventas 6 meses  +  dona productos top
        row2 = ctk.CTkFrame(scroll, fg_color="transparent")
        row2.pack(fill="x", pady=(0,10))
        row2.grid_columnconfigure(0, weight=3)
        row2.grid_columnconfigure(1, weight=2)

        card_bar = ctk.CTkFrame(row2, fg_color=COLORS["bg_card"], corner_radius=12)
        card_bar.grid(row=0, column=0, padx=(0,6), sticky="nsew")
        self._grafico_ventas_meses(card_bar, d["ventas_meses"])

        card_dona = ctk.CTkFrame(row2, fg_color=COLORS["bg_card"], corner_radius=12)
        card_dona.grid(row=0, column=1, padx=(6,0), sticky="nsew")
        self._grafico_top_productos(card_dona, d["top_productos"])

        # Fila 3 — Línea flujo caja  +  barras compras vs ventas
        row3 = ctk.CTkFrame(scroll, fg_color="transparent")
        row3.pack(fill="x", pady=(0,10))
        row3.grid_columnconfigure((0,1), weight=1)

        card_linea = ctk.CTkFrame(row3, fg_color=COLORS["bg_card"], corner_radius=12)
        card_linea.grid(row=0, column=0, padx=(0,6), sticky="nsew")
        self._grafico_flujo(card_linea, d["ventas_meses"], d["compras_meses"])

        card_cv = ctk.CTkFrame(row3, fg_color=COLORS["bg_card"], corner_radius=12)
        card_cv.grid(row=0, column=1, padx=(6,0), sticky="nsew")
        self._grafico_compras_vs_ventas(card_cv, d["ventas_meses"], d["compras_meses"])

        # Fila 4 — Stock bajo (horizontal bars)  +  últimas ventas
        row4 = ctk.CTkFrame(scroll, fg_color="transparent")
        row4.pack(fill="x", pady=(0,10))
        row4.grid_columnconfigure(0, weight=2)
        row4.grid_columnconfigure(1, weight=3)

        card_stock = ctk.CTkFrame(row4, fg_color=COLORS["bg_card"], corner_radius=12)
        card_stock.grid(row=0, column=0, padx=(0,6), sticky="nsew")
        self._grafico_stock(card_stock, d["stock_bajo"])

        card_ult = ctk.CTkFrame(row4, fg_color=COLORS["bg_card"], corner_radius=12)
        card_ult.grid(row=0, column=1, padx=(6,0), sticky="nsew")
        self._ultimas_ventas(card_ult, d["ultimas_ventas"])

    # ── Fetch datos ───────────────────────────────────────────────────────────
    def _fetch_data(self):
        conn = get_connection()
        c = conn.cursor()

        # KPIs
        n_cli   = c.execute("SELECT COUNT(*) FROM clientes WHERE activo=1").fetchone()[0]
        n_prov  = c.execute("SELECT COUNT(*) FROM proveedores WHERE activo=1").fetchone()[0]
        n_prod  = c.execute("SELECT COUNT(*) FROM productos WHERE activo=1").fetchone()[0]
        n_bajo  = c.execute("SELECT COUNT(*) FROM productos WHERE stock<=stock_minimo AND activo=1").fetchone()[0]
        v_tot   = c.execute("SELECT COUNT(*), COALESCE(SUM(total),0) FROM ventas").fetchone()
        cp_tot  = c.execute("SELECT COUNT(*), COALESCE(SUM(total),0) FROM compras").fetchone()

        # Ventas últimos 6 meses
        meses_labels, ventas_vals, compras_vals = [], [], []
        meses_es = {"01":"Ene","02":"Feb","03":"Mar","04":"Abr",
                    "05":"May","06":"Jun","07":"Jul","08":"Ago",
                    "09":"Sep","10":"Oct","11":"Nov","12":"Dic"}
        for i in range(5, -1, -1):
            d_ref = date.today().replace(day=1) - timedelta(days=i*28)
            ym = d_ref.strftime("%Y-%m")
            yr, mo = ym.split("-")
            lbl = f"{meses_es[mo]}\n{yr}"
            meses_labels.append(lbl)
            vv = c.execute(
                "SELECT COALESCE(SUM(total),0) FROM ventas "
                "WHERE STRFTIME('%Y-%m',fecha)=?", (ym,)).fetchone()[0]
            cv = c.execute(
                "SELECT COALESCE(SUM(total),0) FROM compras "
                "WHERE STRFTIME('%Y-%m',fecha)=?", (ym,)).fetchone()[0]
            ventas_vals.append(vv)
            compras_vals.append(cv)

        # Top 5 productos más vendidos
        top = c.execute("""
            SELECT p.nombre, SUM(vd.cantidad) qty
            FROM venta_detalles vd JOIN productos p ON vd.producto_id=p.id
            GROUP BY p.id ORDER BY qty DESC LIMIT 5
        """).fetchall()

        # Stock bajo (hasta 8)
        stock_bajo = c.execute("""
            SELECT nombre, stock, stock_minimo FROM productos
            WHERE stock<=stock_minimo AND activo=1
            ORDER BY stock ASC LIMIT 8
        """).fetchall()

        # Últimas 8 ventas
        ultimas = c.execute("""
            SELECT v.numero_factura, COALESCE(cl.nombre,'Consumidor Final'),
                   v.total, v.fecha
            FROM ventas v LEFT JOIN clientes cl ON v.cliente_id=cl.id
            ORDER BY v.fecha DESC LIMIT 8
        """).fetchall()

        conn.close()
        return {
            "n_cli": n_cli, "n_prov": n_prov, "n_prod": n_prod, "n_bajo": n_bajo,
            "n_ventas": v_tot[0], "tot_ventas": v_tot[1],
            "n_compras": cp_tot[0], "tot_compras": cp_tot[1],
            "ventas_meses": (meses_labels, ventas_vals),
            "compras_meses": compras_vals,
            "top_productos": top,
            "stock_bajo": stock_bajo,
            "ultimas_ventas": ultimas,
            "capital": get_capital(),
        }

    # ── KPI cards ─────────────────────────────────────────────────────────────
    def _kpi_row(self, d):
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", pady=(0,10))
        row.grid_columnconfigure((0,1,2,3,4,5,6), weight=1)

        kpis = [
            ("👥", "Clientes",    str(d["n_cli"]),                COLORS["accent"]),
            ("🏭", "Proveedores", str(d["n_prov"]),               "#a78bfa"),
            ("📦", "Productos",   str(d["n_prod"]),               "#34d399"),
            ("⚠️", "Bajo Stock",  str(d["n_bajo"]),
             "#f87171" if d["n_bajo"] > 0 else "#34d399"),
            ("💰", "Total Ventas",  f"${d['tot_ventas']:,.0f}",   "#34d399"),
            ("🛒", "Total Compras", f"${d['tot_compras']:,.0f}",  "#f59e0b"),
            ("🏦", "Capital Empresa", f"${d['capital']:,.0f}",    COLORS["accent"]),
        ]
        for i, (icon, lbl, val, color) in enumerate(kpis):
            card = ctk.CTkFrame(row, fg_color=COLORS["bg_card"], corner_radius=10)
            card.grid(row=0, column=i, padx=4, sticky="ew", ipady=8)
            ctk.CTkLabel(card, text=icon, font=ctk.CTkFont(size=22)).pack(pady=(8,2))
            ctk.CTkLabel(card, text=val,
                         font=ctk.CTkFont(size=18, weight="bold"),
                         text_color=color).pack()
            ctk.CTkLabel(card, text=lbl,
                         font=ctk.CTkFont(size=10),
                         text_color=COLORS["text_muted"]).pack(pady=(0,8))

    # ── Gráfico 1: Barras — ventas últimos 6 meses ────────────────────────────
    def _grafico_ventas_meses(self, parent, ventas_meses):
        ctk.CTkLabel(parent, text="📊  Ventas — últimos 6 meses",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=FG).pack(anchor="w", padx=14, pady=(12,4))

        labels, vals = ventas_meses
        fig = Figure(figsize=(5.2, 2.6), dpi=96)
        ax  = fig.add_subplot(111)
        _apply_dark(ax, fig)
        fig.subplots_adjust(left=0.12, right=0.97, top=0.92, bottom=0.18)

        x = range(len(labels))
        bars = ax.bar(x, vals, color=C_AZUL, width=0.55,
                      edgecolor=BG_CARD, linewidth=0.8)

        # Colorear el mes más alto
        if vals:
            mx = max(vals)
            for bar, v in zip(bars, vals):
                bar.set_color(C_VERDE if v == mx else C_AZUL)
                bar.set_alpha(0.88)

        # Etiquetas encima de cada barra
        for bar, v in zip(bars, vals):
            if v > 0:
                ax.text(bar.get_x() + bar.get_width()/2,
                        bar.get_height() + max(vals)*0.02,
                        f"${v:,.0f}",
                        ha="center", va="bottom",
                        fontsize=7, color=FG_MUT)

        ax.set_xticks(list(x))
        ax.set_xticklabels(labels, fontsize=7.5)
        ax.set_ylabel("USD", fontsize=8, color=FG_MUT)
        ax.yaxis.set_major_formatter(
            matplotlib.ticker.FuncFormatter(lambda val,_: f"${val:,.0f}"))
        ax.set_axisbelow(True)

        cv = _embed(fig, parent, pady=(0,8))
        self._canvases.append(cv)

    # ── Gráfico 2: Dona — top 5 productos vendidos ───────────────────────────
    def _grafico_top_productos(self, parent, top):
        ctk.CTkLabel(parent, text="🏆  Top 5 productos vendidos",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=FG).pack(anchor="w", padx=14, pady=(12,4))

        if not top:
            ctk.CTkLabel(parent, text="Sin datos de ventas aún",
                         text_color=FG_MUT,
                         font=ctk.CTkFont(size=11)).pack(expand=True, pady=40)
            return

        nombres = [r[0][:18] for r in top]
        qtys    = [r[1] for r in top]
        colores = [C_AZUL, C_VERDE, C_NARANJ, C_VIOLET, C_ROJO][:len(top)]

        fig = Figure(figsize=(3.4, 2.6), dpi=96)
        ax  = fig.add_subplot(111)
        _apply_dark(ax, fig)
        fig.subplots_adjust(left=0.0, right=0.68, top=0.95, bottom=0.05)

        wedges, texts, autotexts = ax.pie(
            qtys, colors=colores,
            autopct="%1.0f%%", pctdistance=0.78,
            startangle=90,
            wedgeprops=dict(width=0.55, edgecolor=BG, linewidth=1.5))

        for at in autotexts:
            at.set_color(FG)
            at.set_fontsize(7.5)

        # Leyenda lateral
        patches = [mpatches.Patch(color=c, label=f"{n} ({q}u)")
                   for c, n, q in zip(colores, nombres, qtys)]
        ax.legend(handles=patches, loc="center left",
                  bbox_to_anchor=(1.02, 0.5),
                  fontsize=7, frameon=False,
                  labelcolor=FG_MUT)

        ax.set_facecolor(BG_CARD)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.grid(False)

        cv = _embed(fig, parent, pady=(0,8))
        self._canvases.append(cv)

    # ── Gráfico 3: Línea — flujo ventas vs compras ───────────────────────────
    def _grafico_flujo(self, parent, ventas_meses, compras_vals):
        ctk.CTkLabel(parent, text="📈  Flujo: Ventas vs Compras",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=FG).pack(anchor="w", padx=14, pady=(12,4))

        labels, v_vals = ventas_meses
        fig = Figure(figsize=(4.2, 2.5), dpi=96)
        ax  = fig.add_subplot(111)
        _apply_dark(ax, fig)
        fig.subplots_adjust(left=0.14, right=0.97, top=0.90, bottom=0.20)

        x = list(range(len(labels)))
        ax.plot(x, v_vals,   color=C_VERDE,  linewidth=2,
                marker="o", markersize=5, label="Ventas",  zorder=3)
        ax.plot(x, compras_vals, color=C_NARANJ, linewidth=2,
                marker="s", markersize=5, label="Compras", zorder=3)

        # Sombreado área bajo las curvas
        ax.fill_between(x, v_vals,       alpha=0.12, color=C_VERDE)
        ax.fill_between(x, compras_vals, alpha=0.12, color=C_NARANJ)

        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=7)
        ax.yaxis.set_major_formatter(
            matplotlib.ticker.FuncFormatter(lambda val,_: f"${val:,.0f}"))
        ax.legend(fontsize=8, frameon=False, labelcolor=FG_MUT,
                  loc="upper left")
        ax.set_axisbelow(True)

        cv = _embed(fig, parent, pady=(0,8))
        self._canvases.append(cv)

    # ── Gráfico 4: Barras agrupadas — compras vs ventas por mes ──────────────
    def _grafico_compras_vs_ventas(self, parent, ventas_meses, compras_vals):
        ctk.CTkLabel(parent, text="⚖️  Comparativo mensual",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=FG).pack(anchor="w", padx=14, pady=(12,4))

        labels, v_vals = ventas_meses
        fig = Figure(figsize=(4.2, 2.5), dpi=96)
        ax  = fig.add_subplot(111)
        _apply_dark(ax, fig)
        fig.subplots_adjust(left=0.14, right=0.97, top=0.90, bottom=0.20)

        import numpy as np
        x   = np.arange(len(labels))
        w   = 0.35
        b1  = ax.bar(x - w/2, v_vals,       w, color=C_VERDE,
                     label="Ventas",  alpha=0.85, edgecolor=BG_CARD)
        b2  = ax.bar(x + w/2, compras_vals, w, color=C_NARANJ,
                     label="Compras", alpha=0.85, edgecolor=BG_CARD)

        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=7)
        ax.yaxis.set_major_formatter(
            matplotlib.ticker.FuncFormatter(lambda val,_: f"${val:,.0f}"))
        ax.legend(fontsize=8, frameon=False, labelcolor=FG_MUT)
        ax.set_axisbelow(True)

        cv = _embed(fig, parent, pady=(0,8))
        self._canvases.append(cv)

    # ── Gráfico 5: Barras horizontales — stock bajo ───────────────────────────
    def _grafico_stock(self, parent, stock_bajo):
        ctk.CTkLabel(parent, text="⚠️  Productos con stock bajo",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=FG).pack(anchor="w", padx=14, pady=(12,4))

        if not stock_bajo:
            ctk.CTkLabel(parent, text="✅  Todos los productos tienen\n    stock suficiente",
                         text_color=C_VERDE,
                         font=ctk.CTkFont(size=11)).pack(expand=True, pady=40)
            return

        nombres  = [r[0][:20] for r in stock_bajo]
        actuales = [r[1] for r in stock_bajo]
        minimos  = [r[2] for r in stock_bajo]

        fig = Figure(figsize=(3.4, 2.6), dpi=96)
        ax  = fig.add_subplot(111)
        _apply_dark(ax, fig)
        n = len(nombres)
        fig.subplots_adjust(left=0.38, right=0.96, top=0.95, bottom=0.10)

        y = list(range(n))
        ax.barh(y, minimos,  color=GRID_C,  height=0.55, label="Mínimo")
        ax.barh(y, actuales, color=C_ROJO,  height=0.55,
                label="Stock actual", alpha=0.85)

        ax.set_yticks(y)
        ax.set_yticklabels(nombres[::-1] if False else nombres,
                           fontsize=7.5, color=FG_MUT)
        ax.invert_yaxis()
        ax.xaxis.set_major_formatter(
            matplotlib.ticker.FuncFormatter(lambda val,_: f"{int(val)}"))
        ax.legend(fontsize=7, frameon=False, labelcolor=FG_MUT,
                  loc="lower right")
        ax.set_axisbelow(True)

        # Etiqueta con el valor actual
        for i, (act, nom) in enumerate(zip(actuales, nombres)):
            ax.text(act + 0.1, i, str(act),
                    va="center", fontsize=7, color=C_ROJO)

        cv = _embed(fig, parent, pady=(0,8))
        self._canvases.append(cv)

    # ── Lista: últimas ventas ─────────────────────────────────────────────────
    def _ultimas_ventas(self, parent, ultimas):
        ctk.CTkLabel(parent, text="💰  Últimas ventas",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=FG).pack(anchor="w", padx=14, pady=(12,6))

        if not ultimas:
            ctk.CTkLabel(parent, text="Sin ventas registradas",
                         text_color=FG_MUT,
                         font=ctk.CTkFont(size=11)).pack(pady=30)
            return

        for r in ultimas:
            row = ctk.CTkFrame(parent, fg_color=COLORS["bg_dark"], corner_radius=6)
            row.pack(fill="x", padx=12, pady=2)
            ctk.CTkLabel(row, text=r[0],
                         font=ctk.CTkFont(size=10, weight="bold"),
                         text_color=COLORS["accent"], width=110
                         ).pack(side="left", padx=8, pady=5)
            ctk.CTkLabel(row, text=r[1][:22],
                         font=ctk.CTkFont(size=10),
                         text_color=COLORS["text_primary"]
                         ).pack(side="left", padx=4)
            ctk.CTkLabel(row, text=f"${r[2]:.2f}",
                         font=ctk.CTkFont(size=11, weight="bold"),
                         text_color=C_VERDE
                         ).pack(side="right", padx=12)
            ctk.CTkLabel(row, text=(r[3] or "")[:10],
                         font=ctk.CTkFont(size=9),
                         text_color=COLORS["text_muted"]
                         ).pack(side="right", padx=4)
