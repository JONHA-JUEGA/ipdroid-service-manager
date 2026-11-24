import socket
import sqlite3
from flask import Flask, render_template_string, request
from database import DB_FILE, guardar_ticket_bd
from printer import limpiar_acentos, imprimir_ticket_termico

app = Flask(__name__)

# Configuración compartida de configuración leída desde el archivo principal
CONFIG_CALLBACK = None

def registrar_config_callback(callback):
    global CONFIG_CALLBACK
    CONFIG_CALLBACK = callback

def obtener_config():
    if CONFIG_CALLBACK:
        return CONFIG_CALLBACK()
    return {"nombre_taller": "iP&Droid", "subtitulo": "SERVICIO TECNICO"}

def obtener_ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
    except:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

# HTML para el mostrador (Celular del personal)
HTML_RECEP = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ taller }} | Recepción</title>
    <style>
        body { background-color: #0d0d0d; color: #e0e0e0; font-family: sans-serif; padding: 15px; margin: 0; }
        .container { max-width: 450px; margin: auto; background: #161616; padding: 20px; border-radius: 12px; border: 1px solid #00e676; }
        h2 { color: #00e676; text-align: center; margin-top: 0; }
        label { display: block; margin-top: 12px; font-size: 0.9rem; color: #a5d6a7; font-weight: bold; }
        input, select, textarea { width: 100%; padding: 10px; margin-top: 5px; background: #222; border: 1px solid #333; border-radius: 6px; color: #fff; font-size: 1rem; box-sizing: border-box; }
        input:focus, select:focus, textarea:focus { outline: none; border-color: #00e676; }
        button { width: 100%; padding: 14px; margin-top: 20px; background-color: #00e676; color: #000; font-weight: bold; font-size: 1.1rem; border: none; border-radius: 8px; cursor: pointer; }
        .alerta { background: #1b5e20; color: #fff; padding: 10px; border-radius: 6px; text-align: center; margin-bottom: 15px; border: 1px solid #00e676; }
        .error { background: #b71c1c; border-color: #ff5252; }
    </style>
</head>
<body>
    <div class="container">
        <h2>{{ taller }}</h2>
        {% if mensaje %}
            <div class="alerta {{ 'error' if es_error else '' }}">{{ mensaje }}</div>
        {% endif %}
        <form method="POST">
            <label>Cliente / Dueño:</label>
            <input type="text" name="cliente" placeholder="Ej. Carlos Mendoza" required>
            <label>Teléfono:</label>
            <input type="tel" name="telefono" placeholder="Ej. 442 123 4567">
            <label>Tipo de equipo:</label>
            <select name="tipo">
                <option value="CELULAR">Celular</option>
                <option value="CONSOLA">Consola (PS4/Xbox/Switch)</option>
                <option value="LAPTOP / PC">Laptop / PC</option>
                <option value="TABLET / IPAD">Tablet / iPad</option>
                <option value="OTRO">Otro</option>
            </select>
            <label>Marca y Modelo:</label>
            <input type="text" name="modelo" placeholder="Ej. Samsung S21 / PS4 Slim" required>
            <label>Contraseña / PIN:</label>
            <input type="text" name="clave" placeholder="Ej. 1234 / Sin clave">
            <label>Falla reportada:</label>
            <textarea name="falla" rows="2" placeholder="Ej. No enciende..." required></textarea>
            <label>Presupuesto Total ($):</label>
            <input type="number" step="0.01" name="costo" placeholder="0.00" required>
            <label>Anticipo / Depósito ($):</label>
            <input type="number" step="0.01" name="anticipo" placeholder="0.00" required>
            <button type="submit">REGISTRAR E IMPRIMIR</button>
        </form>
    </div>
</body>
</html>
"""

# HTML público para el cliente (Solo lectura)
HTML_PUBLICO = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Estado de Equipo | {{ taller }}</title>
    <style>
        body { background-color: #0d0d0d; color: #e0e0e0; font-family: sans-serif; padding: 20px; margin: 0; }
        .container { max-width: 450px; margin: auto; background: #161616; padding: 25px; border-radius: 12px; border: 1px solid #00e676; box-shadow: 0 0 15px rgba(0,230,118,0.1); }
        h2 { color: #00e676; text-align: center; margin-top: 0; }
        .badge { background: #1b5e20; color: #00e676; border: 1px solid #00e676; padding: 12px; text-align: center; font-weight: bold; font-size: 1.1rem; border-radius: 8px; margin: 15px 0; }
        .info-box { background: #222; padding: 12px; border-radius: 6px; margin-top: 10px; font-size: 0.95rem; }
        .info-box p { margin: 6px 0; }
        .footer { text-align: center; margin-top: 20px; font-size: 0.8rem; color: gray; }
    </style>
</head>
<body>
    <div class="container">
        <h2>{{ taller }}</h2>
        <p style="text-align: center; color: #a5d6a7; margin: 0;">Seguimiento de Orden #{{ id }}</p>
        
        <div class="badge">{{ estado }}</div>

        <div class="info-box">
            <p><strong>Cliente:</strong> {{ cliente }}</p>
            <p><strong>Equipo:</strong> {{ tipo }} - {{ modelo }}</p>
            <p><strong>Falla:</strong> {{ falla }}</p>
            <p><strong>Presupuesto:</strong> ${{ "%.2f"|format(costo) }}</p>
            <p><strong>Anticipo:</strong> ${{ "%.2f"|format(anticipo) }}</p>
            <p style="color: #00e676;"><strong>Restante a Pagar:</strong> ${{ "%.2f"|format(restante) }}</p>
            <p><strong>Ingreso:</strong> {{ fecha }}</p>
        </div>

        <div class="footer">
            <p>Aviso: Tienes 3 meses para recoger tu equipo a partir de esta fecha.</p>
        </div>
    </div>
</body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def index_web():
    cfg = obtener_config()
    mensaje = None
    es_error = False
    if request.method == "POST":
        try:
            costo = float(request.form.get("costo", 0))
            anticipo = float(request.form.get("anticipo", 0))
            restante = costo - anticipo

            datos = {
                "cliente": limpiar_acentos(request.form.get("cliente", "").strip()),
                "telefono": limpiar_acentos(request.form.get("telefono", "").strip()),
                "tipo": limpiar_acentos(request.form.get("tipo", "").strip()),
                "modelo": limpiar_acentos(request.form.get("modelo", "").strip()),
                "clave": limpiar_acentos(request.form.get("clave", "").strip()),
                "falla": limpiar_acentos(request.form.get("falla", "").strip()),
                "costo": costo,
                "anticipo": anticipo,
                "restante": restante
            }

            ticket_id, fecha_actual = guardar_ticket_bd(datos)
            datos['fecha'] = fecha_actual

            ip = obtener_ip_local()
            enlace_qr = f"http://{ip}:5000/estado/{ticket_id}"

            imprimir_ticket_termico(datos, ticket_id, cfg, enlace_qr)
            mensaje = f"¡Orden #{ticket_id} creada e impresa con éxito!"
        except Exception as e:
            mensaje = f"Error: {str(e)}"
            es_error = True

    return render_template_string(HTML_RECEP, taller=cfg["nombre_taller"], mensaje=mensaje, es_error=es_error)

@app.route("/estado/<int:ticket_id>")
def estado_publico(ticket_id):
    cfg = obtener_config()
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT fecha, cliente, tipo, modelo, falla, estado, costo, anticipo, restante FROM tickets WHERE id = ?", (ticket_id,))
    res = cursor.fetchone()
    conn.close()

    if not res:
        return "<h1>Orden no encontrada en el sistema</h1>", 404

    return render_template_string(HTML_PUBLICO, 
                                 taller=cfg["nombre_taller"],
                                 id=ticket_id,
                                 fecha=res[0],
                                 cliente=res[1],
                                 tipo=res[2],
                                 modelo=res[3],
                                 falla=res[4],
                                 estado=res[5],
                                 costo=res[6],
                                 anticipo=res[7],
                                 restante=res[8])

def iniciar_servidor():
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)