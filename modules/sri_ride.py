"""
sri_ride.py - Generador de RIDE (Representacion Impresa del Documento Electronico)
Genera el comprobante imprimible en pantalla y exportable a TXT/impresora.
"""
import os, sys
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, get_config

def generar_ride_texto(venta_id: int) -> str:
    """Genera el RIDE como texto formateado (para mostrar en pantalla)."""
    conn = get_connection()
    v = conn.execute("""
        SELECT v.id, v.numero_factura, v.fecha, v.subtotal, v.descuento,
               v.iva, v.total,
               COALESCE(v.sri_clave_acceso,'') sri_clave_acceso,
               COALESCE(v.sri_numero_autorizacion,'') sri_numero_autorizacion,
               COALESCE(v.sri_fecha_autorizacion,'') sri_fecha_autorizacion,
               COALESCE(v.sri_ambiente,'PRUEBAS') sri_ambiente,
               COALESCE(c.nombre,'CONSUMIDOR FINAL') cli_nombre,
               COALESCE(c.cedula_ruc,'9999999999') cli_id,
               COALESCE(c.direccion,'NA') cli_dir,
               COALESCE(c.email,'') cli_email
        FROM ventas v LEFT JOIN clientes c ON v.cliente_id=c.id
        WHERE v.id=?""", (venta_id,)).fetchone()
    dets = conn.execute("""
        SELECT p.nombre, p.codigo, vd.cantidad, vd.precio_unitario,
               vd.descuento, vd.subtotal
        FROM venta_detalles vd JOIN productos p ON vd.producto_id=p.id
        WHERE vd.venta_id=?""", (venta_id,)).fetchall()
    conn.close()

    if not v:
        return "Venta no encontrada."

    emp   = get_config("empresa_nombre",   "MI EMPRESA S.A.")
    ruc   = get_config("empresa_ruc",      "9999999999001")
    dir_  = get_config("empresa_direccion","Av. Principal 123")
    tel   = get_config("empresa_telefono", "")
    ciudad= get_config("empresa_ciudad",   "")
    iva_pct = get_config("iva_porcentaje", "15")

    sep  = "=" * 64
    sep2 = "-" * 64
    lineas = [
        sep,
        emp.center(64),
        f"RUC: {ruc}".center(64),
        f"{dir_}".center(64),
        f"{ciudad}  Tel: {tel}".center(64),
        sep,
        "FACTURA ELECTRONICA".center(64),
        sep2,
        f"N° Comprobante : {v['numero_factura']}",
        f"Clave Acceso   : {v['sri_clave_acceso'] if v['sri_clave_acceso'] else 'PENDIENTE'}",
        f"N° Autorización: {v['sri_numero_autorizacion'] if v['sri_numero_autorizacion'] else 'PENDIENTE'}",
        f"Fecha Emisión  : {(v['fecha'] or '')[:16]}",
        f"Fecha Autoriza : {v['sri_fecha_autorizacion'] if v['sri_fecha_autorizacion'] else 'PENDIENTE'}",
        f"Ambiente       : {v['sri_ambiente'] if v['sri_ambiente'] else 'PRUEBAS'}",
        sep2,
        f"CLIENTE        : {v['cli_nombre']}",
        f"Identificación : {v['cli_id']}",
        f"Dirección      : {v['cli_dir']}",
        sep2,
        f"{'DESCRIPCIÓN':<28} {'CANT':>5} {'P.UNIT':>9} {'SUBTOTAL':>10}",
        sep2,
    ]
    for d in dets:
        nom = d[0][:28].ljust(28)
        lineas.append(f"{nom} {d[2]:>5.0f} {d[3]:>9.2f} {d[5]:>10.2f}")

    lineas += [
        sep2,
        f"{'SUBTOTAL':>50}  ${v['subtotal']:>9.2f}",
        f"{'DESCUENTO':>50}  ${v['descuento']:>9.2f}",
        f"{'IVA ' + iva_pct + '%':>50}  ${v['iva']:>9.2f}",
        sep,
        f"{'TOTAL':>50}  ${v['total']:>9.2f}",
        sep,
        "",
        "GRACIAS POR SU COMPRA".center(64),
        "",
        "Documento valido para sustento tributario".center(64),
        "Consulte en: https://sri.gob.ec".center(64),
        sep,
    ]
    return "\n".join(lineas)
