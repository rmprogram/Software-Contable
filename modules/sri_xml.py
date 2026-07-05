"""
sri_xml.py - Generador de XML para Facturacion Electronica SRI Ecuador
Especificación: Ficha Técnica Comprobantes Electrónicos v2.21
Ambiente: Pruebas (1) | Producción (2)
"""
import os, sys, hashlib
from datetime import datetime
from lxml import etree

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, get_config

# ── Constantes SRI ────────────────────────────────────────────────────────────
AMBIENTE = {"PRUEBAS": "1", "PRODUCCION": "2"}
TIPO_EMISION = {"NORMAL": "1", "CONTINGENCIA": "2"}
TIPO_COMPROBANTE_FACTURA = "01"
TIPO_ID = {
    "RUC":    "04",
    "CEDULA": "05",
    "PASAPORTE": "06",
    "CONSUMIDOR_FINAL": "07",
    "EXTERIOR": "08",
}


def _get_sri_config():
    conn = get_connection()
    r = conn.execute("SELECT * FROM sri_config WHERE activo=1 LIMIT 1").fetchone()
    conn.close()
    if not r:
        raise ValueError("No hay configuración SRI. Configure en Facturación Electrónica > Configuración.")
    return dict(r)


def generar_clave_acceso(fecha_emision, tipo_comprobante, ruc,
                          ambiente, serie, secuencial, codigo_numerico=None,
                          tipo_emision="1"):
    """
    Genera la clave de acceso de 49 dígitos según algoritmo SRI.
    fecha_emision: 'ddmmaaaa'
    """
    if codigo_numerico is None:
        import random
        codigo_numerico = str(random.randint(10000000, 99999999))

    # Concatenar: fecha(8)+tipoComp(2)+RUC(13)+ambiente(1)+serie(6)+secuencial(9)+codigoNum(8)+tipoEmision(1)
    serie_6    = serie.replace("-", "")[:6].zfill(6)          # ej: 001001
    sec_9      = str(secuencial).zfill(9)
    cod_num_8  = str(codigo_numerico).zfill(8)[:8]

    base = (fecha_emision + tipo_comprobante + ruc +
            ambiente + serie_6 + sec_9 + cod_num_8 + tipo_emision)

    # Módulo 11 para dígito verificador
    digito = _modulo11(base)
    return base + str(digito)


def _modulo11(cadena):
    """Calcula el dígito verificador por módulo 11."""
    factores = [2, 3, 4, 5, 6, 7]
    total = 0
    f_idx = 0
    for ch in reversed(cadena):
        total += int(ch) * factores[f_idx % len(factores)]
        f_idx += 1
    residuo = total % 11
    if residuo == 0:   return 0
    if residuo == 1:   return 1
    return 11 - residuo


def _texto(parent, tag, text, **attribs):
    el = etree.SubElement(parent, tag, **attribs)
    el.text = str(text) if text is not None else ""
    return el


