import sqlite3
import os
import sys
import hashlib
from datetime import datetime

def _get_data_dir():
    """
    Datos en AppData del usuario (instalado) o junto al .exe/script (portable).
    - Instalado como app Windows : C:/Users/<user>/AppData/Local/SisContab/
    - Carpeta portable o desarrollo: <carpeta_proyecto>/db/
    """
    if getattr(sys, 'frozen', False):
        # .exe compilado → datos en AppData/Local/SisContab (no requiere admin)
        appdata = os.environ.get('LOCALAPPDATA', os.path.expanduser('~'))
        data_dir = os.path.join(appdata, 'SisContab')
    else:
        # Script Python → junto al proyecto
        data_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'db')
    os.makedirs(data_dir, exist_ok=True)
    return data_dir

_DATA_DIR = _get_data_dir()
DB_PATH   = os.path.join(_DATA_DIR, "contabilidad.db")

# Directorio de respaldos
BACKUP_DIR = os.path.join(_DATA_DIR, "respaldos")
os.makedirs(BACKUP_DIR, exist_ok=True)

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def init_db():
    conn = get_connection()
    c = conn.cursor()
    c.executescript("""
        CREATE TABLE IF NOT EXISTS configuracion (
            clave TEXT PRIMARY KEY,
            valor TEXT
        );

        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            rol TEXT NOT NULL CHECK(rol IN ('Administrador','Contador','Cajero')),
            activo INTEGER DEFAULT 1,
            creado TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE NOT NULL,
            nombre TEXT NOT NULL,
            cedula_ruc TEXT,
            direccion TEXT,
            telefono TEXT,
            email TEXT,
            activo INTEGER DEFAULT 1,
            creado TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS proveedores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE NOT NULL,
            nombre TEXT NOT NULL,
            cedula_ruc TEXT,
            direccion TEXT,
            telefono TEXT,
            email TEXT,
            contacto TEXT,
            activo INTEGER DEFAULT 1,
            creado TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE NOT NULL,
            nombre TEXT NOT NULL,
            descripcion TEXT,
            precio_compra REAL DEFAULT 0,
            precio_venta REAL DEFAULT 0,
            stock INTEGER DEFAULT 0,
            stock_minimo INTEGER DEFAULT 5,
            activo INTEGER DEFAULT 1,
            creado TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS compras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero_factura TEXT UNIQUE NOT NULL,
            proveedor_id INTEGER NOT NULL,
            fecha TEXT DEFAULT (datetime('now','localtime')),
            subtotal REAL DEFAULT 0,
            iva REAL DEFAULT 0,
            total REAL DEFAULT 0,
            estado TEXT DEFAULT 'Pagada',
            observaciones TEXT,
            usuario_id INTEGER,
            FOREIGN KEY(proveedor_id) REFERENCES proveedores(id),
            FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
        );

        CREATE TABLE IF NOT EXISTS compra_detalles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            compra_id INTEGER NOT NULL,
            producto_id INTEGER NOT NULL,
            cantidad INTEGER NOT NULL,
            precio_unitario REAL NOT NULL,
            subtotal REAL NOT NULL,
            FOREIGN KEY(compra_id) REFERENCES compras(id),
            FOREIGN KEY(producto_id) REFERENCES productos(id)
        );

        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero_factura TEXT UNIQUE NOT NULL,
            cliente_id INTEGER,
            fecha TEXT DEFAULT (datetime('now','localtime')),
            subtotal REAL DEFAULT 0,
            descuento REAL DEFAULT 0,
            iva REAL DEFAULT 0,
            total REAL DEFAULT 0,
            estado TEXT DEFAULT 'Pagada',
            observaciones TEXT,
            usuario_id INTEGER,
            FOREIGN KEY(cliente_id) REFERENCES clientes(id),
            FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
        );

        CREATE TABLE IF NOT EXISTS venta_detalles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            venta_id INTEGER NOT NULL,
            producto_id INTEGER NOT NULL,
            cantidad INTEGER NOT NULL,
            precio_unitario REAL NOT NULL,
            descuento REAL DEFAULT 0,
            subtotal REAL NOT NULL,
            FOREIGN KEY(venta_id) REFERENCES ventas(id),
            FOREIGN KEY(producto_id) REFERENCES productos(id)
        );

        CREATE TABLE IF NOT EXISTS inventario_movimientos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER NOT NULL,
            tipo TEXT NOT NULL CHECK(tipo IN ('Entrada','Salida','Ajuste')),
            cantidad INTEGER NOT NULL,
            costo_unitario REAL DEFAULT 0,
            motivo TEXT,
            referencia TEXT,
            fecha TEXT DEFAULT (datetime('now','localtime')),
            usuario_id INTEGER,
            FOREIGN KEY(producto_id) REFERENCES productos(id),
            FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
        );

        CREATE TABLE IF NOT EXISTS tarjetas_digitales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero TEXT UNIQUE NOT NULL,
            titular TEXT,
            saldo REAL DEFAULT 0,
            activa INTEGER DEFAULT 1,
            creado TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS tarjeta_movimientos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tarjeta_id INTEGER NOT NULL,
            tipo TEXT NOT NULL CHECK(tipo IN ('Recarga','Compra','Ajuste','Reverso')),
            monto REAL NOT NULL,
            saldo_resultante REAL NOT NULL,
            referencia TEXT,
            usuario_id INTEGER,
            fecha TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY(tarjeta_id) REFERENCES tarjetas_digitales(id),
            FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
        );

        CREATE TABLE IF NOT EXISTS capital_movimientos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo TEXT NOT NULL CHECK(tipo IN ('Venta','Compra','Ajuste Manual','Inicial')),
            monto REAL NOT NULL,
            saldo_resultante REAL NOT NULL,
            referencia TEXT,
            usuario_id INTEGER,
            fecha TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
        );

        CREATE TABLE IF NOT EXISTS empleados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE NOT NULL,
            cedula TEXT UNIQUE NOT NULL,
            nombres TEXT NOT NULL,
            cargo TEXT,
            fecha_ingreso TEXT NOT NULL,
            fecha_salida TEXT,
            sueldo REAL NOT NULL DEFAULT 0,
            tipo_contrato TEXT DEFAULT 'Indefinido',
            fondo_reserva_mensual INTEGER DEFAULT 1,
            region_decimo TEXT DEFAULT 'Costa y Galápagos',
            cuenta_banco TEXT,
            telefono TEXT,
            direccion TEXT,
            activo INTEGER DEFAULT 1,
            creado TEXT DEFAULT (datetime('now','localtime'))
        );

        CREATE TABLE IF NOT EXISTS nomina_periodos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            anio INTEGER NOT NULL,
            mes INTEGER NOT NULL,
            estado TEXT DEFAULT 'Abierto',
            fecha_cierre TEXT,
            asiento_id INTEGER,
            UNIQUE(anio,mes)
        );

        CREATE TABLE IF NOT EXISTS nomina_detalle (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            periodo_id INTEGER NOT NULL,
            empleado_id INTEGER NOT NULL,
            dias_trabajados REAL DEFAULT 30,
            sueldo_proporcional REAL DEFAULT 0,
            horas_extra_valor REAL DEFAULT 0,
            otros_ingresos REAL DEFAULT 0,
            total_ingresos REAL DEFAULT 0,
            aporte_personal REAL DEFAULT 0,
            otros_descuentos REAL DEFAULT 0,
            total_descuentos REAL DEFAULT 0,
            fondo_reserva REAL DEFAULT 0,
            neto_pagar REAL DEFAULT 0,
            aporte_patronal REAL DEFAULT 0,
            FOREIGN KEY(periodo_id) REFERENCES nomina_periodos(id),
            FOREIGN KEY(empleado_id) REFERENCES empleados(id),
            UNIQUE(periodo_id, empleado_id)
        );

        CREATE TABLE IF NOT EXISTS decimos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empleado_id INTEGER NOT NULL,
            tipo TEXT NOT NULL CHECK(tipo IN ('Tercero','Cuarto')),
            anio_pago INTEGER NOT NULL,
            meses_base REAL DEFAULT 0,
            valor REAL NOT NULL DEFAULT 0,
            pagado INTEGER DEFAULT 0,
            fecha_pago TEXT,
            FOREIGN KEY(empleado_id) REFERENCES empleados(id),
            UNIQUE(empleado_id, tipo, anio_pago)
        );

        CREATE TABLE IF NOT EXISTS liquidaciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empleado_id INTEGER NOT NULL,
            fecha_salida TEXT NOT NULL,
            tipo_salida TEXT NOT NULL,
            anios_servicio INTEGER DEFAULT 0,
            meses_servicio INTEGER DEFAULT 0,
            dias_servicio INTEGER DEFAULT 0,
            sueldo_pendiente REAL DEFAULT 0,
            decimo_tercero REAL DEFAULT 0,
            decimo_cuarto REAL DEFAULT 0,
            vacaciones REAL DEFAULT 0,
            fondo_reserva_pendiente REAL DEFAULT 0,
            indemnizacion REAL DEFAULT 0,
            bonificacion_desahucio REAL DEFAULT 0,
            total REAL DEFAULT 0,
            usuario_id INTEGER,
            creado TEXT DEFAULT (datetime('now','localtime')),
            FOREIGN KEY(empleado_id) REFERENCES empleados(id),
            FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
        );

        CREATE TABLE IF NOT EXISTS plan_cuentas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE NOT NULL,
            descripcion TEXT NOT NULL,
            signo TEXT DEFAULT 'P',
            tipo TEXT DEFAULT 'D',
            tipo_estado INTEGER DEFAULT 1,
            nivel INTEGER DEFAULT 1,
            cuenta_padre TEXT,
            activo INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS asientos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero TEXT UNIQUE NOT NULL,
            fecha TEXT DEFAULT (datetime('now','localtime')),
            descripcion TEXT NOT NULL,
            referencia TEXT,
            tipo TEXT DEFAULT 'Manual',
            usuario_id INTEGER,
            FOREIGN KEY(usuario_id) REFERENCES usuarios(id)
        );

        CREATE TABLE IF NOT EXISTS asiento_detalles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            asiento_id INTEGER NOT NULL,
            cuenta_codigo TEXT NOT NULL,
            descripcion TEXT,
            debe REAL DEFAULT 0,
            haber REAL DEFAULT 0,
            FOREIGN KEY(asiento_id) REFERENCES asientos(id),
            FOREIGN KEY(cuenta_codigo) REFERENCES plan_cuentas(codigo)
        );

        CREATE TABLE IF NOT EXISTS impuestos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            porcentaje REAL NOT NULL,
            tipo TEXT DEFAULT 'IVA',
            activo INTEGER DEFAULT 1
        );
    """)

    # Config default
    defaults = {
        'empresa_nombre': 'Mi Empresa S.A.',
        'empresa_ruc': '9999999999001',
        'empresa_direccion': 'Av. Principal 123',
        'empresa_telefono': '022345678',
        'empresa_email': 'info@miempresa.com',
        'empresa_ciudad': 'Quito',
        'iva_porcentaje': '15',
        'moneda': 'USD',
        'stock_alerta': '5',
        'backup_dir': '',
        'scanner_hid_autofocus': '0',
        'scanner_wifi_auto':     '0',
        'scanner_puerto':        '8765',
    }
    for k, v in defaults.items():
        c.execute("INSERT OR IGNORE INTO configuracion (clave, valor) VALUES (?,?)", (k, v))

    # Admin user
    c.execute("SELECT id FROM usuarios WHERE username='admin'")
    if not c.fetchone():
        c.execute("INSERT INTO usuarios (nombre,username,password,rol) VALUES (?,?,?,?)",
                  ("Administrador","admin",hash_password("admin123"),"Administrador"))

    # Impuestos Ecuador
    c.execute("SELECT COUNT(*) FROM impuestos")
    if c.fetchone()[0] == 0:
        impuestos = [
            ("IVA 15%", 15.0, "IVA"),
            ("IVA 5%",   5.0, "IVA"),
            ("IVA 0%",   0.0, "IVA"),
            ("ICE",     10.0, "ICE"),
        ]
        c.executemany("INSERT INTO impuestos (nombre,porcentaje,tipo) VALUES (?,?,?)", impuestos)

    # ── Plan de Cuentas — Empresa Comercial ─────────────────
    # Usar INSERT OR IGNORE para no romper asientos ya existentes
    # y no borrar cuentas que ya tienen movimientos
    cuentas = [
        # ── 1. ACTIVO ──────────────────────────────────────────
        ("1",      "ACTIVO",                              "P","T",1,1,None),
        # Activo Corriente
        ("1.1",    "ACTIVO CORRIENTE",                    "P","T",1,2,"1"),
        ("1.1.01", "Caja",                                "P","D",1,3,"1.1"),
        ("1.1.02", "Bancos",                              "P","D",1,3,"1.1"),
        ("1.1.03", "Cuentas por cobrar (clientes)",       "P","D",1,3,"1.1"),
        ("1.1.04", "Inventario de mercancías",            "P","D",1,3,"1.1"),
        ("1.1.05", "Anticipo a proveedores",              "P","D",1,3,"1.1"),
        ("1.1.06", "IVA a favor",                         "P","D",1,3,"1.1"),
        ("1.1.07", "Gastos pagados por anticipado",       "P","D",1,3,"1.1"),
        ("1.1.08", "Inversiones temporales",              "P","D",1,3,"1.1"),
        ("1.1.09", "Anticipos a empleados",                "P","D",1,3,"1.1"),
        # Activo No Corriente
        ("1.2",    "ACTIVO NO CORRIENTE",                 "P","T",1,2,"1"),
        ("1.2.01", "Terrenos",                            "P","D",1,3,"1.2"),
        ("1.2.02", "Edificios",                           "P","D",1,3,"1.2"),
        ("1.2.03", "Mobiliario y equipo",                 "P","D",1,3,"1.2"),
        ("1.2.04", "Equipo de cómputo",                   "P","D",1,3,"1.2"),
        ("1.2.05", "Vehículos",                           "P","D",1,3,"1.2"),
        ("1.2.06", "Depreciación acumulada (–)",          "N","D",1,3,"1.2"),
        ("1.2.07", "Intangibles (marcas, licencias)",     "P","D",1,3,"1.2"),
        # ── 2. PASIVO ──────────────────────────────────────────
        ("2",      "PASIVO",                              "P","T",1,1,None),
        # Pasivo Corriente
        ("2.1",    "PASIVO CORRIENTE",                    "P","T",1,2,"2"),
        ("2.1.01", "Cuentas por pagar (proveedores)",     "P","D",1,3,"2.1"),
        ("2.1.02", "Préstamos bancarios c/p",             "P","D",1,3,"2.1"),
        ("2.1.03", "IVA por pagar",                       "P","D",1,3,"2.1"),
        ("2.1.04", "Impuestos por pagar",                 "P","D",1,3,"2.1"),
        ("2.1.05", "Sueldos y salarios por pagar",        "P","D",1,3,"2.1"),
        ("2.1.06", "Anticipo de clientes",                "P","D",1,3,"2.1"),
        ("2.1.07", "Intereses acumulados por pagar",      "P","D",1,3,"2.1"),
        ("2.1.08", "IESS por pagar",                      "P","D",1,3,"2.1"),
        ("2.1.09", "Décimo tercer sueldo por pagar",      "P","D",1,3,"2.1"),
        ("2.1.10", "Décimo cuarto sueldo por pagar",      "P","D",1,3,"2.1"),
        ("2.1.11", "Fondos de reserva por pagar",         "P","D",1,3,"2.1"),
        ("2.1.12", "Provisión vacaciones por pagar",      "P","D",1,3,"2.1"),
        # Pasivo No Corriente
        ("2.2",    "PASIVO NO CORRIENTE",                 "P","T",1,2,"2"),
        ("2.2.01", "Préstamos bancarios l/p",             "P","D",1,3,"2.2"),
        ("2.2.02", "Hipotecas por pagar",                 "P","D",1,3,"2.2"),
        ("2.2.03", "Obligaciones laborales l/p",          "P","D",1,3,"2.2"),
        # ── 3. PATRIMONIO ──────────────────────────────────────
        ("3",      "PATRIMONIO",                          "P","T",1,1,None),
        ("3.1",    "CAPITAL Y RESERVAS",                  "P","T",1,2,"3"),
        ("3.1.01", "Capital social",                      "P","D",1,3,"3.1"),
        ("3.1.02", "Reserva legal",                       "P","D",1,3,"3.1"),
        ("3.1.03", "Utilidades retenidas",                "P","D",1,3,"3.1"),
        ("3.1.04", "Utilidad del ejercicio",              "P","D",1,3,"3.1"),
        ("3.1.05", "Pérdida del ejercicio (–)",           "N","D",1,3,"3.1"),
        ("3.1.06", "Dividendos decretados (–)",           "N","D",1,3,"3.1"),
        # ── 4. INGRESOS ────────────────────────────────────────
        ("4",      "INGRESOS",                            "P","T",2,1,None),
        # Ingresos Operativos
        ("4.1",    "INGRESOS OPERATIVOS",                 "P","T",2,2,"4"),
        ("4.1.01", "Ventas de mercancías",                "P","D",2,3,"4.1"),
        ("4.1.02", "Devoluciones en ventas (–)",          "N","D",2,3,"4.1"),
        ("4.1.03", "Descuentos en ventas (–)",            "N","D",2,3,"4.1"),
        # Ingresos No Operativos
        ("4.2",    "INGRESOS NO OPERATIVOS",              "P","T",2,2,"4"),
        ("4.2.01", "Intereses ganados",                   "P","D",2,3,"4.2"),
        ("4.2.02", "Dividendos recibidos",                "P","D",2,3,"4.2"),
        ("4.2.03", "Utilidad en venta de activos",        "P","D",2,3,"4.2"),
        ("4.2.04", "Otros ingresos",                      "P","D",2,3,"4.2"),
        # ── 5. COSTOS Y GASTOS ─────────────────────────────────
        ("5",      "COSTOS Y GASTOS",                     "P","T",2,1,None),
        # Costo de Ventas
        ("5.1",    "COSTO DE VENTAS",                     "P","T",2,2,"5"),
        ("5.1.01", "Costo de mercancía vendida",          "P","D",2,3,"5.1"),
        ("5.1.02", "Fletes en compras",                   "P","D",2,3,"5.1"),
        ("5.1.03", "Devoluciones en compras (–)",         "N","D",2,3,"5.1"),
        # Gastos de Ventas
        ("5.2",    "GASTOS DE VENTAS",                    "P","T",2,2,"5"),
        ("5.2.01", "Sueldos de vendedores",               "P","D",2,3,"5.2"),
        ("5.2.02", "Comisiones sobre ventas",             "P","D",2,3,"5.2"),
        ("5.2.03", "Publicidad y marketing",              "P","D",2,3,"5.2"),
        ("5.2.04", "Fletes en ventas",                    "P","D",2,3,"5.2"),
        ("5.2.05", "Empaques y envases",                  "P","D",2,3,"5.2"),
        # Gastos de Administración
        ("5.3",    "GASTOS DE ADMINISTRACIÓN",            "P","T",2,2,"5"),
        ("5.3.01", "Sueldos administrativos",             "P","D",2,3,"5.3"),
        ("5.3.02", "Arrendamiento",                       "P","D",2,3,"5.3"),
        ("5.3.03", "Servicios públicos (luz, agua)",      "P","D",2,3,"5.3"),
        ("5.3.04", "Papelería y útiles",                  "P","D",2,3,"5.3"),
        ("5.3.05", "Depreciaciones",                      "P","D",2,3,"5.3"),
        ("5.3.06", "Honorarios profesionales",            "P","D",2,3,"5.3"),
        ("5.3.07", "Seguros",                             "P","D",2,3,"5.3"),
        ("5.3.08", "Mantenimiento y reparaciones",        "P","D",2,3,"5.3"),
        ("5.3.09", "Aporte patronal IESS (gasto)",        "P","D",2,3,"5.3"),
        ("5.3.10", "Décimo tercer sueldo (gasto)",        "P","D",2,3,"5.3"),
        ("5.3.11", "Décimo cuarto sueldo (gasto)",        "P","D",2,3,"5.3"),
        ("5.3.12", "Fondos de reserva (gasto)",           "P","D",2,3,"5.3"),
        ("5.3.13", "Provisión vacaciones (gasto)",        "P","D",2,3,"5.3"),
        ("5.3.14", "Indemnizaciones laborales (gasto)",   "P","D",2,3,"5.3"),
        # Gastos Financieros
        ("5.4",    "GASTOS FINANCIEROS",                  "P","T",2,2,"5"),
        ("5.4.01", "Intereses bancarios",                 "P","D",2,3,"5.4"),
        ("5.4.02", "Comisiones bancarias",                "P","D",2,3,"5.4"),
        ("5.4.03", "Pérdida cambiaria",                   "P","D",2,3,"5.4"),
    ]
    c.executemany("""INSERT OR IGNORE INTO plan_cuentas
        (codigo,descripcion,signo,tipo,tipo_estado,nivel,cuenta_padre)
        VALUES (?,?,?,?,?,?,?)""", cuentas)

    # Datos de muestra
    c.execute("SELECT COUNT(*) FROM clientes")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO clientes (codigo,nombre,cedula_ruc,direccion,telefono) VALUES (?,?,?,?,?)", [
            ("CLI001","Juan Pérez","1712345678","Av. Quito 123","0991234567"),
            ("CLI002","María García","0912345678","Calle 5 de Junio","0987654321"),
            ("CLI003","Empresa ABC S.A.","1791234567001","Av. Amazonas 456","022345678"),
        ])
    c.execute("SELECT COUNT(*) FROM proveedores")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO proveedores (codigo,nombre,cedula_ruc,direccion,telefono) VALUES (?,?,?,?,?)", [
            ("PROV001","Distribuidora XYZ","1791234000001","Zona Industrial Norte","022111222"),
            ("PROV002","Importaciones LMN","0992345678","Av. Principal 789","0994567890"),
        ])
    c.execute("SELECT COUNT(*) FROM productos")
    if c.fetchone()[0] == 0:
        c.executemany("INSERT INTO productos (codigo,nombre,descripcion,precio_compra,precio_venta,stock,stock_minimo) VALUES (?,?,?,?,?,?,?)", [
            ("PROD001","Cuaderno A4","Cuaderno universitario 100 hojas",1.50,2.50,50,10),
            ("PROD002","Bolígrafo Azul","Bolígrafo tinta azul BIC",0.25,0.50,200,20),
            ("PROD003","Resma de Papel","Resma papel bond A4 75g",3.80,5.50,30,8),
            ("PROD004","Carpeta Plástica","Carpeta de presentación A4",0.80,1.50,80,15),
        ])

    # ── Capital inicial de la empresa (solo la primera vez) ──────────────
    c.execute("SELECT COUNT(*) FROM capital_movimientos")
    if c.fetchone()[0] == 0:
        capital_inicial = float(get_config("capital_empresa", "5000") or 5000)
        c.execute("""INSERT INTO capital_movimientos (tipo,monto,saldo_resultante,referencia)
                     VALUES ('Inicial',?,?,'Capital inicial de la empresa')""",
                   (capital_inicial, capital_inicial))
        c.execute("INSERT OR REPLACE INTO configuracion (clave,valor) VALUES ('capital_empresa',?)",
                   (str(capital_inicial),))

    # ── Migración (segura, se puede ejecutar muchas veces):
    #    completar costo_unitario faltante en Entradas de Compras ya registradas,
    #    usando el costo real que ya está guardado en compra_detalles ──────────
    c.execute("""
        UPDATE inventario_movimientos
        SET costo_unitario = (
            SELECT cd.precio_unitario
            FROM compra_detalles cd
            JOIN compras cmp ON cd.compra_id = cmp.id
            WHERE cd.producto_id = inventario_movimientos.producto_id
              AND cmp.numero_factura = inventario_movimientos.referencia
            LIMIT 1
        )
        WHERE tipo='Entrada'
          AND motivo='Compra'
          AND (costo_unitario IS NULL OR costo_unitario = 0)
          AND EXISTS (
              SELECT 1 FROM compra_detalles cd
              JOIN compras cmp ON cd.compra_id = cmp.id
              WHERE cd.producto_id = inventario_movimientos.producto_id
                AND cmp.numero_factura = inventario_movimientos.referencia
          )
    """)

    # ── Migración: productos con stock > 0 pero sin ningún movimiento
    #    registrado (saldo que venía de antes de este cambio). Se les crea
    #    un movimiento de Entrada histórico para que el Kardex cuadre. ──────
    c.execute("""
        SELECT id, stock, precio_compra, creado FROM productos
        WHERE stock > 0
          AND id NOT IN (SELECT DISTINCT producto_id FROM inventario_movimientos)
    """)
    for prod_id, stock_actual, p_compra, creado in c.fetchall():
        c.execute("""INSERT INTO inventario_movimientos
                     (producto_id, tipo, cantidad, costo_unitario, motivo, fecha)
                     VALUES (?,?,?,?,?,?)""",
                  (prod_id, "Entrada", stock_actual, p_compra or 0, "Saldo inicial (migración)", creado))

    conn.commit()
    conn.close()

