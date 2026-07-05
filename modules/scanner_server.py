"""
scanner_server.py — Servidor HTTP para recibir códigos desde el celular.

La librería ZXing viene empaquetada con la aplicación (assets/zxing.min.js)
y se sirve localmente, por lo que NI el celular NI la PC necesitan internet
para que la cámara funcione.

Como respaldo (por ejemplo, si la instalación quedó incompleta y falta el
archivo empaquetado) se intenta descargar de un CDN, pero esto ya no es
el camino principal.
"""

import threading
import queue
import socket
import json
import os
import sys
import ssl
import ipaddress
import datetime
import urllib.request
import urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn

# ── Caché de la librería ZXing ─────────────────────────────────────────────────
_ZXING_JS: bytes | None = None
_ZXING_LOCK = threading.Lock()

# NOTA: la versión 0.1.4 de @zxing/browser publica su build UMD como
# "zxing-browser.min.js" (no "index.min.js" — ese nombre es de otro paquete,
# @zxing/library). Esa diferencia de nombre era la causa de que la descarga
# fallara siempre, incluso con internet disponible en la PC.
_ZXING_URLS = [
    "https://cdn.jsdelivr.net/npm/@zxing/browser@0.1.4/umd/zxing-browser.min.js",
    "https://unpkg.com/@zxing/browser@0.1.4/umd/zxing-browser.min.js",
]


def _ruta_assets() -> str:
    """Carpeta 'assets', tanto en desarrollo como empaquetado (.exe)."""
    if getattr(sys, 'frozen', False):
        base = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, 'assets')


def _cargar_zxing_local() -> bytes | None:
    """Carga ZXing desde el archivo empaquetado con la app (sin red, instantáneo)."""
    ruta = os.path.join(_ruta_assets(), 'zxing.min.js')
    try:
        with open(ruta, 'rb') as f:
            data = f.read()
        if len(data) > 10_000:
            return data
    except Exception:
        pass
    return None


def _descargar_zxing_cdn() -> bytes | None:
    """Respaldo: descarga ZXing de internet (solo si falta el archivo local)."""
    for url in _ZXING_URLS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "SisContab/1.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read()
            if len(data) > 10_000:          # archivo válido, no una página de error
                return data
        except Exception:
            continue
    return None


def _obtener_zxing() -> bool:
    """Asegura que la librería ZXing esté disponible (local primero, CDN de respaldo)."""
    global _ZXING_JS
    with _ZXING_LOCK:
        if _ZXING_JS is not None:
            return True
        data = _cargar_zxing_local() or _descargar_zxing_cdn()
        if data:
            _ZXING_JS = data
            return True
        return False


# ── Certificado HTTPS (necesario para que el celular permita usar la cámara) ───
# Los navegadores móviles (Chrome/Safari) solo permiten acceder a la cámara
# (getUserMedia) en "contextos seguros": HTTPS o "localhost". Una página
# servida por http://192.168.x.x:8765 (IP de la red local) NO califica como
# segura, así que aunque el usuario dé permiso, la API de cámara ni siquiera
# aparece disponible en el navegador. Por eso "Activar Cámara" no funcionaba.
#
# La solución es servir por HTTPS con un certificado autofirmado. El celular
# mostrará una advertencia de seguridad la PRIMERA vez (es normal, por ser un
# certificado no emitido por una entidad pública) — el usuario debe tocar
# "Avanzado" → "Continuar de todos modos" una sola vez, y desde ahí la cámara
# funciona con normalidad dentro de la red local.
def _ruta_certs() -> str:
    """Carpeta donde se guarda el certificado, persistente entre ejecuciones."""
    if getattr(sys, 'frozen', False):
        appdata = os.environ.get('LOCALAPPDATA', os.path.expanduser('~'))
        d = os.path.join(appdata, 'SisContab', 'certs')
    else:
        d = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'db', 'certs')
    os.makedirs(d, exist_ok=True)
    return d


