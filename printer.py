import win32print
from PIL import Image, ImageOps
import os

def limpiar_acentos(texto):
    if not texto:
        return ""
    reemplazos = {
        'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u',
        'Á': 'A', 'É': 'E', 'Í': 'I', 'Ó': 'O', 'Ú': 'U',
        'ñ': 'n', 'Ñ': 'N'
    }
    for k, v in reemplazos.items():
        texto = texto.replace(k, v)
    return texto

def enviar_a_impresora(printer_name, raw_data):
    if not printer_name:
        printer_name = win32print.GetDefaultPrinter()
    hPrinter = win32print.OpenPrinter(printer_name)
    try:
        hJob = win32print.StartDocPrinter(hPrinter, 1, ("Ticket MTF", None, "RAW"))
        win32print.StartPagePrinter(hPrinter)
        
        # COMANDO CLAVE DE REINICIO ESC/POS (ESC @) 
        # Limpia cualquier residuo gráfico o búfer anterior de la impresora
        win32print.WritePrinter(hPrinter, b'\x1b@')
        
        win32print.WritePrinter(hPrinter, raw_data)
        
        # Comando para corte de papel automático (opcional)
        win32print.WritePrinter(hPrinter, b'\x1d\x56\x42\x00')
        
        win32print.EndPagePrinter(hPrinter)
        win32print.EndDocPrinter(hPrinter)
    finally:
        win32print.ClosePrinter(hPrinter)

def generar_bytes_logo(logo_path):
    if not logo_path or not os.path.exists(logo_path):
        return b""
    try:
        img = Image.open(logo_path)
        img = ImageOps.exif_transpose(img)
        img = img.convert("L")
        
        # Ancho estándar exacto para impresoras térmicas de 58mm: 384 píxeles
        basewidth = 384
        wpercent = (basewidth / float(img.size[0]))
        hsize = int(float(img.size[1]) * float(wpercent))
        img = img.resize((basewidth, hsize), Image.Resampling.LANCZOS)
        img = img.point(lambda x: 0 if x < 140 else 255, '1')
        
        width, height = img.size
        pixels = img.load()
        
        bytes_data = bytearray()
        bytes_data.extend(b'\x1d\x76\x30\x00') # Comando raster bit image
        bytes_w = int((width + 7) / 8)
        bytes_data.extend(bytes_w.to_bytes(2, byteorder='little'))
        bytes_data.extend(height.to_bytes(2, byteorder='little'))
        
        for y in range(height):
            for x_byte in range(bytes_w):
                current_byte = 0
                for bit in range(8):
                    x = x_byte * 8 + bit
                    if x < width:
                        if pixels[x, y] == 0:
                            current_byte |= (1 << (7 - bit))
                bytes_data.append(current_byte)
                
        bytes_data.extend(b'\n')
        return bytes(bytes_data)
    except Exception as e:
        print(f"Error procesando logo: {e}")
        return b""

