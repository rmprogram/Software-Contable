import customtkinter as ctk
from tkinter import messagebox
import sys, os, calendar
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection
from modules.widgets import *
from modules import nomina_calc as nc
from modules.exportar_excel import (exportar_rol_pagos, exportar_planilla_iess,
                                     exportar_decimos, exportar_liquidacion)

MESES = ["Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio",
         "Agosto","Septiembre","Octubre","Noviembre","Diciembre"]


def _parse_fecha(txt):
    if not txt:
        return None
    try:
        y, m, d = [int(x) for x in str(txt)[:10].strip().split("-")]
        return date(y, m, d)
    except Exception:
        return None


class NominaFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="🧾  Nómina",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0,12))

        self.tab = ctk.CTkTabview(self, fg_color=COLORS["bg_card"],
                                   segmented_button_fg_color=COLORS["bg_dark"],
                                   segmented_button_selected_color=COLORS["primary"])
        self.tab.pack(fill="both", expand=True)
        self.tab.add("💵  Rol de Pagos")
        self.tab.add("🎄  Décimo Tercero")
        self.tab.add("🏫  Décimo Cuarto")
        self.tab.add("🏦  Fondos de Reserva")
        self.tab.add("📋  Planilla IESS")
        self.tab.add("📤  Liquidaciones")

        self._decimo_anios = {}

        self._build_rol(self.tab.tab("💵  Rol de Pagos"))
        self._build_decimo(self.tab.tab("🎄  Décimo Tercero"), "Tercero")
        self._build_decimo(self.tab.tab("🏫  Décimo Cuarto"), "Cuarto")
        self._build_fondos(self.tab.tab("🏦  Fondos de Reserva"))
        self._build_planilla(self.tab.tab("📋  Planilla IESS"))
        self._build_liquidaciones(self.tab.tab("📤  Liquidaciones"))

    # ══════════════════════════════════════════════════════════════════
    #  ROL DE PAGOS
    # ══════════════════════════════════════════════════════════════════
    def _build_rol(self, parent):
        top = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        top.pack(fill="x", padx=10, pady=(10,8))

        ctk.CTkLabel(top, text="Año:", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(side="left", padx=(15,4), pady=12)
        self._rol_anio = ctk.CTkEntry(top, width=70, height=32, fg_color=COLORS["bg_input"],
                                       border_color=COLORS["border"])
        self._rol_anio.insert(0, str(date.today().year))
        self._rol_anio.pack(side="left", padx=4)

        ctk.CTkLabel(top, text="Mes:", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(side="left", padx=(10,4))
        self._rol_mes_var = ctk.StringVar(value=MESES[date.today().month-1])
        ctk.CTkOptionMenu(top, variable=self._rol_mes_var, values=MESES, width=140,
                           fg_color=COLORS["bg_input"]).pack(side="left", padx=4)

        action_button(top, "Generar / Cargar Rol", self._generar_rol, "primary",
                       icon="⚙️", width=180).pack(side="left", padx=(12,4))
        action_button(top, "Exportar Excel", self._exportar_rol, "success",
                       icon="📥", width=150).pack(side="left", padx=4)
        action_button(top, "Contabilizar", self._contabilizar_rol, "warning",
                       icon="📒", width=140).pack(side="left", padx=4)

        ctk.CTkLabel(parent, text="💡 Doble clic en un empleado para ajustar horas extra, "
                     "otros ingresos/descuentos o días trabajados.",
                     font=ctk.CTkFont(size=10), text_color=COLORS["text_muted"]
                     ).pack(anchor="w", padx=12, pady=(0,4))

        cols = ["ID","Código","Nombres","Cargo","Días","Ingresos","Ap.Personal","F.Reserva","Neto","Ap.Patronal"]
        widths = {"ID":35,"Código":70,"Nombres":160,"Cargo":100,"Días":50,"Ingresos":80,
                  "Ap.Personal":85,"F.Reserva":80,"Neto":80,"Ap.Patronal":85}
        tf, self.tree_rol = styled_treeview(parent, cols, widths, height=11)
        tf.pack(fill="both", expand=True, padx=10, pady=(0,8))
        self.tree_rol.bind("<Double-1>", self._editar_detalle_rol)

        self._rol_tot_frame = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=8)
        self._rol_tot_frame.pack(fill="x", padx=10, pady=(0,10))
        self._rol_periodo_id = None
        self._refrescar_totales_rol({})

    def _periodo_actual_rol(self):
        try:
            anio = int(self._rol_anio.get())
            mes = MESES.index(self._rol_mes_var.get()) + 1
        except Exception:
            return None, None
        return anio, mes

    def _generar_rol(self):
        anio, mes = self._periodo_actual_rol()
        if not anio:
            return messagebox.showwarning("Error", "Año/mes inválido.")
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT id FROM nomina_periodos WHERE anio=? AND mes=?", (anio, mes))
        row = c.fetchone()
        if row:
            periodo_id = row[0]
        else:
            c.execute("INSERT INTO nomina_periodos (anio,mes) VALUES (?,?)", (anio, mes))
            periodo_id = c.lastrowid
            conn.commit()

        periodo_inicio = date(anio, mes, 1)
        ultimo_dia = calendar.monthrange(anio, mes)[1]
        periodo_fin = date(anio, mes, ultimo_dia)

        empleados = c.execute("""SELECT * FROM empleados
                                  WHERE fecha_ingreso<=? AND (fecha_salida IS NULL OR fecha_salida>=?)
                                  ORDER BY nombres""",
                               (periodo_fin.isoformat(), periodo_inicio.isoformat())).fetchall()

        for emp in empleados:
            ing = _parse_fecha(emp["fecha_ingreso"])
            sal = _parse_fecha(emp["fecha_salida"])
            d_inicio = max(periodo_inicio, ing) if ing else periodo_inicio
            d_fin = min(periodo_fin, sal) if sal else periodo_fin
            dias_trabajados = min(30, max(0, (d_fin - d_inicio).days + 1))

            existente = c.execute("SELECT * FROM nomina_detalle WHERE periodo_id=? AND empleado_id=?",
                                   (periodo_id, emp["id"])).fetchone()
            horas_extra = existente["horas_extra_valor"] if existente else 0.0
            otros_ing = existente["otros_ingresos"] if existente else 0.0
            otros_desc = existente["otros_descuentos"] if existente else 0.0
            if existente:
                dias_trabajados = existente["dias_trabajados"]

            aplica_fr = bool(emp["fondo_reserva_mensual"]) and nc.tiene_derecho_fondo_reserva(ing, periodo_fin) if ing else False

            r = nc.calcular_rol_mensual(emp["sueldo"], dias_trabajados, horas_extra,
                                         otros_ing, otros_desc, aplica_fr)
            c.execute("""INSERT INTO nomina_detalle
                         (periodo_id,empleado_id,dias_trabajados,sueldo_proporcional,horas_extra_valor,
                          otros_ingresos,total_ingresos,aporte_personal,otros_descuentos,total_descuentos,
                          fondo_reserva,neto_pagar,aporte_patronal)
                         VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                         ON CONFLICT(periodo_id,empleado_id) DO UPDATE SET
                            dias_trabajados=excluded.dias_trabajados,
                            sueldo_proporcional=excluded.sueldo_proporcional,
                            horas_extra_valor=excluded.horas_extra_valor,
                            otros_ingresos=excluded.otros_ingresos,
                            total_ingresos=excluded.total_ingresos,
                            aporte_personal=excluded.aporte_personal,
                            otros_descuentos=excluded.otros_descuentos,
                            total_descuentos=excluded.total_descuentos,
                            fondo_reserva=excluded.fondo_reserva,
                            neto_pagar=excluded.neto_pagar,
                            aporte_patronal=excluded.aporte_patronal""",
                      (periodo_id, emp["id"], dias_trabajados, r["sueldo_proporcional"], r["horas_extra_valor"],
                       r["otros_ingresos"], r["total_ingresos"], r["aporte_personal"], r["otros_descuentos"],
                       r["total_descuentos"], r["fondo_reserva"], r["neto_pagar"], r["aporte_patronal"]))
        conn.commit()
        self._rol_periodo_id = periodo_id
        self._cargar_tabla_rol(periodo_id)
        conn.close()

    def _cargar_tabla_rol(self, periodo_id):
        for i in self.tree_rol.get_children(): self.tree_rol.delete(i)
        conn = get_connection()
        filas = conn.execute("""
            SELECT e.id, e.codigo, e.nombres, e.cargo, d.dias_trabajados, d.total_ingresos,
                   d.aporte_personal, d.fondo_reserva, d.neto_pagar, d.aporte_patronal
            FROM nomina_detalle d JOIN empleados e ON d.empleado_id=e.id
            WHERE d.periodo_id=? ORDER BY e.nombres
        """, (periodo_id,)).fetchall()
        conn.close()
        tot = {"total_ingresos":0,"aporte_personal":0,"fondo_reserva":0,"neto_pagar":0,"aporte_patronal":0}
        for f in filas:
            self.tree_rol.insert("", "end", iid=f[0], values=(
                f[0], f[1], f[2], f[3] or "", f[4], f"${f[5]:.2f}", f"${f[6]:.2f}",
                f"${f[7]:.2f}", f"${f[8]:.2f}", f"${f[9]:.2f}"))
            tot["total_ingresos"] += f[5]; tot["aporte_personal"] += f[6]
            tot["fondo_reserva"] += f[7]; tot["neto_pagar"] += f[8]; tot["aporte_patronal"] += f[9]
        self._refrescar_totales_rol(tot)

    def _refrescar_totales_rol(self, tot):
        for w in self._rol_tot_frame.winfo_children(): w.destroy()
        labels = [("Total Ingresos", tot.get("total_ingresos",0), COLORS["text_primary"]),
                  ("Ap. Personal", tot.get("aporte_personal",0), "#f87171"),
                  ("Fondo Reserva", tot.get("fondo_reserva",0), "#60a5fa"),
                  ("Neto a Pagar", tot.get("neto_pagar",0), "#34d399"),
                  ("Ap. Patronal", tot.get("aporte_patronal",0), "#f59e0b")]
        for lbl, val, color in labels:
            c = ctk.CTkFrame(self._rol_tot_frame, fg_color=COLORS["bg_dark"], corner_radius=8)
            c.pack(side="left", padx=6, pady=8, ipadx=10, ipady=4)
            ctk.CTkLabel(c, text=lbl, font=ctk.CTkFont(size=10), text_color=COLORS["text_muted"]).pack()
            ctk.CTkLabel(c, text=f"${val:.2f}", font=ctk.CTkFont(size=14, weight="bold"),
                         text_color=color).pack()

    def _editar_detalle_rol(self, _ev):
        sel = self.tree_rol.selection()
        if not sel or not self._rol_periodo_id:
            return
        emp_id = int(sel[0])
        conn = get_connection()
        d = conn.execute("SELECT * FROM nomina_detalle WHERE periodo_id=? AND empleado_id=?",
                          (self._rol_periodo_id, emp_id)).fetchone()
        emp = conn.execute("SELECT * FROM empleados WHERE id=?", (emp_id,)).fetchone()
        conn.close()
        if not d:
            return

        win = ctk.CTkToplevel(self)
        win.title(f"Ajustar rol — {emp['nombres']}")
        win.geometry("380x420")
        win.grab_set()
        win.configure(fg_color=COLORS["bg_dark"])
        win.resizable(False, False)
        ctk.CTkLabel(win, text=f"💵  {emp['nombres']}", font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=(18,4))
        ctk.CTkLabel(win, text=f"Sueldo mensual: ${emp['sueldo']:.2f}",
                     text_color=COLORS["text_secondary"]).pack(pady=(0,10))

        form = ctk.CTkFrame(win, fg_color=COLORS["bg_card"], corner_radius=10)
        form.pack(padx=20, fill="x")
        e_dias = form_field(form, "Días trabajados (máx. 30)", 0, placeholder="30")
        e_dias.insert(0, str(d["dias_trabajados"]))
        e_extra = form_field(form, "Valor horas extra", 1, placeholder="0.00")
        e_extra.insert(0, f"{d['horas_extra_valor']:.2f}")
        e_otrosing = form_field(form, "Otros ingresos", 2, placeholder="0.00")
        e_otrosing.insert(0, f"{d['otros_ingresos']:.2f}")
        e_otrosdesc = form_field(form, "Otros descuentos (anticipos, etc.)", 3, placeholder="0.00")
        e_otrosdesc.insert(0, f"{d['otros_descuentos']:.2f}")

        def guardar():
            try:
                dias = max(0, min(30, float(e_dias.get() or 0)))
                extra = float(e_extra.get() or 0)
                oi = float(e_otrosing.get() or 0)
                od = float(e_otrosdesc.get() or 0)
            except ValueError:
                return messagebox.showwarning("Error", "Valores inválidos.", parent=win)
            aplica_fr = d["fondo_reserva"] > 0 or (bool(emp["fondo_reserva_mensual"]) and
                        nc.tiene_derecho_fondo_reserva(_parse_fecha(emp["fecha_ingreso"]), date.today()))
            r = nc.calcular_rol_mensual(emp["sueldo"], dias, extra, oi, od, aplica_fr)
            conn2 = get_connection()
            conn2.execute("""UPDATE nomina_detalle SET dias_trabajados=?,sueldo_proporcional=?,
                              horas_extra_valor=?,otros_ingresos=?,total_ingresos=?,aporte_personal=?,
                              otros_descuentos=?,total_descuentos=?,fondo_reserva=?,neto_pagar=?,aporte_patronal=?
                              WHERE periodo_id=? AND empleado_id=?""",
                          (dias, r["sueldo_proporcional"], r["horas_extra_valor"], r["otros_ingresos"],
                           r["total_ingresos"], r["aporte_personal"], r["otros_descuentos"],
                           r["total_descuentos"], r["fondo_reserva"], r["neto_pagar"], r["aporte_patronal"],
                           self._rol_periodo_id, emp_id))
            conn2.commit(); conn2.close()
            win.destroy()
            self._cargar_tabla_rol(self._rol_periodo_id)

        ctk.CTkButton(win, text="💾  Recalcular y Guardar", command=guardar, height=40,
                      fg_color=COLORS["primary"], hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=12, weight="bold")).pack(pady=18, padx=20, fill="x")

    def _filas_rol_actual(self):
        filas = []
        for iid in self.tree_rol.get_children():
            v = self.tree_rol.item(iid)["values"]
            filas.append({"codigo":v[1], "nombres":v[2], "cargo":v[3], "dias_trabajados":v[4],
                          "total_ingresos":_n(v[5]), "aporte_personal":_n(v[6]),
                          "fondo_reserva":_n(v[7]), "neto_pagar":_n(v[8]), "aporte_patronal":_n(v[9])})
        return filas

    def _exportar_rol(self):
        filas = self._filas_rol_actual()
        if not filas:
            return messagebox.showwarning("Aviso", "Genere el rol primero.")
        tot = {k: sum(f[k] for f in filas) for k in
               ["total_ingresos","aporte_personal","fondo_reserva","neto_pagar","aporte_patronal"]}
        anio, mes = self._periodo_actual_rol()
        exportar_rol_pagos(f"{MESES[mes-1]} {anio}", filas, tot)

    def _contabilizar_rol(self):
        if not self._rol_periodo_id:
            return messagebox.showwarning("Aviso", "Genere el rol primero.")
        conn = get_connection()
        c = conn.cursor()
        periodo = c.execute("SELECT * FROM nomina_periodos WHERE id=?", (self._rol_periodo_id,)).fetchone()
        if periodo["estado"] == "Cerrado":
            conn.close()
            return messagebox.showinfo("Aviso", "Este período ya fue contabilizado.")
        filas = c.execute("SELECT * FROM nomina_detalle WHERE periodo_id=?", (self._rol_periodo_id,)).fetchall()
        if not filas:
            conn.close()
            return messagebox.showwarning("Aviso", "No hay datos de rol para este período.")

        tot_ingresos = sum(f["total_ingresos"] for f in filas)
        tot_ap_personal = sum(f["aporte_personal"] for f in filas)
        tot_ap_patronal = sum(f["aporte_patronal"] for f in filas)
        tot_fondo = sum(f["fondo_reserva"] for f in filas)
        tot_otros_desc = sum(f["otros_descuentos"] for f in filas)
        tot_neto = sum(f["neto_pagar"] for f in filas)

        if not confirm_dialog("Contabilizar Rol",
                               f"Se generará un asiento contable por el rol de {MESES[periodo['mes']-1]} "
                               f"{periodo['anio']}.\n\nTotal ingresos: ${tot_ingresos:.2f}\n"
                               f"Total neto a pagar: ${tot_neto:.2f}\n\n¿Continuar?"):
            conn.close()
            return

        desc = f"Rol de pagos {MESES[periodo['mes']-1]} {periodo['anio']}"
        c.execute("INSERT INTO asientos (numero,descripcion,tipo,usuario_id) VALUES (?,?,?,?)",
                  (f"NOM-{periodo['anio']}{periodo['mes']:02d}", desc, "Nómina", self.usuario_actual["id"]))
        aid = c.lastrowid

        def linea(codigo, debe, haber, detalle):
            if abs(debe) < 0.005 and abs(haber) < 0.005:
                return
            c.execute("INSERT INTO asiento_detalles (asiento_id,cuenta_codigo,descripcion,debe,haber) VALUES (?,?,?,?,?)",
                      (aid, codigo, detalle, round(debe,2), round(haber,2)))

        linea("5.3.01", tot_ingresos, 0, "Sueldos del período")
        linea("5.3.09", tot_ap_patronal, 0, "Aporte patronal IESS")
        linea("5.3.12", tot_fondo, 0, "Fondos de reserva mensualizados")
        linea("2.1.05", 0, tot_neto, "Neto a pagar a empleados")
        linea("2.1.08", 0, tot_ap_personal + tot_ap_patronal, "Aportes IESS por pagar")
        linea("1.1.09", 0, tot_otros_desc, "Recuperación de anticipos a empleados")

        c.execute("UPDATE nomina_periodos SET estado='Cerrado', fecha_cierre=datetime('now','localtime'), asiento_id=? WHERE id=?",
                  (aid, self._rol_periodo_id))
        conn.commit()
        conn.close()
        messagebox.showinfo("Éxito", "Rol contabilizado correctamente. Revise el asiento en Contabilidad > Libro Diario.")

    # ══════════════════════════════════════════════════════════════════
    #  DÉCIMO TERCERO / CUARTO  (comparten estructura)
    # ══════════════════════════════════════════════════════════════════
    def _build_decimo(self, parent, tipo):
        top = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        top.pack(fill="x", padx=10, pady=(10,8))
        ctk.CTkLabel(top, text="Año de pago:", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(side="left", padx=(15,4), pady=12)
        e_anio = ctk.CTkEntry(top, width=80, height=32, fg_color=COLORS["bg_input"],
                              border_color=COLORS["border"])
        anio_sugerido = nc.anio_pago_vigente_decimo_tercero(date.today()) if tipo=="Tercero" \
            else nc.anio_pago_vigente_decimo_cuarto(date.today(), "Costa y Galápagos")
        e_anio.insert(0, str(anio_sugerido))
        e_anio.pack(side="left", padx=4)
        self._decimo_anios[tipo] = e_anio

        action_button(top, f"Calcular Décimo {tipo}", lambda: self._calcular_decimo(tipo, e_anio, tree, lbl_tot),
                       "primary", icon="🧮", width=190).pack(side="left", padx=(12,4))
        action_button(top, "Marcar Pagado (todos)", lambda: self._marcar_pagado_decimo(tipo, e_anio, tree),
                       "success", icon="✅", width=180).pack(side="left", padx=4)
        action_button(top, "Exportar Excel", lambda: self._exportar_decimo(tipo, e_anio, tree),
                       "warning", icon="📥", width=150).pack(side="left", padx=4)

        nota = ("Período: 1-dic del año anterior al 30-nov del año de pago. Se usa el rol real "
                "cuando existe; si un mes no tiene rol generado, se estima con el sueldo actual. "
                "Para empleados activos se calcula lo acumulado hasta hoy, no se proyectan meses futuros."
                if tipo == "Tercero" else
                "Cada empleado usa la región configurada en su ficha (Costa y Galápagos paga hasta "
                "el 15 de marzo; Sierra y Amazonía hasta el 15 de agosto). Para empleados activos se "
                "calcula lo acumulado hasta hoy, no se proyectan meses futuros.")
        ctk.CTkLabel(parent, text=f"💡 {nota}", font=ctk.CTkFont(size=10),
                     text_color=COLORS["text_muted"], wraplength=900, justify="left").pack(anchor="w", padx=12, pady=(0,4))

        cols = ["ID","Código","Nombres","Meses base","Valor","Pagado"]
        widths = {"ID":35,"Código":80,"Nombres":220,"Meses base":90,"Valor":100,"Pagado":80}
        tf, tree = styled_treeview(parent, cols, widths, height=12)
        tf.pack(fill="both", expand=True, padx=10, pady=(0,8))

        lbl_tot = ctk.CTkLabel(parent, text="Total: $0.00", font=ctk.CTkFont(size=14, weight="bold"),
                                text_color=COLORS["accent"])
        lbl_tot.pack(anchor="e", padx=15, pady=(0,10))

        if tipo == "Tercero":
            self.tree_d3, self._lbl_tot_d3 = tree, lbl_tot
        else:
            self.tree_d4, self._lbl_tot_d4 = tree, lbl_tot

    def _calcular_decimo(self, tipo, e_anio, tree, lbl_tot):
        try:
            anio = int(e_anio.get())
        except ValueError:
            return messagebox.showwarning("Error", "Año inválido.")
        conn = get_connection()
        empleados = conn.execute("SELECT * FROM empleados ORDER BY nombres").fetchall()

        for i in tree.get_children(): tree.delete(i)
        total = 0.0
        for emp in empleados:
            ing = _parse_fecha(emp["fecha_ingreso"])
            sal = _parse_fecha(emp["fecha_salida"])
            if not ing:
                continue
            if tipo == "Tercero":
                p_ini, p_fin = nc.periodo_decimo_tercero(anio)
            else:
                p_ini, p_fin = nc.periodo_decimo_cuarto(anio, emp["region_decimo"] or "Costa y Galápagos")

            inicio_ef = max(ing, p_ini)
            fin_periodo_real = min(sal, p_fin) if sal else min(date.today(), p_fin)
            fin_ef = fin_periodo_real
            if fin_ef < inicio_ef or fin_ef < p_ini or inicio_ef > p_fin:
                continue  # no trabajó en este período

            if tipo == "Tercero":
                # Suma ingresos reales de los roles existentes en el período; si falta
                # algún mes (no se generó el rol), se completa con el sueldo actual.
                meses_cubiertos_rol = conn.execute("""
                    SELECT COALESCE(SUM(d.total_ingresos),0), COUNT(*)
                    FROM nomina_detalle d JOIN nomina_periodos p ON d.periodo_id=p.id
                    WHERE d.empleado_id=? AND date(p.anio||'-'||printf('%02d',p.mes)||'-01')
                          BETWEEN ? AND ?
                """, (emp["id"], p_ini.isoformat(), p_fin.isoformat())).fetchone()
                suma_real, n_meses_rol = meses_cubiertos_rol
                meses_totales = nc.meses_30dias(inicio_ef, fin_ef)
                meses_sin_rol = max(0.0, meses_totales - n_meses_rol)
                valor = round((suma_real + emp["sueldo"] * meses_sin_rol) / 12, 2)
                meses_base = round(meses_totales, 2)
            else:
                meses_base = nc.meses_30dias(inicio_ef, fin_ef)
                valor = nc.calcular_decimo_cuarto(meses_base)
                meses_base = round(meses_base, 2)

            if valor <= 0:
                continue
            ya_pagado = conn.execute("SELECT pagado FROM decimos WHERE empleado_id=? AND tipo=? AND anio_pago=?",
                                      (emp["id"], tipo, anio)).fetchone()
            pagado_txt = "✅ Sí" if (ya_pagado and ya_pagado[0]) else "❌ No"
            tree.insert("", "end", iid=emp["id"], values=(emp["id"], emp["codigo"], emp["nombres"],
                                                            meses_base, f"${valor:.2f}", pagado_txt))
            total += valor

            conn.execute("""INSERT INTO decimos (empleado_id,tipo,anio_pago,meses_base,valor)
                             VALUES (?,?,?,?,?)
                             ON CONFLICT(empleado_id,tipo,anio_pago) DO UPDATE SET
                                meses_base=excluded.meses_base, valor=excluded.valor""",
                         (emp["id"], tipo, anio, meses_base, valor))
        conn.commit()
        conn.close()
        lbl_tot.configure(text=f"Total: ${total:.2f}")

    def _marcar_pagado_decimo(self, tipo, e_anio, tree):
        try:
            anio = int(e_anio.get())
        except ValueError:
            return
        if not tree.get_children():
            return messagebox.showwarning("Aviso", "Calcule el décimo primero.")
        if not confirm_dialog("Confirmar", f"¿Marcar como pagado el Décimo {tipo} {anio} para todos los empleados listados?"):
            return
        conn = get_connection()
        conn.execute("UPDATE decimos SET pagado=1, fecha_pago=date('now','localtime') WHERE tipo=? AND anio_pago=?",
                     (tipo, anio))
        conn.commit(); conn.close()
        for iid in tree.get_children():
            v = list(tree.item(iid)["values"])
            v[-1] = "✅ Sí"
            tree.item(iid, values=v)

    def _exportar_decimo(self, tipo, e_anio, tree):
        if not tree.get_children():
            return messagebox.showwarning("Aviso", "Calcule el décimo primero.")
        anio = e_anio.get()
        filas = []
        total = 0.0
        for iid in tree.get_children():
            v = tree.item(iid)["values"]
            val = _n(v[4])
            filas.append({"codigo": v[1], "nombres": v[2], "meses_base": v[3], "valor": val})
            total += val
        etiqueta = "Decimo Tercer Sueldo" if tipo == "Tercero" else "Decimo Cuarto Sueldo"
        exportar_decimos(etiqueta, anio, filas, round(total,2))

    # ══════════════════════════════════════════════════════════════════
    #  FONDOS DE RESERVA  (informativo)
    # ══════════════════════════════════════════════════════════════════
    def _build_fondos(self, parent):
        hdr = ctk.CTkFrame(parent, fg_color="transparent")
        hdr.pack(fill="x", padx=10, pady=(10,6))
        ctk.CTkLabel(hdr, text="Situación de fondos de reserva por empleado",
                     font=ctk.CTkFont(size=13), text_color=COLORS["text_secondary"]).pack(side="left")
        action_button(hdr, "Actualizar", self._cargar_fondos, "primary", icon="🔄", width=130).pack(side="right")

        ctk.CTkLabel(parent, text="💡 'Mensualizado' = se paga cada mes dentro del Rol de Pagos. "
                     "'Acumulado en IESS' = el empleado pidió que se deposite directo en su cuenta del "
                     "IESS; ese valor NO aparece en el rol ni se contabiliza aquí.",
                     font=ctk.CTkFont(size=10), text_color=COLORS["text_muted"],
                     wraplength=950, justify="left").pack(anchor="w", padx=12, pady=(0,6))

        cols = ["ID","Código","Nombres","Ingreso","Antigüedad","Modalidad","F.Reserva Mensual","Acumulado Pagado"]
        widths = {"ID":35,"Código":75,"Nombres":190,"Ingreso":90,"Antigüedad":90,
                  "Modalidad":170,"F.Reserva Mensual":120,"Acumulado Pagado":120}
        tf, self.tree_fondos = styled_treeview(parent, cols, widths, height=13)
        tf.pack(fill="both", expand=True, padx=10, pady=(0,10))
        self.tree_fondos.tag_configure("sin_derecho", foreground=COLORS["text_muted"])
        self._cargar_fondos()

    def _cargar_fondos(self):
        for i in self.tree_fondos.get_children(): self.tree_fondos.delete(i)
        conn = get_connection()
        empleados = conn.execute("SELECT * FROM empleados WHERE activo=1 ORDER BY nombres").fetchall()
        hoy = date.today()
        for emp in empleados:
            ing = _parse_fecha(emp["fecha_ingreso"])
            if not ing:
                continue
            anios, meses, _d = nc.diferencia_fecha(ing, hoy)
            tiene_derecho = nc.tiene_derecho_fondo_reserva(ing, hoy)
            modalidad = "Mensualizado" if emp["fondo_reserva_mensual"] else "Acumulado en IESS"
            f_mensual = nc.calcular_fondo_reserva_mensual(emp["sueldo"]) if tiene_derecho else 0.0
            acumulado = conn.execute("SELECT COALESCE(SUM(fondo_reserva),0) FROM nomina_detalle WHERE empleado_id=?",
                                      (emp["id"],)).fetchone()[0]
            tag = "" if tiene_derecho else "sin_derecho"
            self.tree_fondos.insert("", "end", iid=emp["id"], tags=(tag,), values=(
                emp["id"], emp["codigo"], emp["nombres"], emp["fecha_ingreso"], f"{anios}a {meses}m",
                modalidad if tiene_derecho else "Sin derecho aún (<1 año)",
                f"${f_mensual:.2f}", f"${acumulado:.2f}"))
        conn.close()

    # ══════════════════════════════════════════════════════════════════
    #  PLANILLA IESS
    # ══════════════════════════════════════════════════════════════════
    def _build_planilla(self, parent):
        top = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        top.pack(fill="x", padx=10, pady=(10,8))
        ctk.CTkLabel(top, text="Año:", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(side="left", padx=(15,4), pady=12)
        self._pl_anio = ctk.CTkEntry(top, width=70, height=32, fg_color=COLORS["bg_input"],
                                      border_color=COLORS["border"])
        self._pl_anio.insert(0, str(date.today().year))
        self._pl_anio.pack(side="left", padx=4)
        ctk.CTkLabel(top, text="Mes:", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(side="left", padx=(10,4))
        self._pl_mes_var = ctk.StringVar(value=MESES[date.today().month-1])
        ctk.CTkOptionMenu(top, variable=self._pl_mes_var, values=MESES, width=140,
                           fg_color=COLORS["bg_input"]).pack(side="left", padx=4)
        action_button(top, "Generar Planilla", self._generar_planilla, "primary",
                       icon="📋", width=170).pack(side="left", padx=(12,4))
        action_button(top, "Exportar Excel", self._exportar_planilla, "success",
                       icon="📥", width=150).pack(side="left", padx=4)

        ctk.CTkLabel(parent, text="💡 Se genera a partir del Rol de Pagos ya procesado para ese mes "
                     "(pestaña 'Rol de Pagos'). Sirve como guía para declarar en el portal SUA del IESS.",
                     font=ctk.CTkFont(size=10), text_color=COLORS["text_muted"]).pack(anchor="w", padx=12, pady=(0,4))

        cols = ["Cédula","Nombres","Remun. Aportación","Ap.Personal 9.45%","Ap.Patronal 11.15%","Total Aporte"]
        widths = {"Cédula":100,"Nombres":190,"Remun. Aportación":130,"Ap.Personal 9.45%":130,
                  "Ap.Patronal 11.15%":130,"Total Aporte":110}
        tf, self.tree_planilla = styled_treeview(parent, cols, widths, height=12)
        tf.pack(fill="both", expand=True, padx=10, pady=(0,8))

        self._lbl_tot_planilla = ctk.CTkLabel(parent, text="Total aportes IESS: $0.00",
                                               font=ctk.CTkFont(size=14, weight="bold"),
                                               text_color=COLORS["accent"])
        self._lbl_tot_planilla.pack(anchor="e", padx=15, pady=(0,10))

    def _generar_planilla(self):
        try:
            anio = int(self._pl_anio.get())
            mes = MESES.index(self._pl_mes_var.get()) + 1
        except Exception:
            return messagebox.showwarning("Error", "Año/mes inválido.")
        conn = get_connection()
        periodo = conn.execute("SELECT id FROM nomina_periodos WHERE anio=? AND mes=?", (anio, mes)).fetchone()
        for i in self.tree_planilla.get_children(): self.tree_planilla.delete(i)
        if not periodo:
            conn.close()
            return messagebox.showwarning("Aviso", "No hay rol generado para ese período. "
                                           "Genere primero el Rol de Pagos en la otra pestaña.")
        filas = conn.execute("""SELECT e.cedula, e.nombres, d.total_ingresos, d.aporte_personal, d.aporte_patronal
                                 FROM nomina_detalle d JOIN empleados e ON d.empleado_id=e.id
                                 WHERE d.periodo_id=? ORDER BY e.nombres""", (periodo[0],)).fetchall()
        conn.close()
        tb = tp = tt = 0.0
        for f in filas:
            tot_ap = f[3] + f[4]
            self.tree_planilla.insert("", "end", values=(f[0], f[1], f"${f[2]:.2f}", f"${f[3]:.2f}",
                                                           f"${f[4]:.2f}", f"${tot_ap:.2f}"))
            tb += f[2]; tp += f[3] + f[4]
        self._lbl_tot_planilla.configure(text=f"Total aportes IESS: ${tp:.2f}")

    def _exportar_planilla(self):
        if not self.tree_planilla.get_children():
            return messagebox.showwarning("Aviso", "Genere la planilla primero.")
        filas, tb, tp_, ta_, tt = [], 0.0, 0.0, 0.0, 0.0
        for iid in self.tree_planilla.get_children():
            v = self.tree_planilla.item(iid)["values"]
            base, ap, apat, tot = _n(v[2]), _n(v[3]), _n(v[4]), _n(v[5])
            filas.append({"cedula": v[0], "nombres": v[1], "base_aportacion": base,
                          "aporte_personal": ap, "aporte_patronal": apat, "total_aporte": tot})
            tb += base; tp_ += ap; ta_ += apat; tt += tot
        totales = {"base_aportacion": round(tb,2), "aporte_personal": round(tp_,2),
                   "aporte_patronal": round(ta_,2), "total_aporte": round(tt,2)}
        periodo_label = f"{self._pl_mes_var.get()} {self._pl_anio.get()}"
        exportar_planilla_iess(periodo_label, filas, totales)

    # ══════════════════════════════════════════════════════════════════
    #  LIQUIDACIONES
    # ══════════════════════════════════════════════════════════════════
    def _build_liquidaciones(self, parent):
        warn = ctk.CTkFrame(parent, fg_color="#3a2a0f", corner_radius=8)
        warn.pack(fill="x", padx=10, pady=(10,8))
        ctk.CTkLabel(warn, text="⚠️  Herramienta de cálculo referencial. Antes de pagar un finiquito "
                     "definitivo (sobre todo en despido intempestivo), verifique los valores con un "
                     "contador o abogado laboral. Cada caso puede tener excepciones (embarazo, "
                     "discapacidad, dirigencia sindical, etc.) no cubiertas aquí.",
                     font=ctk.CTkFont(size=11), text_color="#fbbf24", wraplength=950,
                     justify="left").pack(padx=12, pady=10)

        top = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        top.pack(fill="x", padx=10, pady=(0,8))
        top.grid_columnconfigure((0,1,2), weight=1)

        conn = get_connection()
        emps = conn.execute("SELECT id,codigo,nombres FROM empleados ORDER BY nombres").fetchall()
        conn.close()
        self._liq_emp_map = {f"{e[1]} — {e[2]}": e[0] for e in emps}
        enames = list(self._liq_emp_map.keys())

        ctk.CTkLabel(top, text="Empleado", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=0,sticky="w",padx=15,pady=(10,2))
        self._liq_emp_var = ctk.StringVar(value=enames[0] if enames else "")
        ctk.CTkOptionMenu(top, variable=self._liq_emp_var, values=enames, width=300,
                          fg_color=COLORS["bg_input"]).grid(row=1,column=0,sticky="w",padx=15,pady=(0,10))

        ctk.CTkLabel(top, text="Fecha de salida (YYYY-MM-DD)", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=1,sticky="w",padx=15,pady=(10,2))
        self._liq_fecha = ctk.CTkEntry(top, width=200, height=34, fg_color=COLORS["bg_input"],
                                        border_color=COLORS["border"])
        self._liq_fecha.insert(0, date.today().isoformat())
        self._liq_fecha.grid(row=1,column=1,sticky="w",padx=15,pady=(0,10))

        ctk.CTkLabel(top, text="Tipo de salida", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=2,sticky="w",padx=15,pady=(10,2))
        self._liq_tipo_var = ctk.StringVar(value=nc.TIPOS_SALIDA[0])
        ctk.CTkOptionMenu(top, variable=self._liq_tipo_var, values=nc.TIPOS_SALIDA, width=320,
                          fg_color=COLORS["bg_input"]).grid(row=1,column=2,sticky="w",padx=15,pady=(0,10))

        action_button(top, "Calcular Sugerencias", self._liq_sugerir, "warning",
                       icon="💡", width=180).grid(row=2,column=0,sticky="w",padx=15,pady=(0,12))

        ajustes = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        ajustes.pack(fill="x", padx=10, pady=(0,8))
        ajustes.grid_columnconfigure((0,1,2,3), weight=1)
        ctk.CTkLabel(ajustes, text="Valores base (editables antes de calcular):",
                     font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=0,columnspan=4,sticky="w",padx=12,pady=(10,4))
        self._liq_dias_mes = self._mini_entry(ajustes, "Días trab. último mes", 1, 0)
        self._liq_meses_d3 = self._mini_entry(ajustes, "Meses pend. Décimo 3°", 1, 1)
        self._liq_meses_d4 = self._mini_entry(ajustes, "Meses pend. Décimo 4°", 1, 2)
        self._liq_meses_vac = self._mini_entry(ajustes, "Meses pend. Vacaciones", 1, 3)

        action_button(parent, "🧮  Calcular Liquidación", self._liq_calcular, "primary",
                       width=220).pack(pady=(0,8))

        self._liq_result_frame = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        self._liq_result_frame.pack(fill="x", padx=10, pady=(0,10))
        self._liq_detalle_actual = None

        bf = ctk.CTkFrame(parent, fg_color="transparent")
        bf.pack(pady=(0,10))
        action_button(bf, "Guardar Liquidación", self._liq_guardar, "success", icon="💾", width=190).pack(side="left", padx=4)
        action_button(bf, "Exportar Excel", self._liq_exportar, "warning", icon="📥", width=160).pack(side="left", padx=4)

    def _mini_entry(self, parent, label, row, col):
        f = ctk.CTkFrame(parent, fg_color="transparent")
        f.grid(row=row, column=col, padx=8, pady=(0,10), sticky="ew")
        ctk.CTkLabel(f, text=label, font=ctk.CTkFont(size=10), text_color=COLORS["text_muted"]).pack(anchor="w")
        e = ctk.CTkEntry(f, height=32, fg_color=COLORS["bg_input"], border_color=COLORS["border"])
        e.insert(0, "0")
        e.pack(fill="x")
        return e

    def _liq_empleado_actual(self):
        nombre = self._liq_emp_var.get()
        emp_id = self._liq_emp_map.get(nombre)
        if not emp_id:
            return None
        conn = get_connection()
        emp = conn.execute("SELECT * FROM empleados WHERE id=?", (emp_id,)).fetchone()
        conn.close()
        return emp

    def _liq_sugerir(self):
        emp = self._liq_empleado_actual()
        f_sal = _parse_fecha(self._liq_fecha.get())
        if not emp or not f_sal:
            return messagebox.showwarning("Error", "Seleccione empleado y una fecha de salida válida.")
        ing = _parse_fecha(emp["fecha_ingreso"])
        if not ing:
            return messagebox.showwarning("Error", "El empleado no tiene fecha de ingreso válida.")

        dias_mes = f_sal.day
        anio3 = nc.anio_pago_vigente_decimo_tercero(f_sal)
        p3_ini, p3_fin = nc.periodo_decimo_tercero(anio3)
        meses_d3 = nc.meses_30dias(max(ing, p3_ini), min(f_sal, p3_fin))

        region = emp["region_decimo"] or "Costa y Galápagos"
        anio4 = nc.anio_pago_vigente_decimo_cuarto(f_sal, region)
        p4_ini, p4_fin = nc.periodo_decimo_cuarto(anio4, region)
        meses_d4 = nc.meses_30dias(max(ing, p4_ini), min(f_sal, p4_fin))

        meses_vac = nc.meses_30dias(ing, f_sal)  # asume que nunca ha gozado vacaciones registradas

        for entry, val in [(self._liq_dias_mes, dias_mes), (self._liq_meses_d3, round(meses_d3,2)),
                           (self._liq_meses_d4, round(meses_d4,2)), (self._liq_meses_vac, round(meses_vac,2))]:
            entry.delete(0, "end"); entry.insert(0, str(val))

    def _liq_calcular(self):
        emp = self._liq_empleado_actual()
        f_sal = _parse_fecha(self._liq_fecha.get())
        if not emp or not f_sal:
            return messagebox.showwarning("Error", "Seleccione empleado y una fecha de salida válida.")
        ing = _parse_fecha(emp["fecha_ingreso"])
        if not ing or f_sal < ing:
            return messagebox.showwarning("Error", "La fecha de salida debe ser posterior al ingreso.")
        try:
            dias_mes = float(self._liq_dias_mes.get() or 0)
            meses_d3 = float(self._liq_meses_d3.get() or 0)
            meses_d4 = float(self._liq_meses_d4.get() or 0)
            meses_vac = float(self._liq_meses_vac.get() or 0)
        except ValueError:
            return messagebox.showwarning("Error", "Los valores base deben ser numéricos.")

        det = nc.calcular_liquidacion(emp["sueldo"], ing, f_sal, self._liq_tipo_var.get(),
                                       dias_mes, meses_d3, meses_d4, meses_vac,
                                       fondo_reserva_mensualizado=bool(emp["fondo_reserva_mensual"]))
        det["empleado_id"] = emp["id"]
        det["fecha_salida"] = f_sal.isoformat()
        det["tipo_salida"] = self._liq_tipo_var.get()
        det["sueldo"] = emp["sueldo"]
        det["nombres"] = emp["nombres"]
        self._liq_detalle_actual = det
        self._mostrar_resultado_liquidacion(det)

    def _mostrar_resultado_liquidacion(self, det):
        for w in self._liq_result_frame.winfo_children(): w.destroy()
        ctk.CTkLabel(self._liq_result_frame,
                     text=f"Tiempo de servicio: {det['anios_servicio']} años, {det['meses_servicio']} meses, {det['dias_servicio']} días",
                     font=ctk.CTkFont(size=12, weight="bold"), text_color=COLORS["accent"]
                     ).pack(anchor="w", padx=15, pady=(12,8))

        conceptos = [
            ("Sueldo pendiente último mes", det["sueldo_pendiente"]),
            ("Décimo tercero proporcional", det["decimo_tercero"]),
            ("Décimo cuarto proporcional", det["decimo_cuarto"]),
            ("Vacaciones no gozadas", det["vacaciones"]),
            ("Fondo de reserva pendiente", det["fondo_reserva_pendiente"]),
            ("Indemnización despido intempestivo (Art. 188)", det["indemnizacion"]),
            ("Bonificación por desahucio 25% (Art. 185)", det["bonificacion_desahucio"]),
        ]
        for c1, v in conceptos:
            if abs(v) < 0.005:
                continue
            row = ctk.CTkFrame(self._liq_result_frame, fg_color="transparent")
            row.pack(fill="x", padx=15, pady=2)
            ctk.CTkLabel(row, text=c1, text_color=COLORS["text_secondary"],
                         font=ctk.CTkFont(size=11)).pack(side="left")
            ctk.CTkLabel(row, text=f"${v:.2f}", text_color=COLORS["text_primary"],
                         font=ctk.CTkFont(size=11, weight="bold")).pack(side="right")

        tot_row = ctk.CTkFrame(self._liq_result_frame, fg_color=COLORS["bg_dark"], corner_radius=8)
        tot_row.pack(fill="x", padx=15, pady=(10,12))
        ctk.CTkLabel(tot_row, text="TOTAL LIQUIDACIÓN", font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left", padx=12, pady=10)
        ctk.CTkLabel(tot_row, text=f"${det['total']:.2f}", font=ctk.CTkFont(size=16, weight="bold"),
                     text_color="#34d399").pack(side="right", padx=12)

    def _liq_guardar(self):
        det = self._liq_detalle_actual
        if not det:
            return messagebox.showwarning("Aviso", "Calcule la liquidación primero.")
        conn = get_connection()
        conn.execute("""INSERT INTO liquidaciones
                        (empleado_id,fecha_salida,tipo_salida,anios_servicio,meses_servicio,dias_servicio,
                         sueldo_pendiente,decimo_tercero,decimo_cuarto,vacaciones,fondo_reserva_pendiente,
                         indemnizacion,bonificacion_desahucio,total,usuario_id)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                     (det["empleado_id"], det["fecha_salida"], det["tipo_salida"], det["anios_servicio"],
                      det["meses_servicio"], det["dias_servicio"], det["sueldo_pendiente"], det["decimo_tercero"],
                      det["decimo_cuarto"], det["vacaciones"], det["fondo_reserva_pendiente"], det["indemnizacion"],
                      det["bonificacion_desahucio"], det["total"], self.usuario_actual["id"]))
        conn.commit()
        if confirm_dialog("Empleado", "Liquidación guardada.\n\n¿Marcar también al empleado como inactivo "
                          "con esta fecha de salida?"):
            conn.execute("UPDATE empleados SET activo=0, fecha_salida=? WHERE id=?",
                         (det["fecha_salida"], det["empleado_id"]))
            conn.commit()
        conn.close()
        messagebox.showinfo("Éxito", "Liquidación registrada correctamente.")

    def _liq_exportar(self):
        det = self._liq_detalle_actual
        if not det:
            return messagebox.showwarning("Aviso", "Calcule la liquidación primero.")
        exportar_liquidacion(det["nombres"], det)


def _n(val):
    if isinstance(val, (int, float)):
        return float(val)
    try:
        return float(str(val).replace("$", "").replace(",", "").strip() or 0)
    except Exception:
        return 0.0
