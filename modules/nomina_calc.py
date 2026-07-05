"""
Motor de cálculo de Nómina — Legislación laboral de Ecuador.

Cifras vigentes 2026 (verificar cada enero en trabajo.gob.ec / iess.gob.ec,
ya que el SBU y los porcentajes pueden cambiar por Acuerdo Ministerial):

    SBU 2026                         : $482.00   (Acuerdo MDT-2025-195)
    Aporte personal IESS             : 9.45%   (se descuenta al trabajador)
    Aporte patronal IESS             : 11.15%  (lo asume el empleador, régimen general)
    Fondo de reserva                 : 8.33%   (≈ 1/12, desde el mes 13 de servicio)
    Vacaciones                       : 15 días/año = sueldo/24 por mes trabajado

Convención: para todo cálculo proporcional (sueldo, décimos, vacaciones) se
usa el mes laboral ecuatoriano de 30 días, que es el estándar usado en roles
de pago y liquidaciones en Ecuador.

⚠️  Este módulo es una herramienta de cálculo, no asesoría legal ni contable.
    Las liquidaciones (sobre todo despido intempestivo y bonificación por
    desahucio) tienen excepciones y jurisprudencia que pueden aplicar según
    el caso (embarazo, discapacidad, dirigentes sindicales, etc.). Antes de
    pagar un finiquito definitivo, verifique con un contador o abogado
    laboral, y/o con la calculadora oficial del Ministerio del Trabajo.
"""
from datetime import date
import calendar

# ── Constantes legales vigentes ──────────────────────────────────────────
SBU = 482.00
APORTE_PERSONAL_PCT = 0.0945
APORTE_PATRONAL_PCT = 0.1115
FONDO_RESERVA_PCT = 0.0833
DIAS_VACACIONES_ANUAL = 15

REGIONES_DECIMO_CUARTO = {
    # nombre: (mes_inicio_periodo, mes_fin_periodo, fecha_limite_pago "MM-DD")
    "Costa y Galápagos": (3, 2, "03-15"),   # 1 marzo → 28/29 febrero, paga hasta 15-mar
    "Sierra y Amazonía": (8, 7, "08-15"),   # 1 agosto → 31 julio, paga hasta 15-ago
}


# ══════════════════════════════════════════════════════════════════════
#  ROL DE PAGOS MENSUAL
# ══════════════════════════════════════════════════════════════════════
def calcular_rol_mensual(sueldo, dias_trabajados=30, horas_extra_valor=0.0,
                          otros_ingresos=0.0, otros_descuentos=0.0,
                          aplica_fondo_reserva=False):
    """Calcula un rol de pagos mensual individual.

    sueldo: sueldo mensual completo del empleado.
    dias_trabajados: días del mes que efectivamente trabajó (max 30).
    aplica_fondo_reserva: True si ya cumplió +1 año Y la modalidad es
                          'mensualizado' (se paga junto al rol).
    """
    dias_trabajados = max(0, min(30, dias_trabajados))
    sueldo_proporcional = round(sueldo * dias_trabajados / 30, 2)
    total_ingresos = round(sueldo_proporcional + horas_extra_valor + otros_ingresos, 2)

    aporte_personal = round(total_ingresos * APORTE_PERSONAL_PCT, 2)
    aporte_patronal = round(total_ingresos * APORTE_PATRONAL_PCT, 2)
    fondo_reserva = round(sueldo_proporcional * FONDO_RESERVA_PCT, 2) if aplica_fondo_reserva else 0.0

    total_descuentos = round(aporte_personal + otros_descuentos, 2)
    neto_pagar = round(total_ingresos + fondo_reserva - total_descuentos, 2)

    return {
        "dias_trabajados": dias_trabajados,
        "sueldo_proporcional": sueldo_proporcional,
        "horas_extra_valor": round(horas_extra_valor, 2),
        "otros_ingresos": round(otros_ingresos, 2),
        "total_ingresos": total_ingresos,
        "aporte_personal": aporte_personal,
        "otros_descuentos": round(otros_descuentos, 2),
        "total_descuentos": total_descuentos,
        "fondo_reserva": fondo_reserva,
        "neto_pagar": neto_pagar,
        "aporte_patronal": aporte_patronal,
        "costo_patronal_total": round(total_ingresos + aporte_patronal + fondo_reserva, 2),
    }


