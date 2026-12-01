import csv
import json
import os
import sqlite3
import threading
import tkinter as tk
from tkinter import messagebox, ttk, filedialog, colorchooser
import customtkinter as ctk
import win32print
import qrcode
from PIL import Image, ImageTk, ImageOps
from datetime import datetime

from database import inicializar_bd, DB_FILE, guardar_ticket_bd, registrar_venta_bd
from printer import limpiar_acentos, imprimir_ticket_termico, imprimir_ticket_venta
from server import iniciar_servidor, registrar_config_callback, obtener_ip_local
from updater import verificar_actualizacion_automatica

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("green")

TEMAS_PREDEFINIDOS = {
    "Matrix Green (#00FF88)": {
        "acento": "#00FF88",
        "hover": "#005522",
        "fondo_app": "#080808",
        "fondo_panel": "#121212",
        "texto": "#e0e0e0"
    },
    "Cyber Blue (#00B0FF)": {
        "acento": "#00B0FF",
        "hover": "#004466",
        "fondo_app": "#070b12",
        "fondo_panel": "#101824",
        "texto": "#e3f2fd"
    },
    "Neon Cyan (#00E5FF)": {
        "acento": "#00E5FF",
        "hover": "#005662",
        "fondo_app": "#061012",
        "fondo_panel": "#0f1f24",
        "texto": "#e0f7fa"
    },
    "Electric Amber (#FFB300)": {
        "acento": "#FFB300",
        "hover": "#664700",
        "fondo_app": "#120e07",
        "fondo_panel": "#1f190e",
        "texto": "#fff8e1"
    },
    "Crimson Neon (#FF1744)": {
        "acento": "#FF1744",
        "hover": "#66091b",
        "fondo_app": "#120709",
        "fondo_panel": "#1f0e12",
        "texto": "#ffebee"
    }
}

CONFIG_FILE = "config_mitafa.json"
DEFAULT_CONFIG = {
    "nombre_taller": "IP ANDROID",
    "subtitulo": "SERVICIO TECNICO ESPECIALIZADO",
    "direccion": "COL. JESUS MARIA",
    "telefono_taller": "44-64-00-83-83",
    "logo_path": "",
    "imprimir_grafico": False,
    
    "politica_taller": "Plazo maximo de retiro: 3 meses.\nPasado este tiempo el equipo se\ndispondra para piezas/desarme.",
    "impresora_taller": "",
    "modelo_impresora_taller": "POS-58 (Genérica 58mm)",
    "abrir_caja_taller": False,

    "politica_pos": "Cambios unicamente en accesorios\ncon este ticket dentro de 3 dias.",
    "impresora_pos": "",
    "modelo_impresora_pos": "POS-58 (Genérica 58mm)",
    "abrir_caja_pos": True,

    "def_tipo_equipo": "CELULAR",
    "def_marca": "SAMSUNG",
    "alerta_stock_bajo": 5,
    "modo_escaner_rapido": True,
    "auto_sku": True,
    "filtro_historial_dias": "Todos",

    "tema_color": "Matrix Green (#00FF88)",
    "color_acento": "#00FF88",
    "color_hover": "#005522",
    "color_fondo_app": "#080808",
    "color_fondo_panel": "#121212",
    "color_texto": "#e0e0e0",

    "inv_cols_visibles": {
        "ID": True,
        "Código": True,
        "Producto": True,
        "Categoría": True,
        "Costo": False,
        "Precio": True,
        "Stock": True
    },
    "window_geometry": "1250x760"
}

def cargar_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                merged = {**DEFAULT_CONFIG, **data}
                if "inv_cols_visibles" in data:
                    merged["inv_cols_visibles"] = {**DEFAULT_CONFIG["inv_cols_visibles"], **data["inv_cols_visibles"]}
                return merged
        except:
            pass
    return DEFAULT_CONFIG.copy()

def guardar_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4, ensure_ascii=False)

