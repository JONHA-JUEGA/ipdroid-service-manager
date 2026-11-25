import win32print
from datetime import datetime
import os
from PIL import Image

def limpiar_acentos(texto):
    reemplazos = (
        ("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"),
        ("Á", "A"), ("É", "E"), ("Í", "I"), ("Ó", "O"), ("Ú", "U"),
        ("ñ", "n"), ("Ñ", "N"), ("¿", ""), ("¡", "")
    )
    for a, b in reemplazos:
        texto = texto.replace(a, b)
    return texto

def capitalizar(texto):
    if not texto:
        return ""
    return " ".join([word.capitalize() for word in texto.split()])

def generar_comando_qr(url):
    data = url.encode('ascii')
    store_len = len(data) + 3
    pL = store_len % 256
    pH = store_len // 256
    
    cmd_modelo = b'\x1d\x28\x6b\x04\x00\x31\x41\x32\x00'
    cmd_tamano = b'\x1d\x28\x6b\x03\x00\x31\x43\x04'
    cmd_error = b'\x1d\x28\x6b\x03\x00\x31\x45\x30'
    cmd_almacenar = bytes([0x1d, 0x28, 0x6b, pL, pH, 0x31, 0x50, 0x30]) + data
    cmd_imprimir = b'\x1d\x28\x6b\x03\x00\x31\x51\x30'
    
    return cmd_modelo + cmd_tamano + cmd_error + cmd_almacenar + cmd_imprimir