# ══════════════════════════════════════════════════════════════════════
#  FECHAS — utilidades de calendario laboral
# ══════════════════════════════════════════════════════════════════════
def diferencia_fecha(f1: date, f2: date):
    """Devuelve (años, meses, días) completos entre f1 y f2 (f2 >= f1)."""
    if f2 < f1:
        f1, f2 = f2, f1
    years = f2.year - f1.year
    months = f2.month - f1.month
    days = f2.day - f1.day
    if days < 0:
        months -= 1
        prev_month = f2.month - 1 or 12
        prev_year = f2.year if f2.month > 1 else f2.year - 1
        days += calendar.monthrange(prev_year, prev_month)[1]
    if months < 0:
        years -= 1
        months += 12
    return years, months, days


def meses_30dias(f_desde: date, f_hasta: date) -> float:
    """Meses (mes laboral = 30 días) entre dos fechas inclusive, >= 0."""
    if f_hasta < f_desde:
        return 0.0
    dias = (f_hasta - f_desde).days + 1
    return round(dias / 30.0, 4)


def periodo_decimo_tercero(anio_pago: int):
    """Décimo tercero pagadero en diciembre de `anio_pago`.
    Período de acumulación: 1-dic del año anterior al 30-nov de `anio_pago`."""
    return date(anio_pago - 1, 12, 1), date(anio_pago, 11, 30)


def periodo_decimo_cuarto(anio_pago: int, region: str):
    """Décimo cuarto pagadero en `anio_pago` según la región."""
    mes_ini, mes_fin, _lim = REGIONES_DECIMO_CUARTO[region]
    if mes_ini < mes_fin:          # no cruza fin de año (no se usa actualmente, por claridad)
        return date(anio_pago, mes_ini, 1), date(anio_pago, mes_fin, calendar.monthrange(anio_pago, mes_fin)[1])
    # cruza fin de año calendario (caso Costa: mar→feb, y Sierra: ago→jul)
    inicio = date(anio_pago - 1, mes_ini, 1)
    fin = date(anio_pago, mes_fin, calendar.monthrange(anio_pago, mes_fin)[1])
    return inicio, fin


def anio_pago_vigente(fecha: date, mes_inicio_periodo: int) -> int:
    """Dado el mes en que arranca el período de acumulación (12 para décimo
    tercero, 3 u 8 para décimo cuarto según región), devuelve el año en que
    correspondería pagarse el décimo cuyo período todavía está corriendo
    en `fecha`."""
    return fecha.year + 1 if fecha.month >= mes_inicio_periodo else fecha.year


def anio_pago_vigente_decimo_tercero(fecha: date) -> int:
    return anio_pago_vigente(fecha, 12)


def anio_pago_vigente_decimo_cuarto(fecha: date, region: str) -> int:
    mes_ini, _mes_fin, _lim = REGIONES_DECIMO_CUARTO[region]
    return anio_pago_vigente(fecha, mes_ini)


# ══════════════════════════════════════════════════════════════════════
#  DÉCIMOS
# ══════════════════════════════════════════════════════════════════════
def calcular_decimo_tercero(total_remuneraciones_periodo: float) -> float:
    """Art. 111: suma de todo lo percibido en el período (dic-nov) ÷ 12."""
    return round(total_remuneraciones_periodo / 12, 2)


def calcular_decimo_tercero_proporcional(sueldo_mensual: float, meses_trabajados: float) -> float:
    """Versión para sueldo fijo (sin variables): (sueldo × meses) / 12."""
    return round(sueldo_mensual * meses_trabajados / 12, 2)


def calcular_decimo_cuarto(meses_trabajados: float, sbu: float = SBU) -> float:
    """Art. 113: 1 SBU completo si trabajó todo el período, proporcional si no."""
    meses_trabajados = min(12.0, max(0.0, meses_trabajados))
    return round(sbu * meses_trabajados / 12, 2)


# ══════════════════════════════════════════════════════════════════════
#  FONDOS DE RESERVA
# ══════════════════════════════════════════════════════════════════════
def calcular_fondo_reserva_mensual(sueldo: float) -> float:
    return round(sueldo * FONDO_RESERVA_PCT, 2)


def tiene_derecho_fondo_reserva(fecha_ingreso: date, fecha_corte: date) -> bool:
    """Derecho nace al cumplir 1 año continuo (mes 13)."""
    anios, _, _ = diferencia_fecha(fecha_ingreso, fecha_corte)
    return anios >= 1


