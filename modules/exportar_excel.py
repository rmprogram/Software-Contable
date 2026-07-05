"""
exportar_excel.py — Motor de exportación a Excel para SisContab
Usa openpyxl. Se instala con: pip install openpyxl
"""
import os, sys
from datetime import datetime, date
from tkinter import filedialog, messagebox

try:
    import openpyxl
    from openpyxl.styles import (Font, PatternFill, Alignment, Border, Side,
                                  GradientFill)
    from openpyxl.utils import get_column_letter
    OPENPYXL_OK = True
except ImportError:
    OPENPYXL_OK = False

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, get_config, get_iva

# ── Paleta de colores (hex sin #) ─────────────────────────────────────────────
C_AZUL_OSC   = "0F172A"   # fondo encabezado principal
C_AZUL_MED   = "1E3A5F"   # fondo sección
C_AZUL_CLAR  = "2563EB"   # acento
C_VERDE      = "16A34A"   # positivo
C_ROJO       = "DC2626"   # negativo
C_NARANJA    = "D97706"   # advertencia
C_GRIS_OSC   = "334155"   # fondo filas alternas oscuras
C_GRIS_CLAR  = "1E293B"   # fondo filas alternas claras
C_BLANCO     = "F1F5F9"   # texto claro
C_TEXTO_MUT  = "94A3B8"   # texto secundario


def _fill(hex_color):
    return PatternFill("solid", fgColor=hex_color)

def _font(bold=False, size=11, color="F1F5F9", italic=False):
    return Font(bold=bold, size=size, color=color, italic=italic,
                name="Segoe UI")

def _border_thin():
    s = Side(style="thin", color="334155")
    return Border(left=s, right=s, top=s, bottom=s)

def _center():
    return Alignment(horizontal="center", vertical="center", wrap_text=True)

def _left():
    return Alignment(horizontal="left", vertical="center", wrap_text=True)

def _right():
    return Alignment(horizontal="right", vertical="center")


def _cabecera_empresa(ws, titulo, desde=None, hasta=None, col_span=8):
    """Inserta 3 filas de encabezado con empresa, título y periodo."""
    emp = get_config("empresa_nombre", "Mi Empresa")
    ruc = get_config("empresa_ruc", "")
    ciudad = get_config("empresa_ciudad", "")

    # Fila 1 — nombre empresa
    ws.append([emp])
    ws.merge_cells(start_row=ws.max_row, start_column=1,
                   end_row=ws.max_row, end_column=col_span)
    c = ws.cell(ws.max_row, 1)
    c.font      = _font(bold=True, size=14)
    c.fill      = _fill(C_AZUL_OSC)
    c.alignment = _center()

    # Fila 2 — RUC / ciudad
    info = f"RUC: {ruc}  |  {ciudad}" if ruc else ciudad
    ws.append([info])
    ws.merge_cells(start_row=ws.max_row, start_column=1,
                   end_row=ws.max_row, end_column=col_span)
    c = ws.cell(ws.max_row, 1)
    c.font = _font(size=10, color=C_TEXTO_MUT, italic=True)
    c.fill = _fill(C_AZUL_OSC)
    c.alignment = _center()

    # Fila 3 — título del reporte
    ws.append([titulo.upper()])
    ws.merge_cells(start_row=ws.max_row, start_column=1,
                   end_row=ws.max_row, end_column=col_span)
    c = ws.cell(ws.max_row, 1)
    c.font      = _font(bold=True, size=13, color="60A5FA")
    c.fill      = _fill(C_AZUL_MED)
    c.alignment = _center()

    # Fila 4 — periodo
    if desde and hasta:
        periodo = f"Período: {desde}  al  {hasta}"
    else:
        periodo = f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    ws.append([periodo])
    ws.merge_cells(start_row=ws.max_row, start_column=1,
                   end_row=ws.max_row, end_column=col_span)
    c = ws.cell(ws.max_row, 1)
    c.font      = _font(size=10, color=C_TEXTO_MUT, italic=True)
    c.fill      = _fill(C_AZUL_OSC)
    c.alignment = _center()

    ws.append([])   # fila vacía separadora
    ws.row_dimensions[ws.max_row].height = 6


