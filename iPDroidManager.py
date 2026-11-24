import json
import os
import sqlite3
import threading
import tkinter as tk
from tkinter import messagebox, ttk, filedialog
import customtkinter as ctk
import win32print
import qrcode
from PIL import Image, ImageTk
from datetime import datetime
import urllib.request
import webbrowser

from database import inicializar_bd, DB_FILE, guardar_ticket_bd, registrar_venta_bd
from printer import limpiar_acentos, imprimir_ticket_termico
from server import iniciar_servidor, registrar_config_callback, obtener_ip_local

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("green")

CONFIG_FILE = "config_ipdroid.json"
DEFAULT_CONFIG = {
    "nombre_taller": "iP&Droid",
    "subtitulo": "SERVICIO TECNICO Y ACCESORIOS",
    "direccion": "COL. JESUS MARIA",
    "telefono_taller": "44-64-00-83-83",
    "logo_path": "",
    "imprimir_grafico": False,  # Por defecto desactivado para evitar símbolos raros en impresoras genéricas
    "impresora": "",
    "modelo_impresora": "POS-58 (Genérica 58mm)",
    "abrir_caja": True,
    "politica_texto": "Plazo maximo de retiro: 3 meses.\nPasado este tiempo el equipo se\ndispondra para piezas/desarme.",
    "window_geometry": "900x680"
}

VERSION_ACTUAL = "1.0"

def cargar_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return {**DEFAULT_CONFIG, **json.load(f)}
        except:
            pass
    return DEFAULT_CONFIG.copy()

def guardar_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4, ensure_ascii=False)

