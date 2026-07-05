import customtkinter as ctk
from tkinter import messagebox
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, siguiente_numero
from modules.widgets import *

class ContabilidadFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="📚  Contabilidad",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0,12))

        self.tab = ctk.CTkTabview(self, fg_color=COLORS["bg_card"],
                                   segmented_button_fg_color=COLORS["bg_dark"],
                                   segmented_button_selected_color=COLORS["primary"])
        self.tab.pack(fill="both", expand=True)
        self.tab.add("📒  Libro Diario")
        self.tab.add("📗  Libro Mayor")
        self.tab.add("📘  Plan de Cuentas")

        self._build_diario(self.tab.tab("📒  Libro Diario"))
        self._build_mayor(self.tab.tab("📗  Libro Mayor"))
        self._build_plan(self.tab.tab("📘  Plan de Cuentas"))

    # ── LIBRO DIARIO ─────────────────────────────────────────
    def _build_diario(self, parent):
        hdr = ctk.CTkFrame(parent, fg_color="transparent")
        hdr.pack(fill="x", padx=10, pady=(10,6))
        ctk.CTkLabel(hdr, text="Asientos contables registrados",
                     font=ctk.CTkFont(size=13), text_color=COLORS["text_secondary"]).pack(side="left")
        if self.usuario_actual["rol"] in ("Administrador","Contador"):
            action_button(hdr,"Nuevo Asiento",self._nuevo_asiento,"primary",icon="➕",width=150).pack(side="right")

        # Filtro fechas
        ff = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=8)
        ff.pack(fill="x", padx=10, pady=(0,8))
        ctk.CTkLabel(ff,text="Desde:",text_color=COLORS["text_secondary"],
                     font=ctk.CTkFont(size=11)).pack(side="left",padx=(12,4),pady=8)
        self._d_desde = ctk.CTkEntry(ff,width=110,height=30,fg_color=COLORS["bg_input"],
                                      border_color=COLORS["border"],placeholder_text="YYYY-MM-DD")
        self._d_desde.pack(side="left",padx=4)
        ctk.CTkLabel(ff,text="Hasta:",text_color=COLORS["text_secondary"],
                     font=ctk.CTkFont(size=11)).pack(side="left",padx=(8,4))
        self._d_hasta = ctk.CTkEntry(ff,width=110,height=30,fg_color=COLORS["bg_input"],
                                      border_color=COLORS["border"],placeholder_text="YYYY-MM-DD")
        self._d_hasta.pack(side="left",padx=4)
        action_button(ff,"Filtrar",self._load_diario,"warning",icon="🔍",width=90).pack(side="left",padx=8)
        action_button(ff,"Ver Todo",lambda:self._load_diario(todo=True),"primary",icon="📋",width=90).pack(side="left")

        cols=["N°","Fecha","Descripción","Debe","Haber","Tipo"]
        widths={"N°":100,"Fecha":120,"Descripción":280,"Debe":100,"Haber":100,"Tipo":90}
        tf,self.tree_d=styled_treeview(parent,cols,widths,height=10)
        tf.pack(fill="both",expand=True,padx=10,pady=(0,5))
        self.tree_d.bind("<<TreeviewSelect>>",self._on_sel_diario)
        self._as_sel=None

        bf=ctk.CTkFrame(parent,fg_color="transparent"); bf.pack(pady=6,padx=10,fill="x")
        action_button(bf,"Ver Detalle",self._ver_asiento,"warning",icon="🔍",width=130).pack(side="left",padx=4)

        self._tot_frame=ctk.CTkFrame(parent,fg_color=COLORS["bg_card"],corner_radius=8)
        self._tot_frame.pack(fill="x",padx=10,pady=(0,8))
        self._lbl_totd=ctk.CTkLabel(self._tot_frame,text="Total Debe: $0.00",
                                     font=ctk.CTkFont(size=13,weight="bold"),text_color="#34d399")
        self._lbl_totd.pack(side="left",padx=20,pady=8)
        self._lbl_toth=ctk.CTkLabel(self._tot_frame,text="Total Haber: $0.00",
                                     font=ctk.CTkFont(size=13,weight="bold"),text_color="#f87171")
        self._lbl_toth.pack(side="left",padx=20)
        self._load_diario(todo=True)

    def _load_diario(self, todo=False):
        for i in self.tree_d.get_children(): self.tree_d.delete(i)
        conn=get_connection(); c=conn.cursor()
        q="""SELECT a.id,a.numero,a.fecha,a.descripcion,
                    COALESCE(SUM(d.debe),0),COALESCE(SUM(d.haber),0),a.tipo
             FROM asientos a LEFT JOIN asiento_detalles d ON a.id=d.asiento_id"""
        params=[]
        if not todo:
            desde=self._d_desde.get().strip(); hasta=self._d_hasta.get().strip()
            if desde and hasta:
                q+=" WHERE a.fecha BETWEEN ? AND ?"; params=[desde,hasta+" 23:59:59"]
        q+=" GROUP BY a.id ORDER BY a.fecha DESC,a.id DESC"
        c.execute(q,params)
        rows=c.fetchall(); conn.close()
        td=th=0
        for r in rows:
            self.tree_d.insert("","end",iid=r[0],
                               values=(r[1],r[2][:10] if r[2] else "",r[3],
                                       f"${r[4]:.2f}",f"${r[5]:.2f}",r[6]))
            td+=r[4]; th+=r[5]
        self._lbl_totd.configure(text=f"Total Debe: ${td:.2f}")
        self._lbl_toth.configure(text=f"Total Haber: ${th:.2f}")

    def _on_sel_diario(self,_):
        sel=self.tree_d.selection()
        self._as_sel=int(sel[0]) if sel else None

    def _ver_asiento(self):
        if not self._as_sel: return messagebox.showwarning("Aviso","Seleccione un asiento.")
        conn=get_connection()
        a=dict(conn.execute("SELECT * FROM asientos WHERE id=?",(self._as_sel,)).fetchone())
        dets=conn.execute("""SELECT cuenta_codigo,descripcion,debe,haber 
                              FROM asiento_detalles WHERE asiento_id=? ORDER BY id""",(self._as_sel,)).fetchall()
        conn.close()
        win=ctk.CTkToplevel(self); win.title(f"Asiento {a['numero']}")
        win.geometry("640x480"); win.grab_set(); win.configure(fg_color=COLORS["bg_dark"])
        ctk.CTkLabel(win,text=f"📒  Asiento {a['numero']}  —  {a['fecha'][:10] if a['fecha'] else ''}",
                     font=ctk.CTkFont(size=14,weight="bold"),text_color=COLORS["accent"]).pack(pady=12)
        ctk.CTkLabel(win,text=a["descripcion"],text_color=COLORS["text_secondary"]).pack()
        cols=["Cuenta","Descripción","Debe","Haber"]
        widths={"Cuenta":120,"Descripción":240,"Debe":100,"Haber":100}
        tf,tree=styled_treeview(win,cols,widths,height=10); tf.pack(fill="x",padx=15,pady=10)
        td=th=0
        for r in dets:
            tree.insert("","end",values=(r[0],r[1] or "",f"${r[2]:.2f}",f"${r[3]:.2f}"))
            td+=r[2]; th+=r[3]
        tot=ctk.CTkFrame(win,fg_color=COLORS["bg_card"],corner_radius=8); tot.pack(fill="x",padx=15)
        ctk.CTkLabel(tot,text=f"Debe: ${td:.2f}",font=ctk.CTkFont(size=12,weight="bold"),
                     text_color="#34d399").pack(side="left",padx=20,pady=8)
        ctk.CTkLabel(tot,text=f"Haber: ${th:.2f}",font=ctk.CTkFont(size=12,weight="bold"),
                     text_color="#f87171").pack(side="left",padx=20)
        bal=ctk.CTkLabel(tot,text="✅ Balanceado" if abs(td-th)<0.01 else "❌ Desbalanceado",
                         font=ctk.CTkFont(size=12,weight="bold"),
                         text_color="#34d399" if abs(td-th)<0.01 else "#f87171")
        bal.pack(side="right",padx=20)

    def _nuevo_asiento(self):
        win=ctk.CTkToplevel(self); win.title("Nuevo Asiento Contable")
        win.geometry("760x620"); win.grab_set(); win.configure(fg_color=COLORS["bg_dark"])
        ctk.CTkLabel(win,text="📒  Nuevo Asiento Contable",
                     font=ctk.CTkFont(size=15,weight="bold"),text_color=COLORS["accent"]).pack(pady=(15,8))

        conn=get_connection()
        cuentas=conn.execute("SELECT codigo,descripcion FROM plan_cuentas WHERE tipo='D' ORDER BY codigo").fetchall()
        conn.close()
        cmap={f"{c[0]} — {c[1]}":c[0] for c in cuentas}
        cnames=list(cmap.keys())

        top=ctk.CTkFrame(win,fg_color=COLORS["bg_card"],corner_radius=10)
        top.pack(padx=15,fill="x",pady=5)
        top.grid_columnconfigure((0,1),weight=1)
        ctk.CTkLabel(top,text="N° Asiento",font=ctk.CTkFont(size=11,weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=0,sticky="w",padx=10,pady=(10,2))
        e_num=ctk.CTkEntry(top,height=32,fg_color=COLORS["bg_input"],border_color=COLORS["border"])
        e_num.insert(0,siguiente_numero("asientos","numero","AS-"))
        e_num.grid(row=1,column=0,sticky="ew",padx=10,pady=(0,10))
        ctk.CTkLabel(top,text="Descripción *",font=ctk.CTkFont(size=11,weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=1,sticky="w",padx=10,pady=(10,2))
        e_desc=ctk.CTkEntry(top,height=32,fg_color=COLORS["bg_input"],border_color=COLORS["border"],
                            placeholder_text="Ej: Venta de mercadería al contado")
        e_desc.grid(row=1,column=1,sticky="ew",padx=10,pady=(0,10))

        add=ctk.CTkFrame(win,fg_color=COLORS["bg_card"],corner_radius=10)
        add.pack(padx=15,fill="x",pady=5)
        ctk.CTkLabel(add,text="➕  Agregar línea",font=ctk.CTkFont(size=12,weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=0,column=0,columnspan=4,sticky="w",padx=10,pady=(8,4))
        cv=ctk.StringVar(value=cnames[0] if cnames else "")
        ctk.CTkOptionMenu(add,variable=cv,values=cnames,width=300,height=30,
                          fg_color=COLORS["bg_input"]).grid(row=1,column=0,padx=8,pady=6)
        e_debe=ctk.CTkEntry(add,placeholder_text="Debe",width=100,height=30,
                             fg_color=COLORS["bg_input"],border_color=COLORS["border"])
        e_debe.grid(row=1,column=1,padx=4)
        e_haber=ctk.CTkEntry(add,placeholder_text="Haber",width=100,height=30,
                              fg_color=COLORS["bg_input"],border_color=COLORS["border"])
        e_haber.grid(row=1,column=2,padx=4)

        lineas=[]
        cols2=["Cuenta","Debe","Haber"]
        widths2={"Cuenta":360,"Debe":120,"Haber":120}
        tf2,tree2=styled_treeview(win,cols2,widths2,height=6); tf2.pack(padx=15,fill="x",pady=5)

        tot2=ctk.CTkFrame(win,fg_color=COLORS["bg_card"],corner_radius=8); tot2.pack(padx=15,fill="x",pady=5)
        lbl_d=ctk.CTkLabel(tot2,text="Debe: $0.00",font=ctk.CTkFont(size=12,weight="bold"),text_color="#34d399")
        lbl_d.pack(side="left",padx=16,pady=8)
        lbl_h=ctk.CTkLabel(tot2,text="Haber: $0.00",font=ctk.CTkFont(size=12,weight="bold"),text_color="#f87171")
        lbl_h.pack(side="left",padx=16)
        lbl_bal=ctk.CTkLabel(tot2,text="",font=ctk.CTkFont(size=12,weight="bold")); lbl_bal.pack(side="right",padx=16)

        def upd_tots():
            d=sum(l["debe"] for l in lineas); h=sum(l["haber"] for l in lineas)
            lbl_d.configure(text=f"Debe: ${d:.2f}"); lbl_h.configure(text=f"Haber: ${h:.2f}")
            if abs(d-h)<0.01: lbl_bal.configure(text="✅ Balanceado",text_color="#34d399")
            else: lbl_bal.configure(text=f"❌ Diferencia: ${abs(d-h):.2f}",text_color="#f87171")

        def agregar():
            cn=cv.get()
            try: d=float(e_debe.get() or 0); h=float(e_haber.get() or 0)
            except: return messagebox.showwarning("Error","Valores inválidos.",parent=win)
            if d==0 and h==0: return messagebox.showwarning("Error","Ingrese debe o haber.",parent=win)
            lineas.append({"cuenta_nombre":cn,"cuenta_cod":cmap.get(cn,""),"debe":d,"haber":h})
            tree2.insert("","end",values=(cn,f"${d:.2f}",f"${h:.2f}"))
            e_debe.delete(0,"end"); e_haber.delete(0,"end"); upd_tots()

        ctk.CTkButton(add,text="➕ Agregar",command=agregar,width=100,height=30,
                      fg_color=COLORS["success"],hover_color=COLORS["success_hover"],
                      font=ctk.CTkFont(size=11,weight="bold")).grid(row=1,column=3,padx=8)

        def guardar():
            if not lineas: return messagebox.showwarning("Error","Agregue líneas.",parent=win)
            d=sum(l["debe"] for l in lineas); h=sum(l["haber"] for l in lineas)
            if abs(d-h)>0.01: return messagebox.showwarning("Error","El asiento no está balanceado.",parent=win)
            desc=e_desc.get().strip()
            if not desc: return messagebox.showwarning("Error","Ingrese descripción.",parent=win)
            conn2=get_connection(); c2=conn2.cursor()
            try:
                c2.execute("INSERT INTO asientos (numero,descripcion,tipo,usuario_id) VALUES (?,?,?,?)",
                           (e_num.get(),desc,"Manual",self.usuario_actual["id"]))
                aid=c2.lastrowid
                for l in lineas:
                    c2.execute("INSERT INTO asiento_detalles (asiento_id,cuenta_codigo,debe,haber) VALUES (?,?,?,?)",
                               (aid,l["cuenta_cod"],l["debe"],l["haber"]))
                conn2.commit(); messagebox.showinfo("Éxito","Asiento registrado.",parent=win)
                win.destroy(); self._load_diario(todo=True)
            except Exception as ex: messagebox.showerror("Error",str(ex),parent=win)
            finally: conn2.close()

        ctk.CTkButton(win,text="💾  Guardar Asiento",command=guardar,height=40,
                      fg_color=COLORS["primary"],hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13,weight="bold")).pack(pady=10,padx=15,fill="x")

    # ── LIBRO MAYOR ──────────────────────────────────────────
    def _build_mayor(self, parent):
        top=ctk.CTkFrame(parent,fg_color=COLORS["bg_card"],corner_radius=10)
        top.pack(fill="x",padx=10,pady=(10,8))

        conn=get_connection()
        cuentas_d=conn.execute("SELECT codigo,descripcion FROM plan_cuentas WHERE tipo='D' ORDER BY codigo").fetchall()
        conn.close()
        self._may_map={f"{c[0]} — {c[1]}":c[0] for c in cuentas_d}
        mnames=list(self._may_map.keys())

        ctk.CTkLabel(top,text="Cuenta:",font=ctk.CTkFont(size=12,weight="bold"),
                     text_color=COLORS["text_secondary"]).pack(side="left",padx=15,pady=10)
        self._may_var=ctk.StringVar(value=mnames[0] if mnames else "")
        ctk.CTkOptionMenu(top,variable=self._may_var,values=mnames,width=380,height=34,
                          fg_color=COLORS["bg_input"]).pack(side="left",padx=8)
        action_button(top,"Ver Mayor",self._load_mayor,"primary",icon="🔍",width=110).pack(side="left",padx=8)

        self._may_info=ctk.CTkFrame(parent,fg_color=COLORS["bg_card"],corner_radius=8)
        self._may_info.pack(fill="x",padx=10,pady=(0,8))

        cols=["Fecha","N° Asiento","Descripción","Debe","Haber","Saldo"]
        widths={"Fecha":110,"N° Asiento":110,"Descripción":240,"Debe":100,"Haber":100,"Saldo":100}
        tf,self.tree_m=styled_treeview(parent,cols,widths,height=14)
        tf.pack(fill="both",expand=True,padx=10,pady=(0,10))

    def _load_mayor(self):
        for i in self.tree_m.get_children(): self.tree_m.delete(i)
        for w in self._may_info.winfo_children(): w.destroy()
        cn=self._may_var.get()
        if not cn: return
        cod=self._may_map.get(cn,"")
        conn=get_connection()
        movs=conn.execute("""
            SELECT a.fecha,a.numero,COALESCE(d.descripcion,a.descripcion),d.debe,d.haber
            FROM asiento_detalles d JOIN asientos a ON d.asiento_id=a.id
            WHERE d.cuenta_codigo=? ORDER BY a.fecha ASC,a.id ASC
        """,(cod,)).fetchall()
        conn.close()
        saldo=td=th=0
        for r in movs:
            saldo+=r[3]-r[4]; td+=r[3]; th+=r[4]
            tag="green" if saldo>=0 else "red"
            self.tree_m.insert("","end",tags=(tag,),
                               values=(r[0][:10] if r[0] else "",r[1],r[2],
                                       f"${r[3]:.2f}",f"${r[4]:.2f}",f"${saldo:.2f}"))
        self.tree_m.tag_configure("green",foreground="#34d399")
        self.tree_m.tag_configure("red",foreground="#f87171")

        row=ctk.CTkFrame(self._may_info,fg_color="transparent")
        row.pack(padx=15,pady=10,fill="x")
        for lbl,val,color in [("Total Debe",f"${td:.2f}","#34d399"),
                               ("Total Haber",f"${th:.2f}","#f87171"),
                               ("Saldo Final",f"${saldo:.2f}",COLORS["accent"])]:
            c=ctk.CTkFrame(row,fg_color=COLORS["bg_dark"],corner_radius=8)
            c.pack(side="left",padx=5,ipadx=20,ipady=8)
            ctk.CTkLabel(c,text=lbl,font=ctk.CTkFont(size=10),text_color=COLORS["text_muted"]).pack()
            ctk.CTkLabel(c,text=val,font=ctk.CTkFont(size=16,weight="bold"),text_color=color).pack()

    # ── PLAN DE CUENTAS ──────────────────────────────────────
    def _build_plan(self, parent):
        hdr=ctk.CTkFrame(parent,fg_color="transparent")
        hdr.pack(fill="x",padx=10,pady=(10,6))
        sf,_=search_bar(parent,self._search_plan); sf.pack(fill="x",padx=10,pady=(0,8))

        cols=["Código","Descripción","Signo","Tipo","Estado","Nivel"]
        widths={"Código":110,"Descripción":320,"Signo":60,"Tipo":60,"Estado":60,"Nivel":55}
        tf,self.tree_plan=styled_treeview(parent,cols,widths,height=16)
        tf.pack(fill="both",expand=True,padx=10,pady=(0,10))
        self._load_plan()

    def _load_plan(self,filtro=""):
        for i in self.tree_plan.get_children(): self.tree_plan.delete(i)
        conn=get_connection()
        rows=conn.execute("""SELECT codigo,descripcion,signo,tipo,tipo_estado,nivel
                              FROM plan_cuentas WHERE descripcion LIKE ? OR codigo LIKE ?
                              ORDER BY codigo""",(f"%{filtro}%",)*2).fetchall()
        conn.close()
        tipo_est={1:"Situación",2:"Resultados",3:"Efectivo",5:"Patrimonio"}
        for r in rows:
            indent="  "*max(0,r[5]-1)
            self.tree_plan.insert("","end",values=(r[0],indent+r[1],r[2],r[3],
                                                   tipo_est.get(r[4],"—"),r[5]))

    def _search_plan(self,txt): self._load_plan(txt)
