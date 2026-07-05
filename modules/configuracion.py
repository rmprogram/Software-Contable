import customtkinter as ctk
from tkinter import messagebox, filedialog
import os, sys, shutil
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import get_connection, get_config, set_config, DB_PATH
from modules.widgets import *

class ConfiguracionFrame(ctk.CTkFrame):
    def __init__(self, parent, usuario_actual):
        super().__init__(parent, fg_color="transparent")
        self.usuario_actual = usuario_actual
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="⚙️  Configuración del Sistema",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", pady=(0,16))

        self.tab = ctk.CTkTabview(self, fg_color=COLORS["bg_card"],
                                   segmented_button_fg_color=COLORS["bg_dark"],
                                   segmented_button_selected_color=COLORS["primary"])
        self.tab.pack(fill="both", expand=True)
        self.tab.add("🏢  Empresa")
        self.tab.add("💰  Impuestos")
        self.tab.add("💾  Respaldo")

        self._build_empresa(self.tab.tab("🏢  Empresa"))
        self._build_impuestos(self.tab.tab("💰  Impuestos"))
        self._build_backup(self.tab.tab("💾  Respaldo"))

    # ── Empresa ──────────────────────────────────────────────
    def _build_empresa(self, parent):
        form = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=10)
        form.pack(padx=20, pady=20, fill="x")
        form.grid_columnconfigure((0,1), weight=1)

        campos = [
            ("empresa_nombre",    "Nombre / Razón Social *", 0, 0),
            ("empresa_ruc",       "RUC *",                   0, 1),
            ("empresa_direccion", "Dirección",               1, 0),
            ("empresa_ciudad",    "Ciudad",                  1, 1),
            ("empresa_telefono",  "Teléfono",                2, 0),
            ("empresa_email",     "Email",                   2, 1),
        ]
        self._emp_entries = {}
        for clave, label, row, col in campos:
            ctk.CTkLabel(form, text=label,
                         font=ctk.CTkFont(size=12, weight="bold"),
                         text_color=COLORS["text_secondary"]).grid(
                             row=row*2, column=col, sticky="w", padx=12, pady=(10,2))
            e = ctk.CTkEntry(form, height=36, corner_radius=6,
                             fg_color=COLORS["bg_input"], border_color=COLORS["border"])
            e.insert(0, get_config(clave))
            e.grid(row=row*2+1, column=col, sticky="ew", padx=12, pady=(0,4))
            self._emp_entries[clave] = e

        # IVA
        ctk.CTkLabel(form, text="IVA % por defecto",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(
                         row=6, column=0, sticky="w", padx=12, pady=(10,2))
        self._iva_entry = ctk.CTkEntry(form, height=36, corner_radius=6,
                                       fg_color=COLORS["bg_input"], border_color=COLORS["border"])
        self._iva_entry.insert(0, get_config("iva_porcentaje", "15"))
        self._iva_entry.grid(row=7, column=0, sticky="ew", padx=12, pady=(0,4))

        ctk.CTkLabel(form, text="Alerta stock mínimo (unidades)",
                     font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(
                         row=6, column=1, sticky="w", padx=12, pady=(10,2))
        self._stock_entry = ctk.CTkEntry(form, height=36, corner_radius=6,
                                          fg_color=COLORS["bg_input"], border_color=COLORS["border"])
        self._stock_entry.insert(0, get_config("stock_alerta", "5"))
        self._stock_entry.grid(row=7, column=1, sticky="ew", padx=12, pady=(0,4))

        ctk.CTkButton(form, text="💾  Guardar Configuración",
                      command=self._guardar_empresa,
                      height=40, fg_color=COLORS["primary"],
                      hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13, weight="bold")).grid(
                          row=8, column=0, columnspan=2, padx=12, pady=16, sticky="ew")

    def _guardar_empresa(self):
        for clave, entry in self._emp_entries.items():
            set_config(clave, entry.get().strip())
        set_config("iva_porcentaje", self._iva_entry.get().strip())
        set_config("stock_alerta",   self._stock_entry.get().strip())
        messagebox.showinfo("Éxito", "Configuración guardada correctamente.")

    # ── Impuestos ─────────────────────────────────────────────
    def _build_impuestos(self, parent):
        hdr = ctk.CTkFrame(parent, fg_color="transparent")
        hdr.pack(fill="x", padx=15, pady=(15,8))
        ctk.CTkLabel(hdr, text="Tasas de Impuestos",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        action_button(hdr, "Nuevo", self._nuevo_impuesto, "primary", icon="➕", width=100).pack(side="right")

        cols = ["ID","Nombre","Porcentaje %","Tipo","Estado"]
        widths = {"ID":50,"Nombre":200,"Porcentaje %":120,"Tipo":100,"Estado":80}
        tf, self.tree_imp = styled_treeview(parent, cols, widths, height=10)
        tf.pack(fill="both", expand=True, padx=15, pady=(0,10))
        self.tree_imp.bind("<<TreeviewSelect>>", lambda e: setattr(self,'_imp_sel',
            int(self.tree_imp.selection()[0]) if self.tree_imp.selection() else None))
        self._imp_sel = None

        bf = ctk.CTkFrame(parent, fg_color="transparent")
        bf.pack(pady=5)
        action_button(bf,"Editar",self._editar_impuesto,"primary",icon="✏️").pack(side="left",padx=4)
        action_button(bf,"Activar/Desactivar",self._toggle_impuesto,"warning",icon="🔄",width=160).pack(side="left",padx=4)
        self._load_impuestos()

    def _load_impuestos(self):
        for i in self.tree_imp.get_children(): self.tree_imp.delete(i)
        conn = get_connection()
        for r in conn.execute("SELECT id,nombre,porcentaje,tipo,activo FROM impuestos ORDER BY tipo,porcentaje"):
            self.tree_imp.insert("","end",iid=r[0],values=(r[0],r[1],f"{r[2]:.1f}%",r[3],"✅" if r[4] else "❌"))
        conn.close()

    def _nuevo_impuesto(self): self._form_impuesto()
    def _editar_impuesto(self):
        if not self._imp_sel: return messagebox.showwarning("Aviso","Seleccione un impuesto.")
        conn=get_connection(); r=dict(conn.execute("SELECT * FROM impuestos WHERE id=?",(self._imp_sel,)).fetchone()); conn.close()
        self._form_impuesto(r)

    def _form_impuesto(self, data=None):
        win = ctk.CTkToplevel(self); win.title("Impuesto"); win.geometry("360x300")
        win.grab_set(); win.configure(fg_color=COLORS["bg_dark"]); win.resizable(False,False)
        ctk.CTkLabel(win,text="💰  Impuesto",font=ctk.CTkFont(size=15,weight="bold"),
                     text_color=COLORS["accent"]).pack(pady=15)
        form=ctk.CTkFrame(win,fg_color=COLORS["bg_card"],corner_radius=10); form.pack(padx=20,fill="x")
        e_nom=form_field(form,"Nombre *",0,placeholder="Ej: IVA 15%")
        e_pct=form_field(form,"Porcentaje *",1,placeholder="15")
        ctk.CTkLabel(form,text="Tipo",font=ctk.CTkFont(size=12,weight="bold"),
                     text_color=COLORS["text_secondary"]).grid(row=4,column=0,sticky="w",padx=8,pady=(8,2))
        tipo_var=ctk.StringVar(value=data["tipo"] if data else "IVA")
        ctk.CTkOptionMenu(form,variable=tipo_var,values=["IVA","ICE","IRBPNR","Otro"],
                          width=220,height=34,fg_color=COLORS["bg_input"]).grid(row=5,column=0,sticky="ew",padx=8)
        if data: e_nom.insert(0,data["nombre"]); e_pct.insert(0,str(data["porcentaje"]))
        def guardar():
            try: pct=float(e_pct.get())
            except: return messagebox.showwarning("Error","Porcentaje inválido.",parent=win)
            conn=get_connection()
            if data: conn.execute("UPDATE impuestos SET nombre=?,porcentaje=?,tipo=? WHERE id=?",
                                  (e_nom.get(),pct,tipo_var.get(),data["id"]))
            else: conn.execute("INSERT INTO impuestos (nombre,porcentaje,tipo) VALUES (?,?,?)",
                               (e_nom.get(),pct,tipo_var.get()))
            conn.commit(); conn.close(); win.destroy(); self._load_impuestos()
        ctk.CTkButton(win,text="💾  Guardar",command=guardar,height=38,
                      fg_color=COLORS["primary"],hover_color=COLORS["primary_hover"],
                      font=ctk.CTkFont(size=13,weight="bold")).pack(pady=15,padx=20,fill="x")

    def _toggle_impuesto(self):
        if not self._imp_sel: return messagebox.showwarning("Aviso","Seleccione un impuesto.")
        conn=get_connection()
        conn.execute("UPDATE impuestos SET activo=CASE WHEN activo=1 THEN 0 ELSE 1 END WHERE id=?",(self._imp_sel,))
        conn.commit(); conn.close(); self._load_impuestos()

    # ── Respaldo ──────────────────────────────────────────────
    def _build_backup(self, parent):
        frame=ctk.CTkFrame(parent,fg_color="transparent"); frame.pack(fill="both",expand=True,padx=20,pady=20)

        info=ctk.CTkFrame(frame,fg_color=COLORS["bg_card"],corner_radius=12); info.pack(fill="x",pady=(0,16))
        ctk.CTkLabel(info,text="💾  Respaldo y Restauración",
                     font=ctk.CTkFont(size=14,weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w",padx=20,pady=(16,4))
        ctk.CTkLabel(info,text=f"Base de datos: {DB_PATH}",
                     font=ctk.CTkFont(size=11),text_color=COLORS["text_muted"]).pack(anchor="w",padx=20,pady=(0,16))

        btns=ctk.CTkFrame(frame,fg_color=COLORS["bg_card"],corner_radius=12); btns.pack(fill="x",pady=(0,16))
        for text,cmd,color,desc in [
            ("📤  Crear Respaldo Ahora", self._backup_now, "success",
             "Guarda una copia de la base de datos con fecha y hora"),
            ("📥  Restaurar Respaldo",   self._restore,    "warning",
             "Reemplaza la base de datos con un respaldo anterior"),
            ("📂  Abrir Carpeta Respaldos", self._open_folder, "primary",
             "Abre la carpeta donde se guardan los respaldos"),
        ]:
            row=ctk.CTkFrame(btns,fg_color="transparent"); row.pack(fill="x",padx=20,pady=8)
            ctk.CTkLabel(row,text=desc,font=ctk.CTkFont(size=11),
                         text_color=COLORS["text_muted"],anchor="w").pack(side="right",padx=10)
            action_button(row,text,cmd,color,width=200).pack(side="left")

        # Log de respaldos
        log_frame=ctk.CTkFrame(frame,fg_color=COLORS["bg_card"],corner_radius=12); log_frame.pack(fill="both",expand=True)
        ctk.CTkLabel(log_frame,text="📋  Respaldos disponibles",
                     font=ctk.CTkFont(size=13,weight="bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w",padx=16,pady=(12,6))
        cols=["Archivo","Tamaño","Fecha"]; widths={"Archivo":320,"Tamaño":100,"Fecha":160}
        tf,self.tree_bk=styled_treeview(log_frame,cols,widths,height=8)
        tf.pack(fill="both",expand=True,padx=10,pady=(0,10))
        self._load_backups()

    def _backup_dir(self):
        from db.database import BACKUP_DIR
        return BACKUP_DIR

    def _backup_now(self):
        ts=datetime.now().strftime("%Y%m%d_%H%M%S")
        dest=os.path.join(self._backup_dir(),f"siscontab_{ts}.db")
        shutil.copy2(DB_PATH,dest)
        messagebox.showinfo("Respaldo creado",f"Respaldo guardado:\n{dest}")
        self._load_backups()

    def _restore(self):
        f=filedialog.askopenfilename(title="Seleccionar respaldo",
            filetypes=[("Base de datos","*.db"),("Todos","*.*")],
            initialdir=self._backup_dir())
        if not f: return
        if confirm_dialog("Restaurar","¿Restaurar este respaldo? Se perderán los datos actuales."):
            shutil.copy2(f,DB_PATH)
            messagebox.showinfo("Éxito","Respaldo restaurado. Reinicie la aplicación.")

    def _open_folder(self):
        d=self._backup_dir()
        if sys.platform=="win32": os.startfile(d)
        else: os.system(f'xdg-open "{d}"')

    def _load_backups(self):
        for i in self.tree_bk.get_children(): self.tree_bk.delete(i)
        bd=self._backup_dir()
        files=sorted([f for f in os.listdir(bd) if f.endswith(".db")],reverse=True)
        for f in files:
            fp=os.path.join(bd,f); sz=os.path.getsize(fp)
            mt=datetime.fromtimestamp(os.path.getmtime(fp)).strftime("%Y-%m-%d %H:%M")
            self.tree_bk.insert("","end",values=(f,f"{sz/1024:.1f} KB",mt))


