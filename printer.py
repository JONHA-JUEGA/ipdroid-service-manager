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

def obtener_bytes_logo(image_path):
    if not image_path or not os.path.exists(image_path):
        return b""
    try:
        img = Image.open(image_path)
        basewidth = 384  # Ancho estándar en puntos para papel térmico de 58mm
        wpercent = (basewidth / float(img.size[0]))
        hsize = int(float(img.size[1]) * float(wpercent))
        img = img.resize((basewidth, hsize), Image.Resampling.LANCZOS)
        img = img.convert("1")  # Blanco y negro puro
        
        width_bytes = (img.width + 7) // 8
        height = img.height
        
        # Comando raster ESC/POS GS v 0
        header = b'\x1d\x76\x30\x00' + bytes([width_bytes % 256, width_bytes // 256, height % 256, height // 256])
        
        raster_data = bytearray()
        for y in range(height):
            for x_byte in range(width_bytes):
                byte_val = 0
                for bit in range(8):
                    x = x_byte * 8 + bit
                    if x < img.width:
                        pixel = img.getpixel((x, y))
                        if pixel == 0:  # Pixel negro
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
    modelo_cap = capitalizar(datos['modelo'])
    falla_cap = capitalizar(datos['falla'])
    tipo_cap = datos['tipo'].upper()

    politica_custom = cfg.get("politica_texto", "Plazo maximo de retiro: 3 meses.\nPasado este tiempo el equipo se\ndispondra para piezas/desarme.")
    direccion = cfg.get("direccion", "COL. JESUS MARIA")
    telefono_taller = cfg.get("telefono_taller", "44-64-00-83-83")
    logo_path = cfg.get("logo_path", "")
    imprimir_grafico = cfg.get("imprimir_grafico", False)

    cuerpo = INIT
    
    if cfg.get("abrir_caja", True):
        cuerpo += PULSO_CAJA

    # Imprimir logotipo gráfico solo si el usuario lo activó en ajustes
    if imprimir_grafico and logo_path:
        cuerpo += obtener_bytes_logo(logo_path)

    # Encabezado del Negocio
    cuerpo += CENTRAR + NEGRITA_ON + DOBLE_ALTO + f"{cfg['nombre_taller']}\n".encode('ascii', 'ignore')
    cuerpo += TEXTO_NORMAL + f"{cfg['subtitulo']}\n".encode('ascii', 'ignore')
    if direccion:
        cuerpo += f"{limpiar_acentos(direccion)}\n".encode('ascii', 'ignore')
    if telefono_taller:
        cuerpo += f"{telefono_taller}\n".encode('ascii', 'ignore')
        
    cuerpo += NEGRITA_OFF + f"ORDEN #{ticket_id} - {datos['fecha']}\n".encode('ascii', 'ignore')
    cuerpo += b"--------------------------------\n"
    
    # Equipo
    cuerpo += IZQUIERDA
    cuerpo += NEGRITA_ON + b"EQUIPO: " + NEGRITA_OFF + f"{tipo_cap}\n".encode('ascii', 'ignore')
    cuerpo += NEGRITA_ON + DOBLE_ALTO + f"{modelo_cap}\n".encode('ascii', 'ignore')
    cuerpo += TEXTO_NORMAL + NEGRITA_OFF
    cuerpo += b"--------------------------------\n"
    
    # Cliente
    cuerpo += NEGRITA_ON + b"CLIENTE: " + NEGRITA_OFF + NEGRITA_ON + f"{cliente_cap}\n".encode('ascii', 'ignore') + NEGRITA_OFF
    if datos['telefono']:
        cuerpo += NEGRITA_ON + b"TEL: " + NEGRITA_OFF + f"{datos['telefono']}\n".encode('ascii', 'ignore')
    if datos['clave']:
        cuerpo += NEGRITA_ON + b"CLAVE: " + NEGRITA_OFF + f"{datos['clave']}\n".encode('ascii', 'ignore')
    
    cuerpo += b"--------------------------------\n"
    # Falla
    cuerpo += NEGRITA_ON + b"FALLA:\n" + NEGRITA_OFF
    cuerpo += NEGRITA_ON + f"{falla_cap}\n".encode('ascii', 'ignore') + NEGRITA_OFF
    cuerpo += b"--------------------------------\n"
    
    # Costos
    cuerpo += f"COSTO TOTAL: ${datos['costo']:.2f}\n".encode('ascii', 'ignore')
    cuerpo += f"ANTICIPO:    ${datos['anticipo']:.2f}\n".encode('ascii', 'ignore')
    cuerpo += NEGRITA_ON + f"RESTANTE:    ${datos['restante']:.2f}\n".encode('ascii', 'ignore') + NEGRITA_OFF
    cuerpo += b"--------------------------------\n"
    
    # Políticas
    cuerpo += CENTRAR + b"IMPORTANTE:\n" + limpiar_acentos(politica_custom).encode('ascii', 'ignore') + b"\n--------------------------------\n"
    cuerpo += b"Escanea para ver estado:\n\n"
    
    try:
        cuerpo += generar_comando_qr(url_seguimiento)
    except Exception:
        cuerpo += f"{url_seguimiento}\n".encode('ascii', 'ignore')

    cuerpo += b"\n\n\n"
    cuerpo += CORTE

    hPrinter = win32print.OpenPrinter(impresora)
    try:
        hJob = win32print.StartDocPrinter(hPrinter, 1, ("Ticket iP&Droid", None, "RAW"))
        try:
            win32print.StartPagePrinter(hPrinter)
            win32print.WritePrinter(hPrinter, cuerpo)
            win32print.EndPagePrinter(hPrinter)
        finally:
            win32print.EndDocPrinter(hPrinter)
    finally:
        win32print.ClosePrinter(hPrinter)