def imprimir_ticket_termico(datos, ticket_id, cfg, enlace_qr=""):
    printer_name = cfg.get("impresora_taller", "")
    
    data = bytearray()
    data.extend(b'\x1b@')
    data.extend(b'\x1b\x61\x01') # Centrar

    # Imprimir logotipo si está activo
    if cfg.get("imprimir_grafico", False) and cfg.get("logo_path"):
        data.extend(generar_bytes_logo(cfg.get("logo_path")))

    nombre_taller = limpiar_acentos(cfg.get("nombre_taller", "IP ANDROID"))
    subtitulo = limpiar_acentos(cfg.get("subtitulo", "SERVICIO TECNICO"))
    direccion = limpiar_acentos(cfg.get("direccion", ""))
    telefono = limpiar_acentos(cfg.get("telefono_taller", ""))

    data.extend(f"\x1b!\x30{nombre_taller}\n\x1b!\x00{subtitulo}\n".encode('latin1', errors='ignore'))
    if direccion:
        data.extend(f"{direccion}\n".encode('latin1', errors='ignore'))
    if telefono:
        data.extend(f"TEL: {telefono}\n".encode('latin1', errors='ignore'))
    
    data.extend(f"--------------------------------\n".encode('latin1', errors='ignore'))
    data.extend(f"\x1b!\x08ORDEN TALLER #{ticket_id}\x1b!\x00\n".encode('latin1', errors='ignore'))
    data.extend(f"FECHA: {datos.get('fecha', '')}\n".encode('latin1', errors='ignore'))
    data.extend(f"--------------------------------\n".encode('latin1', errors='ignore'))

    # Alinear a la izquierda para datos del equipo
    data.extend(b'\x1b\x61\x00') 
    data.extend(f"EQUIPO: {datos.get('tipo', '')} {datos.get('marca', '')} {datos.get('modelo', '')}\n".encode('latin1', errors='ignore'))
    if datos.get('clave'):
        data.extend(f"CONTRASENA: {datos.get('clave', '')}\n".encode('latin1', errors='ignore'))
    data.extend(f"CLIENTE: {datos.get('cliente', '')}\n".encode('latin1', errors='ignore'))
    data.extend(f"TEL: {datos.get('telefono', '')}\n".encode('latin1', errors='ignore'))
    data.extend(f"--------------------------------\n".encode('latin1', errors='ignore'))
    data.extend(f"FALLA / REPARACION:\n{datos.get('falla', '')}\n".encode('latin1', errors='ignore'))
    data.extend(f"--------------------------------\n".encode('latin1', errors='ignore'))
    data.extend(f"COSTO TOTAL: ${datos.get('costo', 0.0):.2f}\n".encode('latin1', errors='ignore'))
    data.extend(f"ANTICIPO:    ${datos.get('anticipo', 0.0):.2f} ({datos.get('pago_anticipo', 'EFECTIVO')})\n".encode('latin1', errors='ignore'))
    data.extend(f"RESTANTE:    ${datos.get('restante', 0.0):.2f}\n".encode('latin1', errors='ignore'))
    data.extend(f"--------------------------------\n".encode('latin1', errors='ignore'))

    # Centrar política
    data.extend(b'\x1b\x61\x01')
    politica = limpiar_acentos(cfg.get("politica_taller", ""))
    data.extend(f"IMPORTANTE:\n{politica}\n".encode('latin1', errors='ignore'))
    data.extend(f"--------------------------------\n".encode('latin1', errors='ignore'))

    if enlace_qr:
        data.extend(f"Estatus del equipo:\n{enlace_qr}\n".encode('latin1', errors='ignore'))

    data.extend(b'\n\n\n')
    enviar_a_impresora(printer_name, bytes(data))

def imprimir_ticket_venta(carrito, total, metodo_pago, cfg):
    printer_name = cfg.get("impresora_pos", "")
    data = bytearray()
    data.extend(b'\x1b@')
    data.extend(b'\x1b\x61\x01')

    if cfg.get("imprimir_grafico", False) and cfg.get("logo_path"):
        data.extend(generar_bytes_logo(cfg.get("logo_path")))

    nombre_taller = limpiar_acentos(cfg.get("nombre_taller", "IP ANDROID"))
    subtitulo = limpiar_acentos(cfg.get("subtitulo", "VENTA DE ACCESORIOS"))
    
    data.extend(f"\x1b!\x30{nombre_taller}\n\x1b!\x00{subtitulo}\n".encode('latin1', errors='ignore'))
    data.extend(f"--------------------------------\n".encode('latin1', errors='ignore'))
    data.extend(f"TICKET DE VENTA - POS\n".encode('latin1', errors='ignore'))
    data.extend(f"--------------------------------\n".encode('latin1', errors='ignore'))

    data.extend(b'\x1b\x61\x00')
    for item in carrito:
        linea = f"{item['cantidad']}x {item['nombre']} - ${item['subtotal']:.2f}\n"
        data.extend(limpiar_acentos(linea).encode('latin1', errors='ignore'))

    data.extend(f"--------------------------------\n".encode('latin1', errors='ignore'))
    data.extend(f"\x1b!\x08TOTAL: ${total:.2f} ({metodo_pago})\x1b!\x00\n".encode('latin1', errors='ignore'))
    data.extend(f"--------------------------------\n".encode('latin1', errors='ignore'))

    data.extend(b'\x1b\x61\x01')
    politica = limpiar_acentos(cfg.get("politica_pos", ""))
    data.extend(f"{politica}\n".encode('latin1', errors='ignore'))
    data.extend(b'\n\n\n')

    enviar_a_impresora(printer_name, bytes(data))