def _fila_encabezado(ws, columnas, col_span=None):
    """Fila de encabezados de columna con estilo."""
    ws.append(columnas)
    r = ws.max_row
    for i in range(1, len(columnas) + 1):
        c = ws.cell(r, i)
        c.font      = _font(bold=True, size=10, color=C_BLANCO)
        c.fill      = _fill(C_AZUL_CLAR)
        c.alignment = _center()
        c.border    = _border_thin()
    ws.row_dimensions[r].height = 20


def _fila_dato(ws, valores, fila_idx, totales=False, color_monto=None):
    """Fila de datos con color alterno oscuro/claro."""
    ws.append(valores)
    r = ws.max_row
    bg = C_GRIS_OSC if fila_idx % 2 == 0 else C_GRIS_CLAR
    if totales:
        bg = C_AZUL_MED
    for i, v in enumerate(valores, 1):
        c = ws.cell(r, i)
        c.fill   = _fill(bg)
        c.border = _border_thin()
        c.alignment = _right() if isinstance(v, (int, float)) else _left()
        if totales:
            c.font = _font(bold=True, size=10,
                           color=color_monto or C_BLANCO)
        else:
            # Colorear montos negativos en rojo
            if isinstance(v, (int, float)) and v < 0:
                c.font = _font(size=10, color=C_ROJO)
            else:
                c.font = _font(size=10)
    ws.row_dimensions[r].height = 16


def _ajustar_columnas(ws, anchos):
    """Fija anchos de columna en caracteres."""
    for i, a in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = a


def _guardar(wb, nombre_sugerido):
    """Abre diálogo de guardado y graba el archivo."""
    if not OPENPYXL_OK:
        messagebox.showerror("Error",
            "Falta la librería openpyxl.\n"
            "Instálela con:  pip install openpyxl")
        return False
    ruta = filedialog.asksaveasfilename(
        title="Guardar Excel",
        defaultextension=".xlsx",
        initialfile=nombre_sugerido,
        filetypes=[("Excel", "*.xlsx"), ("Todos", "*.*")]
    )
    if not ruta:
        return False
    try:
        wb.save(ruta)
        messagebox.showinfo("Exportado",
            f"Archivo guardado correctamente:\n{ruta}")
        # Intentar abrir automáticamente
        if sys.platform == "win32":
            os.startfile(ruta)
        return True
    except Exception as e:
        messagebox.showerror("Error al guardar", str(e))
        return False


# ══════════════════════════════════════════════════════════════════════════════
#  FUNCIONES PÚBLICAS — una por cada reporte
# ══════════════════════════════════════════════════════════════════════════════

def exportar_ventas_diarias(desde, hasta, datos_tree):
    """datos_tree: lista de tuplas (fecha, n_ventas, sub, desc, iva, total)."""
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Ventas Diarias"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A6"

    cols = ["Fecha", "N° Ventas", "Subtotal ($)", "Descuento ($)",
            "IVA ($)", "Total ($)"]
    anchos = [14, 12, 16, 16, 14, 16]

    _cabecera_empresa(ws, "Reporte de Ventas Diarias", desde, hasta,
                      col_span=len(cols))
    _fila_encabezado(ws, cols)

    tt = ts = td = ti = 0
    for idx, row in enumerate(datos_tree):
        # row puede ser tupla con strings "$X.XX" o valores crudos
        fecha = row[0]
        n     = row[1]
        sub   = _num(row[2]);  ts += sub
        desc  = _num(row[3]);  td += desc
        iva   = _num(row[4]);  ti += iva
        tot   = _num(row[5]);  tt += tot
        _fila_dato(ws, [fecha, n, sub, desc, iva, tot], idx)

    # Fila totales
    _fila_dato(ws, ["TOTALES", "", ts, td, ti, tt],
               0, totales=True, color_monto="34D399")

    _ajustar_columnas(ws, anchos)
    _guardar(wb, f"VentasDiarias_{desde}_{hasta}.xlsx")