class AppiPDroid(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("iP&Droid Service Manager - Taller Principal")
        
        self.cfg = cargar_config()
        registrar_config_callback(lambda: self.cfg)

        geometry_inicial = self.cfg.get("window_geometry", "900x680")
        self.geometry(geometry_inicial)
        self.minsize(850, 620)

        inicializar_bd()
        t = threading.Thread(target=iniciar_servidor, daemon=True)
        t.start()

        self.crear_pestanas()
        self.after(2000, self.verificar_actualizaciones)
        self.protocol("WM_DELETE_WINDOW", self.al_cerrar)

    def crear_pestanas(self):
        self.tabview = ctk.CTkTabview(self)
        self.tabview.pack(padx=15, pady=15, fill="both", expand=True)

        self.tab_home = self.tabview.add("💻 Mostrador / QR")
        self.tab_manual = self.tabview.add("✍️ Registro PC")
        self.tab_ventas = self.tabview.add("⚡ Venta Rápida")
        self.tab_preview = self.tabview.add("👁️ Vista Previa en Vivo")
        self.tab_equipos = self.tabview.add("📂 Historial Equipos")
        self.tab_ventas_hist = self.tabview.add("📊 Historial Ventas")
        self.tab_settings = self.tabview.add("⚙️ Ajustes")

        self.setup_tab_home()
        self.setup_tab_manual()
        self.setup_tab_ventas()
        self.setup_tab_preview()
        self.setup_tab_equipos()
        self.setup_tab_ventas_hist()
        self.setup_tab_settings()

    def verificar_actualizaciones(self):
        url_version_remota = "https://raw.githubusercontent.com/tu-usuario/tu-repo/main/version.json"
        try:
            req = urllib.request.Request(url_version_remota, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=3) as response:
                data = json.loads(response.read().decode('utf-8'))
                version_remota = data.get("version")
                changelog = data.get("changelog", "Mejoras generales del sistema.")
                url_descarga = data.get("url_exe")
                
                if version_remota and version_remota != VERSION_ACTUAL:
                    actualizar = messagebox.askyesno(
                        "Actualización Disponible",
                        f"¡Hay una nueva versión de iP&Droid Manager ({version_remota})!\n\n"
                        f"Novedades:\n{changelog}\n\n"
                        "¿Deseas descargarla e instalarla ahora?"
                    )
                    if actualizar:
                        webbrowser.open(url_descarga)
        except Exception:
            pass

    def setup_tab_home(self):
        ip = obtener_ip_local()
        url = f"http://{ip}:5000"

        ctk.CTkLabel(self.tab_home, text="Escanea para registrar equipos desde el celular en mostrador", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        ctk.CTkLabel(self.tab_home, text=url, font=ctk.CTkFont(size=14, underline=True), text_color="#00e676").pack(pady=2)

        qr = qrcode.QRCode(box_size=5, border=2)
        qr.add_data(url)
        qr.make(fit=True)
        img_qr = qr.make_image(fill_color="black", back_color="white")
        img_qr.save("temp_qr.png")

        self.qr_img_tk = ImageTk.PhotoImage(Image.open("temp_qr.png"))
        ctk.CTkLabel(self.tab_home, image=self.qr_img_tk, text="").pack(pady=10)
        ctk.CTkLabel(self.tab_home, text="Los tickets generados incluirán dirección, teléfono, anticipo y política de 3 meses.", text_color="gray").pack(pady=5)

    def setup_tab_manual(self):
        ctk.CTkLabel(self.tab_manual, text="Nuevo Registro de Equipo con Control Financiero", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)
        
        form_frame = ctk.CTkScrollableFrame(self.tab_manual, fg_color="transparent")
        form_frame.pack(padx=10, pady=5, fill="both", expand=True)

        self.entries = {}
        campos = [
            ("Cliente / Dueño:", "cliente", "entry"), 
            ("Teléfono:", "telefono", "entry"), 
            ("Tipo de Equipo:", "tipo", "combo"), 
            ("Modelo:", "modelo", "entry"), 
            ("Contraseña / PIN:", "clave", "entry"), 
            ("Falla reportada:", "falla", "textbox"),
            ("Costo Total ($):", "costo", "entry"),
            ("Anticipo ($):", "anticipo", "entry")
        ]

        for label_text, key, tipo_w in campos:
            f = ctk.CTkFrame(form_frame, fg_color="transparent")
            f.pack(fill="x", padx=10, pady=5)
            ctk.CTkLabel(f, text=label_text, width=160, anchor="w").pack(side="left")
            
            if tipo_w == "textbox":
                ent = ctk.CTkTextbox(f, height=50, width=350)
            elif tipo_w == "combo":
                ent = ctk.CTkComboBox(f, values=["CELULAR", "CONSOLA", "LAPTOP / PC", "TABLET / IPAD", "OTRO"], width=350)
                ent.set("CELULAR")
            else:
                ent = ctk.CTkEntry(f, width=350)
                if key in ["costo", "anticipo"]:
                    ent.insert(0, "0.00")
            ent.pack(side="right")
            self.entries[key] = ent

        ctk.CTkButton(self.tab_manual, text="REGISTRAR E IMPRIMIR TICKET", fg_color="#00e676", text_color="black", font=ctk.CTkFont(weight="bold"), height=40, command=self.enviar_registro_manual).pack(pady=15)

    def enviar_registro_manual(self):
        try:
            costo = float(self.entries["costo"].get().strip() or 0)
            anticipo = float(self.entries["anticipo"].get().strip() or 0)
        except ValueError:
            messagebox.showerror("Error", "El costo y el anticipo deben ser valores numéricos válidos.")
            return

        restante = costo - anticipo

        datos = {
            "cliente": limpiar_acentos(self.entries["cliente"].get().strip()),
            "telefono": limpiar_acentos(self.entries["telefono"].get().strip()),
            "tipo": limpiar_acentos(self.entries["tipo"].get() if isinstance(self.entries["tipo"], ctk.CTkComboBox) else self.entries["tipo"].get().strip()),
            "modelo": limpiar_acentos(self.entries["modelo"].get().strip()),
            "clave": limpiar_acentos(self.entries["clave"].get().strip()),
            "falla": limpiar_acentos(self.entries["falla"].get("1.0", "end-1c").strip()),
            "costo": costo,
            "anticipo": anticipo,
            "restante": restante
        }
        if not datos["cliente"] or not datos["modelo"]:
            messagebox.showerror("Error", "Rellena al menos el Cliente y el Modelo.")
            return
        try:
            ticket_id, fecha_actual = guardar_ticket_bd(datos)
            datos['fecha'] = fecha_actual

            ip = obtener_ip_local()
            enlace_qr = f"http://{ip}:5000/estado/{ticket_id}"

            imprimir_ticket_termico(datos, ticket_id, self.cfg, enlace_qr)
            messagebox.showinfo("Éxito", f"¡Orden #{ticket_id} registrada e impresa!\nRestante a cobrar: ${restante:.2f}")
            self.cargar_datos_equipos()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def setup_tab_ventas(self):
        ctk.CTkLabel(self.tab_ventas, text="⚡ Módulo de Venta Rápida (Accesorios / Extras)", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=15)

        f_v = ctk.CTkFrame(self.tab_ventas, fg_color="transparent")
        f_v.pack(padx=20, pady=10, fill="x")

        f1 = ctk.CTkFrame(f_v, fg_color="transparent")
        f1.pack(fill="x", padx=10, pady=8)
        ctk.CTkLabel(f1, text="Descripción del Producto:", width=180, anchor="w").pack(side="left")
        self.ent_prod = ctk.CTkEntry(f1, width=320, placeholder_text="Ej. Cargador Tipo C / Mica / Ficha Pelotas")
        self.ent_prod.pack(side="right")

        f2 = ctk.CTkFrame(f_v, fg_color="transparent")
        f2.pack(fill="x", padx=10, pady=8)
        ctk.CTkLabel(f2, text="Monto ($ MXN):", width=180, anchor="w").pack(side="left")
        self.ent_monto = ctk.CTkEntry(f2, width=320, placeholder_text="Ej. 150.00")
        self.ent_monto.pack(side="right")

        ctk.CTkButton(self.tab_ventas, text="REGISTRAR VENTA RÁPIDA", fg_color="#00e676", text_color="black", font=ctk.CTkFont(weight="bold"), height=40, command=self.registrar_venta_rapida).pack(pady=20)

    def registrar_venta_rapida(self):
        prod = limpiar_acentos(self.ent_prod.get().strip())
        monto_str = self.ent_monto.get().strip()

        if not prod or not monto_str:
            messagebox.showerror("Error", "Ingresa el producto y el monto.")
            return
        try:
            monto = float(monto_str)
        except ValueError:
            messagebox.showerror("Error", "El monto debe ser un número válido.")
            return

        registrar_venta_bd(prod, monto)
        messagebox.showinfo("Venta Registrada", f"Se registró con éxito la venta de: {prod} por ${monto:.2f}")
        self.ent_prod.delete(0, 'end')
        self.ent_monto.delete(0, 'end')
        self.cargar_datos_ventas()

    def setup_tab_preview(self):
        ctk.CTkLabel(self.tab_preview, text="👁️ Vista Previa en Vivo y Customización del Ticket", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=5)
        
        preview_container = ctk.CTkFrame(self.tab_preview, fg_color="transparent")
        preview_container.pack(padx=10, pady=5, fill="both", expand=True)

        controls_frame = ctk.CTkScrollableFrame(preview_container, width=380, fg_color="#181818")
        controls_frame.pack(side="left", fill="both", padx=5, pady=5)

        ctk.CTkLabel(controls_frame, text="Personalizar datos en vivo:", font=ctk.CTkFont(weight="bold"), text_color="#00e676").pack(anchor="w", padx=10, pady=10)

        ctk.CTkLabel(controls_frame, text="Nombre del Taller:", anchor="w").pack(anchor="w", padx=10)
        self.prev_ent_taller = ctk.CTkEntry(controls_frame, width=330)
        self.prev_ent_taller.pack(padx=10, pady=5)
        self.prev_ent_taller.insert(0, self.cfg.get("nombre_taller", ""))
        self.prev_ent_taller.bind("<KeyRelease>", lambda e: self.actualizar_vista_previa())

        ctk.CTkLabel(controls_frame, text="Subtítulo / Eslogan:", anchor="w").pack(anchor="w", padx=10)
        self.prev_ent_sub = ctk.CTkEntry(controls_frame, width=330)
        self.prev_ent_sub.pack(padx=10, pady=5)
        self.prev_ent_sub.insert(0, self.cfg.get("subtitulo", ""))
        self.prev_ent_sub.bind("<KeyRelease>", lambda e: self.actualizar_vista_previa())

        ctk.CTkLabel(controls_frame, text="Dirección / Colonia:", anchor="w").pack(anchor="w", padx=10)
        self.prev_ent_dir = ctk.CTkEntry(controls_frame, width=330)
        self.prev_ent_dir.pack(padx=10, pady=5)
        self.prev_ent_dir.insert(0, self.cfg.get("direccion", ""))
        self.prev_ent_dir.bind("<KeyRelease>", lambda e: self.actualizar_vista_previa())

        ctk.CTkLabel(controls_frame, text="Teléfono del Taller:", anchor="w").pack(anchor="w", padx=10)
        self.prev_ent_tel = ctk.CTkEntry(controls_frame, width=330)
        self.prev_ent_tel.pack(padx=10, pady=5)
        self.prev_ent_tel.insert(0, self.cfg.get("telefono_taller", ""))
        self.prev_ent_tel.bind("<KeyRelease>", lambda e: self.actualizar_vista_previa())

        ctk.CTkLabel(controls_frame, text="Política / Aviso Importante (3 meses):", anchor="w").pack(anchor="w", padx=10)
        self.prev_txt_politica = ctk.CTkTextbox(controls_frame, width=330, height=70)
        self.prev_txt_politica.pack(padx=10, pady=5)
        self.prev_txt_politica.insert("0.0", self.cfg.get("politica_texto", ""))
        self.prev_txt_politica.bind("<KeyRelease>", lambda e: self.actualizar_vista_previa())

        ctk.CTkButton(controls_frame, text="Sincronizar y Guardar Cambios", fg_color="#00e676", text_color="black", font=ctk.CTkFont(weight="bold"), command=self.sincronizar_preview_ajustes).pack(pady=15)

        preview_frame = ctk.CTkFrame(preview_container, fg_color="#121212", border_color="#00e676", border_width=1)
        preview_frame.pack(side="right", fill="both", expand=True, padx=5, pady=5)

        self.txt_preview = ctk.CTkTextbox(preview_frame, font=("Courier New", 11), text_color="#00e676", fg_color="#121212")
        self.txt_preview.pack(padx=10, pady=10, fill="both", expand=True)

        self.actualizar_vista_previa()

    def actualizar_vista_previa(self):
        taller = self.prev_ent_taller.get() or "iP&Droid"
        sub = self.prev_ent_sub.get() or "SERVICIO TECNICO"
        dir_taller = self.prev_ent_dir.get() or "COL. JESUS MARIA"
        tel_taller = self.prev_ent_tel.get() or "44-64-00-83-83"
        politica = self.prev_txt_politica.get("0.0", "end-1c") or "Plazo maximo de retiro: 3 meses."
        ip = obtener_ip_local()

        ejemplo_ticket = f"""========================================
             {taller}
        {sub}
        {dir_taller}
        {tel_taller}
       ORDEN #001 - 24/11/2026 02:24 PM
----------------------------------------
EQUIPO: CELULAR
Samsung S20 Plus
----------------------------------------
CLIENTE: Jonathan
----------------------------------------
FALLA:
Display $1200 Bateria $500
----------------------------------------
COSTO TOTAL: $1700.00
ANTICIPO:    $900.00
RESTANTE:    $800.00
----------------------------------------
IMPORTANTE:
{politica}
----------------------------------------
Escanea para ver estado:
[Codigo QR de Seguimiento Real]
http://{ip}:5000/estado/1
========================================
"""
        self.txt_preview.configure(state="normal")
        self.txt_preview.delete("0.0", "end")
        self.txt_preview.insert("0.0", ejemplo_ticket)
        self.txt_preview.configure(state="disabled")

    def sincronizar_preview_ajustes(self):
        self.cfg["nombre_taller"] = self.prev_ent_taller.get().strip()
        self.cfg["subtitulo"] = self.prev_ent_sub.get().strip()
        self.cfg["direccion"] = self.prev_ent_dir.get().strip()
        self.cfg["telefono_taller"] = self.prev_ent_tel.get().strip()
        self.cfg["politica_texto"] = self.prev_txt_politica.get("0.0", "end-1c").strip()
        guardar_config(self.cfg)
        
        if hasattr(self, 'ent_taller'):
            self.ent_taller.delete(0, 'end')
            self.ent_taller.insert(0, self.cfg["nombre_taller"])
        if hasattr(self, 'ent_sub'):
            self.ent_sub.delete(0, 'end')
            self.ent_sub.insert(0, self.cfg["subtitulo"])
        if hasattr(self, 'ent_dir'):
            self.ent_dir.delete(0, 'end')
            self.ent_dir.insert(0, self.cfg["direccion"])
        if hasattr(self, 'ent_tel_taller'):
            self.ent_tel_taller.delete(0, 'end')
            self.ent_tel_taller.insert(0, self.cfg["telefono_taller"])
            
        self.actualizar_vista_previa()
        messagebox.showinfo("Sincronizado", "¡Ajustes y datos del taller actualizados en vivo!")

    def setup_tab_equipos(self):
        ctk.CTkLabel(self.tab_equipos, text="📂 Historial de Equipos (Taller de Reparación)", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=5)

        search_frame = ctk.CTkFrame(self.tab_equipos, fg_color="transparent")
        search_frame.pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(search_frame, text="Buscar:").pack(side="left", padx=5)
        self.ent_buscar_eq = ctk.CTkEntry(search_frame, placeholder_text="Cliente, modelo, teléfono...", width=260)
        self.ent_buscar_eq.pack(side="left", padx=5)

        ctk.CTkButton(search_frame, text="Filtrar", width=80, command=self.cargar_datos_equipos).pack(side="left", padx=5)
        ctk.CTkButton(search_frame, text="Ver Todos", width=80, fg_color="#333", command=lambda: [self.ent_buscar_eq.delete(0, 'end'), self.cargar_datos_equipos()]).pack(side="left", padx=5)

        status_frame = ctk.CTkFrame(self.tab_equipos, fg_color="transparent")
        status_frame.pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(status_frame, text="Cambiar estado a:", text_color="#00e676").pack(side="left", padx=5)
        estados_posibles = [
            "Recibido / En Diagnostico",
            "En Espera de Refacción / Aprobación",
            "En Reparación Activa",
            "¡Listo para Entregar!",
            "Entregado al Cliente",
            "Ingresado por Garantía"
        ]
        self.combo_estado = ctk.CTkComboBox(status_frame, values=estados_posibles, width=200)
        self.combo_estado.pack(side="left", padx=5)
        ctk.CTkButton(status_frame, text="Actualizar Estado", width=120, fg_color="#00e676", text_color="black", font=ctk.CTkFont(weight="bold"), command=self.actualizar_estado_equipo).pack(side="left", padx=5)
        ctk.CTkButton(status_frame, text="🖨️ Reimprimir", width=100, fg_color="#ff9100", text_color="black", font=ctk.CTkFont(weight="bold"), command=self.reimprimir_ticket_seleccionado).pack(side="left", padx=5)

        table_frame = ctk.CTkFrame(self.tab_equipos)
        table_frame.pack(padx=10, pady=5, fill="both", expand=True)

        columns = ("ID", "Fecha", "Cliente", "Modelo", "Costo", "Anticipo", "Restante", "Estado")
        self.tree_eq = ttk.Treeview(table_frame, columns=columns, show="headings", height=12)

        for col in columns:
            self.tree_eq.heading(col, text=col)
            self.tree_eq.column(col, width=50 if col == "ID" else 110)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_eq.yview)
        self.tree_eq.configure(yscrollcommand=scrollbar.set)

        self.tree_eq.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.cargar_datos_equipos()

    def cargar_datos_equipos(self):
        for row in self.tree_eq.get_children():
            self.tree_eq.delete(row)

        query_text = self.ent_buscar_eq.get().strip()
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        if query_text:
            cursor.execute('''
                SELECT id, fecha, cliente, modelo, costo, anticipo, restante, estado FROM tickets
                WHERE cliente LIKE ? OR modelo LIKE ? OR telefono LIKE ?
                ORDER BY id DESC
            ''', (f'%{query_text}%', f'%{query_text}%', f'%{query_text}%'))
        else:
            cursor.execute('SELECT id, fecha, cliente, modelo, costo, anticipo, restante, estado FROM tickets ORDER BY id DESC')

        rows = cursor.fetchall()
        conn.close()

        for row in rows:
            row_fmt = list(row)
            row_fmt[4] = f"${row_fmt[4]:.2f}"
            row_fmt[5] = f"${row_fmt[5]:.2f}"
            row_fmt[6] = f"${row_fmt[6]:.2f}"
            self.tree_eq.insert("", "end", values=row_fmt)

    def actualizar_estado_equipo(self):
        selected_item = self.tree_eq.selection()
        if not selected_item:
            messagebox.showwarning("Aviso", "Selecciona un equipo de la tabla para cambiar su estado.")
            return

        item_data = self.tree_eq.item(selected_item)['values']
        ticket_id = item_data[0]
        nuevo_estado = self.combo_estado.get()

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("UPDATE tickets SET estado = ? WHERE id = ?", (nuevo_estado, ticket_id))
        conn.commit()
        conn.close()

        messagebox.showinfo("Actualizado", f"El equipo #{ticket_id} ahora está: {nuevo_estado}")
        self.cargar_datos_equipos()

    def reimprimir_ticket_seleccionado(self):
        selected_item = self.tree_eq.selection()
        if not selected_item:
            messagebox.showwarning("Aviso", "Selecciona una orden de la tabla para reimprimir.")
            return

        item_data = self.tree_eq.item(selected_item)['values']
        ticket_id = item_data[0]

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT fecha, cliente, telefono, tipo, modelo, clave, falla, costo, anticipo, restante FROM tickets WHERE id = ?", (ticket_id,))
        res = cursor.fetchone()
        conn.close()

        if res:
            datos = {
                "fecha": res[0],
                "cliente": res[1],
                "telefono": res[2],
                "tipo": res[3],
                "modelo": res[4],
                "clave": res[5],
                "falla": res[6],
                "costo": res[7],
                "anticipo": res[8],
                "restante": res[9]
            }
            try:
                ip = obtener_ip_local()
                enlace_qr = f"http://{ip}:5000/estado/{ticket_id}"
                imprimir_ticket_termico(datos, ticket_id, self.cfg, enlace_qr)
                messagebox.showinfo("Copia Impresa", f"¡Copia de la Orden #{ticket_id} impresa correctamente!")
            except Exception as e:
                messagebox.showerror("Error de Impresión", str(e))

    def setup_tab_ventas_hist(self):
        ctk.CTkLabel(self.tab_ventas_hist, text="📊 Historial de Ventas Rápidas (Accesorios / Extras)", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=5)

        table_frame = ctk.CTkFrame(self.tab_ventas_hist)
        table_frame.pack(padx=10, pady=10, fill="both", expand=True)

        columns = ("ID", "Fecha", "Producto / Descripción", "Monto")
        self.tree_ventas = ttk.Treeview(table_frame, columns=columns, show="headings", height=14)

        for col in columns:
            self.tree_ventas.heading(col, text=col)
            self.tree_ventas.column(col, width=70 if col == "ID" else (150 if col != "Producto / Descripción" else 300))

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_ventas.yview)
        self.tree_ventas.configure(yscrollcommand=scrollbar.set)

        self.tree_ventas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        btn_refresh = ctk.CTkButton(self.tab_ventas_hist, text="🔄 Actualizar Historial de Ventas", fg_color="#00e676", text_color="black", command=self.cargar_datos_ventas)
        btn_refresh.pack(pady=10)

        self.cargar_datos_ventas()

    def cargar_datos_ventas(self):
        for row in self.tree_ventas.get_children():
            self.tree_ventas.delete(row)

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT id, fecha, producto, monto FROM ventas ORDER BY id DESC")
        rows = cursor.fetchall()
        conn.close()

        for row in rows:
            row_fmt = list(row)
            row_fmt[3] = f"${row_fmt[3]:.2f}"
            self.tree_ventas.insert("", "end", values=row_fmt)

    def setup_tab_settings(self):
        settings_frame = ctk.CTkScrollableFrame(self.tabview.tab("⚙️ Ajustes"), width=890, height=560)
        settings_frame.pack(padx=10, pady=10, fill="both", expand=True)

        lbl_sec1 = ctk.CTkLabel(settings_frame, text="General - Datos del Taller y Logotipo", font=ctk.CTkFont(size=14, weight="bold"), text_color="#00e676")
        lbl_sec1.pack(anchor="w", padx=10, pady=(10, 5))

        f1 = ctk.CTkFrame(settings_frame, fg_color="#1a1a1a")
        f1.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f1, text="Nombre del Negocio:", width=180, anchor="w").pack(side="left", padx=10, pady=10)
        self.ent_taller = ctk.CTkEntry(f1, width=300)
        self.ent_taller.pack(side="right", padx=10, pady=10)
        self.ent_taller.insert(0, self.cfg.get("nombre_taller", ""))

        f2 = ctk.CTkFrame(settings_frame, fg_color="#1a1a1a")
        f2.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f2, text="Subtítulo / Eslogan:", width=180, anchor="w").pack(side="left", padx=10, pady=10)
        self.ent_sub = ctk.CTkEntry(f2, width=300)
        self.ent_sub.pack(side="right", padx=10, pady=10)
        self.ent_sub.insert(0, self.cfg.get("subtitulo", ""))

        f_dir = ctk.CTkFrame(settings_frame, fg_color="#1a1a1a")
        f_dir.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f_dir, text="Dirección / Colonia:", width=180, anchor="w").pack(side="left", padx=10, pady=10)
        self.ent_dir = ctk.CTkEntry(f_dir, width=300)
        self.ent_dir.pack(side="right", padx=10, pady=10)
        self.ent_dir.insert(0, self.cfg.get("direccion", ""))

        f_tel = ctk.CTkFrame(settings_frame, fg_color="#1a1a1a")
        f_tel.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f_tel, text="Teléfono del Taller:", width=180, anchor="w").pack(side="left", padx=10, pady=10)
        self.ent_tel_taller = ctk.CTkEntry(f_tel, width=300)
        self.ent_tel_taller.pack(side="right", padx=10, pady=10)
        self.ent_tel_taller.insert(0, self.cfg.get("telefono_taller", ""))

        f_logo = ctk.CTkFrame(settings_frame, fg_color="#1a1a1a")
        f_logo.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f_logo, text="Logotipo (PNG/JPG):", width=180, anchor="w").pack(side="left", padx=10, pady=10)
        self.ent_logo = ctk.CTkEntry(f_logo, width=190)
        self.ent_logo.pack(side="left", padx=5, pady=10)
        self.ent_logo.insert(0, self.cfg.get("logo_path", ""))
        ctk.CTkButton(f_logo, text="📂 Buscar", width=95, fg_color="#333", text_color="white", command=self.seleccionar_logo).pack(side="right", padx=10, pady=10)

        # Checkbox para activar/desactivar impresión gráfica del logo
        f_chk_logo = ctk.CTkFrame(settings_frame, fg_color="#1a1a1a")
        f_chk_logo.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f_chk_logo, text="Modo Gráfico de Logo:", width=180, anchor="w").pack(side="left", padx=10, pady=10)
        self.chk_grafico_var = ctk.BooleanVar(value=self.cfg.get("imprimir_grafico", False))
        self.chk_grafico = ctk.CTkCheckBox(f_chk_grafico_var, text="Imprimir imagen de logo (Desmarcar si salen letras raras)", variable=self.chk_grafico_var)
        # Nota: Ajustamos el widget checkbox correctamente
        self.chk_grafico = ctk.CTkCheckBox(f_chk_logo, text="Imprimir imagen (Desmarcar si salen símbolos raros)", variable=self.chk_grafico_var)
        self.chk_grafico.pack(side="right", padx=20, pady=10)

        lbl_sec2 = ctk.CTkLabel(settings_frame, text="Dispositivos - Impresora de Tickets y Cajón de Dinero", font=ctk.CTkFont(size=14, weight="bold"), text_color="#00e676")
        lbl_sec2.pack(anchor="w", padx=10, pady=(15, 5))

        f_modelo_imp = ctk.CTkFrame(settings_frame, fg_color="#1a1a1a")
        f_modelo_imp.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f_modelo_imp, text="Modelo / Ancho:", width=180, anchor="w").pack(side="left", padx=10, pady=10)
        
        modelos_thermal = [
            "POS-58 (Genérica 58mm)",
            "POS-80 (Genérica 80mm)",
            "EPSON TM-T20II / TM-T88",
            "Xprinter XP-58 / XP-80",
            "Rongta RP58 / RP80",
            "Bixolon SRP-350",
            "HP / Térmica USB Estándar"
        ]
        self.combo_modelo_imp = ctk.CTkComboBox(f_modelo_imp, values=modelos_thermal, width=300)
        self.combo_modelo_imp.pack(side="right", padx=10, pady=10)
        self.combo_modelo_imp.set(self.cfg.get("modelo_impresora", "POS-58 (Genérica 58mm)"))

        f3 = ctk.CTkFrame(settings_frame, fg_color="#1a1a1a")
        f3.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f3, text="Impresora USB Windows:", width=180, anchor="w").pack(side="left", padx=10, pady=10)
        
        self.btn_refrescar = ctk.CTkButton(f3, text="🔄 Actualizar", width=100, fg_color="#333", text_color="white", command=self.actualizar_lista_impresoras)
        self.btn_refrescar.pack(side="right", padx=10, pady=10)

        impresoras = [p[2] for p in win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)]
        self.combo_impr = ctk.CTkComboBox(f3, values=impresoras if impresoras else ["Sin impresoras"], width=190)
        self.combo_impr.pack(side="right", padx=0, pady=10)
        if self.cfg.get("impresora") in impresoras:
            self.combo_impr.set(self.cfg.get("impresora"))
        elif impresoras:
            self.combo_impr.set(impresoras[0])

        f_caja = ctk.CTkFrame(settings_frame, fg_color="#1a1a1a")
        f_caja.pack(fill="x", padx=10, pady=5)
        ctk.CTkLabel(f_caja, text="Cajón de Dinero:", width=180, anchor="w").pack(side="left", padx=10, pady=10)
        self.chk_caja_var = ctk.BooleanVar(value=self.cfg.get("abrir_caja", True))
        self.chk_caja = ctk.CTkCheckBox(f_caja, text="Abrir cajón automáticamente al imprimir ticket", variable=self.chk_caja_var)
        self.chk_caja.pack(side="right", padx=30, pady=10)

        ctk.CTkButton(settings_frame, text="GUARDAR CONFIGURACIÓN", fg_color="#00e676", text_color="black", font=ctk.CTkFont(weight="bold"), height=40, command=self.guardar_ajustes).pack(pady=30)

    def seleccionar_logo(self):
        ruta = filedialog.askopenfilename(title="Seleccionar Logotipo", filetypes=[("Archivos de Imagen", "*.png *.jpg *.jpeg")])
        if ruta:
            self.ent_logo.delete(0, 'end')
            self.ent_logo.insert(0, ruta)

    def actualizar_lista_impresoras(self):
        try:
            impresoras = [p[2] for p in win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)]
            self.combo_impr.configure(values=impresoras if impresoras else ["Sin impresoras"])
            if impresoras:
                self.combo_impr.set(impresoras[0])
            messagebox.showinfo("Dispositivos", "¡Lista de impresoras USB actualizada correctamente!")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudieron leer las impresoras: {str(e)}")

    def guardar_ajustes(self):
        self.cfg["nombre_taller"] = self.ent_taller.get().strip()
        self.cfg["subtitulo"] = self.ent_sub.get().strip()
        self.cfg["direccion"] = self.ent_dir.get().strip()
        self.cfg["telefono_taller"] = self.ent_tel_taller.get().strip()
        self.cfg["logo_path"] = self.ent_logo.get().strip()
        self.cfg["imprimir_grafico"] = self.chk_grafico_var.get()
        self.cfg["modelo_impresora"] = self.combo_modelo_imp.get()
        self.cfg["impresora"] = self.combo_impr.get()
        self.cfg["abrir_caja"] = self.chk_caja_var.get()
        guardar_config(self.cfg)
        
        if hasattr(self, 'prev_ent_taller'):
            self.prev_ent_taller.delete(0, 'end')
            self.prev_ent_taller.insert(0, self.cfg["nombre_taller"])
        if hasattr(self, 'prev_ent_sub'):
            self.prev_ent_sub.delete(0, 'end')
            self.prev_ent_sub.insert(0, self.cfg["subtitulo"])
        if hasattr(self, 'prev_ent_dir'):
            self.prev_ent_dir.delete(0, 'end')
            self.prev_ent_dir.insert(0, self.cfg["direccion"])
        if hasattr(self, 'prev_ent_tel'):
            self.prev_ent_tel.delete(0, 'end')
            self.prev_ent_tel.insert(0, self.cfg["telefono_taller"])
            
        self.actualizar_vista_previa()
        messagebox.showinfo("Guardado", "¡Ajustes y datos del taller actualizados en vivo!")

    def al_cerrar(self):
        geom = self.geometry()
        self.cfg["window_geometry"] = geom
        guardar_config(self.cfg)
        self.destroy()

if __name__ == "__main__":
    app = AppiPDroid()
    app.mainloop()