def _certificado_cubre_ip(ruta_crt: str, ip: str) -> bool:
    """True si el certificado ya emitido incluye la IP actual en su SAN."""
    try:
        from cryptography import x509
        with open(ruta_crt, 'rb') as f:
            cert = x509.load_pem_x509_certificate(f.read())
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        ips = [str(v) for v in san.get_values_for_type(x509.IPAddress)]
        return ip in ips
    except Exception:
        return False


def _generar_certificado(ip: str, ruta_crt: str, ruta_key: str) -> None:
    """Genera un certificado autofirmado válido para 'localhost' y la IP local."""
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "SisContab Scanner")])

    san = [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
    try:
        san.append(x509.IPAddress(ipaddress.ip_address(ip)))
    except ValueError:
        pass

    ahora = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(nombre)
        .issuer_name(nombre)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(ahora - datetime.timedelta(days=1))
        .not_valid_after(ahora + datetime.timedelta(days=3650))
        .add_extension(x509.SubjectAlternativeName(san), critical=False)
        .sign(key, hashes.SHA256())
    )

    with open(ruta_crt, 'wb') as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(ruta_key, 'wb') as f:
        f.write(key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        ))


def _obtener_certificado(ip: str):
    """Devuelve (ruta_crt, ruta_key), generando el certificado si hace falta
    (primera vez, o si la IP local cambió desde la última ejecución)."""
    d = _ruta_certs()
    ruta_crt = os.path.join(d, 'scanner.crt')
    ruta_key = os.path.join(d, 'scanner.key')
    hace_falta = (not os.path.exists(ruta_crt) or not os.path.exists(ruta_key)
                  or not _certificado_cubre_ip(ruta_crt, ip))
    if hace_falta:
        _generar_certificado(ip, ruta_crt, ruta_key)
    return ruta_crt, ruta_key