def exportar_ventas_mensuales(desde, hasta, datos_tree):
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Ventas Mensuales"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A6"

    cols = ["Mes", "N° Ventas", "Subtotal ($)", "Descuento ($)",
            "IVA ($)", "Total ($)"]
    anchos = [18, 12, 16, 16, 14, 16]

    _cabecera_empresa(ws, "Reporte de Ventas Mensuales", desde, hasta,
                      col_span=len(cols))
    _fila_encabezado(ws, cols)

    tt = ts = td = ti = 0
    for idx, row in enumerate(datos_tree):
        mes  = row[0]; n = row[1]
        sub  = _num(row[2]); ts += sub
        desc = _num(row[3]); td += desc
        iva  = _num(row[4]); ti += iva
        tot  = _num(row[5]); tt += tot
        _fila_dato(ws, [mes, n, sub, desc, iva, tot], idx)

    _fila_dato(ws, ["TOTALES", "", ts, td, ti, tt],
               0, totales=True, color_monto="34D399")
    _ajustar_columnas(ws, anchos)
    _guardar(wb, f"VentasMensuales_{desde}_{hasta}.xlsx")


def exportar_ganancias(desde, hasta, datos_tree):
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Ganancias"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A6"

    cols = ["Producto", "Unid. Vendidas", "Ingresos ($)",
            "Costo ($)", "Utilidad Bruta ($)", "Margen %"]
    anchos = [30, 14, 16, 14, 18, 12]

    _cabecera_empresa(ws, "Reporte de Ganancias por Producto",
                      desde, hasta, col_span=len(cols))
    _fila_encabezado(ws, cols)

    ting = tcost = tutil = 0
    for idx, row in enumerate(datos_tree):
        prod  = row[0]
        unid  = _num(row[1])
        ing   = _num(row[2]); ting  += ing
        costo = _num(row[3]); tcost += costo
        util  = _num(row[4]); tutil += util
        marg  = _num(row[5], pct=True)
        _fila_dato(ws, [prod, int(unid), ing, costo, util,
                        f"{marg:.1f}%"], idx)

    marg_tot = tutil / ting * 100 if ting else 0
    _fila_dato(ws, ["TOTALES", "", ting, tcost, tutil,
                    f"{marg_tot:.1f}%"],
               0, totales=True, color_monto="34D399")
    _ajustar_columnas(ws, anchos)
    _guardar(wb, f"Ganancias_{desde}_{hasta}.xlsx")


def exportar_inventario():
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    conn = get_connection()
    rows = conn.execute("""SELECT codigo, nombre, stock, stock_minimo,
                                  precio_compra, precio_venta
                           FROM productos WHERE activo=1
                           ORDER BY nombre""").fetchall()
    conn.close()

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Inventario"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A6"

    cols = ["Codigo", "Producto", "Stock", "Stock Min.",
            "P.Compra ($)", "P.Venta ($)", "Valor Compra ($)",
            "Valor Venta ($)", "Estado"]
    anchos = [10, 28, 9, 10, 13, 13, 15, 15, 10]

    _cabecera_empresa(ws, "Reporte de Inventario",
                      col_span=len(cols))
    _fila_encabezado(ws, cols)

    tv_c = tv_v = 0
    for idx, r in enumerate(rows):
        vc = r[2] * r[4]; vv = r[2] * r[5]
        tv_c += vc; tv_v += vv
        estado = "Bajo stock" if r[2] <= r[3] else "OK"
        _fila_dato(ws, [r[0], r[1], r[2], r[3],
                        r[4], r[5], vc, vv, estado], idx)
        # Colorear fila bajo stock
        if r[2] <= r[3]:
            for col in range(1, len(cols) + 1):
                ws.cell(ws.max_row, col).font = _font(size=10, color=C_ROJO)

    _fila_dato(ws, ["", "TOTALES", "", "", "", "", tv_c, tv_v, ""],
               0, totales=True, color_monto="34D399")
    _ajustar_columnas(ws, anchos)
    hoy = date.today().strftime("%Y%m%d")
    _guardar(wb, f"Inventario_{hoy}.xlsx")