def generar_xml_factura(venta_id):
    """
    Genera el XML de la factura electrónica SRI para una venta dada.
    Retorna (xml_bytes, clave_acceso, numero_autorizacion_provisional)
    """
    cfg = _get_sri_config()
    conn = get_connection()

    # Datos de la venta
    v = conn.execute("""
        SELECT v.*, COALESCE(c.nombre,'CONSUMIDOR FINAL') cli_nombre,
               COALESCE(c.cedula_ruc,'9999999999') cli_id,
               COALESCE(c.direccion,'NA') cli_dir,
               COALESCE(c.email,'') cli_email,
               COALESCE(c.telefono,'') cli_tel
        FROM ventas v LEFT JOIN clientes c ON v.cliente_id=c.id
        WHERE v.id=?""", (venta_id,)).fetchone()

    detalles = conn.execute("""
        SELECT p.nombre, p.codigo, vd.cantidad,
               vd.precio_unitario, vd.descuento, vd.subtotal
        FROM venta_detalles vd JOIN productos p ON vd.producto_id=p.id
        WHERE vd.venta_id=?""", (venta_id,)).fetchall()

    conn.close()

    if not v:
        raise ValueError(f"Venta {venta_id} no encontrada.")

    # Determinar tipo de identificación del cliente
    cli_id_raw = v["cli_id"].replace("-","").strip()
    if cli_id_raw == "9999999999":
        tipo_id_cli = TIPO_ID["CONSUMIDOR_FINAL"]
    elif len(cli_id_raw) == 13:
        tipo_id_cli = TIPO_ID["RUC"]
    elif len(cli_id_raw) == 10:
        tipo_id_cli = TIPO_ID["CEDULA"]
    else:
        tipo_id_cli = TIPO_ID["PASAPORTE"]

    # Datos de emisión
    fecha_obj = datetime.now()
    fecha_emision_str = fecha_obj.strftime("%d/%m/%Y")
    fecha_clave       = fecha_obj.strftime("%d%m%Y")

    amb_cod  = AMBIENTE.get(cfg["ambiente"], "1")
    te_cod   = TIPO_EMISION.get(cfg.get("tipo_emision","NORMAL"), "1")
    serie    = f"{cfg['codigo_establecimiento']}{cfg['codigo_punto_emision']}"
    sec      = cfg["secuencial_actual"]

    clave_acceso = generar_clave_acceso(
        fecha_clave, TIPO_COMPROBANTE_FACTURA,
        cfg["ruc_emisor"], amb_cod, serie, sec,
        tipo_emision=te_cod)

    numero_comprobante = (f"{cfg['codigo_establecimiento']}-"
                          f"{cfg['codigo_punto_emision']}-"
                          f"{str(sec).zfill(9)}")

    # ── Construcción XML ──────────────────────────────────────────────────────
    factura = etree.Element("factura", id="comprobante", version="1.1.0")

    # infoTributaria
    it = etree.SubElement(factura, "infoTributaria")
    _texto(it, "ambiente",          amb_cod)
    _texto(it, "tipoEmision",       te_cod)
    _texto(it, "razonSocial",       cfg["razon_social"])
    _texto(it, "nombreComercial",   cfg.get("nombre_comercial") or cfg["razon_social"])
    _texto(it, "ruc",               cfg["ruc_emisor"])
    _texto(it, "claveAcceso",       clave_acceso)
    _texto(it, "codDoc",            TIPO_COMPROBANTE_FACTURA)
    _texto(it, "estab",             cfg["codigo_establecimiento"])
    _texto(it, "ptoEmi",            cfg["codigo_punto_emision"])
    _texto(it, "secuencial",        str(sec).zfill(9))
    _texto(it, "dirMatriz",         cfg["direccion_matriz"])

    # infoFactura
    inf = etree.SubElement(factura, "infoFactura")
    _texto(inf, "fechaEmision",           fecha_emision_str)
    _texto(inf, "dirEstablecimiento",     cfg["direccion_establecimiento"])
    _texto(inf, "obligadoContabilidad",   "SI")
    _texto(inf, "tipoIdentificacionComprador", tipo_id_cli)
    _texto(inf, "razonSocialComprador",   v["cli_nombre"])
    _texto(inf, "identificacionComprador",cli_id_raw)
    _texto(inf, "direccionComprador",     v["cli_dir"] or "NA")
    _texto(inf, "totalSinImpuestos",      f"{v['subtotal'] - v['descuento']:.2f}")
    _texto(inf, "totalDescuento",         f"{v['descuento']:.2f}")

    # totalConImpuestos
    tci = etree.SubElement(inf, "totalConImpuestos")
    ti_el = etree.SubElement(tci, "totalImpuesto")
    iva_pct = float(get_config("iva_porcentaje","15"))
    _texto(ti_el, "codigo",            "2")   # IVA
    _texto(ti_el, "codigoPorcentaje",  _cod_porcentaje_iva(iva_pct))
    _texto(ti_el, "baseImponible",     f"{v['subtotal'] - v['descuento']:.2f}")
    _texto(ti_el, "valor",             f"{v['iva']:.2f}")

    _texto(inf, "propina",             "0.00")
    _texto(inf, "importeTotal",        f"{v['total']:.2f}")
    _texto(inf, "moneda",              "DOLAR")

    # pagos
    pagos = etree.SubElement(inf, "pagos")
    pago  = etree.SubElement(pagos, "pago")
    _texto(pago, "formaPago",   "01")   # SIN UTILIZACION DEL SISTEMA FINANCIERO
    _texto(pago, "total",       f"{v['total']:.2f}")
    _texto(pago, "plazo",       "0")
    _texto(pago, "unidadTiempo","dias")

    # detalles
    dets_el = etree.SubElement(factura, "detalles")
    for det in detalles:
        d_el   = etree.SubElement(dets_el, "detalle")
        precio_unit = det[3]
        cant        = det[2]
        desc_val    = det[4]
        subtotal    = det[5]
        precio_total_sin_imp = precio_unit * cant

        _texto(d_el, "codigoPrincipal",    det[1] or "S/C")
        _texto(d_el, "descripcion",         det[0])
        _texto(d_el, "cantidad",            f"{cant:.2f}")
        _texto(d_el, "precioUnitario",      f"{precio_unit:.6f}")
        _texto(d_el, "descuento",           f"{desc_val:.2f}")
        _texto(d_el, "precioTotalSinImpuesto", f"{precio_total_sin_imp - desc_val:.2f}")

        imps = etree.SubElement(d_el, "impuestos")
        imp  = etree.SubElement(imps, "impuesto")
        _texto(imp, "codigo",           "2")
        _texto(imp, "codigoPorcentaje", _cod_porcentaje_iva(iva_pct))
        _texto(imp, "tarifa",           f"{iva_pct:.0f}")
        base_imp = precio_total_sin_imp - desc_val
        _texto(imp, "baseImponible",    f"{base_imp:.2f}")
        _texto(imp, "valor",            f"{base_imp * iva_pct / 100:.2f}")

    # infoAdicional (email, teléfono)
    if v["cli_email"] or v["cli_tel"]:
        ia = etree.SubElement(factura, "infoAdicional")
        if v["cli_email"]:
            cam = etree.SubElement(ia, "campoAdicional", nombre="email")
            cam.text = v["cli_email"]
        if v["cli_tel"]:
            cam2 = etree.SubElement(ia, "campoAdicional", nombre="telefono")
            cam2.text = v["cli_tel"]

    xml_bytes = etree.tostring(factura, pretty_print=True,
                               xml_declaration=True, encoding="UTF-8")
    return xml_bytes, clave_acceso, numero_comprobante


def _cod_porcentaje_iva(pct):
    """Código de porcentaje IVA según catálogo SRI."""
    pct = float(pct)
    if pct == 0:   return "0"
    if pct == 5:   return "5"
    if pct == 8:   return "8"   # histórico
    if pct == 12:  return "2"   # histórico
    if pct == 14:  return "3"   # histórico
    if pct == 15:  return "4"
    return "4"   # default 15%