# ── Página HTML del scanner ────────────────────────────────────────────────────
def _build_page(zxing_disponible: bool) -> str:
    if zxing_disponible:
        script_tag = '<script src="/zxing.js"></script>'
        cam_section = """
  <div class="card" id="camCard" style="display:none">
    <video id="preview" autoplay muted playsinline
           style="width:100%;border-radius:10px;border:2px solid #818cf8;
                  background:#000;display:block;max-height:260px;object-fit:cover">
    </video>
  </div>
  <div class="card">
    <button class="cam"  id="btnCam">📷 Activar Cámara</button>
    <button class="stop" id="btnStop" style="display:none">⏹ Detener Cámara</button>
  </div>"""
        cam_js = """
async function startCamera() {
  btnCam.disabled = true;
  if (!window.isSecureContext || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    setStatus('❌ El navegador bloquea la cámara en esta conexión. Verifique que la URL empiece con https:// y que haya aceptado la advertencia de seguridad.', 'err');
    btnCam.disabled = false;
    return;
  }
  setStatus('⏳ Iniciando cámara…', 'info');
  try {
    const codeReader = new ZXingBrowser.BrowserMultiFormatReader();
    const devices = await ZXingBrowser.BrowserCodeReader.listVideoInputDevices();
    if (!devices || !devices.length) {
      setStatus('❌ No se encontró cámara', 'err');
      btnCam.disabled = false; return;
    }
    const back = devices.find(d => /back|rear|environment/i.test(d.label))
               || devices[devices.length - 1];
    controls = await codeReader.decodeFromVideoDevice(
      back.deviceId, preview,
      (result) => {
        if (!result) return;
        const code = result.getText();
        const now  = Date.now();
        if (code === lastCode && now - lastTs < 2200) return;
        lastCode = code; lastTs = now;
        enviar(code);
      }
    );
    camCard.style.display = 'block';
    btnCam.style.display  = 'none';
    btnStop.style.display = 'block';
    btnCam.disabled       = false;
    setStatus('📷 Cámara activa — apunte al código', 'info');
  } catch(e) {
    btnCam.disabled = false;
    if (e.name === 'NotAllowedError')
      setStatus('❌ Permiso de cámara denegado — permítalo en el navegador', 'err');
    else
      setStatus('❌ Error: ' + e.message, 'err');
  }
}
function stopCamera() {
  if (controls) { controls.stop(); controls = null; }
  camCard.style.display = 'none';
  btnCam.style.display  = 'block';
  btnStop.style.display = 'none';
  setStatus('Cámara detenida', 'info');
}
btnCam.onclick  = startCamera;
btnStop.onclick = stopCamera;"""
    else:
        script_tag = ""
        cam_section = """
  <div class="card" style="border-color:#ef4444">
    <p style="color:#f59e0b;font-size:.9rem;text-align:center">
      ⚠️ La librería de cámara no pudo descargarse.<br>
      Use el campo manual para enviar códigos.
    </p>
  </div>"""
        cam_js = ""

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1.0,user-scalable=no">
  <title>Scanner · SisContab</title>
  {script_tag}
  <style>
    *{{box-sizing:border-box;margin:0;padding:0}}
    body{{font-family:system-ui,sans-serif;background:#0f1117;color:#e2e8f0;
         display:flex;flex-direction:column;align-items:center;
         padding:16px;min-height:100vh}}
    h1{{color:#818cf8;font-size:1.4rem;margin-bottom:2px}}
    .sub{{color:#64748b;font-size:.8rem;margin-bottom:14px}}
    .card{{background:#1e293b;border-radius:14px;padding:16px;width:100%;
           max-width:420px;margin:8px 0;border:1px solid #334155}}
    input{{width:100%;padding:14px;border-radius:10px;border:2px solid #818cf8;
           background:#0f172a;color:#fff;font-size:1.1rem;margin:8px 0;
           outline:none;letter-spacing:1px}}
    input:focus{{border-color:#a78bfa}}
    button{{width:100%;padding:14px;border-radius:10px;border:none;
            font-size:1rem;font-weight:700;cursor:pointer;margin:5px 0;
            transition:opacity .15s}}
    button:active{{opacity:.7}}
    button:disabled{{opacity:.4;cursor:default}}
    .cam {{background:#818cf8;color:#fff}}
    .stop{{background:#ef4444;color:#fff}}
    .send{{background:#22c55e;color:#000}}
    #status{{text-align:center;padding:12px;border-radius:10px;
             margin:4px 0;font-size:.92rem;font-weight:600;word-break:break-all}}
    .ok  {{background:#14532d;color:#4ade80}}
    .err {{background:#450a0a;color:#f87171}}
    .info{{background:#1e3a5f;color:#93c5fd}}
    .warn{{background:#451a03;color:#fbbf24}}
    #counter{{color:#f59e0b;font-size:.85rem;text-align:center;margin-top:6px}}
    .tabs{{display:flex;width:100%;max-width:420px;gap:6px;margin-bottom:4px}}
    .tab{{flex:1;padding:12px 6px;border-radius:10px;border:2px solid #334155;
          background:#1e293b;color:#94a3b8;font-size:.85rem;font-weight:700;
          text-align:center;cursor:pointer;transition:all .15s}}
    .tab.active{{border-color:#818cf8;color:#fff}}
    .tab.active.tabProd{{background:#312e81}}
    .tab.active.tabCard{{background:#3b0764;border-color:#c084fc}}
    .cardMode .send{{background:#c084fc}}
    .cardMode input{{border-color:#c084fc}}
    .cardWarn{{color:#e9d5ff;font-size:.8rem;text-align:center;margin-bottom:4px}}
  </style>
</head>
<body>
  <h1>📷 Scanner SisContab</h1>
  <p class="sub" id="subtitulo">Escanee productos para el Punto de Venta</p>

  <div class="tabs">
    <div class="tab active tabProd" id="tabProducto">📦 Productos</div>
    <div class="tab tabCard" id="tabTarjeta">💳 Cobrar con Tarjeta</div>
  </div>

  <div class="card" id="statusCard">
    <div id="status" class="info">⏳ Listo — conectado al POS</div>
    <div id="counter">Códigos enviados: 0</div>
  </div>

  <div class="card" id="certNotice" style="display:none;border-color:#f59e0b">
    <p style="color:#fbbf24;font-size:.82rem;text-align:center">
      🔒 ¿Vio una advertencia de "conexión no privada" al entrar? Es normal
      — toque <b>Avanzado → Continuar</b> una sola vez. Es un certificado
      local para permitir el uso de la cámara, no sale de su red.
    </p>
  </div>

  {cam_section}

  <div class="card" id="manualCard">
    <p class="cardWarn" id="cardWarn" style="display:none">
      ⚠️ Al escanear o enviar el código se cobrará automáticamente el total
      del carrito actual con esta tarjeta digital.
    </p>
    <label style="color:#94a3b8;font-size:.82rem;display:block;margin-bottom:4px" id="lblManual">
      ✏️ O ingrese el código manualmente:
    </label>
    <input id="codInput" type="text" inputmode="text"
           placeholder="Código de barras…"
           autocomplete="off" autocorrect="off" spellcheck="false">
    <button class="send" id="btnSend">➕ Enviar Código</button>
  </div>

<script>
'use strict';
let count=0, controls=null, lastCode='', lastTs=0, modo='producto';
const codIn   = document.getElementById('codInput');
const st      = document.getElementById('status');
const cnt     = document.getElementById('counter');
const btnCam  = document.getElementById('btnCam');
const btnStop = document.getElementById('btnStop');
const camCard = document.getElementById('camCard');
const preview = document.getElementById('preview');
const tabProd = document.getElementById('tabProducto');
const tabCard = document.getElementById('tabTarjeta');
const subt    = document.getElementById('subtitulo');
const cardWarn= document.getElementById('cardWarn');
const lblManual = document.getElementById('lblManual');
const btnSend = document.getElementById('btnSend');

function setModo(m) {{
  modo = m;
  const esTarjeta = (m === 'tarjeta');
  tabProd.classList.toggle('active', !esTarjeta);
  tabCard.classList.toggle('active', esTarjeta);
  document.body.classList.toggle('cardMode', esTarjeta);
  cardWarn.style.display = esTarjeta ? 'block' : 'none';
  codIn.placeholder = esTarjeta ? 'Número de tarjeta digital…' : 'Código de barras…';
  lblManual.textContent = esTarjeta
    ? '✏️ O ingrese el número de la tarjeta manualmente:'
    : '✏️ O ingrese el código manualmente:';
  btnSend.textContent = esTarjeta ? '💳 Cobrar con esta Tarjeta' : '➕ Enviar Código';
  subt.textContent = esTarjeta
    ? 'Escanee o ingrese la tarjeta digital del cliente para cobrar'
    : 'Escanee productos para el Punto de Venta';
  setStatus(esTarjeta ? '💳 Modo cobro — escanee la tarjeta' : 'Listo — apunte al código', 'info');
  codIn.focus();
}}
tabProd.onclick = () => setModo('producto');
tabCard.onclick = () => setModo('tarjeta');

function setStatus(msg, type) {{ st.textContent=msg; st.className=type||'info'; }}

async function enviar(codigo) {{
  codigo = codigo.trim();
  if (!codigo) return;
  const esTarjeta = (modo === 'tarjeta');
  setStatus(esTarjeta ? '⏳ Cobrando…' : '⏳ Enviando…', 'info');
  try {{
    const r = await fetch('/scan', {{
      method:'POST',
      headers:{{'Content-Type':'application/json'}},
      body: JSON.stringify({{codigo, modo}})
    }});
    const d = await r.json();
    if (d.ok) {{
      count++;
      cnt.textContent = 'Códigos enviados: ' + count;
      setStatus('✅ ' + (esTarjeta ? (d.msg || 'Cobro realizado') : codigo), 'ok');
      setTimeout(() => setStatus(esTarjeta ? '💳 Modo cobro — escanee la tarjeta' : 'Listo — apunte al siguiente código', 'info'), esTarjeta ? 3500 : 2000);
    }} else {{
      setStatus('❌ ' + (d.msg||'Error'), 'err');
      setTimeout(() => setStatus(esTarjeta ? '💳 Modo cobro — escanee la tarjeta' : 'Listo — apunte al siguiente código', 'info'), 4000);
    }}
  }} catch(e) {{
    setStatus('❌ Sin conexión al servidor POS', 'err');
  }}
}}

btnSend.onclick = () => {{
  enviar(codIn.value); codIn.value=''; codIn.focus();
}};
codIn.addEventListener('keydown', e => {{
  if (e.key==='Enter') {{ enviar(codIn.value); codIn.value=''; }}
}});

{cam_js}

if (location.protocol === 'https:') {{
  document.getElementById('certNotice').style.display = 'block';
}}

codIn.focus();
</script>
</body>
</html>"""


# ── Manejador HTTP ─────────────────────────────────────────────────────────────
class _Handler(BaseHTTPRequestHandler):
    server_version = "SisContab-Scanner/1.0"

    def setup(self):
        # Si el socket es HTTPS, el saludo TLS (handshake) se hace aquí,
        # dentro del hilo de esta conexión — no en el bucle principal que
        # acepta conexiones. Si se hiciera ahí (comportamiento por defecto),
        # una sola conexión lenta o incompleta (algo muy común en celulares,
        # que suelen abrir varias conexiones a la vez al cargar una página)
        # bloquearía a TODAS las demás y la página parecería "no cargar".
        if isinstance(self.request, ssl.SSLSocket):
            try:
                self.request.settimeout(8)
                self.request.do_handshake()
            except Exception:
                # Conexión que no completó el saludo TLS (ruido de red,
                # un escaneo, o un enlace http:// viejo golpeando el puerto
                # https). Se descarta sin afectar a otras conexiones.
                try:
                    self.request.close()
                except Exception:
                    pass
                return
            self.request.settimeout(None)
        super().setup()

    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path in ('/', '/index.html'):
            body = self.server.html_page
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', len(body))
            self.end_headers()
            self.wfile.write(body)

        elif self.path == '/zxing.js' and _ZXING_JS:
            self.send_response(200)
            self.send_header('Content-Type', 'application/javascript')
            self.send_header('Content-Length', len(_ZXING_JS))
            self.send_header('Cache-Control', 'max-age=86400')
            self.end_headers()
            self.wfile.write(_ZXING_JS)

        elif self.path == '/ping':
            self._json({'ok': True})
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == '/scan':
            try:
                length = int(self.headers.get('Content-Length', 0))
                data   = json.loads(self.rfile.read(length).decode('utf-8'))
                codigo = str(data.get('codigo', '')).strip()
                modo   = str(data.get('modo', 'producto')).strip() or 'producto'
                if not codigo:
                    self._json({'ok': False, 'msg': 'Código vacío'}, 400)
                    return
                cb = getattr(self.server, 'scan_callback', None)
                if not cb:
                    self._json({'ok': False, 'msg': 'El POS no está conectado.'}, 503)
                    return
                if modo == 'tarjeta':
                    # Modo cobro: esperamos el resultado real (cobrado o
                    # rechazado) para poder mostrárselo al cajero en el
                    # celular, en vez de responder de inmediato.
                    result_q = queue.Queue()
                    cb(codigo, modo, result_q)
                    try:
                        ok, msg = result_q.get(timeout=15)
                    except queue.Empty:
                        ok, msg = False, 'El POS no respondió a tiempo.'
                    self._json({'ok': ok, 'msg': msg, 'codigo': codigo})
                else:
                    cb(codigo, modo)
                    self._json({'ok': True, 'codigo': codigo})
            except Exception as e:
                self._json({'ok': False, 'msg': str(e)}, 500)
        else:
            self.send_response(404)
            self.end_headers()

    def _json(self, data, code=200):
        body = json.dumps(data).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(body))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)


# ── Servidor con hilos ──────────────────────────────────────────────────────────
# ThreadingMixIn: atiende varias conexiones del celular/PC al mismo tiempo en
# vez de una por una. Combinado con el handshake TLS diferido (arriba), esto
# es lo que evita que la página se quede "cargando" indefinidamente.
class _ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


# ── Clase principal ────────────────────────────────────────────────────────────
class ScannerServer:
    """Servidor WiFi para recibir códigos desde un celular en la red local."""

    def __init__(self):
        self._server        = None
        self._thread        = None
        self.activo         = False
        self.puerto         = 8765
        self.callback       = None
        self.zxing_ok       = False      # True si la librería está disponible
        self.https_ok       = False      # True si el servidor quedó en HTTPS
        self.ultimo_error_https = None   # Motivo si HTTPS no pudo activarse

    def get_ip(self):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('8.8.8.8', 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return '127.0.0.1'

    def get_url(self):
        esquema = "https" if self.https_ok else "http"
        return f"{esquema}://{self.get_ip()}:{self.puerto}"

    def start(self, puerto=None, callback=None):
        if self.activo:
            return True, "Ya está activo"
        if puerto:
            self.puerto = puerto
        if callback:
            self.callback = callback

        # La librería local se lee del disco al instante (no requiere red).
        global _ZXING_JS
        if _ZXING_JS is None:
            with _ZXING_LOCK:
                if _ZXING_JS is None:
                    _ZXING_JS = _cargar_zxing_local()
        zxing_listo = _ZXING_JS is not None

        try:
            self._server = _ThreadingHTTPServer(('0.0.0.0', self.puerto), _Handler)

            # Intentar habilitar HTTPS con certificado autofirmado: sin esto,
            # el celular NO permite usar la cámara aunque el usuario dé
            # permiso, porque http://<ip-local> no es un "contexto seguro"
            # para los navegadores móviles.
            https_ok = False
            self.ultimo_error_https = None
            try:
                ip = self.get_ip()
                ruta_crt, ruta_key = _obtener_certificado(ip)
                ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                ctx.load_cert_chain(certfile=ruta_crt, keyfile=ruta_key)
                # do_handshake_on_connect=False: el saludo TLS se hace luego,
                # dentro de _Handler.setup() (en el hilo de cada conexión),
                # para no bloquear la aceptación de nuevas conexiones.
                self._server.socket = ctx.wrap_socket(
                    self._server.socket, server_side=True,
                    do_handshake_on_connect=False)
                https_ok = True
            except Exception as e:
                # Si algo falla generando el certificado (p.ej. permisos de
                # disco), se sigue con HTTP: el código manual y el lector HID
                # seguirán funcionando, solo la cámara del celular no.
                https_ok = False
                self.ultimo_error_https = str(e)

            self._server.scan_callback = self.callback
            self._server.html_page     = _build_page(zxing_listo).encode('utf-8')
            self._thread = threading.Thread(
                target=self._server.serve_forever, daemon=True)
            self._thread.start()
            self.activo   = True
            self.zxing_ok = zxing_listo
            self.https_ok = https_ok

            if not zxing_listo:
                # Respaldo: el archivo empaquetado no estaba (instalación
                # incompleta/dañada) — se intenta bajar de internet en segundo
                # plano, sin bloquear el arranque del servidor.
                dl_thread = threading.Thread(
                    target=self._descargar_y_servir, daemon=True)
                dl_thread.start()

            return True, self.get_url()
        except OSError as e:
            return False, str(e)

    def _descargar_y_servir(self):
        """Respaldo: descarga ZXing de internet y actualiza la página sin reiniciar el servidor."""
        global _ZXING_JS
        ok = _obtener_zxing()
        self.zxing_ok = ok
        if self._server:
            self._server.html_page = _build_page(ok).encode('utf-8')

    def stop(self):
        if self._server:
            self._server.shutdown()
            self._server = None
        self.activo = False

    def set_callback(self, callback):
        self.callback = callback
        if self._server:
            self._server.scan_callback = callback


# ── Singleton de módulo ────────────────────────────────────────────────────────
_instancia: ScannerServer | None = None


def get_scanner_server() -> ScannerServer:
    """Retorna la instancia única del servidor (persiste entre frames)."""
    global _instancia
    if _instancia is None:
        _instancia = ScannerServer()
    return _instancia