# ══════════════════════════════════════════════════════════════════════
#  VACACIONES
# ══════════════════════════════════════════════════════════════════════
def calcular_vacaciones_pendientes(sueldo: float, meses_trabajados: float) -> float:
    """15 días/año ⇒ sueldo/24 por mes trabajado desde el ingreso (o desde
    la última vez que se gozaron vacaciones)."""
    return round((sueldo / 24.0) * meses_trabajados, 2)


# ══════════════════════════════════════════════════════════════════════
#  LIQUIDACIÓN / FINIQUITO
# ══════════════════════════════════════════════════════════════════════
TIPOS_SALIDA = [
    "Renuncia voluntaria (sin previo aviso)",
    "Renuncia con desahucio (15 días de previo aviso)",
    "Mutuo acuerdo",
    "Visto bueno (causa justa comprobada)",
    "Despido intempestivo",
]


def calcular_indemnizacion_despido(sueldo: float, anios: int, meses: int, dias: int):
    """Art. 188 Código del Trabajo. La fracción de año se considera año completo."""
    anios_calculo = anios + (1 if (meses > 0 or dias > 0) else 0)
    if anios_calculo <= 3:
        meses_indem = 3
    else:
        meses_indem = min(anios_calculo, 25)
    return round(sueldo * meses_indem, 2), meses_indem, anios_calculo


def calcular_bonificacion_desahucio(sueldo: float, anios_completos: int) -> float:
    """Art. 185. 25% de la última remuneración por cada AÑO COMPLETO
    (las fracciones de año NO se consideran para este rubro)."""
    return round(sueldo * 0.25 * anios_completos, 2)


def calcular_liquidacion(sueldo: float, fecha_ingreso: date, fecha_salida: date,
                          tipo_salida: str,
                          dias_trabajados_ultimo_mes: int,
                          meses_decimo_tercero_pendiente: float,
                          meses_decimo_cuarto_pendiente: float,
                          meses_vacaciones_pendientes: float,
                          fondo_reserva_mensualizado: bool = True):
    """Calcula el desglose completo de una liquidación / finiquito.

    Los tres parámetros `meses_..._pendiente` son sugeridos por la interfaz
    (calculados automáticamente desde las fechas) pero quedan editables,
    por si ya se pagó una parte de esos beneficios antes de la salida.
    """
    anios, meses, dias = diferencia_fecha(fecha_ingreso, fecha_salida)

    sueldo_pendiente = round(sueldo / 30 * dias_trabajados_ultimo_mes, 2)
    decimo_tercero = calcular_decimo_tercero_proporcional(sueldo, meses_decimo_tercero_pendiente)
    decimo_cuarto = calcular_decimo_cuarto(meses_decimo_cuarto_pendiente)
    vacaciones = calcular_vacaciones_pendientes(sueldo, meses_vacaciones_pendientes)

    fondo_reserva_pendiente = 0.0
    if tiene_derecho_fondo_reserva(fecha_ingreso, fecha_salida) and fondo_reserva_mensualizado:
        # solo el prorrateo del último mes (los meses anteriores ya se
        # pagaron mes a mes dentro del rol de pagos normal)
        fondo_reserva_pendiente = round(calcular_fondo_reserva_mensual(sueldo) * dias_trabajados_ultimo_mes / 30, 2)

    indemnizacion = 0.0
    bonificacion = 0.0
    meses_indem = anios_indem = 0

    if tipo_salida == "Despido intempestivo":
        indemnizacion, meses_indem, anios_indem = calcular_indemnizacion_despido(sueldo, anios, meses, dias)
        bonificacion = calcular_bonificacion_desahucio(sueldo, anios)
    elif tipo_salida in ("Renuncia con desahucio (15 días de previo aviso)", "Mutuo acuerdo"):
        bonificacion = calcular_bonificacion_desahucio(sueldo, anios)
    # "Renuncia voluntaria (sin previo aviso)" y "Visto bueno" -> sin indemnización ni bonificación

    total = round(sueldo_pendiente + decimo_tercero + decimo_cuarto + vacaciones
                  + fondo_reserva_pendiente + indemnizacion + bonificacion, 2)

    return {
        "anios_servicio": anios, "meses_servicio": meses, "dias_servicio": dias,
        "sueldo_pendiente": sueldo_pendiente,
        "decimo_tercero": decimo_tercero,
        "decimo_cuarto": decimo_cuarto,
        "vacaciones": vacaciones,
        "fondo_reserva_pendiente": fondo_reserva_pendiente,
        "indemnizacion": indemnizacion,
        "meses_indemnizacion": meses_indem,
        "anios_indemnizacion": anios_indem,
        "bonificacion_desahucio": bonificacion,
        "total": total,
    }