def exportar_balance():
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    conn = get_connection()
    inv_val = (conn.execute("SELECT SUM(stock*precio_compra) FROM productos WHERE activo=1").fetchone()[0] or 0)
    cx_c    = (conn.execute("SELECT SUM(total) FROM ventas WHERE estado='Credito'").fetchone()[0] or 0)
    cx_p    = (conn.execute("SELECT SUM(total) FROM compras WHERE estado='Credito'").fetchone()[0] or 0)
    ingresos= (conn.execute("SELECT SUM(total) FROM ventas").fetchone()[0] or 0)
    egresos = (conn.execute("SELECT SUM(total) FROM compras").fetchone()[0] or 0)
    conn.close()

    efectivo     = ingresos - egresos
    activo_c     = efectivo + cx_c + inv_val
    total_activo = activo_c
    total_pasivo = cx_p
    patrimonio   = total_activo - total_pasivo

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Balance General"
    ws.sheet_view.showGridLines = False

    cols = ["Cuenta", "Importe ($)"]
    anchos = [40, 20]
    _cabecera_empresa(ws, "Balance General",
                      col_span=len(cols))
    _fila_encabezado(ws, cols)

    def sec(titulo, color_hex):
        ws.append([titulo, ""])
        r = ws.max_row
        for i in [1, 2]:
            c = ws.cell(r, i)
            c.fill = _fill(color_hex)
            c.font = _font(bold=True, size=11)
            c.alignment = _left()
        ws.row_dimensions[r].height = 18

    def lin(lbl, val, bold=False, color="F1F5F9"):
        ws.append([lbl, val])
        r = ws.max_row
        ws.cell(r, 1).font = _font(bold=bold, size=10, color=color)
        ws.cell(r, 1).fill = _fill(C_GRIS_CLAR)
        ws.cell(r, 1).alignment = _left()
        ws.cell(r, 2).font = _font(bold=bold, size=10, color=color)
        ws.cell(r, 2).fill = _fill(C_GRIS_CLAR)
        ws.cell(r, 2).alignment = _right()
        for i in [1, 2]:
            ws.cell(r, i).border = _border_thin()

    sec("ACTIVOS", "1E3A5F")
    lin("  ACTIVO CORRIENTE", activo_c, bold=True)
    lin("    Efectivo y equivalentes", efectivo)
    lin("    Cuentas por cobrar clientes", cx_c)
    lin("    Inventarios", inv_val)
    lin("TOTAL ACTIVO", total_activo, bold=True, color="34D399")
    ws.append([])

    sec("PASIVOS", "3B1515")
    lin("  PASIVO CORRIENTE", total_pasivo, bold=True)
    lin("    Cuentas por pagar proveedores", cx_p)
    lin("TOTAL PASIVO", total_pasivo, bold=True, color=C_ROJO)
    ws.append([])

    sec("PATRIMONIO", "1A1F3B")
    lin("  PATRIMONIO NETO", patrimonio, bold=True, color="A78BFA")
    lin("TOTAL PASIVO + PATRIMONIO",
        total_pasivo + patrimonio, bold=True,
        color="34D399" if abs((total_pasivo+patrimonio)-total_activo) < 0.01 else C_ROJO)

    _ajustar_columnas(ws, anchos)
    hoy = date.today().strftime("%Y%m%d")
    _guardar(wb, f"BalanceGeneral_{hoy}.xlsx")


