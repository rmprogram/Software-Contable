"""
sri_firma.py - Firma digital XAdES-BES para comprobantes SRI Ecuador
Usa cryptography + lxml. El certificado es un archivo .p12 (PKCS#12).
"""
import os, sys, base64, hashlib
from datetime import datetime, timezone
from lxml import etree
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography import x509

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _sha1_b64(data: bytes) -> str:
    return base64.b64encode(hashlib.sha1(data).digest()).decode()


def _sha256_b64(data: bytes) -> str:
    return base64.b64encode(hashlib.sha256(data).digest()).decode()


def firmar_xml(xml_bytes: bytes, p12_path: str, p12_password: str) -> bytes:
    """
    Firma el XML con XAdES-BES usando el certificado .p12 del BCE/ANF.
    Retorna el XML firmado como bytes.
    """
    # Cargar certificado .p12
    try:
        with open(p12_path, "rb") as f:
            p12_data = f.read()
        password_bytes = p12_password.encode("utf-8") if p12_password else None
        private_key, certificate, chain = pkcs12.load_key_and_certificates(
            p12_data, password_bytes)
    except Exception as e:
        raise ValueError(f"Error al cargar certificado .p12: {e}")

    # Parsear XML original
    root = etree.fromstring(xml_bytes)

    # Namespace XML-DSig y XAdES
    NS_DS    = "http://www.w3.org/2000/09/xmldsig#"
    NS_XADES = "http://uri.etsi.org/01903/v1.3.2#"
    NS_EC    = "http://www.w3.org/2001/10/xml-exc-c14n#"

    # Canonicalizar el documento completo (C14N)
    c14n_doc = etree.tostring(root, method="c14n", exclusive=True)
    digest_doc = _sha1_b64(c14n_doc)

    # Obtener datos del certificado
    cert_der      = certificate.public_bytes(serialization.Encoding.DER)
    cert_b64      = _b64(cert_der)
    cert_digest   = _sha1_b64(cert_der)
    cert_serial   = str(certificate.serial_number)
    issuer_dn     = certificate.issuer.rfc4514_string()

    # SignedInfo
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Construir bloque Signature manualmente (XAdES-BES simplificado)
    sig_id = "Signature1"
    ref_id = "Reference-ID-" + sig_id

    signature = etree.SubElement(root, f"{{{NS_DS}}}Signature",
                                 Id=sig_id,
                                 nsmap={"ds": NS_DS, "xades": NS_XADES})

    signed_info = etree.SubElement(signature, f"{{{NS_DS}}}SignedInfo")
    etree.SubElement(signed_info, f"{{{NS_DS}}}CanonicalizationMethod",
                     Algorithm="http://www.w3.org/TR/2001/REC-xml-c14n-20010315")
    etree.SubElement(signed_info, f"{{{NS_DS}}}SignatureMethod",
                     Algorithm="http://www.w3.org/2000/09/xmldsig#rsa-sha1")

    # Referencia al documento
    ref = etree.SubElement(signed_info, f"{{{NS_DS}}}Reference",
                           Id=ref_id, URI="#comprobante")
    transforms = etree.SubElement(ref, f"{{{NS_DS}}}Transforms")
    etree.SubElement(transforms, f"{{{NS_DS}}}Transform",
                     Algorithm="http://www.w3.org/2001/10/xml-exc-c14n#")
    etree.SubElement(ref, f"{{{NS_DS}}}DigestMethod",
                     Algorithm="http://www.w3.org/2000/09/xmldsig#sha1")
    dm_val = etree.SubElement(ref, f"{{{NS_DS}}}DigestValue")
    dm_val.text = digest_doc

    # SignatureValue (placeholder, se firma después)
    sig_val_el = etree.SubElement(signature, f"{{{NS_DS}}}SignatureValue",
                                  Id=f"SignatureValue-{sig_id}")

    # KeyInfo
    key_info = etree.SubElement(signature, f"{{{NS_DS}}}KeyInfo",
                                Id=f"KeyInfo-{sig_id}")
    x509_data = etree.SubElement(key_info, f"{{{NS_DS}}}X509Data")
    cert_el = etree.SubElement(x509_data, f"{{{NS_DS}}}X509Certificate")
    cert_el.text = cert_b64

    # Object con QualifyingProperties (XAdES)
    obj_el = etree.SubElement(signature, f"{{{NS_DS}}}Object",
                              Id=f"QualifyingProperties-{sig_id}")
    qp = etree.SubElement(obj_el, f"{{{NS_XADES}}}QualifyingProperties",
                          Target=f"#{sig_id}")
    sp = etree.SubElement(qp, f"{{{NS_XADES}}}SignedProperties",
                          Id=f"SignedProperties-{sig_id}")
    ssp = etree.SubElement(sp, f"{{{NS_XADES}}}SignedSignatureProperties")
    st = etree.SubElement(ssp, f"{{{NS_XADES}}}SigningTime")
    st.text = ahora

    # Firmar SignedInfo canonicalizado
    c14n_si = etree.tostring(signed_info, method="c14n", exclusive=True)
    firma_bytes = private_key.sign(c14n_si, padding.PKCS1v15(), hashes.SHA1())
    sig_val_el.text = _b64(firma_bytes)

    xml_firmado = etree.tostring(root, pretty_print=True,
                                 xml_declaration=True, encoding="UTF-8")
    return xml_firmado