def obtener_bytes_logo(image_path, cfg):
    if not image_path or not os.path.exists(image_path):
        return b""
    try:
        modelo = cfg.get("modelo_impresora", "POS-58 (Genérica 58mm)")
        basewidth = 576 if ("80" in modelo or "TM-T88" in modelo) else 384

        img = Image.open(image_path)
        wpercent = (basewidth / float(img.size[0]))
        hsize = int(float(img.size[1]) * float(wpercent))
        img = img.resize((basewidth, hsize), Image.Resampling.LANCZOS)
        img = img.convert("1")
        
        width_bytes = (img.width + 7) // 8
        height = img.height
        
        header = b'\x1d\x76\x30\x00' + bytes([width_bytes % 256, width_bytes // 256, height % 256, height // 256])
        
        raster_data = bytearray()
        for y in range(height):
            for x_byte in range(width_bytes):
                byte_val = 0
                for bit in range(8):
                    x = x_byte * 8 + bit
                    if x < img.width:
                        pixel = img.getpixel((x, y))
                        if pixel == 0:
                            byte_val |= (1 << (7 - bit))
                raster_data.append(byte_val)
                
        return b'\x1b\x61\x01' + header + bytes(raster_data) + b'\n'
    except Exception as e:
        print(f"Error procesando logo: {e}")
        return b""

def imprimir_ticket_termico(datos, ticket_id, cfg, url_seguimiento):
    impresora = cfg.get("impresora")
    if not impresora:
        raise Exception("No hay impresora térmica configurada en Ajustes.")

    ESC = b'\x1b'
    GS = b'\x1d'
    INIT = ESC + b'@'
    CENTRAR = ESC + b'a\x01'
    IZQUIERDA = ESC + b'a\x00'
    NEGRITA_ON = ESC + b'E\x01'
    NEGRITA_OFF = ESC + b'E\x00'
    DOBLE_ALTO = GS + b'!\x11'
    TEXTO_NORMAL = GS + b'!\x00'
    CORTE = GS + b'V\x41\x03'
    PULSO_CAJA = b'\x1b\x70\x00\x19\xfa'

    cliente_cap = capitalizar(datos['cliente'])
    marca_cap = capitalizar(datos['marca'])
    modelo_cap = capitalizar(datos['modelo'])
    falla_cap = limpiar_acentos(datos['falla'])
    tipo_cap = datos['tipo'].upper()

    politica_custom = cfg.get("politica_taller", "Plazo maximo de retiro: 3 meses.")
    direccion = cfg.get("direccion", "COL. JESUS MARIA")
    telefono_taller = cfg.get("telefono_taller", "44-64-00-83-83")
    logo_path = cfg.get("logo_path", "")
    imprimir_grafico = cfg.get("imprimir_grafico", False)

    cuerpo = INIT
    if cfg.get("abrir_caja", True):
        cuerpo += PULSO_CAJA

    if imprimir_grafico and logo_path:
        cuerpo += obtener_bytes_logo(logo_path, cfg)

    cuerpo += CENTRAR + NEGRITA_ON + DOBLE_ALTO + f"{cfg['nombre_taller']}\n".encode('ascii', 'ignore')
    cuerpo += TEXTO_NORMAL + f"{cfg['subtitulo']}\n".encode('ascii', 'ignore')
    if direccion:
        cuerpo += f"{limpiar_acentos(direccion)}\n".encode('ascii', 'ignore')
    if telefono_taller:
        cuerpo += f"{telefono_taller}\n".encode('ascii', 'ignore')
        
    cuerpo += NEGRITA_OFF + f"ORDEN TALLER #{ticket_id} - {datos['fecha']}\n".encode('ascii', 'ignore')
    cuerpo += b"--------------------------------\n"
    
    cuerpo += IZQUIERDA
    cuerpo += NEGRITA_ON + b"EQUIPO: " + NEGRITA_OFF + f"{tipo_cap}\n".encode('ascii', 'ignore')
    cuerpo += NEGRITA_ON + DOBLE_ALTO + f"{marca_cap} {modelo_cap}\n".encode('ascii', 'ignore')
    cuerpo += TEXTO_NORMAL + NEGRITA_OFF
    cuerpo += b"--------------------------------\n"
    
    cuerpo += NEGRITA_ON + b"CLIENTE: " + NEGRITA_OFF + NEGRITA_ON + f"{cliente_cap}\n".encode('ascii', 'ignore') + NEGRITA_OFF
    if datos['telefono']:
        cuerpo += NEGRITA_ON + b"TEL: " + NEGRITA_OFF + f"{datos['telefono']}\n".encode('ascii', 'ignore')
    if datos['clave']:
        cuerpo += NEGRITA_ON + b"CLAVE / PIN: " + NEGRITA_OFF + f"{datos['clave']}\n".encode('ascii', 'ignore')
    
    cuerpo += b"--------------------------------\n"
    cuerpo += NEGRITA_ON + b"REPARACIONES / FALLAS:\n" + NEGRITA_OFF
    cuerpo += f"{falla_cap}\n".encode('ascii', 'ignore')
    cuerpo += b"--------------------------------\n"
    
    cuerpo += f"COSTO TOTAL: ${datos['costo']:.2f}\n".encode('ascii', 'ignore')
    cuerpo += f"ANTICIPO:    ${datos['anticipo']:.2f} ({datos['pago_anticipo']})\n".encode('ascii', 'ignore')
    cuerpo += NEGRITA_ON + f"RESTANTE:    ${datos['restante']:.2f}\n".encode('ascii', 'ignore') + NEGRITA_OFF
    cuerpo += b"--------------------------------\n"
    
    cuerpo += CENTRAR + b"IMPORTANTE:\n" + limpiar_acentos(politica_custom).encode('ascii', 'ignore') + b"\n--------------------------------\n"
    cuerpo += b"Escanea para verificar estatus:\n\n"
    
    try:
        cuerpo += generar_comando_qr(url_seguimiento)
    except Exception:
        cuerpo += f"{url_seguimiento}\n".encode('ascii', 'ignore')

    cuerpo += b"\n\n\n" + CORTE
    enviar_a_impresora(impresora, cuerpo)

def imprimir_ticket_venta(productos_lista, total_monto, metodo_pago, cfg):
    impresora = cfg.get("impresora")
    if not impresora:
        raise Exception("No hay impresora térmica configurada en Ajustes.")

    ESC = b'\x1b'
    GS = b'\x1d'
    INIT = ESC + b'@'
    CENTRAR = ESC + b'a\x01'
    IZQUIERDA = ESC + b'a\x00'
    NEGRITA_ON = ESC + b'E\x01'
    NEGRITA_OFF = ESC + b'E\x00'
    DOBLE_ALTO = GS + b'!\x11'
    TEXTO_NORMAL = GS + b'!\x00'
    CORTE = GS + b'V\x41\x03'
    PULSO_CAJA = b'\x1b\x70\x00\x19\xfa'

    fecha_actual = datetime.now().strftime("%d/%m/%Y %I:%M %p")
    direccion = cfg.get("direccion", "COL. JESUS MARIA")
    telefono_taller = cfg.get("telefono_taller", "44-64-00-83-83")
    logo_path = cfg.get("logo_path", "")
    imprimir_grafico = cfg.get("imprimir_grafico", False)
    politica_pos = cfg.get("politica_pos", "Cambios unicamente en accesorios\ncon este ticket dentro de 3 dias.")

    cuerpo = INIT
    if cfg.get("abrir_caja", True) and metodo_pago == "EFECTIVO":
        cuerpo += PULSO_CAJA

    if imprimir_grafico and logo_path:
        cuerpo += obtener_bytes_logo(logo_path, cfg)

    cuerpo += CENTRAR + NEGRITA_ON + DOBLE_ALTO + f"{cfg['nombre_taller']}\n".encode('ascii', 'ignore')
    cuerpo += TEXTO_NORMAL + b"PUNTO DE VENTA - ACCESORIOS\n"
    if direccion:
        cuerpo += f"{limpiar_acentos(direccion)}\n".encode('ascii', 'ignore')
    if telefono_taller:
        cuerpo += f"{telefono_taller}\n".encode('ascii', 'ignore')
        
    cuerpo += NEGRITA_OFF + f"FECHA: {fecha_actual}\n".encode('ascii', 'ignore')
    cuerpo += b"--------------------------------\n"
    
    cuerpo += IZQUIERDA + NEGRITA_ON + b"ARTICULOS VENDIDOS:\n" + NEGRITA_OFF
    for prod in productos_lista:
        cuerpo += f"- {limpiar_acentos(prod['nombre'])} x{prod['cantidad']} (${prod['subtotal']:.2f})\n".encode('ascii', 'ignore')
        
    cuerpo += b"--------------------------------\n"
    cuerpo += NEGRITA_ON + DOBLE_ALTO + f"TOTAL: ${total_monto:.2f} ({metodo_pago})\n".encode('ascii', 'ignore')
    cuerpo += TEXTO_NORMAL + NEGRITA_OFF
    cuerpo += b"--------------------------------\n"
    cuerpo += CENTRAR + b"GRACIAS POR SU COMPRA!\n"
    cuerpo += limpiar_acentos(politica_pos).encode('ascii', 'ignore') + b"\n\n\n"
    cuerpo += CORTE

    enviar_a_impresora(impresora, cuerpo)

def enviar_a_impresora(impresora, cuerpo):
    hPrinter = win32print.OpenPrinter(impresora)
    try:
        hJob = win32print.StartDocPrinter(hPrinter, 1, ("Ticket MiTaFá", None, "RAW"))
        try:
            win32print.StartPagePrinter(hPrinter)
            win32print.WritePrinter(hPrinter, cuerpo)
            win32print.EndPagePrinter(hPrinter)
        finally:
            win32print.EndDocPrinter(hPrinter)
    finally:
        win32print.ClosePrinter(hPrinter)