def exportar_estado_resultados(desde, hasta):
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    conn = get_connection()
    v = conn.execute("""SELECT COALESCE(SUM(subtotal),0),COALESCE(SUM(descuento),0),
                               COALESCE(SUM(iva),0),COALESCE(SUM(total),0)
                        FROM ventas WHERE DATE(fecha) BETWEEN ? AND ?""",
                     (desde, hasta)).fetchone()
    costo = conn.execute("""SELECT COALESCE(SUM(vd.cantidad*p.precio_compra),0)
                             FROM venta_detalles vd
                             JOIN ventas ve ON vd.venta_id=ve.id
                             JOIN productos p ON vd.producto_id=p.id
                             WHERE DATE(ve.fecha) BETWEEN ? AND ?""",
                         (desde, hasta)).fetchone()[0]
    conn.close()

    ingresos      = v[0]; descuentos = v[1]
    iva_cobrado   = v[2]
    ingreso_neto  = ingresos - descuentos
    ut_bruta      = ingreso_neto - costo
    pt            = ut_bruta * 0.15
    ut_ant_ir     = ut_bruta - pt
    ir            = ut_ant_ir * 0.25
    ut_neta       = ut_ant_ir - ir

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Estado de Resultados"
    ws.sheet_view.showGridLines = False

    cols = ["Concepto", "Importe ($)"]
    anchos = [42, 20]
    _cabecera_empresa(ws, "Estado de Resultados", desde, hasta,
                      col_span=len(cols))
    _fila_encabezado(ws, cols)

    def sec(titulo, color_hex):
        ws.append([titulo, ""])
        r = ws.max_row
        for i in [1, 2]:
            c = ws.cell(r, i)
            c.fill = _fill(color_hex)
            c.font = _font(bold=True, size=11)
        ws.row_dimensions[r].height = 18

    def lin(lbl, val, bold=False, color="F1F5F9", nivel=0):
        ws.append(["  " * nivel + lbl, val])
        r = ws.max_row
        bg = C_GRIS_OSC if ws.max_row % 2 == 0 else C_GRIS_CLAR
        ws.cell(r, 1).font = _font(bold=bold, size=10, color=color)
        ws.cell(r, 1).fill = _fill(bg)
        ws.cell(r, 1).alignment = _left()
        ws.cell(r, 2).font = _font(bold=bold, size=10, color=color)
        ws.cell(r, 2).fill = _fill(bg)
        ws.cell(r, 2).alignment = _right()
        for i in [1, 2]:
            ws.cell(r, i).border = _border_thin()

    sec("INGRESOS", "0F3D20")
    lin("Ventas brutas",              ingresos,     nivel=1)
    lin("(-) Descuentos en ventas",  -descuentos,   nivel=1, color=C_NARANJA)
    lin("INGRESOS NETOS",             ingreso_neto,  bold=True, color="34D399")
    ws.append([])
    sec("COSTOS", "3B0F0F")
    lin("Costo de mercaderia vendida", costo,  nivel=1)
    lin("UTILIDAD BRUTA",             ut_bruta, bold=True,
        color="34D399" if ut_bruta >= 0 else C_ROJO)
    ws.append([])
    sec("DEDUCCIONES LEGALES", "1A1F3B")
    lin("(-) 15% Participacion trabajadores", -pt, nivel=1, color=C_NARANJA)
    lin("Utilidad antes de IR",       ut_ant_ir, nivel=1)
    lin("(-) 25% Impuesto a la Renta", -ir, nivel=1, color=C_NARANJA)
    ws.append([])
    lin("UTILIDAD NETA DEL EJERCICIO", ut_neta, bold=True,
        color="34D399" if ut_neta >= 0 else C_ROJO)
    ws.append([])
    iva_pct = int(get_iva() * 100)
    lin(f"IVA {iva_pct}% cobrado en ventas (informativo)",
        iva_cobrado, color="94A3B8")

    _ajustar_columnas(ws, anchos)
    _guardar(wb, f"EstadoResultados_{desde}_{hasta}.xlsx")