class VentanaModalCentrada(ctk.CTkToplevel):
    def __init__(self, parent, titulo, ancho=420, alto=250):
        super().__init__(parent)
        self.title(titulo)
        self.geometry(f"{ancho}x{alto}")
        self.resizable(False, False)
        self.grab_set()
        
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() // 2) - (ancho // 2)
        y = parent.winfo_y() + (parent.winfo_height() // 2) - (alto // 2)
        self.geometry(f"+{x}+{y}")
        
        cfg_actual = parent.cfg if hasattr(parent, "cfg") else cargar_config()
        self.configure(fg_color=cfg_actual.get("color_fondo_app", "#080808"))

class AppMiTaFa(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("IP ANDROID - Sistema Profesional de Taller y Ventas")
        
        self.cfg = cargar_config()
        registrar_config_callback(lambda: self.cfg)

        geometry_inicial = self.cfg.get("window_geometry", "1250x760")
        self.geometry(geometry_inicial)
        self.minsize(1150, 720)

        self.widgets_acento_texto = []
        self.widgets_acento_btn = []
        self.widgets_acento_borde = []
        self.widgets_panel = []

        inicializar_bd()
        t = threading.Thread(target=iniciar_servidor, daemon=True)
        t.start()

        self.carrito_pos = []
        self.reparaciones_taller = []
        self.pestana_actual = 0

        self.crear_interfaz_matrix()
        self.configurar_atajos_teclado()
        self.aplicar_tema_en_vivo()
        self.after(2000, verificar_actualizacion_automatica)
        self.protocol("WM_DELETE_WINDOW", self.al_cerrar)

    def reg_acento_texto(self, w):
        self.widgets_acento_texto.append(w)
        return w

    def reg_acento_btn(self, w):
        self.widgets_acento_btn.append(w)
        return w

    def reg_acento_borde(self, w):
        self.widgets_acento_borde.append(w)
        return w

    def reg_panel(self, w):
        self.widgets_panel.append(w)
        return w

    def aplicar_tema_en_vivo(self):
        acento = self.cfg.get("color_acento", "#00FF88")
        hover = self.cfg.get("color_hover", "#005522")
        fondo_app = self.cfg.get("color_fondo_app", "#080808")
        fondo_panel = self.cfg.get("color_fondo_panel", "#121212")

        self.configure(fg_color=fondo_app)
        self.nav_frame.configure(fg_color=fondo_app, border_color=acento)
        self.container.configure(fg_color=fondo_app)

        for idx, btn in self.botones_nav.items():
            if idx == self.pestana_actual:
                btn.configure(fg_color=acento, text_color="#000000", border_color=acento, hover_color=acento)
            else:
                btn.configure(fg_color=fondo_panel, text_color=acento, border_color=acento, hover_color=hover)

        for w in self.widgets_acento_texto:
            try:
                w.configure(text_color=acento)
            except:
                pass

        for w in self.widgets_acento_btn:
            try:
                w.configure(fg_color=acento, hover_color=hover, text_color="#000000")
            except:
                pass

        for w in self.widgets_acento_borde:
            try:
                w.configure(border_color=acento, fg_color=fondo_panel)
            except:
                pass

        for w in self.widgets_panel:
            try:
                w.configure(fg_color=fondo_panel)
            except:
                pass

        if hasattr(self, "settings_tabview"):
            try:
                self.settings_tabview.configure(fg_color=fondo_panel, segmented_button_selected_color=acento, segmented_button_selected_hover_color=hover)
            except:
                pass

    def seleccionar_preset_tema(self, nombre_tema):
        if nombre_tema in TEMAS_PREDEFINIDOS:
            datos = TEMAS_PREDEFINIDOS[nombre_tema]
            self.cfg["tema_color"] = nombre_tema
            self.cfg["color_acento"] = datos["acento"]
            self.cfg["color_hover"] = datos["hover"]
            self.cfg["color_fondo_app"] = datos["fondo_app"]
            self.cfg["color_fondo_panel"] = datos["fondo_panel"]
            self.cfg["color_texto"] = datos["texto"]
            self.actualizar_botones_muestra_color()
            self.aplicar_tema_en_vivo()

    def elegir_color_individual(self, clave_cfg, titulo):
        color_actual = self.cfg.get(clave_cfg, "#00FF88")
        resultado = colorchooser.askcolor(color=color_actual, title=titulo)
        if resultado and resultado[1]:
            hex_color = resultado[1].upper()
            self.cfg[clave_cfg] = hex_color
            self.cfg["tema_color"] = "Personalizado"
            if hasattr(self, "combo_tema"):
                self.combo_tema.set("Personalizado")
            self.actualizar_botones_muestra_color()
            self.aplicar_tema_en_vivo()

    def actualizar_botones_muestra_color(self):
        if hasattr(self, "btn_pick_acento"):
            self.btn_pick_acento.configure(fg_color=self.cfg["color_acento"], text=self.cfg["color_acento"])
            self.btn_pick_hover.configure(fg_color=self.cfg["color_hover"], text=self.cfg["color_hover"])
            self.btn_pick_app.configure(fg_color=self.cfg["color_fondo_app"], text=self.cfg["color_fondo_app"])
            self.btn_pick_panel.configure(fg_color=self.cfg["color_fondo_panel"], text=self.cfg["color_fondo_panel"])

    def crear_interfaz_matrix(self):
        acento = self.cfg.get("color_acento", "#00FF88")
        fondo_app = self.cfg.get("color_fondo_app", "#080808")
        fondo_panel = self.cfg.get("color_fondo_panel", "#121212")

        self.nav_frame = ctk.CTkFrame(self, fg_color=fondo_app, height=70, corner_radius=0, border_width=2, border_color=acento)
        self.nav_frame.pack(side="top", fill="x", padx=10, pady=10)

        self.botones_nav = {}
        modulos = [
            ("📥 [F1] Recepción", 0),
            ("⚡ [F2] POS Carrito", 1),
            ("📦 [F3] Inventario", 2),
            ("📂 [F4] Historial", 3),
            ("📊 [F5] Corte Caja", 4),
            ("⚙️ [F6] Ajustes", 5)
        ]

        for texto, idx in modulos:
            btn = ctk.CTkButton(
                self.nav_frame, 
                text=texto, 
                font=ctk.CTkFont(size=13, weight="bold"),
                fg_color=fondo_panel,
                text_color=acento,
                border_width=2,
                border_color=acento,
                height=45,
                corner_radius=8,
                command=lambda i=idx: self.cambiar_pestana(i)
            )
            btn.pack(side="left", fill="both", expand=True, padx=4, pady=10)
            self.botones_nav[idx] = btn

        self.container = ctk.CTkFrame(self, fg_color=fondo_app, corner_radius=0)
        self.container.pack(side="bottom", fill="both", expand=True, padx=10, pady=(0, 10))

        self.frames = {}
        for i in range(6):
            fr = ctk.CTkFrame(self.container, fg_color="transparent")
            self.frames[i] = fr

        self.setup_tab_registro(self.frames[0])
        self.setup_tab_pos(self.frames[1])
        self.setup_tab_inventario(self.frames[2])
        self.setup_tab_equipos(self.frames[3])
        self.setup_tab_ventas_hist(self.frames[4])
        self.setup_tab_settings(self.frames[5])

        self.cambiar_pestana(0)

    def cambiar_pestana(self, index):
        self.pestana_actual = index
        acento = self.cfg.get("color_acento", "#00FF88")
        fondo_panel = self.cfg.get("color_fondo_panel", "#121212")

        for i, fr in self.frames.items():
            fr.pack_forget()
            self.botones_nav[i].configure(fg_color=fondo_panel, text_color=acento)
        
        self.frames[index].pack(fill="both", expand=True)
        self.botones_nav[index].configure(fg_color=acento, text_color="#000000")

        if index == 1:
            self.actualizar_combo_pos()
        elif index == 2:
            self.cargar_datos_inventario()

    def configurar_atajos_teclado(self):
        self.bind("<F1>", lambda e: self.cambiar_pestana(0))
        self.bind("<F2>", lambda e: self.cambiar_pestana(1))
        self.bind("<F3>", lambda e: self.cambiar_pestana(2))
        self.bind("<F4>", lambda e: self.cambiar_pestana(3))
        self.bind("<F5>", lambda e: self.cambiar_pestana(4))
        self.bind("<F6>", lambda e: self.cambiar_pestana(5))
        self.bind("<F12>", lambda e: self.cobrar_carrito_pos("EFECTIVO") or "break")

    def setup_tab_registro(self, parent):
        main_reg_frame = ctk.CTkFrame(parent, fg_color="transparent")
        main_reg_frame.pack(padx=10, pady=10, fill="both", expand=True)

        left_frame = self.reg_acento_borde(ctk.CTkFrame(main_reg_frame, border_width=2))
        left_frame.pack(side="left", fill="both", expand=True, padx=5, pady=5)

        self.reg_acento_texto(ctk.CTkLabel(left_frame, text="💻 Recepción y Registro de Taller [F1]", font=ctk.CTkFont(size=16, weight="bold"))).pack(pady=8)
        
        form_scroll = ctk.CTkScrollableFrame(left_frame, fg_color="transparent")
        form_scroll.pack(padx=5, pady=5, fill="both", expand=True)

        grid_container = ctk.CTkFrame(form_scroll, fg_color="transparent")
        grid_container.pack(anchor="center", pady=10)

        self.entries = {}
        fila = 0

        def agregar_campo_grid(label_text, widget):
            nonlocal fila
            lbl = ctk.CTkLabel(grid_container, text=label_text, width=150, anchor="e")
            lbl.grid(row=fila, column=0, padx=8, pady=5, sticky="e")
            widget.grid(row=fila, column=1, padx=8, pady=5, sticky="w")
            fila += 1
            return widget

        ent_cliente = ctk.CTkEntry(grid_container, width=300)
        ent_telefono = ctk.CTkEntry(grid_container, width=300)
        ent_modelo = ctk.CTkEntry(grid_container, width=300)
        ent_clave = ctk.CTkEntry(grid_container, width=300, placeholder_text="Desbloqueo del equipo")

        ent_cliente.bind("<Return>", lambda e: ent_telefono.focus())
        ent_telefono.bind("<Return>", lambda e: ent_modelo.focus())
        ent_modelo.bind("<Return>", lambda e: ent_clave.focus())

        self.entries["cliente"] = agregar_campo_grid("Cliente / Dueño:", ent_cliente)
        self.entries["telefono"] = agregar_campo_grid("Teléfono:", ent_telefono)
        
        self.combo_tipo = ctk.CTkComboBox(grid_container, values=["CELULAR", "CONSOLA", "LAPTOP / PC", "TABLET / IPAD", "OTRO"], width=300)
        self.combo_tipo.set(self.cfg.get("def_tipo_equipo", "CELULAR"))
        self.entries["tipo"] = agregar_campo_grid("Tipo de Equipo:", self.combo_tipo)

        self.combo_marca = ctk.CTkComboBox(grid_container, values=["APPLE", "SAMSUNG", "MOTOROLA", "XIAOMI", "HUAWEI", "SONY", "NINTENDO", "OTRO"], width=300)
        self.combo_marca.set(self.cfg.get("def_marca", "SAMSUNG"))
        self.entries["marca"] = agregar_campo_grid("Marca:", self.combo_marca)

        self.entries["modelo"] = agregar_campo_grid("Modelo:", ent_modelo)
        self.entries["clave"] = agregar_campo_grid("Contraseña / PIN:", ent_clave)

        lbl_falla = self.reg_acento_texto(ctk.CTkLabel(grid_container, text="🛠️ Fallas / Refacciones:", font=ctk.CTkFont(weight="bold"), anchor="e"))
        lbl_falla.grid(row=fila, column=0, padx=8, pady=5, sticky="ne")

        rep_box = ctk.CTkFrame(grid_container, fg_color="#181818", border_color="#333", border_width=1)
        rep_box.grid(row=fila, column=1, padx=8, pady=5, sticky="w")
        fila += 1

        sub_rep = ctk.CTkFrame(rep_box, fg_color="transparent")
        sub_rep.pack(fill="x", padx=5, pady=5)
        self.combo_reparacion = ctk.CTkComboBox(sub_rep, values=["DISPLAY", "BATERIA", "CENTRO DE CARGA", "ALTAVOZ / BOCINA", "CAMARA", "SOFTWARE / DESBLOQUEO", "OTRO"], width=180)
        self.combo_reparacion.set("DISPLAY")
        self.combo_reparacion.pack(side="left", padx=2)

        self.ent_precio_rep = ctk.CTkEntry(sub_rep, placeholder_text="Precio ($)", width=80)
        self.ent_precio_rep.insert(0, "0.00")
        self.ent_precio_rep.pack(side="left", padx=2)

        self.reg_acento_btn(ctk.CTkButton(sub_rep, text="➕ Agregar", width=70, command=self.agregar_reparacion_taller)).pack(side="left", padx=2)

        self.tree_reparaciones = ttk.Treeview(rep_box, columns=("Concepto", "Precio"), show="headings", height=3)
        self.tree_reparaciones.heading("Concepto", text="Concepto / Refacción", anchor="center")
        self.tree_reparaciones.heading("Precio", text="Precio ($)", anchor="center")
        self.tree_reparaciones.column("Concepto", width=220, anchor="center")
        self.tree_reparaciones.column("Precio", width=80, anchor="center")
        self.tree_reparaciones.pack(padx=5, pady=5, fill="x")

        ctk.CTkButton(rep_box, text="❌ Quitar Seleccionado", fg_color="#ff5252", height=24, command=self.quitar_reparacion_taller).pack(anchor="e", padx=5, pady=2)

        ent_costo = ctk.CTkEntry(grid_container, width=300)
        ent_costo.insert(0, "0.00")
        ent_costo.bind("<FocusIn>", lambda e: ent_costo.delete(0, 'end') if ent_costo.get() == "0.00" else None)

        ent_anticipo = ctk.CTkEntry(grid_container, width=300)
        ent_anticipo.insert(0, "0.00")
        ent_anticipo.bind("<FocusIn>", lambda e: ent_anticipo.delete(0, 'end') if ent_anticipo.get() == "0.00" else None)

        self.entries["costo"] = agregar_campo_grid("Costo Total ($):", ent_costo)
        self.entries["anticipo"] = agregar_campo_grid("Anticipo ($):", ent_anticipo)

        self.combo_pago_ant = ctk.CTkComboBox(grid_container, values=["EFECTIVO", "TARJETA"], width=300)
        self.combo_pago_ant.set("EFECTIVO")
        self.entries["pago_anticipo"] = agregar_campo_grid("Método Anticipo:", self.combo_pago_ant)

        self.chk_copia_equipo_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(left_frame, text="Imprimir doble ticket (Copia para etiqueta de equipo)", variable=self.chk_copia_equipo_var).pack(padx=15, pady=2, anchor="w")

        self.reg_acento_btn(ctk.CTkButton(left_frame, text="🖨️ REGISTRAR E IMPRIMIR TICKET", font=ctk.CTkFont(weight="bold", size=14), height=45, command=self.enviar_registro_manual)).pack(padx=15, pady=8, fill="x")

        right_frame = self.reg_panel(ctk.CTkFrame(main_reg_frame, border_color="#333", border_width=1))
        right_frame.pack(side="right", fill="both", expand=False, padx=5, pady=5, ipadx=10)

        self.reg_acento_texto(ctk.CTkLabel(right_frame, text="📱 QR Recepción Taller", font=ctk.CTkFont(size=14, weight="bold"))).pack(pady=5)
        
        url_taller = f"http://{obtener_ip_local()}:5000/registro-taller"
        qr = qrcode.QRCode(box_size=3, border=1)
        qr.add_data(url_taller)
        qr.make(fit=True)
        qr.make_image(fill_color="black", back_color="white").save("temp_qr_taller.png")
        self.qr_taller_tk = ImageTk.PhotoImage(Image.open("temp_qr_taller.png"))
        ctk.CTkLabel(right_frame, image=self.qr_taller_tk, text="").pack(pady=5)
        ctk.CTkLabel(right_frame, text="Escanea para Recepción", text_color="gray", font=ctk.CTkFont(size=10)).pack(pady=2)

    def agregar_reparacion_taller(self):
        concepto = self.combo_reparacion.get()
        try:
            precio = float(self.ent_precio_rep.get().strip() or 0)
        except ValueError:
            messagebox.showerror("Error", "El precio debe ser numérico.")
            return

        self.reparaciones_taller.append({"concepto": concepto, "precio": precio})
        self.actualizar_tabla_reparaciones()

    def quitar_reparacion_taller(self):
        sel = self.tree_reparaciones.selection()
        if not sel:
            return
        idx = self.tree_reparaciones.index(sel[0])
        del self.reparaciones_taller[idx]
        self.actualizar_tabla_reparaciones()

    def actualizar_tabla_reparaciones(self):
        for row in self.tree_reparaciones.get_children():
            self.tree_reparaciones.delete(row)
        
        suma_total = 0.0
        for r in self.reparaciones_taller:
            self.tree_reparaciones.insert("", "end", values=(r['concepto'], f"${r['precio']:.2f}"))
            suma_total += r['precio']

        self.entries["costo"].delete(0, 'end')
        self.entries["costo"].insert(0, f"{suma_total:.2f}")

    def enviar_registro_manual(self):
        try:
            costo = float(self.entries["costo"].get().strip() or 0)
            anticipo = float(self.entries["anticipo"].get().strip() or 0)
        except ValueError:
            messagebox.showerror("Error", "Costo y anticipo deben ser numéricos.")
            return

        tipo_eq = self.combo_tipo.get()
        marca_eq = self.combo_marca.get()

        falla_texto = " + ".join([f"{r['concepto']} (${r['precio']:.2f})" for r in self.reparaciones_taller])
        if not falla_texto:
            falla_texto = "Servicio tecnico general"

        restante = costo - anticipo
        datos = {
            "cliente": limpiar_acentos(self.entries["cliente"].get().strip()),
            "telefono": limpiar_acentos(self.entries["telefono"].get().strip()),
            "tipo": limpiar_acentos(tipo_eq),
            "marca": limpiar_acentos(marca_eq),
            "modelo": limpiar_acentos(self.entries["modelo"].get().strip()),
            "clave": limpiar_acentos(self.entries["clave"].get().strip()),
            "falla": limpiar_acentos(falla_texto),
            "costo": costo,
            "anticipo": anticipo,
            "restante": restante,
            "pago_anticipo": self.entries["pago_anticipo"].get()
        }

        if not datos["cliente"] or not datos["modelo"]:
            messagebox.showerror("Error", "Rellena al menos Cliente y Modelo.")
            return
        try:
            ticket_id, fecha_actual = guardar_ticket_bd(datos)
            datos['fecha'] = fecha_actual
            enlace_qr = f"http://{obtener_ip_local()}:5000/estado/{ticket_id}"

            cfg_taller = {
                **self.cfg,
                "impresora": self.cfg.get("impresora_taller", ""),
                "modelo_impresora": self.cfg.get("modelo_impresora_taller", "POS-58 (Genérica 58mm)"),
                "abrir_caja": self.cfg.get("abrir_caja_taller", False)
            }
            
            # Imprimir ticket principal para el cliente
            imprimir_ticket_termico(datos, ticket_id, cfg_taller, enlace_qr)
            
            # Si se marcó la copia doble, imprimir etiqueta de control para el equipo
            if self.chk_copia_equipo_var.get():
                datos_copia = datos.copy()
                datos_copia['cliente'] = f"[ ETIQUETA EQUIPO ] {datos['cliente']}"
                imprimir_ticket_termico(datos_copia, ticket_id, cfg_taller, enlace_qr)
            
            win_ok = VentanaModalCentrada(self, "Registro Exitoso", 400, 200)
            ctk.CTkLabel(win_ok, text=f"¡Orden Taller #{ticket_id} impresa!", font=ctk.CTkFont(size=15, weight="bold"), text_color=self.cfg["color_acento"]).pack(pady=20)
            ctk.CTkLabel(win_ok, text=f"Restante a cobrar al entregar: ${restante:.2f}", font=ctk.CTkFont(size=13)).pack(pady=5)
            ctk.CTkButton(win_ok, text="Aceptar", fg_color=self.cfg["color_acento"], text_color="black", font=ctk.CTkFont(weight="bold"), command=win_ok.destroy).pack(pady=15)
            
            self.entries["cliente"].delete(0, 'end')
            self.entries["telefono"].delete(0, 'end')
            self.entries["modelo"].delete(0, 'end')
            self.entries["clave"].delete(0, 'end')
            self.entries["costo"].delete(0, 'end')
            self.entries["costo"].insert(0, "0.00")
            self.entries["anticipo"].delete(0, 'end')
            self.entries["anticipo"].insert(0, "0.00")
            self.reparaciones_taller.clear()
            self.actualizar_tabla_reparaciones()
            self.entries["cliente"].focus()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def setup_tab_pos(self, parent):
        self.reg_acento_texto(ctk.CTkLabel(parent, text="⚡ Punto de Venta de Accesorios [F2] (Cobro con F12)", font=ctk.CTkFont(size=16, weight="bold"))).pack(pady=10)

        pos_main = ctk.CTkFrame(parent, fg_color="transparent")
        pos_main.pack(padx=15, pady=5, fill="both", expand=True)

        left_pos = self.reg_panel(ctk.CTkFrame(pos_main, border_color="#333", border_width=1))
        left_pos.pack(side="left", fill="both", expand=True, padx=5, pady=5)

        ctk.CTkLabel(left_pos, text="Seleccionar del Inventario", font=ctk.CTkFont(weight="bold")).pack(pady=10)
        
        self.combo_pos_inv = ctk.CTkComboBox(left_pos, values=["Sin productos"], width=320)
        self.combo_pos_inv.pack(pady=5)
        self.combo_pos_inv.bind("<Return>", lambda e: self.agregar_al_carrito())

        cant_frame = ctk.CTkFrame(left_pos, fg_color="transparent")
        cant_frame.pack(pady=5)
        ctk.CTkLabel(cant_frame, text="Cantidad:").pack(side="left", padx=5)
        self.ent_cant_pos = ctk.CTkEntry(cant_frame, width=80)
        self.ent_cant_pos.insert(0, "1")
        self.ent_cant_pos.pack(side="left", padx=5)
        self.ent_cant_pos.bind("<FocusIn>", lambda e: self.ent_cant_pos.delete(0, 'end') if self.ent_cant_pos.get() == "1" else None)

        self.reg_acento_btn(ctk.CTkButton(left_pos, text="➕ Agregar al Carrito", font=ctk.CTkFont(weight="bold"), command=self.agregar_al_carrito)).pack(pady=5)

        self.reg_acento_texto(ctk.CTkLabel(left_pos, text="Catálogo Visual Rápido (Toca o haz clic para vender):", font=ctk.CTkFont(size=12, weight="bold"))).pack(pady=(10, 2), anchor="w", padx=10)
        
        self.grid_productos_pos = ctk.CTkScrollableFrame(left_pos, fg_color="#141414", height=300)
        self.grid_productos_pos.pack(padx=10, pady=5, fill="both", expand=True)

        self.actualizar_combo_pos()

        right_pos = self.reg_acento_borde(ctk.CTkFrame(pos_main, border_width=1, width=450))
        right_pos.pack(side="right", fill="both", expand=False, padx=5, pady=5, ipadx=10)

        self.reg_acento_texto(ctk.CTkLabel(right_pos, text="🛒 Carrito de Venta", font=ctk.CTkFont(size=14, weight="bold"))).pack(pady=10)

        columns = ("Producto", "Cant", "Subtotal")
        self.tree_carrito = ttk.Treeview(right_pos, columns=columns, show="headings", height=10)
        for col in columns:
            self.tree_carrito.heading(col, text=col, anchor="center")
            self.tree_carrito.column(col, width=180 if col == "Producto" else 70, anchor="center")
        self.tree_carrito.pack(padx=10, pady=5, fill="both", expand=True)

        self.lbl_total_carrito = self.reg_acento_texto(ctk.CTkLabel(right_pos, text="TOTAL: $0.00", font=ctk.CTkFont(size=18, weight="bold")))
        self.lbl_total_carrito.pack(pady=10)

        btn_acciones = ctk.CTkFrame(right_pos, fg_color="transparent")
        btn_acciones.pack(fill="x", padx=10, pady=10)

        ctk.CTkButton(btn_acciones, text="❌ Quitar", fg_color="#ff5252", width=100, command=self.quitar_del_carrito).pack(side="left", padx=5)
        self.reg_acento_btn(ctk.CTkButton(btn_acciones, text="💵 Cobrar Efectivo [F12]", font=ctk.CTkFont(weight="bold"), command=lambda: self.cobrar_carrito_pos("EFECTIVO"))).pack(side="right", padx=5)
        ctk.CTkButton(btn_acciones, text="💳 Tarjeta", fg_color="#0091ea", text_color="white", font=ctk.CTkFont(weight="bold"), command=lambda: self.cobrar_carrito_pos("TARJETA")).pack(side="right", padx=5)

    def actualizar_combo_pos(self):
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT id, nombre, precio, foto_path, stock FROM inventario")
        self.inventario_cache = cursor.fetchall()
        conn.close()
        
        prods_nombres = [row[1] for row in self.inventario_cache]
        self.combo_pos_inv.configure(values=prods_nombres if prods_nombres else ["Sin productos"])
        if prods_nombres:
            self.combo_pos_inv.set(prods_nombres[0])
            
        self.actualizar_grid_visual_pos()

    def actualizar_grid_visual_pos(self):
        for w in self.grid_productos_pos.winfo_children():
            w.destroy()

        if not self.inventario_cache:
            ctk.CTkLabel(self.grid_productos_pos, text="No hay productos en inventario", text_color="gray").pack(pady=20)
            return

        fila_actual = None
        for i, prod in enumerate(self.inventario_cache):
            prod_id, nombre, precio, foto_path, stock = prod
            
            if i % 3 == 0:
                fila_actual = ctk.CTkFrame(self.grid_productos_pos, fg_color="transparent")
                fila_actual.pack(fill="x", anchor="w", pady=4)

            card = ctk.CTkFrame(fila_actual, fg_color="#1e1e1e", border_color="#333", border_width=1, corner_radius=6, width=120, height=110)
            card.pack(side="left", padx=5)
            card.pack_propagate(False)

            img_ctk = None
            if foto_path and os.path.exists(foto_path):
                try:
                    pil_img = Image.open(foto_path)
                    pil_img = ImageOps.exif_transpose(pil_img)
                    img_ctk = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(45, 45))
                except:
                    pass

            if img_ctk:
                lbl_img = ctk.CTkLabel(card, image=img_ctk, text="")
                lbl_img.image = img_ctk 
                lbl_img.pack(pady=(6, 2))
            else:
                ctk.CTkLabel(card, text="📦", font=ctk.CTkFont(size=20)).pack(pady=(6, 2))

            nombre_corto = (nombre[:12] + '..') if len(nombre) > 12 else nombre
            ctk.CTkLabel(card, text=nombre_corto, font=ctk.CTkFont(size=11, weight="bold")).pack()
            ctk.CTkLabel(card, text=f"${precio:.2f}", font=ctk.CTkFont(size=11), text_color=self.cfg["color_acento"]).pack()

            def al_entrar(e, c=card):
                c.configure(fg_color="#2b2b2b", border_color=self.cfg["color_acento"])
            def al_salir(e, c=card):
                c.configure(fg_color="#1e1e1e", border_color="#333")

            def hacer_click_card(n=nombre):
                self.combo_pos_inv.set(n)
                self.agregar_al_carrito()

            card.bind("<Enter>", al_entrar)
            card.bind("<Leave>", al_salir)
            card.bind("<Button-1>", lambda e, n=nombre: hacer_click_card(n))
            for child in card.winfo_children():
                child.bind("<Enter>", al_entrar)
                child.bind("<Leave>", al_salir)
                child.bind("<Button-1>", lambda e, n=nombre: hacer_click_card(n))

    def agregar_al_carrito(self):
        prod_sel = self.combo_pos_inv.get()
        if not prod_sel or prod_sel == "Sin productos":
            return
        
        try:
            cantidad_a_agregar = int(self.ent_cant_pos.get().strip() or 1)
            if cantidad_a_agregar <= 0:
                cantidad_a_agregar = 1
        except ValueError:
            cantidad_a_agregar = 1
        
        precio_prod = 0.0
        for p in self.inventario_cache:
            if p[1] == prod_sel:
                precio_prod = p[2]
                break

        encontrado = False
        for item in self.carrito_pos:
            if item['nombre'] == prod_sel:
                item['cantidad'] += cantidad_a_agregar
                item['subtotal'] = item['cantidad'] * item['precio']
                encontrado = True
                break
        
        if not encontrado:
            self.carrito_pos.append({
                "nombre": prod_sel, 
                "precio": precio_prod, 
                "cantidad": cantidad_a_agregar, 
                "subtotal": cantidad_a_agregar * precio_prod
            })

        self.ent_cant_pos.delete(0, 'end')
        self.ent_cant_pos.insert(0, "1")
        self.actualizar_vista_carrito()

    def quitar_del_carrito(self):
        sel = self.tree_carrito.selection()
        if not sel:
            return
        idx = self.tree_carrito.index(sel[0])
        del self.carrito_pos[idx]
        self.actualizar_vista_carrito()

    def actualizar_vista_carrito(self):
        for row in self.tree_carrito.get_children():
            self.tree_carrito.delete(row)
        
        total = 0.0
        for item in self.carrito_pos:
            self.tree_carrito.insert("", "end", values=(item['nombre'], item['cantidad'], f"${item['subtotal']:.2f}"))
            total += item['subtotal']
        
        self.lbl_total_carrito.configure(text=f"TOTAL: ${total:.2f}")

    def cobrar_carrito_pos(self, metodo):
        if not self.carrito_pos:
            messagebox.showwarning("Aviso", "El carrito está vacío.")
            return

        total_venta = sum(item['subtotal'] for item in self.carrito_pos)

        if metodo == "EFECTIVO":
            win_cobro = VentanaModalCentrada(self, "Cobro en Efectivo", 400, 220)
            ctk.CTkLabel(win_cobro, text=f"Total a pagar: ${total_venta:.2f}", font=ctk.CTkFont(size=16, weight="bold"), text_color=self.cfg["color_acento"]).pack(pady=15)
            ctk.CTkLabel(win_cobro, text="Ingrese efectivo recibido del cliente:", font=ctk.CTkFont(size=13)).pack(pady=5)
            
            ent_rec = ctk.CTkEntry(win_cobro, width=200, font=ctk.CTkFont(size=14))
            ent_rec.pack(pady=10)
            ent_rec.focus()

            resultado_cobro = {"recibido": None}

            def procesar_cobro(e=None):
                try:
                    rec = float(ent_rec.get().strip())
                    if rec < total_venta:
                        messagebox.showerror("Error", "El efectivo recibido es menor al total.")
                        return
                    resultado_cobro["recibido"] = rec
                    win_cobro.destroy()
                except ValueError:
                    messagebox.showerror("Error", "Ingrese una cantidad numérica válida.")

            ent_rec.bind("<Return>", procesar_cobro)
            ctk.CTkButton(win_cobro, text="Confirmar Cobro", fg_color=self.cfg["color_acento"], text_color="black", font=ctk.CTkFont(weight="bold"), command=procesar_cobro).pack(pady=10)
            
            self.wait_window(win_cobro)
            if resultado_cobro["recibido"] is None:
                return
            
            recibido = resultado_cobro["recibido"]
            cambio = recibido - total_venta

            win_cambio = VentanaModalCentrada(self, "Cambio a Entregar", 400, 200)
            ctk.CTkLabel(win_cambio, text="CAMBIO A ENTREGAR:", font=ctk.CTkFont(size=14, weight="bold")).pack(pady=10)
            ctk.CTkLabel(win_cambio, text=f"${cambio:.2f}", font=ctk.CTkFont(size=26, weight="bold"), text_color=self.cfg["color_acento"]).pack(pady=5)
            ctk.CTkButton(win_cambio, text="Imprimir y Finalizar", fg_color=self.cfg["color_acento"], text_color="black", font=ctk.CTkFont(weight="bold"), command=win_cambio.destroy).pack(pady=15)
            self.wait_window(win_cambio)

        try:
            cfg_pos = {
                **self.cfg,
                "impresora": self.cfg.get("impresora_pos", ""),
                "modelo_impresora": self.cfg.get("modelo_impresora_pos", "POS-58 (Genérica 58mm)"),
                "abrir_caja": self.cfg.get("abrir_caja_pos", True)
            }
            imprimir_ticket_venta(self.carrito_pos, total_venta, metodo, cfg_pos)
            registrar_venta_bd(", ".join([f"{i['cantidad']}x {i['nombre']}" for i in self.carrito_pos]), total_venta, metodo)
            
            win_exito = VentanaModalCentrada(self, "Venta Exitosa", 400, 180)
            ctk.CTkLabel(win_exito, text=f"¡Venta cobrada e impresa por ${total_venta:.2f}!", font=ctk.CTkFont(size=14, weight="bold"), text_color=self.cfg["color_acento"]).pack(pady=20)
            ctk.CTkButton(win_exito, text="Aceptar", fg_color=self.cfg["color_acento"], text_color="black", font=ctk.CTkFont(weight="bold"), command=win_exito.destroy).pack(pady=10)
            
            self.carrito_pos.clear()
            self.actualizar_vista_carrito()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def setup_tab_inventario(self, parent):
        self.reg_acento_texto(ctk.CTkLabel(parent, text="📦 Control Profesional de Inventario [F3]", font=ctk.CTkFont(size=16, weight="bold"))).pack(pady=6)

        inv_main_split = ctk.CTkFrame(parent, fg_color="transparent")
        inv_main_split.pack(padx=10, pady=5, fill="both", expand=True)

        left_inv_pane = ctk.CTkFrame(inv_main_split, fg_color="transparent")
        left_inv_pane.pack(side="left", fill="both", expand=True, padx=2)

        top_bar = self.reg_panel(ctk.CTkFrame(left_inv_pane, border_width=1, border_color="#333"))
        top_bar.pack(fill="x", pady=2)

        fila_form = ctk.CTkFrame(top_bar, fg_color="transparent")
        fila_form.pack(padx=8, pady=6, fill="x")

        self.inv_codigo = ctk.CTkEntry(fila_form, placeholder_text="Código / SKU", width=120)
        self.inv_codigo.pack(side="left", padx=4)

        self.inv_nombre = ctk.CTkEntry(fila_form, placeholder_text="Nombre del Producto", width=200)
        self.inv_nombre.pack(side="left", padx=4)

        self.inv_categoria = ctk.CTkComboBox(fila_form, values=["MICAS", "FUNDAS", "CARGADORES", "CABLES / AUDIFONOS", "REFACCIONES", "GENERAL"], width=140)
        self.inv_categoria.set("GENERAL")
        self.inv_categoria.pack(side="left", padx=4)

        self.inv_costo = ctk.CTkEntry(fila_form, placeholder_text="Costo ($)", width=75)
        self.inv_costo.pack(side="left", padx=4)

        self.inv_precio = ctk.CTkEntry(fila_form, placeholder_text="Precio ($)", width=75)
        self.inv_precio.pack(side="left", padx=4)

        self.inv_stock = ctk.CTkEntry(fila_form, placeholder_text="Stock", width=60)
        self.inv_stock.pack(side="left", padx=4)

        self.reg_acento_btn(ctk.CTkButton(fila_form, text="➕ Agregar", width=85, font=ctk.CTkFont(weight="bold"), command=self.agregar_producto_inv)).pack(side="left", padx=4)

        fila_tools = ctk.CTkFrame(top_bar, fg_color="transparent")
        fila_tools.pack(padx=8, pady=(0, 6), fill="x")

        ctk.CTkButton(fila_tools, text="🗑️ Eliminar", fg_color="#ff5252", hover_color="#c62828", text_color="white", width=130, command=self.eliminar_producto_inv).pack(side="left", padx=4)
        ctk.CTkButton(fila_tools, text="✏️ Editar", fg_color="#2979ff", hover_color="#1565c0", text_color="white", width=120, command=self.editar_producto_inv).pack(side="left", padx=4)
        ctk.CTkButton(fila_tools, text="📥 Importar", fg_color="#00897b", hover_color="#00695c", text_color="white", width=120, command=self.importar_inventario_csv).pack(side="left", padx=4)
        ctk.CTkButton(fila_tools, text="📤 Exportar", fg_color="#43a047", hover_color="#2e7d32", text_color="white", width=120, command=self.exportar_inventario_csv).pack(side="left", padx=4)
        ctk.CTkButton(fila_tools, text="⚙️ Columnas", fg_color="#424242", hover_color="#616161", text_color="white", width=100, command=self.abrir_selector_columnas_inv).pack(side="right", padx=4)

        self.inv_table_frame = ctk.CTkFrame(left_inv_pane)
        self.inv_table_frame.pack(pady=5, fill="both", expand=True)

        right_qr_pane = self.reg_panel(ctk.CTkFrame(inv_main_split, border_color="#333", border_width=1, width=220))
        right_qr_pane.pack(side="right", fill="y", padx=5, pady=2)
        right_qr_pane.pack_propagate(False)

        self.reg_acento_texto(ctk.CTkLabel(right_qr_pane, text="📱 Códigos QR Móviles", font=ctk.CTkFont(size=13, weight="bold"))).pack(pady=8)

        ctk.CTkLabel(right_qr_pane, text="Alta de Inventario:", font=ctk.CTkFont(size=11)).pack()
        url_inv = f"http://{obtener_ip_local()}:5000/inventario-movil"
        qr1 = qrcode.QRCode(box_size=3, border=1)
        qr1.add_data(url_inv)
        qr1.make(fit=True)
        qr1.make_image(fill_color="black", back_color="white").save("temp_qr_inv.png")
        self.qr_inv_tk = ImageTk.PhotoImage(Image.open("temp_qr_inv.png"))
        ctk.CTkLabel(right_qr_pane, image=self.qr_inv_tk, text="").pack(pady=2)

        ctk.CTkLabel(right_qr_pane, text="Entrada Stock (Escáner):", font=ctk.CTkFont(size=11), text_color="#FFB300").pack(pady=(10, 0))
        url_stock = f"http://{obtener_ip_local()}:5000/stock-movil"
        qr2 = qrcode.QRCode(box_size=3, border=1)
        qr2.add_data(url_stock)
        qr2.make(fit=True)
        qr2.make_image(fill_color="black", back_color="white").save("temp_qr_stock.png")
        self.qr_stock_tk = ImageTk.PhotoImage(Image.open("temp_qr_stock.png"))
        ctk.CTkLabel(right_qr_pane, image=self.qr_stock_tk, text="").pack(pady=2)

        self.construir_tabla_inventario()
        self.cargar_datos_inventario()

    def construir_tabla_inventario(self):
        for w in self.inv_table_frame.winfo_children():
            w.destroy()

        cols_cfg = self.cfg.get("inv_cols_visibles", DEFAULT_CONFIG["inv_cols_visibles"])
        columnas_activas = [col for col, activo in cols_cfg.items() if activo]
        if not columnas_activas:
            columnas_activas = ["ID", "Producto", "Precio", "Stock"]

        self.columnas_inv_actuales = columnas_activas

        anchos = {
            "ID": 50,
            "Código": 110,
            "Producto": 240,
            "Categoría": 130,
            "Costo": 90,
            "Precio": 90,
            "Stock": 70
        }

        self.tree_inv = ttk.Treeview(self.inv_table_frame, columns=columnas_activas, show="headings", height=13)
        for col in columnas_activas:
            self.tree_inv.heading(col, text=col, anchor="center")
            self.tree_inv.column(col, width=anchos.get(col, 100), anchor="center")

        self.tree_inv.bind("<Double-1>", lambda e: self.editar_producto_inv())
        self.tree_inv.pack(side="left", fill="both", expand=True)

    def cargar_datos_inventario(self):
        if not hasattr(self, "tree_inv"):
            return
        for row in self.tree_inv.get_children():
            self.tree_inv.delete(row)

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT id, codigo, nombre, categoria, costo_compra, precio, stock FROM inventario ORDER BY id DESC")
        for row in cursor.fetchall():
            mapa_valores = {
                "ID": row[0],
                "Código": row[1] or "-",
                "Producto": row[2],
                "Categoría": row[3] or "GENERAL",
                "Costo": f"${(row[4] or 0.0):.2f}",
                "Precio": f"${(row[5] or 0.0):.2f}",
                "Stock": row[6]
            }
            valores_fila = [mapa_valores[col] for col in self.columnas_inv_actuales]
            self.tree_inv.insert("", "end", values=valores_fila, iid=str(row[0]))
        conn.close()

    def agregar_producto_inv(self):
        cod = limpiar_acentos(self.inv_codigo.get().strip())
        nom = limpiar_acentos(self.inv_nombre.get().strip())
        cat = limpiar_acentos(self.inv_categoria.get().strip())
        cos_s = self.inv_costo.get().strip() or "0"
        pre_s = self.inv_precio.get().strip()
        stk_s = self.inv_stock.get().strip()

        if not nom or not pre_s or not stk_s:
            messagebox.showerror("Error", "Rellena al menos Nombre, Precio y Stock.")
            return
        try:
            costo = float(cos_s)
            precio = float(pre_s)
            stock = int(stk_s)
        except ValueError:
            messagebox.showerror("Error", "Costo, Precio y Stock deben ser numéricos.")
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        if cod:
            cursor.execute("SELECT id FROM inventario WHERE codigo = ?", (cod,))
            if cursor.fetchone():
                if not messagebox.askyesno("Código Duplicado", f"El código/QR '{cod}' ya está registrado.\n¿Deseas agregarlo de todos modos?"):
                    conn.close()
                    return

        cursor.execute("INSERT INTO inventario (codigo, nombre, categoria, costo_compra, precio, stock) VALUES (?, ?, ?, ?, ?, ?)",
                       (cod, nom, cat, costo, precio, stock))
        conn.commit()
        conn.close()

        self.inv_codigo.delete(0, 'end')
        self.inv_nombre.delete(0, 'end')
        self.inv_costo.delete(0, 'end')
        self.inv_precio.delete(0, 'end')
        self.inv_stock.delete(0, 'end')
        self.cargar_datos_inventario()
        messagebox.showinfo("Éxito", "Producto agregado al inventario.")

    def editar_producto_inv(self):
        sel = self.tree_inv.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona un producto de la tabla para editar.")
            return
        prod_id = int(sel[0])

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT codigo, nombre, categoria, costo_compra, precio, stock, foto_path FROM inventario WHERE id = ?", (prod_id,))
        prod = cursor.fetchone()
        conn.close()
        if not prod:
            return

        win = VentanaModalCentrada(self, f"Editar Producto #{prod_id}", 460, 520)

        campos = {}
        etiquetas = [
            ("Código / SKU:", prod[0] or ""), 
            ("Producto:", prod[1] or ""), 
            ("Categoría:", prod[2] or "GENERAL"),
            ("Costo Compra ($):", str(prod[3] or 0.0)), 
            ("Precio Venta ($):", str(prod[4] or 0.0)), 
            ("Stock:", str(prod[5] or 0))
        ]

        for lbl_txt, val in etiquetas:
            f = ctk.CTkFrame(win, fg_color="transparent")
            f.pack(fill="x", padx=20, pady=4)
            ctk.CTkLabel(f, text=lbl_txt, width=130, anchor="e").pack(side="left", padx=5)
            ent = ctk.CTkEntry(f, width=220)
            ent.insert(0, val)
            ent.pack(side="left", padx=5)
            campos[lbl_txt] = ent

        foto_estado = {"path": prod[6] or ""}
        
        f_foto = ctk.CTkFrame(win, fg_color="transparent")
        f_foto.pack(fill="x", padx=20, pady=6)
        ctk.CTkLabel(f_foto, text="Fotografía:", width=130, anchor="e").pack(side="left", padx=5)

        lbl_thumb = ctk.CTkLabel(f_foto, text="[Sin Vista Previa]", width=60, height=60)
        lbl_thumb.pack(side="left", padx=2)

        def actualizar_miniatura():
            if foto_estado["path"] and os.path.exists(foto_estado["path"]):
                try:
                    p_img = Image.open(foto_estado["path"])
                    p_img = ImageOps.exif_transpose(p_img)
                    c_img = ctk.CTkImage(light_image=p_img, dark_image=p_img, size=(55, 55))
                    lbl_thumb.configure(image=c_img, text="")
                    lbl_thumb.image = c_img
                except:
                    lbl_thumb.configure(text="[Error]")
            else:
                lbl_thumb.configure(image="", text="[Sin Foto]")

        actualizar_miniatura()

        btns_foto_frame = ctk.CTkFrame(f_foto, fg_color="transparent")
        btns_foto_frame.pack(side="left", padx=5)

        def cambiar_foto_producto():
            nueva_ruta = filedialog.askopenfilename(title="Seleccionar foto", filetypes=[("Imágenes", "*.png *.jpg *.jpeg")])
            if nueva_ruta:
                foto_estado["path"] = nueva_ruta
                actualizar_miniatura()

        def rotar_foto_producto():
            if foto_estado["path"] and os.path.exists(foto_estado["path"]):
                try:
                    with Image.open(foto_estado["path"]) as im:
                        im = ImageOps.exif_transpose(im)
                        im_rotada = im.rotate(-90, expand=True)
                        im_rotada.save(foto_estado["path"])
                    actualizar_miniatura()
                    messagebox.showinfo("Éxito", "Imagen rotada 90° correctamente.")
                except Exception as e:
                    messagebox.showerror("Error", f"No se pudo rotar: {e}")
            else:
                messagebox.showwarning("Aviso", "No hay ninguna imagen cargada para rotar.")

        ctk.CTkButton(btns_foto_frame, text="📁 Cambiar", width=95, command=cambiar_foto_producto).pack(pady=2)
        ctk.CTkButton(btns_foto_frame, text="🔄 Rotar 90°", width=95, fg_color="#ff9800", hover_color="#f57c00", text_color="black", command=rotar_foto_producto).pack(pady=2)

        def guardar_edicion():
            try:
                c_val = float(campos["Costo Compra ($):"].get().strip() or 0)
                p_val = float(campos["Precio Venta ($):"].get().strip())
                s_val = int(campos["Stock:"].get().strip())
            except ValueError:
                messagebox.showerror("Error", "Valores numéricos inválidos.")
                return

            conn_u = sqlite3.connect(DB_FILE)
            cur_u = conn_u.cursor()
            cur_u.execute("""
                UPDATE inventario SET codigo=?, nombre=?, categoria=?, costo_compra=?, precio=?, stock=?, foto_path=? WHERE id=?
            """, (
                limpiar_acentos(campos["Código / SKU:"].get().strip()),
                limpiar_acentos(campos["Producto:"].get().strip()),
                limpiar_acentos(campos["Categoría:"].get().strip()),
                c_val, p_val, s_val, foto_estado["path"], prod_id
            ))
            conn_u.commit()
            conn_u.close()
            self.cargar_datos_inventario()
            win.destroy()

        ctk.CTkButton(win, text="💾 Guardar Cambios", fg_color=self.cfg["color_acento"], text_color="black", font=ctk.CTkFont(weight="bold"), command=guardar_edicion).pack(pady=15)

    def eliminar_producto_inv(self):
        sel = self.tree_inv.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona un producto para eliminar.")
            return
        prod_id = int(sel[0])
        if not messagebox.askyesno("Confirmar", "¿Eliminar el producto seleccionado del inventario?"):
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM inventario WHERE id = ?", (prod_id,))
        conn.commit()
        conn.close()
        self.cargar_datos_inventario()

    def exportar_inventario_csv(self):
        ruta = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("Archivo Excel CSV", "*.csv")], initialfile="Inventario_MTF.csv")
        if not ruta:
            return
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT id, codigo, nombre, categoria, costo_compra, precio, stock FROM inventario ORDER BY id ASC")
        filas = cursor.fetchall()
        conn.close()

        with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Codigo", "Producto", "Categoria", "Costo_Compra", "Precio_Venta", "Stock"])
            writer.writerows(filas)
        messagebox.showinfo("Exportado", f"Inventario exportado correctamente a:\n{ruta}\n\nPuedes abrirlo directamente en Microsoft Excel.")

    def importar_inventario_csv(self):
        ruta = filedialog.askopenfilename(title="Seleccionar lista CSV / Excel", filetypes=[("Archivos CSV", "*.csv"), ("Todos los archivos", "*.*")])
        if not ruta:
            return
        try:
            importados = 0
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            with open(ruta, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    nombre = limpiar_acentos((row.get("Producto") or row.get("Nombre") or row.get("producto") or "").strip())
                    if not nombre:
                        continue
                    codigo = limpiar_acentos((row.get("Codigo") or row.get("SKU") or row.get("QR") or "").strip())
                    categoria = limpiar_acentos((row.get("Categoria") or "GENERAL").strip())
                    try:
                        costo = float(row.get("Costo_Compra") or row.get("Costo") or 0)
                        precio = float(row.get("Precio_Venta") or row.get("Precio") or 0)
                        stock = int(float(row.get("Stock") or 0))
                    except ValueError:
                        continue
                    cursor.execute("INSERT INTO inventario (codigo, nombre, categoria, costo_compra, precio, stock) VALUES (?, ?, ?, ?, ?, ?)",
                                   (codigo, nombre, categoria, costo, precio, stock))
                    importados += 1
            conn.commit()
            conn.close()
            self.cargar_datos_inventario()
            messagebox.showinfo("Importación Completa", f"Se importaron {importados} productos al inventario.")
        except Exception as e:
            messagebox.showerror("Error al Importar", f"Verifica que el archivo tenga columnas como Producto, Precio, Stock:\n{e}")

    def abrir_selector_columnas_inv(self):
        win = VentanaModalCentrada(self, "Personalizar Columnas", 320, 340)

        ctk.CTkLabel(win, text="Selecciona las columnas visibles:", font=ctk.CTkFont(weight="bold")).pack(pady=10)
        vars_cols = {}
        cols_actuales = self.cfg.get("inv_cols_visibles", DEFAULT_CONFIG["inv_cols_visibles"])

        for col, estado in cols_actuales.items():
            var = ctk.BooleanVar(value=estado)
            ctk.CTkCheckBox(win, text=col, variable=var).pack(anchor="w", padx=40, pady=5)
            vars_cols[col] = var

        def aplicar_cols():
            for col, var in vars_cols.items():
                self.cfg["inv_cols_visibles"][col] = var.get()
            guardar_config(self.cfg)
            self.construir_tabla_inventario()
            self.cargar_datos_inventario()
            win.destroy()

        ctk.CTkButton(win, text="Aplicar Columnas", fg_color=self.cfg["color_acento"], text_color="black", font=ctk.CTkFont(weight="bold"), command=aplicar_cols).pack(pady=15)

    def setup_tab_equipos(self, parent):
        self.reg_acento_texto(ctk.CTkLabel(parent, text="📂 Historial de Equipos [F4]", font=ctk.CTkFont(size=16, weight="bold"))).pack(pady=5)

        search_frame = ctk.CTkFrame(parent, fg_color="transparent")
        search_frame.pack(anchor="center", pady=5)

        ctk.CTkLabel(search_frame, text="Buscar:").pack(side="left", padx=5)
        self.ent_buscar_eq = ctk.CTkEntry(search_frame, placeholder_text="Cliente, modelo...", width=260)
        self.ent_buscar_eq.pack(side="left", padx=5)
        self.ent_buscar_eq.bind("<Return>", lambda e: self.cargar_datos_equipos())

        ctk.CTkButton(search_frame, text="Filtrar", width=80, command=self.cargar_datos_equipos).pack(side="left", padx=5)

        status_frame = ctk.CTkFrame(parent, fg_color="transparent")
        status_frame.pack(anchor="center", pady=5)

        self.reg_acento_texto(ctk.CTkLabel(status_frame, text="Cambiar estado:")).pack(side="left", padx=5)
        estados_posibles = ["Recibido / En Diagnostico", "En Espera de Refacción", "En Reparación Activa", "¡Listo para Entregar!", "Entregado al Cliente"]
        self.combo_estado = ctk.CTkComboBox(status_frame, values=estados_posibles, width=200)
        self.combo_estado.pack(side="left", padx=5)
        self.reg_acento_btn(ctk.CTkButton(status_frame, text="Actualizar Estado", width=120, font=ctk.CTkFont(weight="bold"), command=self.actualizar_estado_equipo)).pack(side="left", padx=5)

        # Panel de botones de acción para la tabla de equipos en [F4]
        acciones_eq_frame = ctk.CTkFrame(parent, fg_color="transparent")
        acciones_eq_frame.pack(anchor="center", pady=5)

        ctk.CTkButton(acciones_eq_frame, text="🖨️ Reimprimir Ticket", fg_color="#00897b", text_color="white", font=ctk.CTkFont(weight="bold"), command=self.reimprimir_ticket_seleccionado).pack(side="left", padx=5)
        ctk.CTkButton(acciones_eq_frame, text="🗑️ Eliminar Orden", fg_color="#ff5252", text_color="white", font=ctk.CTkFont(weight="bold"), command=self.eliminar_equipo_historial).pack(side="left", padx=5)

        table_frame = ctk.CTkFrame(parent)
        table_frame.pack(padx=10, pady=5, fill="both", expand=True)

        columns = ("ID", "Fecha", "Cliente", "Modelo", "Costo", "Anticipo", "Restante", "Estado")
        self.tree_eq = ttk.Treeview(table_frame, columns=columns, show="headings", height=11)
        for col in columns:
            self.tree_eq.heading(col, text=col, anchor="center")
            self.tree_eq.column(col, width=50 if col == "ID" else 110, anchor="center")

        self.tree_eq.pack(side="left", fill="both", expand=True)
        self.cargar_datos_equipos()

    def cargar_datos_equipos(self):
        for row in self.tree_eq.get_children():
            self.tree_eq.delete(row)

        query = self.ent_buscar_eq.get().strip()
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        if query:
            cursor.execute('SELECT id, fecha, cliente, modelo, costo, anticipo, restante, estado FROM tickets WHERE cliente LIKE ? OR modelo LIKE ? ORDER BY id DESC', (f'%{query}%', f'%{query}%'))
        else:
            cursor.execute('SELECT id, fecha, cliente, modelo, costo, anticipo, restante, estado FROM tickets ORDER BY id DESC')

        for row in cursor.fetchall():
            self.tree_eq.insert("", "end", values=(row[0], row[1], row[2], row[3], f"${row[4]:.2f}", f"${row[5]:.2f}", f"${row[6]:.2f}", row[7]))
        conn.close()

    def actualizar_estado_equipo(self):
        sel = self.tree_eq.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona un equipo.")
            return
        ticket_id = self.tree_eq.item(sel)['values'][0]
        nuevo_estado = self.combo_estado.get()

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("UPDATE tickets SET estado = ? WHERE id = ?", (nuevo_estado, ticket_id))
        conn.commit()
        conn.close()
        messagebox.showinfo("Actualizado", f"Equipo #{ticket_id} actualizado a: {nuevo_estado}")
        self.cargar_datos_equipos()

    def reimprimir_ticket_seleccionado(self):
        sel = self.tree_eq.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona una orden del historial para reimprimir.")
            return
        ticket_id = self.tree_eq.item(sel)['values'][0]

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT id, fecha, cliente, telefono, tipo, marca, modelo, clave, falla, costo, anticipo, restante, estado FROM tickets WHERE id = ?", (ticket_id,))
        row = cursor.fetchone()
        conn.close()

        if not row:
            messagebox.showerror("Error", "No se encontró la orden en la base de datos.")
            return

        datos = {
            "fecha": row[1],
            "cliente": row[2],
            "telefono": row[3],
            "tipo": row[4],
            "marca": row[5],
            "modelo": row[6],
            "clave": row[7],
            "falla": row[8],
            "costo": row[9],
            "anticipo": row[10],
            "restante": row[11]
        }
        enlace_qr = f"http://{obtener_ip_local()}:5000/estado/{ticket_id}"

        cfg_taller = {
            **self.cfg,
            "impresora": self.cfg.get("impresora_taller", ""),
            "modelo_impresora": self.cfg.get("modelo_impresora_taller", "POS-58 (Genérica 58mm)"),
            "abrir_caja": self.cfg.get("abrir_caja_taller", False)
        }

        try:
            imprimir_ticket_termico(datos, ticket_id, cfg_taller, enlace_qr)
            messagebox.showinfo("Reimpresión", f"Orden #{ticket_id} reimpresa correctamente.")
        except Exception as e:
            messagebox.showerror("Error al Imprimir", str(e))

    def eliminar_equipo_historial(self):
        sel = self.tree_eq.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona una orden para eliminar.")
            return
        ticket_id = self.tree_eq.item(sel)['values'][0]

        if not messagebox.askyesno("Confirmar Eliminación", f"¿Estás seguro de eliminar permanentemente la Orden #{ticket_id}?"):
            return

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM tickets WHERE id = ?", (ticket_id,))
        conn.commit()
        conn.close()
        self.cargar_datos_equipos()
        messagebox.showinfo("Eliminado", f"Orden #{ticket_id} eliminada del historial.")

    def setup_tab_ventas_hist(self, parent):
        self.reg_acento_texto(ctk.CTkLabel(parent, text="📊 Historial de Ventas y Corte de Caja [F5]", font=ctk.CTkFont(size=16, weight="bold"))).pack(pady=5)

        self.reg_acento_btn(ctk.CTkButton(parent, text="💵 GENERAR CORTE DE CAJA DIARIO", font=ctk.CTkFont(weight="bold", size=14), height=45, command=self.generar_corte_caja)).pack(pady=10)

        table_frame = ctk.CTkFrame(parent)
        table_frame.pack(padx=10, pady=5, fill="both", expand=True)

        columns = ("ID", "Fecha", "Productos / Detalle", "Monto", "Método")
        self.tree_ventas = ttk.Treeview(table_frame, columns=columns, show="headings", height=12)
        for col in columns:
            self.tree_ventas.heading(col, text=col, anchor="center")
            self.tree_ventas.column(col, width=70 if col == "ID" else (300 if "Detalle" in col else 120), anchor="center")

        self.tree_ventas.pack(side="left", fill="both", expand=True)
        self.cargar_datos_ventas()

    def cargar_datos_ventas(self):
        for row in self.tree_ventas.get_children():
            self.tree_ventas.delete(row)
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT id, fecha, productos, monto, metodo_pago FROM ventas ORDER BY id DESC")
        for row in cursor.fetchall():
            self.tree_ventas.insert("", "end", values=(row[0], row[1], row[2], f"${row[3]:.2f}", row[4]))
        conn.close()

    def generar_corte_caja(self):
        fecha_hoy = datetime.now().strftime("%d/%m/%Y")
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*), SUM(anticipo) FROM tickets WHERE fecha LIKE ?", (f"{fecha_hoy}%",))
        res_t = cursor.fetchone()
        reps, tot_taller = res_t[0] or 0, res_t[1] or 0.0

        cursor.execute("SELECT COUNT(*), SUM(monto) FROM ventas WHERE fecha LIKE ?", (f"{fecha_hoy}%",))
        res_v = cursor.fetchone()
        ventas_num, tot_ventas = res_v[0] or 0, res_v[1] or 0.0
        
        conn.close()

        total = tot_taller + tot_ventas
        mensaje = (
            f"=== CORTE DE CAJA DIARIO ({fecha_hoy}) ===\n\n"
            f"🛠️ Reparaciones Recibidas: {reps} (${tot_taller:.2f})\n"
            f"⚡ Ventas de Accesorios: {ventas_num} (${tot_ventas:.2f})\n"
            f"----------------------------------------\n"
            f"💵 TOTAL EN CAJA:  ${total:.2f}"
        )
        messagebox.showinfo("Corte de Caja MTF", mensaje)

    def setup_tab_settings(self, parent):
        self.reg_acento_texto(ctk.CTkLabel(parent, text="⚙️ Centro de Configuración y Ajustes [F6]", font=ctk.CTkFont(size=16, weight="bold"))).pack(pady=5)

        self.settings_tabview = ctk.CTkTabview(parent, fg_color=self.cfg["color_fondo_panel"], segmented_button_selected_color=self.cfg["color_acento"])
        self.settings_tabview.pack(padx=10, pady=5, fill="both", expand=True)

        sub_negocio = self.settings_tabview.add("🏢 Negocio")
        sub_tema = self.settings_tabview.add("🎨 Tema y Colores")
        sub_ticket_taller = self.settings_tabview.add("🎫 Ticket Taller")
        sub_ticket_pos = self.settings_tabview.add("🎫 Ticket POS")
        sub_recepcion = self.settings_tabview.add("📥 Recepción")
        sub_pos_ajustes = self.settings_tabview.add("⚡ POS Carrito")
        sub_inventario = self.settings_tabview.add("📦 Inventario")
        sub_historial = self.settings_tabview.add("📂 Historial")

        def crear_frame_grid_ajuste(sub_tab):
            f = ctk.CTkScrollableFrame(sub_tab, fg_color="transparent")
            f.pack(fill="both", expand=True, padx=10, pady=10)
            inner = ctk.CTkFrame(f, fg_color="transparent")
            inner.pack(anchor="center", pady=10)
            return inner

        def agregar_ajuste_grid(parent_frame, label_text, widget, non_local_counter):
            lbl = ctk.CTkLabel(parent_frame, text=label_text, width=230, anchor="e")
            lbl.grid(row=non_local_counter[0], column=0, padx=8, pady=5, sticky="e")
            widget.grid(row=non_local_counter[0], column=1, padx=8, pady=5, sticky="w")
            non_local_counter[0] += 1
            return widget

        f_neg = crear_frame_grid_ajuste(sub_negocio)
        cnt_neg = [0]
        self.ent_taller = agregar_ajuste_grid(f_neg, "Nombre del Taller:", ctk.CTkEntry(f_neg, width=320), cnt_neg)
        self.ent_taller.insert(0, self.cfg.get("nombre_taller", ""))

        self.ent_sub = agregar_ajuste_grid(f_neg, "Subtítulo Comercial:", ctk.CTkEntry(f_neg, width=320), cnt_neg)
        self.ent_sub.insert(0, self.cfg.get("subtitulo", ""))

        self.ent_dir = agregar_ajuste_grid(f_neg, "Dirección:", ctk.CTkEntry(f_neg, width=320), cnt_neg)
        self.ent_dir.insert(0, self.cfg.get("direccion", ""))

        self.ent_tel_taller = agregar_ajuste_grid(f_neg, "Teléfono:", ctk.CTkEntry(f_neg, width=320), cnt_neg)
        self.ent_tel_taller.insert(0, self.cfg.get("telefono_taller", ""))

        lbl_logo_title = self.reg_acento_texto(ctk.CTkLabel(f_neg, text="Logotipo Monocromático para Tickets:", font=ctk.CTkFont(weight="bold")))
        lbl_logo_title.grid(row=cnt_neg[0], column=0, columnspan=2, padx=8, pady=(15, 2))
        cnt_neg[0] += 1

        logo_box = ctk.CTkFrame(f_neg, fg_color="transparent")
        logo_box.grid(row=cnt_neg[0], column=0, columnspan=2, padx=8, pady=5)
        cnt_neg[0] += 1

        self.lbl_logo_path = self.reg_acento_texto(ctk.CTkLabel(logo_box, text=self.cfg.get("logo_path", "Ningún archivo seleccionado")))
        self.lbl_logo_path.pack(side="left", padx=5)
        ctk.CTkButton(logo_box, text="📂 Seleccionar Logotipo", command=self.seleccionar_logo).pack(side="left", padx=5)

        self.chk_grafico_var = ctk.BooleanVar(value=self.cfg.get("imprimir_grafico", False))
        chk_graf = ctk.CTkCheckBox(f_neg, text="Imprimir logotipo gráfico en tickets térmicos", variable=self.chk_grafico_var)
        chk_graf.grid(row=cnt_neg[0], column=0, columnspan=2, padx=8, pady=10)

        f_tema = crear_frame_grid_ajuste(sub_tema)
        cnt_tema = [0]
        opciones_temas = list(TEMAS_PREDEFINIDOS.keys()) + ["Personalizado"]
        self.combo_tema = ctk.CTkComboBox(f_tema, values=opciones_temas, width=300, command=self.seleccionar_preset_tema)
        self.combo_tema.set(self.cfg.get("tema_color", "Matrix Green (#00FF88)"))
        agregar_ajuste_grid(f_tema, "Tema Predefinido (Cambio en Vivo):", self.combo_tema, cnt_tema)

        self.btn_pick_acento = ctk.CTkButton(f_tema, text=self.cfg["color_acento"], fg_color=self.cfg["color_acento"], text_color="black", width=200,
                                             command=lambda: self.elegir_color_individual("color_acento", "Color Principal / Neón"))
        agregar_ajuste_grid(f_tema, "Color Principal / Neón:", self.btn_pick_acento, cnt_tema)

        self.btn_pick_hover = ctk.CTkButton(f_tema, text=self.cfg["color_hover"], fg_color=self.cfg["color_hover"], text_color="white", width=200,
                                            command=lambda: self.elegir_color_individual("color_hover", "Color Secundario / Hover"))
        agregar_ajuste_grid(f_tema, "Color Secundario / Hover:", self.btn_pick_hover, cnt_tema)

        self.btn_pick_app = ctk.CTkButton(f_tema, text=self.cfg["color_fondo_app"], fg_color=self.cfg["color_fondo_app"], text_color="white", width=200,
                                          command=lambda: self.elegir_color_individual("color_fondo_app", "Fondo General de Ventana"))
        agregar_ajuste_grid(f_tema, "Fondo General de Ventana:", self.btn_pick_app, cnt_tema)

        self.btn_pick_panel = ctk.CTkButton(f_tema, text=self.cfg["color_fondo_panel"], fg_color=self.cfg["color_fondo_panel"], text_color="white", width=200,
                                            command=lambda: self.elegir_color_individual("color_fondo_panel", "Fondo de Tarjetas / Paneles"))
        agregar_ajuste_grid(f_tema, "Fondo de Tarjetas / Paneles:", self.btn_pick_panel, cnt_tema)

        ctk.CTkLabel(f_tema, text="Los cambios de color se aplican al momento. Pulsa 'Guardar Configuración' abajo para conservarlos.", text_color="gray").grid(row=cnt_tema[0], column=0, columnspan=2, pady=10)

        f_tt = crear_frame_grid_ajuste(sub_ticket_taller)
        cnt_tt = [0]
        ctk.CTkLabel(f_tt, text="Política y Garantía (Ticket de Taller):", font=ctk.CTkFont(weight="bold")).grid(row=cnt_tt[0], column=0, columnspan=2, pady=5)
        cnt_tt[0] += 1
        self.txt_pol_taller = ctk.CTkTextbox(f_tt, width=450, height=90)
        self.txt_pol_taller.grid(row=cnt_tt[0], column=0, columnspan=2, pady=5)
        self.txt_pol_taller.insert("0.0", self.cfg.get("politica_taller", ""))
        cnt_tt[0] += 1

        impresoras = [p[2] for p in win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)]
        self.combo_imp_taller = ctk.CTkComboBox(f_tt, values=impresoras if impresoras else ["Sin impresoras"], width=300)
        if self.cfg.get("impresora_taller") in impresoras:
            self.combo_imp_taller.set(self.cfg.get("impresora_taller"))
        agregar_ajuste_grid(f_tt, "Impresora Taller:", self.combo_imp_taller, cnt_tt)

        self.combo_modelo_taller = ctk.CTkComboBox(f_tt, values=["POS-58 (Genérica 58mm)", "POS-80 (Genérica 80mm)", "EPSON TM-T20II / TM-T88"], width=300)
        self.combo_modelo_taller.set(self.cfg.get("modelo_impresora_taller", "POS-58 (Genérica 58mm)"))
        agregar_ajuste_grid(f_tt, "Modelo Impresora Taller:", self.combo_modelo_taller, cnt_tt)

        self.chk_caja_taller_var = ctk.BooleanVar(value=self.cfg.get("abrir_caja_taller", False))
        chk_cj_t = ctk.CTkCheckBox(f_tt, text="Abrir cajón de dinero automáticamente al registrar taller", variable=self.chk_caja_taller_var)
        chk_cj_t.grid(row=cnt_tt[0], column=0, columnspan=2, pady=10)

        f_tp = crear_frame_grid_ajuste(sub_ticket_pos)
        cnt_tp = [0]
        ctk.CTkLabel(f_tp, text="Política de Cambios (Ticket Accesorios POS):", font=ctk.CTkFont(weight="bold")).grid(row=cnt_tp[0], column=0, columnspan=2, pady=5)
        cnt_tp[0] += 1
        self.txt_pol_pos = ctk.CTkTextbox(f_tp, width=450, height=90)
        self.txt_pol_pos.grid(row=cnt_tp[0], column=0, columnspan=2, pady=5)
        self.txt_pol_pos.insert("0.0", self.cfg.get("politica_pos", ""))
        cnt_tp[0] += 1

        self.combo_imp_pos = ctk.CTkComboBox(f_tp, values=impresoras if impresoras else ["Sin impresoras"], width=300)
        if self.cfg.get("impresora_pos") in impresoras:
            self.combo_imp_pos.set(self.cfg.get("impresora_pos"))
        agregar_ajuste_grid(f_tp, "Impresora POS:", self.combo_imp_pos, cnt_tp)

        self.combo_modelo_pos = ctk.CTkComboBox(f_tp, values=["POS-58 (Genérica 58mm)", "POS-80 (Genérica 80mm)", "EPSON TM-T20II / TM-T88"], width=300)
        self.combo_modelo_pos.set(self.cfg.get("modelo_impresora_pos", "POS-58 (Genérica 58mm)"))
        agregar_ajuste_grid(f_tp, "Modelo Impresora POS:", self.combo_modelo_pos, cnt_tp)

        self.chk_caja_pos_var = ctk.BooleanVar(value=self.cfg.get("abrir_caja_pos", True))
        chk_cj_p = ctk.CTkCheckBox(f_tp, text="Abrir cajón de dinero automáticamente al cobrar POS", variable=self.chk_caja_pos_var)
        chk_cj_p.grid(row=cnt_tp[0], column=0, columnspan=2, pady=10)

        f_rec = crear_frame_grid_ajuste(sub_recepcion)
        cnt_rec = [0]
        self.combo_def_tipo = ctk.CTkComboBox(f_rec, values=["CELULAR", "CONSOLA", "LAPTOP / PC", "TABLET / IPAD"], width=300)
        self.combo_def_tipo.set(self.cfg.get("def_tipo_equipo", "CELULAR"))
        agregar_ajuste_grid(f_rec, "Tipo de Equipo Predeterminado:", self.combo_def_tipo, cnt_rec)

        self.combo_def_marca = ctk.CTkComboBox(f_rec, values=["APPLE", "SAMSUNG", "MOTOROLA", "XIAOMI", "HUAWEI", "SONY"], width=300)
        self.combo_def_marca.set(self.cfg.get("def_marca", "SAMSUNG"))
        agregar_ajuste_grid(f_rec, "Marca Predeterminada:", self.combo_def_marca, cnt_rec)

        f_pos_aj = crear_frame_grid_ajuste(sub_pos_ajustes)
        cnt_paj = [0]
        self.chk_escaner_var = ctk.BooleanVar(value=self.cfg.get("modo_escaner_rapido", True))
        chk_esc = ctk.CTkCheckBox(f_pos_aj, text="Habilitar enfoque rápido en buscador de inventario POS", variable=self.chk_escaner_var)
        chk_esc.grid(row=cnt_paj[0], column=0, columnspan=2, pady=10)

        f_inv = crear_frame_grid_ajuste(sub_inventario)
        cnt_inv = [0]
        self.ent_stock_bajo = ctk.CTkEntry(f_inv, width=300)
        self.ent_stock_bajo.insert(0, str(self.cfg.get("alerta_stock_bajo", 5)))
        agregar_ajuste_grid(f_inv, "Umbral de Alerta de Stock Bajo:", self.ent_stock_bajo, cnt_inv)

        self.chk_autosku_var = ctk.BooleanVar(value=self.cfg.get("auto_sku", True))
        chk_sku = ctk.CTkCheckBox(f_inv, text="Generar IDs secuenciales automáticos para nuevos productos", variable=self.chk_autosku_var)
        chk_sku.grid(row=cnt_inv[0], column=0, columnspan=2, pady=8)
        cnt_inv[0] += 1

        ctk.CTkButton(f_inv, text="⚙️ Configurar Columnas Visibles de Inventario", command=self.abrir_selector_columnas_inv).grid(row=cnt_inv[0], column=0, columnspan=2, pady=8)

        f_hist = crear_frame_grid_ajuste(sub_historial)
        cnt_hist = [0]
        self.combo_filtro_dias = ctk.CTkComboBox(f_hist, values=["Todos", "Hoy", "Últimos 7 días", "Último Mes"], width=300)
        self.combo_filtro_dias.set(self.cfg.get("filtro_historial_dias", "Todos"))
        agregar_ajuste_grid(f_hist, "Filtro Temporal Inicial en Historial:", self.combo_filtro_dias, cnt_hist)

        self.reg_acento_btn(ctk.CTkButton(parent, text="💾 GUARDAR CONFIGURACIÓN GENERAL", font=ctk.CTkFont(weight="bold", size=14), height=45, command=self.guardar_ajustes)).pack(pady=10)

    def seleccionar_logo(self):
        file_path = filedialog.askopenfilename(title="Seleccionar logotipo", filetypes=[("Archivos de Imagen", "*.png *.bmp")])
        if not file_path:
            return
        try:
            img = Image.open(file_path)
            w, h = img.size
            if w != 384:
                if not messagebox.askyesno("Advertencia de Tamaño", f"El ancho de tu imagen es de {w}px.\nSe recomienda un ancho exacto de 384 píxeles para 58mm.\n\n¿Deseas seleccionarla de todos modos?"):
                    return
            self.cfg["logo_path"] = file_path
            self.lbl_logo_path.configure(text=file_path)
            messagebox.showinfo("Éxito", "Logotipo cargado y validado correctamente.")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo leer la imagen:\n{e}")

    def guardar_ajustes(self):
        self.cfg["nombre_taller"] = self.ent_taller.get().strip()
        self.cfg["subtitulo"] = self.ent_sub.get().strip()
        self.cfg["direccion"] = self.ent_dir.get().strip()
        self.cfg["telefono_taller"] = self.ent_tel_taller.get().strip()
        self.cfg["imprimir_grafico"] = self.chk_grafico_var.get()
        
        self.cfg["tema_color"] = self.combo_tema.get()

        self.cfg["politica_taller"] = self.txt_pol_taller.get("0.0", "end-1c").strip()
        self.cfg["impresora_taller"] = self.combo_imp_taller.get()
        self.cfg["modelo_impresora_taller"] = self.combo_modelo_taller.get()
        self.cfg["abrir_caja_taller"] = self.chk_caja_taller_var.get()

        self.cfg["politica_pos"] = self.txt_pol_pos.get("0.0", "end-1c").strip()
        self.cfg["impresora_pos"] = self.combo_imp_pos.get()
        self.cfg["modelo_impresora_pos"] = self.combo_modelo_pos.get()
        self.cfg["abrir_caja_pos"] = self.chk_caja_pos_var.get()

        self.cfg["def_tipo_equipo"] = self.combo_def_tipo.get()
        self.cfg["def_marca"] = self.combo_def_marca.get()
        self.cfg["modo_escaner_rapido"] = self.chk_escaner_var.get()
        self.cfg["auto_sku"] = self.chk_autosku_var.get()
        self.cfg["filtro_historial_dias"] = self.combo_filtro_dias.get()

        try:
            self.cfg["alerta_stock_bajo"] = int(self.ent_stock_bajo.get().strip() or 5)
        except ValueError:
            self.cfg["alerta_stock_bajo"] = 5

        guardar_config(self.cfg)
        self.aplicar_tema_en_vivo()
        messagebox.showinfo("Guardado", "¡Ajustes y colores de IP Android guardados correctamente!")

    def al_cerrar(self):
        self.cfg["window_geometry"] = self.geometry()
        guardar_config(self.cfg)
        self.destroy()

if __name__ == "__main__":
    threading.Thread(target=verificar_actualizacion_automatica, daemon=True).start()
    
    app = AppMiTaFa()
    app.mainloop()