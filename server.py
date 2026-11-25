from flask import Flask, render_template_string, request
import socket
import sqlite3
from datetime import datetime

app = Flask(__name__)
DB_FILE = "mitafa_taller.db"
_config_callback = None

def registrar_config_callback(cb):
    global _config_callback
    _config_callback = cb

def obtener_ip_local():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        cliente = request.form.get('cliente', '')
        telefono = request.form.get('telefono', '')
        tipo = request.form.get('tipo', 'CELULAR')
        marca = request.form.get('marca', 'SAMSUNG')
        modelo = request.form.get('modelo', '')
        clave = request.form.get('clave', '')
        
        # Obtener fallas y refacciones enviadas desde el formulario móvil
        fallas_lista = request.form.getlist('reparacion_concepto[]')
        precios_lista = request.form.getlist('reparacion_precio[]')
        
        reparaciones_combinadas = []
        costo_calculado = 0.0
        
        for c, p in zip(fallas_lista, precios_lista):
            if c:
                try:
                    val = float(p or 0)
                except ValueError:
                    val = 0.0
                reparaciones_combinadas.append(f"{c} (${val:.2f})")
                costo_calculado += val

        falla = " + ".join(reparaciones_combinadas) if reparaciones_combinadas else "Servicio tecnico general"
        
        # Si el costo manual ingresado es mayor, respetarlo, si no usar la suma
        costo_manual = float(request.form.get('costo', 0) or 0)
        costo = costo_manual if costo_manual > 0 else costo_calculado

        anticipo = float(request.form.get('anticipo', 0) or 0)
        pago_anticipo = request.form.get('pago_anticipo', 'EFECTIVO')
        restante = costo - anticipo
        fecha_actual = datetime.now().strftime("%d/%m/%Y %I:%M %p")
        estado_inicial = "Recibido / En Diagnostico"

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO tickets (fecha, cliente, telefono, tipo, marca, modelo, clave, falla, costo, anticipo, restante, pago_anticipo, estado)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (fecha_actual, cliente, telefono, tipo, marca, modelo, clave, falla, costo, anticipo, restante, pago_anticipo, estado_inicial))
        conn.commit()
        conn.close()

        return """
        <!DOCTYPE html>
        <html lang="es">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Registro Exitoso</title>
            <style>
                body { background: #0b0b0b; color: #00FF88; font-family: monospace; text-align: center; padding: 30px; }
                .box { background: #121212; border: 2px solid #00FF88; padding: 25px; border-radius: 12px; margin-top: 20px; }
                a { color: #00FF88; display: inline-block; margin-top: 20px; text-decoration: none; border: 1px solid #00FF88; padding: 10px 20px; border-radius: 5px; }
            </style>
        </head>
        <body>
            <div class="box">
                <h2>¡Equipo Registrado con Éxito!</h2>
                <p>El equipo se ha guardado correctamente en el sistema del taller.</p>
                <a href="/">Registrar otro equipo</a>
            </div>
        </body>
        </html>
        """

    return """
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>MiTaFá - Recepción Móvil</title>
        <style>
            body { background: #0b0b0b; color: #e0e0e0; font-family: sans-serif; padding: 15px; margin: 0; }
            .container { background: #121212; border: 2px solid #00FF88; padding: 20px; border-radius: 12px; max-width: 450px; margin: auto; }
            h2 { color: #00FF88; text-align: center; margin-top: 0; }
            label { display: block; margin-top: 10px; font-size: 14px; color: #00FF88; }
            input, select { width: 100%; padding: 10px; margin-top: 5px; background: #181818; border: 1px solid #333; color: #fff; border-radius: 6px; box-sizing: border-box; }
            .rep-row { display: flex; gap: 5px; margin-top: 5px; }
            button { background: #00FF88; color: #000; font-weight: bold; border: none; padding: 12px; width: 100%; border-radius: 6px; margin-top: 20px; font-size: 16px; cursor: pointer; }
            .btn-add { background: #333; color: #00FF88; border: 1px solid #00FF88; padding: 8px; width: auto; margin-top: 5px; cursor: pointer; border-radius: 4px; }
        </style>
        <script>
            function agregarFilaReparacion() {
                const container = document.getElementById('reparaciones-container');
                const div = document.createElement('div');
                div.className = 'rep-row';
                div.innerHTML = `
                    <select name="reparacion_concepto[]" style="flex: 2;">
                        <option value="DISPLAY">DISPLAY</option>
                        <option value="BATERIA">BATERIA</option>
                        <option value="CENTRO DE CARGA">CENTRO DE CARGA</option>
                        <option value="ALTAVOZ / BOCINA">ALTAVOZ / BOCINA</option>
                        <option value="CAMARA">CAMARA</option>
                        <option value="SOFTWARE / DESBLOQUEO">SOFTWARE</option>
                        <option value="OTRO">OTRO</option>
                    </select>
                    <input type="number" step="0.01" name="reparacion_precio[]" placeholder="Precio" value="0.00" style="flex: 1;" oninput="calcularTotal()">
                `;
                container.appendChild(div);
            }
            function calcularTotal() {
                const precios = document.querySelectorAll('input[name="reparacion_precio[]"]');
                let suma = 0;
                precios.forEach(p => {
                    suma += parseFloat(p.value || 0);
                });
                document.getElementById('costo-input').value = suma.toFixed(2);
            }
        </script>
    </head>
    <body>
        <div class="container">
            <h2>Mi Taller Fácil (M.T.F.)</h2>
            <p style="text-align:center; font-size: 13px; color: gray;">Recepción Móvil - Personal del Taller</p>
            <form method="POST">
                <label>Cliente / Dueño:</label>
                <input type="text" name="cliente" required placeholder="Nombre del cliente">

                <label>Teléfono:</label>
                <input type="text" name="telefono" placeholder="Número de contacto">

                <label>Tipo de Equipo:</label>
                <select name="tipo">
                    <option value="CELULAR">CELULAR</option>
                    <option value="CONSOLA">CONSOLA</option>
                    <option value="LAPTOP / PC">LAPTOP / PC</option>
                    <option value="TABLET / IPAD">TABLET / IPAD</option>
                    <option value="OTRO">OTRO</option>
                </select>

                <label>Marca:</label>
                <select name="marca">
                    <option value="SAMSUNG">SAMSUNG</option>
                    <option value="APPLE">APPLE</option>
                    <option value="MOTOROLA">MOTOROLA</option>
                    <option value="XIAOMI">XIAOMI</option>
                    <option value="HUAWEI">HUAWEI</option>
                    <option value="SONY">SONY</option>
                    <option value="NINTENDO">NINTENDO</option>
                    <option value="OTRO">OTRO</option>
                </select>

                <label>Modelo:</label>
                <input type="text" name="modelo" required placeholder="Ej. A54, iPhone 11, etc.">

                <label>Contraseña / PIN:</label>
                <input type="text" name="clave" placeholder="Código de desbloqueo">

                <label>🛠️ Fallas / Refacciones:</label>
                <div id="reparaciones-container">
                    <div class="rep-row">
                        <select name="reparacion_concepto[]" style="flex: 2;">
                            <option value="DISPLAY">DISPLAY</option>
                            <option value="BATERIA">BATERIA</option>
                            <option value="CENTRO DE CARGA">CENTRO DE CARGA</option>
                            <option value="ALTAVOZ / BOCINA">ALTAVOZ / BOCINA</option>
                            <option value="CAMARA">CAMARA</option>
                            <option value="SOFTWARE / DESBLOQUEO">SOFTWARE</option>
                            <option value="OTRO">OTRO</option>
                        </select>
                        <input type="number" step="0.01" name="reparacion_precio[]" placeholder="Precio" value="0.00" style="flex: 1;" oninput="calcularTotal()">
                    </div>
                </div>
                <button type="button" class="btn-add" onclick="agregarFilaReparacion()">➕ Agregar otra falla</button>

                <label>Costo Total ($):</label>
                <input type="number" step="0.01" name="costo" id="costo-input" value="0.00">

                <label>Anticipo ($):</label>
                <input type="number" step="0.01" name="anticipo" value="0.00">

                <label>Método de Pago Anticipo:</label>
                <select name="pago_anticipo">
                    <option value="EFECTIVO">EFECTIVO</option>
                    <option value="TARJETA">TARJETA</option>
                </select>

                <button type="submit">REGISTRAR EQUIPO</button>
            </form>
        </div>
    </body>
    </html>
    """