def exportar_kardex(producto_nombre, filas_kardex, metodo):
    """
    filas_kardex: lista de dicts con claves
      fecha, detalle, tipo,
      ent_cant, ent_vunit, ent_total,
      sal_cant, sal_vunit, sal_total,
      exist_cant, exist_vunit, exist_total
    """
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Kardex"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A8"

    n_cols = 11
    _cabecera_empresa(ws, f"Kardex de Inventario — {metodo}",
                      col_span=n_cols)

    # Fila producto
    ws.append([f"Producto: {producto_nombre}"])
    ws.merge_cells(start_row=ws.max_row, start_column=1,
                   end_row=ws.max_row, end_column=n_cols)
    c = ws.cell(ws.max_row, 1)
    c.font = _font(bold=True, size=11, color="60A5FA")
    c.fill = _fill(C_AZUL_OSC)
    c.alignment = _left()

    # Encabezados agrupados
    ws.append(["", "",
               "ENTRADAS", "", "",
               "SALIDAS",  "", "",
               "EXISTENCIAS", "", ""])
    r_grup = ws.max_row
    for col, (label, color) in enumerate([
        (2, ("", C_AZUL_OSC)),
        (3, ("ENTRADAS",    "16A34A")),
        (6, ("SALIDAS",     "DC2626")),
        (9, ("EXISTENCIAS", "2563EB")),
    ], 0):
        pass

    grp_data = [
        (1, 2, "", C_AZUL_OSC),
        (3, 5, "ENTRADAS",    "16A34A"),
        (6, 8, "SALIDAS",     "DC2626"),
        (9, 11, "EXISTENCIAS", "2563EB"),
    ]
    for c1, c2, label, color in grp_data:
        ws.merge_cells(start_row=r_grup, start_column=c1,
                       end_row=r_grup, end_column=c2)
        cell = ws.cell(r_grup, c1)
        cell.value     = label
        cell.font      = _font(bold=True, size=10)
        cell.fill      = _fill(color)
        cell.alignment = _center()
        cell.border    = _border_thin()
    ws.row_dimensions[r_grup].height = 18

    # Sub-encabezados
    sub_cols = ["Fecha", "Detalle",
                "Cant.", "V.Unit.", "Total",
                "Cant.", "V.Unit.", "Total",
                "Cant.", "V.Unit.", "Total"]
    _fila_encabezado(ws, sub_cols)

    col_colors = {
        "entrada": "16A34A",
        "salida":  "DC2626",
        "ajuste":  "D97706",
    }

    for idx, f in enumerate(filas_kardex):
        tipo = f.get("tipo", "")
        color_txt = col_colors.get(tipo.lower(), "F1F5F9")

        def v(x):
            return x if x != "" else None

        vals = [
            f.get("fecha", "")[:10] if f.get("fecha") else "",
            f.get("detalle", ""),
            v(f.get("ent_cant", "")),
            v(f.get("ent_vunit", "")),
            v(f.get("ent_total", "")),
            v(f.get("sal_cant", "")),
            v(f.get("sal_vunit", "")),
            v(f.get("sal_total", "")),
            v(f.get("exist_cant", "")),
            v(f.get("exist_vunit", "")),
            v(f.get("exist_total", "")),
        ]
        ws.append(vals)
        r = ws.max_row
        bg = C_GRIS_OSC if idx % 2 == 0 else C_GRIS_CLAR
        for i, val in enumerate(vals, 1):
            c = ws.cell(r, i)
            c.fill   = _fill(bg)
            c.border = _border_thin()
            c.font   = _font(size=10, color=color_txt)
            c.alignment = _right() if isinstance(val, (int, float)) else _left()
        ws.row_dimensions[r].height = 15

    anchos = [12, 22, 7, 10, 11, 7, 10, 11, 7, 10, 11]
    _ajustar_columnas(ws, anchos)

    nombre_archivo = producto_nombre.replace(" ", "_").replace("/", "-")
    _guardar(wb, f"Kardex_{nombre_archivo}_{metodo}.xlsx")