def get_config(clave, default=""):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT valor FROM configuracion WHERE clave=?", (clave,))
    r = c.fetchone()
    conn.close()
    return r[0] if r else default

def set_config(clave, valor):
    conn = get_connection()
    conn.execute("INSERT OR REPLACE INTO configuracion (clave,valor) VALUES (?,?)", (clave, valor))
    conn.commit()
    conn.close()

def get_iva():
    return float(get_config('iva_porcentaje', '15')) / 100

def get_capital():
    """Devuelve el capital actual de la empresa."""
    return float(get_config("capital_empresa", "5000") or 0)

def registrar_movimiento_capital(tipo, monto, referencia="", usuario_id=None, conn=None):
    """Registra un movimiento de capital (Venta=+, Compra=-, Ajuste Manual=+/-)
    y actualiza el saldo guardado en configuracion.
    Si se pasa una conexión `conn` abierta (misma transacción de una venta/compra),
    se usa esa; si no, se abre y cierra una propia.
    Devuelve el nuevo saldo de capital."""
    propia = conn is None
    if propia:
        conn = get_connection()
    c = conn.cursor()
    actual = float(get_config("capital_empresa", "5000") or 0) if propia else \
        float((c.execute("SELECT valor FROM configuracion WHERE clave='capital_empresa'").fetchone() or ["0"])[0] or 0)
    nuevo = actual + monto
    c.execute("INSERT OR REPLACE INTO configuracion (clave,valor) VALUES ('capital_empresa',?)", (str(nuevo),))
    c.execute("""INSERT INTO capital_movimientos (tipo,monto,saldo_resultante,referencia,usuario_id)
                 VALUES (?,?,?,?,?)""", (tipo, monto, nuevo, referencia, usuario_id))
    if propia:
        conn.commit()
        conn.close()
    return nuevo

