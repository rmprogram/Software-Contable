# 📊 SisContab — Sistema Contable v1.0

Sistema contable profesional para empresas comerciales.

---

## 🚀 Instalación en Windows (recomendado)

### Paso 1 — Construir
1. Instale **Python 3.10–3.13** desde [python.org](https://python.org)  
   ✅ Marque **"Add Python to PATH"**
2. Doble clic en **`CONSTRUIR_EXE.bat`**
3. Espere 3–6 minutos

### Paso 2 — Instalar (con NSIS)
- Instale **NSIS** desde [nsis.sf.net](https://nsis.sf.net)
- Vuelva a ejecutar `CONSTRUIR_EXE.bat`
- Se genera `SisContab_Instalador.exe`
- Ejecute el instalador en cualquier PC — no requiere Python

### Sin NSIS (portable)
- Copie la carpeta `dist\SisContab\` completa
- Ejecute `SisContab.exe` desde allí

---

## 📁 Dónde se guardan los datos

| Modo | Ubicación de la base de datos |
|------|-------------------------------|
| Instalado | `C:\Users\<usuario>\AppData\Local\SisContab\` |
| Portable | Carpeta `db\` junto al .exe |

> Los datos **no se borran** al desinstalar si elige conservarlos.

---

## 🔑 Acceso inicial

| Usuario | Contraseña |
|---------|-----------|
| `admin` | `admin123` |

---

## 📦 Módulos incluidos

- 🏠 Dashboard con KPIs en tiempo real
- 🔔 Alertas automáticas de stock bajo
- 🧑‍💼 Clientes | 🏭 Proveedores | 📦 Productos
- 🛒 Compras con actualización de inventario
- 💰 Ventas con IVA, descuentos y comprobante
- 📊 Inventario con entradas/salidas
- 📋 Kardex por producto
- 📚 Contabilidad: Libro Diario, Mayor, Plan de Cuentas
- 📈 Reportes: Ventas, Ganancias, Balance, Estado de Resultados
- ⚙️ Configuración: empresa, impuestos, respaldos

---

## 🇪🇨 Plan de Cuentas — Empresa Comercial

Catálogo de 73 cuentas organizado en 5 grupos:
`1-Activo` · `2-Pasivo` · `3-Patrimonio` · `4-Ingresos` · `5-Costos y Gastos`