def exportar_rol_pagos(periodo_label, filas, totales):
    """filas: lista de dicts con codigo,nombres,cargo,dias_trabajados,total_ingresos,
    aporte_personal,fondo_reserva,neto_pagar,aporte_patronal."""
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Rol de Pagos"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A6"

    cols = ["Código","Nombres","Cargo","Días","Ingresos","Ap. Personal 9.45%",
            "Fondo Reserva","Neto a Pagar","Ap. Patronal 11.15%"]
    anchos = [10, 26, 16, 7, 12, 14, 13, 13, 16]

    _cabecera_empresa(ws, f"Rol de Pagos — {periodo_label}", col_span=len(cols))
    _fila_encabezado(ws, cols)

    for idx, f in enumerate(filas):
        _fila_dato(ws, [f["codigo"], f["nombres"], f.get("cargo","") or "", f["dias_trabajados"],
                        f["total_ingresos"], f["aporte_personal"], f["fondo_reserva"],
                        f["neto_pagar"], f["aporte_patronal"]], idx)

    _fila_dato(ws, ["TOTALES","","","", totales["total_ingresos"], totales["aporte_personal"],
                    totales["fondo_reserva"], totales["neto_pagar"], totales["aporte_patronal"]],
               0, totales=True, color_monto="34D399")
    _ajustar_columnas(ws, anchos)
    _guardar(wb, f"RolDePagos_{periodo_label.replace(' ','_').replace('/','-')}.xlsx")


def exportar_planilla_iess(periodo_label, filas, totales):
    """filas: lista de dicts con cedula,nombres,base_aportacion,aporte_personal,
    aporte_patronal,total_aporte."""
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Planilla IESS"
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A6"

    cols = ["Cédula","Nombres","Remuneración Aportación","Ap. Personal 9.45%",
            "Ap. Patronal 11.15%","Total Aporte IESS"]
    anchos = [14, 28, 22, 16, 16, 16]

    _cabecera_empresa(ws, f"Planilla de Aportes IESS — {periodo_label}", col_span=len(cols))
    _fila_encabezado(ws, cols)

    for idx, f in enumerate(filas):
        _fila_dato(ws, [f["cedula"], f["nombres"], f["base_aportacion"],
                        f["aporte_personal"], f["aporte_patronal"], f["total_aporte"]], idx)

    _fila_dato(ws, ["TOTALES","", totales["base_aportacion"], totales["aporte_personal"],
                    totales["aporte_patronal"], totales["total_aporte"]],
               0, totales=True, color_monto="34D399")
    _ajustar_columnas(ws, anchos)

    ws.append([])
    ws.append(["Nota: planilla referencial para declarar en el portal SUA del IESS (www.iess.gob.ec)."
               " No reemplaza la declaración oficial."])
    ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=len(cols))
    ws.cell(ws.max_row,1).font = _font(size=9, italic=True, color=C_TEXTO_MUT)

    _guardar(wb, f"PlanillaIESS_{periodo_label.replace(' ','_').replace('/','-')}.xlsx")


def exportar_decimos(tipo_label, anio, filas, total_valor):
    """filas: lista de dicts con codigo,nombres,meses_base,valor."""
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = tipo_label[:31]
    ws.sheet_view.showGridLines = False
    ws.freeze_panes = "A6"

    cols = ["Código","Nombres","Meses base","Valor a Pagar"]
    anchos = [10, 30, 12, 16]

    _cabecera_empresa(ws, f"{tipo_label} — Año {anio}", col_span=len(cols))
    _fila_encabezado(ws, cols)

    for idx, f in enumerate(filas):
        _fila_dato(ws, [f["codigo"], f["nombres"], f["meses_base"], f["valor"]], idx)

    _fila_dato(ws, ["TOTAL","","", total_valor], 0, totales=True, color_monto="34D399")
    _ajustar_columnas(ws, anchos)
    _guardar(wb, f"{tipo_label.replace(' ','_')}_{anio}.xlsx")