def verificar_password_admin(password):
    """Verifica que `password` corresponda a algún usuario Administrador activo.
    Devuelve el registro del usuario administrador si coincide, o None."""
    conn = get_connection()
    c = conn.cursor()
    row = c.execute(
        "SELECT * FROM usuarios WHERE rol='Administrador' AND activo=1 AND password=?",
        (hash_password(password),)
    ).fetchone()
    conn.close()
    return row

def generar_numero_tarjeta():
    """Genera un número de tarjeta digital simulado (16 dígitos, sin valor real),
    con prefijo fijo 4090 (no corresponde a ninguna red real)."""
    import random
    conn = get_connection()
    c = conn.cursor()
    while True:
        numero = "4090" + "".join(str(random.randint(0, 9)) for _ in range(12))
        if not c.execute("SELECT 1 FROM tarjetas_digitales WHERE numero=?", (numero,)).fetchone():
            conn.close()
            return numero

def buscar_tarjeta(numero):
    """Busca una tarjeta digital activa por su número. Devuelve la fila o None."""
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM tarjetas_digitales WHERE numero=? AND activa=1", (numero.strip(),)
    ).fetchone()
    conn.close()
    return row

def cobrar_con_tarjeta(numero, monto, referencia="", usuario_id=None, conn=None):
    """Intenta cobrar `monto` de la tarjeta digital `numero`.
    Devuelve (True, nuevo_saldo) si tuvo éxito, o (False, mensaje_error) si no.
    Si se pasa una conexión `conn` ya abierta (p. ej. la misma transacción
    de la venta en el POS), la reutiliza en vez de abrir una segunda
    conexión de escritura — abrir dos a la vez es lo que provocaba el
    error 'database is locked'. Si no se pasa, usa su propia transacción."""
    propia = conn is None
    if propia:
        conn = get_connection()
    c = conn.cursor()
    try:
        row = c.execute(
            "SELECT id, saldo, activa FROM tarjetas_digitales WHERE numero=?", (numero.strip(),)
        ).fetchone()
        if not row:
            return False, "Tarjeta no encontrada."
        if not row["activa"]:
            return False, "Tarjeta inactiva."
        if row["saldo"] < monto:
            return False, f"Saldo insuficiente. Disponible: ${row['saldo']:.2f}"
        nuevo_saldo = row["saldo"] - monto
        c.execute("UPDATE tarjetas_digitales SET saldo=? WHERE id=?", (nuevo_saldo, row["id"]))
        c.execute("""INSERT INTO tarjeta_movimientos (tarjeta_id,tipo,monto,saldo_resultante,referencia,usuario_id)
                     VALUES (?,?,?,?,?,?)""",
                  (row["id"], "Compra", -monto, nuevo_saldo, referencia, usuario_id))
        if propia:
            conn.commit()
        return True, nuevo_saldo
    except Exception as ex:
        if propia:
            conn.rollback()
        return False, str(ex)
    finally:
        if propia:
            conn.close()

def siguiente_numero(tabla, campo, prefijo):
    conn = get_connection()
    c = conn.cursor()
    c.execute(f"SELECT MAX(CAST(SUBSTR({campo},{len(prefijo)+1}) AS INTEGER)) FROM {tabla}")
    row = c.fetchone()[0]
    conn.close()
    return f"{prefijo}{((row or 0)+1):06d}"