@app.route('/estado/<int:ticket_id>')
def estado_equipo(ticket_id):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT id, fecha, cliente, tipo, modelo, estado, costo, restante FROM tickets WHERE id = ?", (ticket_id,))
    res = cursor.fetchone()
    conn.close()

    if not res:
        return "<h3>Orden no encontrada</h3>", 404

    return f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Estatus Orden #{res[0]}</title>
        <style>
            body {{ background: #0b0b0b; color: #e0e0e0; font-family: sans-serif; padding: 15px; }}
            .card {{ background: #151515; border: 2px solid #00FF88; border-radius: 12px; padding: 20px; max-width: 400px; margin: auto; }}
            h2 {{ color: #00FF88; text-align: center; }}
            p {{ font-size: 15px; margin: 8px 0; }}
            .status {{ background: #00FF88; color: #000; font-weight: bold; padding: 8px; border-radius: 6px; text-align: center; margin-top: 15px; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h2>Mi Taller Fácil</h2>
            <p><b>Orden:</b> #{res[0]}</p>
            <p><b>Fecha:</b> {res[1]}</p>
            <p><b>Cliente:</b> {res[2]}</p>
            <p><b>Equipo:</b> {res[3]} - {res[4]}</p>
            <p><b>Costo Total:</b> ${res[7]+res[6]:.2f} | <b>Restante:</b> ${res[7]:.2f}</p>
            <div class="status">ESTATUS: {res[5]}</div>
        </div>
    </body>
    </html>
    """

def iniciar_servidor():
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)