def exportar_liquidacion(empleado_nombre, detalle):
    """detalle: dict devuelto por nomina_calc.calcular_liquidacion(), más
    'tipo_salida', 'fecha_salida', 'sueldo'."""
    if not OPENPYXL_OK:
        messagebox.showerror("Error", "Instale openpyxl: pip install openpyxl")
        return
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Liquidación"
    ws.sheet_view.showGridLines = False
    col_span = 2

    _cabecera_empresa(ws, "Acta de Liquidación / Finiquito", col_span=col_span)

    ws.append([f"Empleado: {empleado_nombre}"])
    ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=col_span)
    ws.cell(ws.max_row,1).font = _font(bold=True, size=11, color="60A5FA")
    ws.cell(ws.max_row,1).fill = _fill(C_AZUL_OSC)

    ws.append([f"Fecha de salida: {detalle.get('fecha_salida','')}   |   Tipo: {detalle.get('tipo_salida','')}"])
    ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=col_span)
    ws.cell(ws.max_row,1).font = _font(size=10, italic=True, color=C_TEXTO_MUT)
    ws.cell(ws.max_row,1).fill = _fill(C_AZUL_OSC)
    ws.append([f"Tiempo de servicio: {detalle.get('anios_servicio',0)} años, "
               f"{detalle.get('meses_servicio',0)} meses, {detalle.get('dias_servicio',0)} días"])
    ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=col_span)
    ws.cell(ws.max_row,1).font = _font(size=10, italic=True, color=C_TEXTO_MUT)
    ws.cell(ws.max_row,1).fill = _fill(C_AZUL_OSC)
    ws.append([])

    _fila_encabezado(ws, ["Concepto", "Valor"])
    conceptos = [
        ("Sueldo pendiente último mes", detalle.get("sueldo_pendiente",0)),
        ("Décimo tercero proporcional", detalle.get("decimo_tercero",0)),
        ("Décimo cuarto proporcional", detalle.get("decimo_cuarto",0)),
        ("Vacaciones no gozadas", detalle.get("vacaciones",0)),
        ("Fondo de reserva pendiente", detalle.get("fondo_reserva_pendiente",0)),
        ("Indemnización despido intempestivo (Art. 188)", detalle.get("indemnizacion",0)),
        ("Bonificación por desahucio 25% (Art. 185)", detalle.get("bonificacion_desahucio",0)),
    ]
    for idx, (c1, v) in enumerate(conceptos):
        _fila_dato(ws, [c1, v], idx)
    _fila_dato(ws, ["TOTAL LIQUIDACIÓN", detalle.get("total",0)], 0, totales=True, color_monto="34D399")

    ws.append([])
    ws.append(["⚠️ Herramienta de cálculo referencial. Verifique con un contador o abogado "
               "laboral antes de pagar un finiquito definitivo."])
    ws.merge_cells(start_row=ws.max_row, start_column=1, end_row=ws.max_row, end_column=col_span)
    ws.cell(ws.max_row,1).font = _font(size=9, italic=True, color="F59E0B")

    _ajustar_columnas(ws, [38, 16])
    nombre_archivo = empleado_nombre.replace(" ", "_").replace("/", "-")
    _guardar(wb, f"Liquidacion_{nombre_archivo}.xlsx")


# ── helpers internos ──────────────────────────────────────────────────────────
def _num(val, pct=False):
    """Convierte string '$1,234.56' o '12.3%' a float."""
    if isinstance(val, (int, float)):
        return float(val)
    try:
        clean = str(val).replace("$", "").replace(",", "").replace("%", "").strip()
        return float(clean) if clean else 0.0
    except:
        return 0.0
