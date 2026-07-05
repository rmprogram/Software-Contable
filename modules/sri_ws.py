"""
sri_ws.py - Comunicacion con Webservices SRI Ecuador
Endpoints SOAP para recepción y autorización de comprobantes electrónicos.
"""
import os, sys, base64, requests
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ── URLs SRI por ambiente ─────────────────────────────────────────────────────
WS_RECEPCION = {
    "PRUEBAS":    "https://celcer.sri.gob.ec/comprobantes-electronicos-ws/RecepcionComprobantesOffline?wsdl",
    "PRODUCCION": "https://cel.sri.gob.ec/comprobantes-electronicos-ws/RecepcionComprobantesOffline?wsdl",
}
WS_AUTORIZACION = {
    "PRUEBAS":    "https://celcer.sri.gob.ec/comprobantes-electronicos-ws/AutorizacionComprobantesOffline?wsdl",
    "PRODUCCION": "https://cel.sri.gob.ec/comprobantes-electronicos-ws/AutorizacionComprobantesOffline?wsdl",
}

TIMEOUT = 30  # segundos


def _soap_body_recepcion(xml_b64: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ec="http://ec.gob.sri.ws.recepcion">
  <soapenv:Header/>
  <soapenv:Body>
    <ec:validarComprobante>
      <xml>{xml_b64}</xml>
    </ec:validarComprobante>
  </soapenv:Body>
</soapenv:Envelope>"""


def _soap_body_autorizacion(clave_acceso: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<soapenv:Envelope
    xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ec="http://ec.gob.sri.ws.autorizacion">
  <soapenv:Header/>
  <soapenv:Body>
    <ec:autorizacionComprobante>
      <claveAccesoComprobante>{clave_acceso}</claveAccesoComprobante>
    </ec:autorizacionComprobante>
  </soapenv:Body>
</soapenv:Envelope>"""


def enviar_comprobante(xml_bytes: bytes, ambiente: str) -> dict:
    """
    Envía el comprobante al SRI (recepción).
    Retorna dict con: estado, mensaje, errores
    """
    xml_b64 = base64.b64encode(xml_bytes).decode()
    url = WS_RECEPCION.get(ambiente, WS_RECEPCION["PRUEBAS"])
    soap_body = _soap_body_recepcion(xml_b64)

    try:
        resp = requests.post(
            url,
            data=soap_body.encode("utf-8"),
            headers={"Content-Type": "text/xml; charset=utf-8",
                     "SOAPAction": ""},
            timeout=TIMEOUT,
            verify=False   # SRI usa certificados propios
        )
        return _parsear_respuesta_recepcion(resp.text)
    except requests.exceptions.ConnectionError:
        return {"estado": "ERROR_RED",
                "mensaje": "Sin conexión al SRI. Verifique internet.",
                "errores": []}
    except requests.exceptions.Timeout:
        return {"estado": "ERROR_TIMEOUT",
                "mensaje": "El SRI no respondió a tiempo.",
                "errores": []}
    except Exception as e:
        return {"estado": "ERROR", "mensaje": str(e), "errores": []}


def consultar_autorizacion(clave_acceso: str, ambiente: str) -> dict:
    """
    Consulta la autorización de un comprobante ya enviado.
    Retorna dict con: autorizado, numero_autorizacion, fecha_autorizacion,
                      ambiente, comprobante_xml, mensajes
    """
    url = WS_AUTORIZACION.get(ambiente, WS_AUTORIZACION["PRUEBAS"])
    soap_body = _soap_body_autorizacion(clave_acceso)

    try:
        resp = requests.post(
            url,
            data=soap_body.encode("utf-8"),
            headers={"Content-Type": "text/xml; charset=utf-8",
                     "SOAPAction": ""},
            timeout=TIMEOUT,
            verify=False
        )
        return _parsear_respuesta_autorizacion(resp.text)
    except requests.exceptions.ConnectionError:
        return {"autorizado": False,
                "mensaje": "Sin conexión al SRI.",
                "numero_autorizacion": None,
                "fecha_autorizacion": None}
    except Exception as e:
        return {"autorizado": False, "mensaje": str(e),
                "numero_autorizacion": None, "fecha_autorizacion": None}


def _parsear_respuesta_recepcion(xml_text: str) -> dict:
    try:
        root = _parse_soap(xml_text)
        # Buscar estado
        estado_el = root.find(".//{*}estado")
        estado = estado_el.text if estado_el is not None else "DESCONOCIDO"
        # Buscar mensajes de error
        errores = []
        for msg in root.findall(".//{*}mensaje"):
            errores.append(msg.text or "")
        for msg in root.findall(".//{*}informacionAdicional"):
            errores.append(msg.text or "")
        return {"estado": estado, "mensaje": "; ".join(errores) or estado,
                "errores": errores}
    except Exception as e:
        return {"estado": "ERROR_PARSE", "mensaje": str(e), "errores": []}


def _parsear_respuesta_autorizacion(xml_text: str) -> dict:
    try:
        root = _parse_soap(xml_text)
        num_aut  = root.find(".//{*}numeroAutorizacion")
        fecha_el = root.find(".//{*}fechaAutorizacion")
        amb_el   = root.find(".//{*}ambiente")
        estado_el= root.find(".//{*}estado")

        numero    = num_aut.text  if num_aut  is not None else None
        fecha     = fecha_el.text if fecha_el is not None else None
        estado    = estado_el.text if estado_el is not None else "NO_AUTORIZADO"
        autorizado = estado == "AUTORIZADO"

        mensajes = [m.text or "" for m in root.findall(".//{*}mensaje")]

        return {
            "autorizado":          autorizado,
            "estado":              estado,
            "numero_autorizacion": numero,
            "fecha_autorizacion":  fecha,
            "mensajes":            mensajes,
            "mensaje":             "; ".join(mensajes) if mensajes else estado,
        }
    except Exception as e:
        return {"autorizado": False, "mensaje": str(e),
                "numero_autorizacion": None, "fecha_autorizacion": None,
                "estado": "ERROR_PARSE"}


def _parse_soap(xml_text: str):
    from lxml import etree
    try:
        return etree.fromstring(xml_text.encode("utf-8"))
    except Exception:
        # Intentar limpiando BOM u otros artefactos
        cleaned = xml_text.strip().lstrip("\ufeff")
        return etree.fromstring(cleaned.encode("utf-8"))
