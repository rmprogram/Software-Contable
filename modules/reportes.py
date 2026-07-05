import customtkinter as ctk
from tkinter import messagebox, filedialog
import os, sys
from datetime import datetime, date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, get_config, get_iva
from modules.exportar_excel import (exportar_ventas_diarias,
    exportar_ventas_mensuales, exportar_ganancias,
    exportar_inventario, exportar_balance, exportar_estado_resultados)
from modules.widgets import *

class ReportesFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="📊  Reportes",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0,12))

        self.tab = ctk.CTkTabview(self, fg_color=COLORS["bg_card"],
                                   segmented_button_fg_color=COLORS["bg_dark"],
                                   segmented_button_selected_color=COLORS["primary"])
        self.tab.pack(fill="both", expand=True)
        self.tab.add("📅  Ventas Diarias")
        self.tab.add("📆  Ventas Mensuales")
        self.tab.add("💹  Ganancias")
        self.tab.add("📦  Inventario")
        self.tab.add("⚖️  Balance General")
        self.tab.add("📋  Estado Resultados")

        self._build_diarias(self.tab.tab("📅  Ventas Diarias"))
        self._build_mensuales(self.tab.tab("📆  Ventas Mensuales"))
        self._build_ganancias(self.tab.tab("💹  Ganancias"))
        self._build_inventario(self.tab.tab("📦  Inventario"))
        self._build_balance(self.tab.tab("⚖️  Balance General"))
        self._build_estado_res(self.tab.tab("📋  Estado Resultados"))

    # ── helper filtro ──────────────────────────────────────────
    def _filtro_frame(self, parent, cmd):
        ff=ctk.CTkFrame(parent,fg_color=COLORS["bg_card"],corner_radius=8)
        ff.pack(fill="x",padx=10,pady=(10,8))
        hoy=date.today().strftime("%Y-%m-%d")
        ini=date.today().replace(day=1).strftime("%Y-%m-%d")
        ctk.CTkLabel(ff,text="Desde:",text_color=COLORS["text_secondary"],
                     font=ctk.CTkFont(size=11)).pack(side="left",padx=(12,4),pady=8)
        e_d=ctk.CTkEntry(ff,width=110,height=30,fg_color=COLORS["bg_input"],
                          border_color=COLORS["border"])
        e_d.insert(0,ini); e_d.pack(side="left",padx=4)
        ctk.CTkLabel(ff,text="Hasta:",text_color=COLORS["text_secondary"],
                     font=ctk.CTkFont(size=11)).pack(side="left",padx=(8,4))
        e_h=ctk.CTkEntry(ff,width=110,height=30,fg_color=COLORS["bg_input"],
                          border_color=COLORS["border"])
        e_h.insert(0,hoy); e_h.pack(side="left",padx=4)
        action_button(ff,"Generar",lambda:cmd(e_d.get(),e_h.get()),"primary",icon="📊",width=100).pack(side="left",padx=10)
        return e_d,e_h

    # ── Ventas Diarias ────────────────────────────────────────
    def _build_diarias(self, parent):
        self._fd_d,self._fd_h=self._filtro_frame(parent,self._load_diarias)

        # KPI strip
        self._kpi_d=ctk.CTkFrame(parent,fg_color="transparent"); self._kpi_d.pack(fill="x",padx=10,pady=(0,8))

        cols=["Fecha","N° Ventas","Subtotal","Descuento","IVA","Total"]
        widths={"Fecha":120,"N° Ventas":90,"Subtotal":110,"Descuento":100,"IVA":100,"Total":110}
        tf,self.tree_vd=styled_treeview(parent,cols,widths,height=14)
        tf.pack(fill="both",expand=True,padx=10,pady=(0,8))
        action_button(parent,"Exportar a Excel",self._export_diarias,"success",icon="📥",width=160).pack(pady=(0,6))
        self._load_diarias(date.today().replace(day=1).strftime("%Y-%m-%d"),date.today().strftime("%Y-%m-%d"))

    def _load_diarias(self, desde, hasta):
        for i in self.tree_vd.get_children(): self.tree_vd.delete(i)
        for w in self._kpi_d.winfo_children(): w.destroy()
        conn=get_connection()
        rows=conn.execute("""
            SELECT DATE(fecha) f, COUNT(*), SUM(subtotal), SUM(descuento), SUM(iva), SUM(total)
            FROM ventas WHERE DATE(fecha) BETWEEN ? AND ?
            GROUP BY f ORDER BY f DESC
        """,(desde,hasta)).fetchall()
        conn.close()
        tt=ts=td_=ti=0; n=0
        for r in rows:
            self.tree_vd.insert("","end",values=(r[0],r[1],f"${r[2]:.2f}",
                                                  f"${r[3]:.2f}",f"${r[4]:.2f}",f"${r[5]:.2f}"))
            n+=r[1]; ts+=r[2]; td_+=r[3]; ti+=r[4]; tt+=r[5]
        for lbl,val,color in [("Días con ventas",str(len(rows)),COLORS["accent"]),
                               ("Total transacc.",str(n),"#a78bfa"),
                               ("Total IVA",f"${ti:.2f}","#f59e0b"),
                               ("TOTAL VENTAS",f"${tt:.2f}","#34d399")]:
            c=ctk.CTkFrame(self._kpi_d,fg_color=COLORS["bg_card"],corner_radius=8)
            c.pack(side="left",padx=4,expand=True,fill="x",ipady=6)
            ctk.CTkLabel(c,text=lbl,font=ctk.CTkFont(size=10),text_color=COLORS["text_muted"]).pack()
            ctk.CTkLabel(c,text=val,font=ctk.CTkFont(size=16,weight="bold"),text_color=color).pack()

    def _export_diarias(self):
        datos = [self.tree_vd.item(i)["values"] for i in self.tree_vd.get_children()]
        if not datos: return
        exportar_ventas_diarias(self._fd_d.get(), self._fd_h.get(), datos)

    # ── Ventas Mensuales ──────────────────────────────────────
    def _build_mensuales(self, parent):
        ini=f"{date.today().year}-01-01"; hoy=date.today().strftime("%Y-%m-%d")
        self._fm_d,self._fm_h=self._filtro_frame(parent,self._load_mensuales)
        self._kpi_m=ctk.CTkFrame(parent,fg_color="transparent"); self._kpi_m.pack(fill="x",padx=10,pady=(0,8))
        cols=["Mes","N° Ventas","Subtotal","Descuento","IVA","Total"]
        widths={"Mes":140,"N° Ventas":90,"Subtotal":110,"Descuento":100,"IVA":100,"Total":110}
        tf,self.tree_vm=styled_treeview(parent,cols,widths,height=14)
        tf.pack(fill="both",expand=True,padx=10,pady=(0,8))
        action_button(parent,"Exportar a Excel",self._export_mensuales,"success",icon="📥",width=160).pack(pady=(0,6))
        self._load_mensuales(ini,hoy)

    def _load_mensuales(self,desde,hasta):
        for i in self.tree_vm.get_children(): self.tree_vm.delete(i)
        for w in self._kpi_m.winfo_children(): w.destroy()
        conn=get_connection()
        rows=conn.execute("""
            SELECT STRFTIME('%Y-%m',fecha) m,COUNT(*),SUM(subtotal),SUM(descuento),SUM(iva),SUM(total)
            FROM ventas WHERE DATE(fecha) BETWEEN ? AND ?
            GROUP BY m ORDER BY m DESC
        """,(desde,hasta)).fetchall()
        conn.close()
        meses_es={"01":"Enero","02":"Febrero","03":"Marzo","04":"Abril","05":"Mayo","06":"Junio",
                  "07":"Julio","08":"Agosto","09":"Septiembre","10":"Octubre","11":"Noviembre","12":"Diciembre"}
        tt=0
        for r in rows:
            yr,mo=r[0].split("-"); mes_nom=f"{meses_es.get(mo,mo)} {yr}"
            self.tree_vm.insert("","end",values=(mes_nom,r[1],f"${r[2]:.2f}",
                                                  f"${r[3]:.2f}",f"${r[4]:.2f}",f"${r[5]:.2f}"))
            tt+=r[5]
        for lbl,val,color in [("Meses",str(len(rows)),COLORS["accent"]),
                               ("TOTAL AÑO",f"${tt:.2f}","#34d399"),
                               ("Prom. Mensual",f"${tt/max(len(rows),1):.2f}","#f59e0b")]:
            c=ctk.CTkFrame(self._kpi_m,fg_color=COLORS["bg_card"],corner_radius=8)
            c.pack(side="left",padx=4,expand=True,fill="x",ipady=6)
            ctk.CTkLabel(c,text=lbl,font=ctk.CTkFont(size=10),text_color=COLORS["text_muted"]).pack()
            ctk.CTkLabel(c,text=val,font=ctk.CTkFont(size=16,weight="bold"),text_color=color).pack()

    def _export_mensuales(self):
        datos = [self.tree_vm.item(i)["values"] for i in self.tree_vm.get_children()]
        if not datos: return
        exportar_ventas_mensuales(self._fm_d.get(), self._fm_h.get(), datos)

    # ── Ganancias ────────────────────────────────────────────
    def _build_ganancias(self, parent):
        ini=f"{date.today().year}-01-01"; hoy=date.today().strftime("%Y-%m-%d")
        self._fg_d,self._fg_h=self._filtro_frame(parent,self._load_ganancias)
        self._kpi_g=ctk.CTkFrame(parent,fg_color="transparent"); self._kpi_g.pack(fill="x",padx=10,pady=(0,8))
        cols=["Producto","Unidades Vendidas","Ingresos","Costo","Utilidad Bruta","Margen %"]
        widths={"Producto":220,"Unidades Vendidas":120,"Ingresos":110,"Costo":100,"Utilidad Bruta":120,"Margen %":90}
        tf,self.tree_g=styled_treeview(parent,cols,widths,height=14)
        tf.pack(fill="both",expand=True,padx=10,pady=(0,8))
        action_button(parent,"Exportar a Excel",self._export_ganancias,"success",icon="📥",width=160).pack(pady=(0,6))
        self._load_ganancias(ini,hoy)

    def _load_ganancias(self,desde,hasta):
        for i in self.tree_g.get_children(): self.tree_g.delete(i)
        for w in self._kpi_g.winfo_children(): w.destroy()
        conn=get_connection()
        rows=conn.execute("""
            SELECT p.nombre, SUM(vd.cantidad), SUM(vd.subtotal),
                   SUM(vd.cantidad*p.precio_compra),
                   SUM(vd.subtotal)-SUM(vd.cantidad*p.precio_compra)
            FROM venta_detalles vd
            JOIN ventas v ON vd.venta_id=v.id
            JOIN productos p ON vd.producto_id=p.id
            WHERE DATE(v.fecha) BETWEEN ? AND ?
            GROUP BY p.id ORDER BY 5 DESC
        """,(desde,hasta)).fetchall()
        conn.close()
        ting=tcost=tutil=0
        for r in rows:
            margen=r[4]/r[2]*100 if r[2]>0 else 0
            tag="ok" if r[4]>=0 else "neg"
            self.tree_g.insert("","end",tags=(tag,),
                               values=(r[0],r[1],f"${r[2]:.2f}",f"${r[3]:.2f}",
                                       f"${r[4]:.2f}",f"{margen:.1f}%"))
            ting+=r[2]; tcost+=r[3]; tutil+=r[4]
        self.tree_g.tag_configure("ok",foreground="#34d399")
        self.tree_g.tag_configure("neg",foreground="#f87171")
        margen_tot=tutil/ting*100 if ting>0 else 0
        for lbl,val,color in [("Ingresos",f"${ting:.2f}","#34d399"),
                               ("Costos",f"${tcost:.2f}","#f87171"),
                               ("Utilidad Bruta",f"${tutil:.2f}",COLORS["accent"]),
                               ("Margen Promedio",f"{margen_tot:.1f}%","#f59e0b")]:
            c=ctk.CTkFrame(self._kpi_g,fg_color=COLORS["bg_card"],corner_radius=8)
            c.pack(side="left",padx=4,expand=True,fill="x",ipady=6)
            ctk.CTkLabel(c,text=lbl,font=ctk.CTkFont(size=10),text_color=COLORS["text_muted"]).pack()
            ctk.CTkLabel(c,text=val,font=ctk.CTkFont(size=16,weight="bold"),text_color=color).pack()

    def _export_ganancias(self):
        datos = [self.tree_g.item(i)["values"] for i in self.tree_g.get_children()]
        if not datos: return
        exportar_ganancias(self._fg_d.get(), self._fg_h.get(), datos)

    # ── Inventario ───────────────────────────────────────────
    def _build_inventario(self, parent):
        hdr=ctk.CTkFrame(parent,fg_color="transparent"); hdr.pack(fill="x",padx=10,pady=(10,8))
        action_button(hdr,"Actualizar",self._load_inventario,"primary",icon="🔄",width=120).pack(side="right")
        action_button(hdr,"Exportar a Excel",exportar_inventario,"success",icon="📥",width=160).pack(side="right",padx=8)
        self._kpi_inv=ctk.CTkFrame(parent,fg_color="transparent"); self._kpi_inv.pack(fill="x",padx=10,pady=(0,8))
        cols=["Código","Producto","Stock","Stock Mín.","P.Compra","P.Venta","Valor Compra","Valor Venta","Estado"]
        widths={"Código":80,"Producto":180,"Stock":70,"Stock Mín.":80,
                "P.Compra":90,"P.Venta":90,"Valor Compra":100,"Valor Venta":100,"Estado":80}
        tf,self.tree_inv=styled_treeview(parent,cols,widths,height=14)
        tf.pack(fill="both",expand=True,padx=10,pady=(0,8))
        self.tree_inv.tag_configure("bajo",foreground="#f87171")
        self._load_inventario()

    def _load_inventario(self):
        for i in self.tree_inv.get_children(): self.tree_inv.delete(i)
        for w in self._kpi_inv.winfo_children(): w.destroy()
        conn=get_connection()
        rows=conn.execute("""SELECT codigo,nombre,stock,stock_minimo,precio_compra,precio_venta
                              FROM productos WHERE activo=1 ORDER BY nombre""").fetchall()
        conn.close()
        tv_c=tv_v=n_bajo=0
        for r in rows:
            vc=r[2]*r[4]; vv=r[2]*r[5]
            est="⚠️ Bajo" if r[2]<=r[3] else "✅ OK"
            tag="bajo" if r[2]<=r[3] else ""
            self.tree_inv.insert("","end",tags=(tag,),
                                  values=(r[0],r[1],r[2],r[3],f"${r[4]:.2f}",f"${r[5]:.2f}",
                                          f"${vc:.2f}",f"${vv:.2f}",est))
            tv_c+=vc; tv_v+=vv
            if r[2]<=r[3]: n_bajo+=1
        for lbl,val,color in [("Productos",str(len(rows)),COLORS["accent"]),
                               ("Bajo stock",str(n_bajo),"#f87171" if n_bajo else "#34d399"),
                               ("Valor a costo",f"${tv_c:.2f}","#f59e0b"),
                               ("Valor a venta",f"${tv_v:.2f}","#34d399")]:
            c=ctk.CTkFrame(self._kpi_inv,fg_color=COLORS["bg_card"],corner_radius=8)
            c.pack(side="left",padx=4,expand=True,fill="x",ipady=6)
            ctk.CTkLabel(c,text=lbl,font=ctk.CTkFont(size=10),text_color=COLORS["text_muted"]).pack()
            ctk.CTkLabel(c,text=val,font=ctk.CTkFont(size=16,weight="bold"),text_color=color).pack()

    # ── Balance General ───────────────────────────────────────
    def _build_balance(self, parent):
        hdr=ctk.CTkFrame(parent,fg_color="transparent"); hdr.pack(fill="x",padx=10,pady=(10,8))
        action_button(hdr,"Generar Balance",self._load_balance,"primary",icon="⚖️",width=160).pack(side="right")
        action_button(hdr,"Exportar a Excel",exportar_balance,"success",icon="📥",width=160).pack(side="right",padx=8)
        self._bal_scroll=ctk.CTkScrollableFrame(parent,fg_color=COLORS["bg_card"],corner_radius=10)
        self._bal_scroll.pack(fill="both",expand=True,padx=10,pady=(0,10))
        self._load_balance()

    def _load_balance(self):
        for w in self._bal_scroll.winfo_children(): w.destroy()
        conn=get_connection()
        emp=get_config("empresa_nombre","Mi Empresa")

        # Calcular totales desde asientos
        cuentas=conn.execute("""
            SELECT pc.codigo,pc.descripcion,pc.tipo_estado,pc.signo,pc.tipo,
                   COALESCE(SUM(d.debe),0)-COALESCE(SUM(d.haber),0) saldo
            FROM plan_cuentas pc
            LEFT JOIN asiento_detalles d ON d.cuenta_codigo=pc.codigo
            WHERE pc.tipo_estado=1 AND pc.tipo='D'
            GROUP BY pc.codigo ORDER BY pc.codigo
        """).fetchall()

        # Complementar con datos reales del sistema
        row_inv=conn.execute("SELECT SUM(stock*precio_compra) FROM productos WHERE activo=1").fetchone()
        row_cx=conn.execute("SELECT SUM(total) FROM ventas WHERE estado='Crédito'").fetchone()
        row_cx_p=conn.execute("SELECT SUM(total) FROM compras WHERE estado='Crédito'").fetchone()
        row_ef=conn.execute("SELECT SUM(total) FROM ventas").fetchone()
        row_comp=conn.execute("SELECT SUM(total) FROM compras").fetchone()
        conn.close()

        inv_val=row_inv[0] or 0
        cx_c=row_cx[0] or 0
        cx_p=row_cx_p[0] or 0
        ingresos=row_ef[0] or 0
        egresos=row_comp[0] or 0
        efectivo=ingresos-egresos

        activo_c=efectivo+cx_c+inv_val
        activo_nc=0
        total_activo=activo_c+activo_nc
        pasivo_c=cx_p
        total_pasivo=pasivo_c
        patrimonio=total_activo-total_pasivo

        def seccion(titulo,color):
            ctk.CTkLabel(self._bal_scroll,text=titulo,
                         font=ctk.CTkFont(size=14,weight="bold"),
                         text_color=color).pack(anchor="w",padx=15,pady=(12,4))
            ctk.CTkFrame(self._bal_scroll,height=1,fg_color=color).pack(fill="x",padx=15,pady=(0,6))

        def linea(label,val,nivel=0,bold=False,color=COLORS["text_primary"]):
            row=ctk.CTkFrame(self._bal_scroll,fg_color="transparent")
            row.pack(fill="x",padx=15+nivel*20,pady=1)
            ctk.CTkLabel(row,text=label,font=ctk.CTkFont(size=11,weight="bold" if bold else "normal"),
                         text_color=color,anchor="w").pack(side="left")
            ctk.CTkLabel(row,text=f"${val:>12,.2f}",
                         font=ctk.CTkFont(size=11,weight="bold" if bold else "normal"),
                         text_color=color).pack(side="right")

        emp_n=get_config("empresa_nombre","Mi Empresa")
        ctk.CTkLabel(self._bal_scroll,text=emp_n,
                     font=ctk.CTkFont(size=16,weight="bold"),text_color=COLORS["accent"]).pack(pady=(15,2))
        ctk.CTkLabel(self._bal_scroll,text=f"BALANCE GENERAL — {date.today().strftime('%d/%m/%Y')}",
                     font=ctk.CTkFont(size=13,weight="bold"),text_color=COLORS["text_primary"]).pack()
        ctk.CTkLabel(self._bal_scroll,text="(Expresado en Dólares USD)",
                     font=ctk.CTkFont(size=10),text_color=COLORS["text_muted"]).pack(pady=(0,10))

        seccion("ACTIVOS",COLORS["accent"])
        linea("ACTIVO CORRIENTE",activo_c,0,True)
        linea("  Efectivo y equivalentes",efectivo,1)
        linea("  Cuentas por cobrar clientes",cx_c,1)
        linea("  Inventarios",inv_val,1)
        linea("TOTAL ACTIVO",total_activo,0,True,"#34d399")

        seccion("PASIVOS","#f87171")
        linea("PASIVO CORRIENTE",pasivo_c,0,True)
        linea("  Cuentas por pagar proveedores",cx_p,1)
        linea("TOTAL PASIVO",total_pasivo,0,True,"#f87171")

        seccion("PATRIMONIO","#a78bfa")
        linea("PATRIMONIO NETO",patrimonio,0,True,"#a78bfa")
        linea("TOTAL PASIVO + PATRIMONIO",total_pasivo+patrimonio,0,True,
              "#34d399" if abs((total_pasivo+patrimonio)-total_activo)<0.01 else "#f87171")

    # ── Estado de Resultados ──────────────────────────────────
    def _build_estado_res(self, parent):
        hdr=ctk.CTkFrame(parent,fg_color="transparent"); hdr.pack(fill="x",padx=10,pady=(10,8))
        ini=date.today().replace(day=1).strftime("%Y-%m-%d"); hoy=date.today().strftime("%Y-%m-%d")
        ff=ctk.CTkFrame(parent,fg_color=COLORS["bg_card"],corner_radius=8); ff.pack(fill="x",padx=10,pady=(0,8))
        ctk.CTkLabel(ff,text="Desde:",text_color=COLORS["text_secondary"],
                     font=ctk.CTkFont(size=11)).pack(side="left",padx=(12,4),pady=8)
        self._er_d=ctk.CTkEntry(ff,width=110,height=30,fg_color=COLORS["bg_input"],border_color=COLORS["border"])
        self._er_d.insert(0,ini); self._er_d.pack(side="left",padx=4)
        ctk.CTkLabel(ff,text="Hasta:",text_color=COLORS["text_secondary"],
                     font=ctk.CTkFont(size=11)).pack(side="left",padx=(8,4))
        self._er_h=ctk.CTkEntry(ff,width=110,height=30,fg_color=COLORS["bg_input"],border_color=COLORS["border"])
        self._er_h.insert(0,hoy); self._er_h.pack(side="left",padx=4)
        action_button(ff,"Generar",lambda:self._load_estado_res(self._er_d.get(),self._er_h.get()),
                      "primary",icon="📋",width=100).pack(side="left",padx=10)
        action_button(ff,"Exportar Excel",
                      lambda:exportar_estado_resultados(self._er_d.get(),self._er_h.get()),
                      "success",icon="📥",width=140).pack(side="left",padx=4)

        self._er_scroll=ctk.CTkScrollableFrame(parent,fg_color=COLORS["bg_card"],corner_radius=10)
        self._er_scroll.pack(fill="both",expand=True,padx=10,pady=(0,10))
        self._load_estado_res(ini,hoy)

    def _load_estado_res(self,desde,hasta):
        for w in self._er_scroll.winfo_children(): w.destroy()
        conn=get_connection()
        v=conn.execute("SELECT COALESCE(SUM(subtotal),0),COALESCE(SUM(descuento),0),COALESCE(SUM(iva),0),COALESCE(SUM(total),0) FROM ventas WHERE DATE(fecha) BETWEEN ? AND ?",(desde,hasta)).fetchone()
        c_=conn.execute("SELECT COALESCE(SUM(subtotal),0),COALESCE(SUM(iva),0),COALESCE(SUM(total),0) FROM compras WHERE DATE(fecha) BETWEEN ? AND ?",(desde,hasta)).fetchone()
        costo=conn.execute("SELECT COALESCE(SUM(vd.cantidad*p.precio_compra),0) FROM venta_detalles vd JOIN ventas ve ON vd.venta_id=ve.id JOIN productos p ON vd.producto_id=p.id WHERE DATE(ve.fecha) BETWEEN ? AND ?",(desde,hasta)).fetchone()[0]
        conn.close()

        ingresos=v[0]; descuentos=v[1]; iva_cobrado=v[2]; total_v=v[3]
        ingreso_neto=ingresos-descuentos
        utilidad_bruta=ingreso_neto-costo
        ut_oper=utilidad_bruta
        pt=ut_oper*0.15; ut_ant_ir=ut_oper-pt; ir=ut_ant_ir*0.25
        ut_neta=ut_ant_ir-ir

        def linea(lbl,val,bold=False,color=COLORS["text_primary"],nivel=0):
            row=ctk.CTkFrame(self._er_scroll,fg_color="transparent")
            row.pack(fill="x",padx=15+nivel*20,pady=2)
            ctk.CTkLabel(row,text=lbl,font=ctk.CTkFont(size=11,weight="bold" if bold else "normal"),
                         text_color=color,anchor="w").pack(side="left")
            ctk.CTkLabel(row,text=f"${val:>12,.2f}",
                         font=ctk.CTkFont(size=11,weight="bold" if bold else "normal"),
                         text_color=color).pack(side="right")

        def sep(color=COLORS["border"]):
            ctk.CTkFrame(self._er_scroll,height=1,fg_color=color).pack(fill="x",padx=15,pady=4)

        emp=get_config("empresa_nombre","Mi Empresa")
        ctk.CTkLabel(self._er_scroll,text=emp,
                     font=ctk.CTkFont(size=16,weight="bold"),text_color=COLORS["accent"]).pack(pady=(15,2))
        ctk.CTkLabel(self._er_scroll,text="ESTADO DE RESULTADOS",
                     font=ctk.CTkFont(size=13,weight="bold"),text_color=COLORS["text_primary"]).pack()
        ctk.CTkLabel(self._er_scroll,text=f"Del {desde} al {hasta}  |  (en USD)",
                     font=ctk.CTkFont(size=10),text_color=COLORS["text_muted"]).pack(pady=(0,8))
        sep(COLORS["accent"])
        linea("INGRESOS",ingresos,True,COLORS["accent"])
        linea("Ventas brutas",ingresos,nivel=1)
        linea("(-) Descuentos en ventas",-descuentos,nivel=1,color="#f59e0b")
        linea("INGRESOS NETOS",ingreso_neto,True,"#34d399"); sep()
        linea("COSTO DE VENTAS",costo,True,"#f87171")
        linea("Costo mercadería vendida",costo,nivel=1); sep()
        linea("UTILIDAD BRUTA",utilidad_bruta,True,
              "#34d399" if utilidad_bruta>=0 else "#f87171"); sep()
        linea("GASTOS OPERACIONALES",0,True); sep()
        linea("UTILIDAD OPERACIONAL",ut_oper,True,
              "#34d399" if ut_oper>=0 else "#f87171"); sep()
        linea("(-) 15% Participación trabajadores",-pt,nivel=1,color="#f59e0b")
        linea("Utilidad antes IR",ut_ant_ir,nivel=1)
        linea("(-) 25% Impuesto a la Renta",-ir,nivel=1,color="#f59e0b"); sep()
        ctk.CTkLabel(self._er_scroll,
                     text=f"UTILIDAD NETA DEL EJERCICIO:  ${ut_neta:,.2f}",
                     font=ctk.CTkFont(size=16,weight="bold"),
                     text_color="#34d399" if ut_neta>=0 else "#f87171").pack(pady=15)
        linea(f"IVA {int(get_iva()*100)}% cobrado en ventas",iva_cobrado,nivel=0,color=COLORS["text_muted"])
