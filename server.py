import os
import json
import time
import sqlite3
import socket
import qrcode
from flask import Flask, render_template_string, request, send_file
from werkzeug.utils import secure_filename
from PIL import Image, ImageOps

app = Flask(__name__)

UPLOAD_FOLDER = os.path.join(os.getcwd(), 'uploads', 'productos')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

QR_FOLDER = os.path.join(os.getcwd(), 'uploads', 'qrs')
os.makedirs(QR_FOLDER, exist_ok=True)

DB_FILE = "taller.db"
_config_callback = None

def registrar_config_callback(callback):
    global _config_callback
    _config_callback = callback

def obtener_ip_local():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def generar_qr_url(url, nombre_archivo):
    ruta = os.path.join(QR_FOLDER, nombre_archivo)
    qr = qrcode.QRCode(box_size=5, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    img.save(ruta)
    return ruta

MOBILE_INDEX_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Mi Taller Fácil - Panel Móvil</title>
    <style>
        body { background-color: #080808; color: #00FF88; font-family: sans-serif; margin: 0; padding: 20px; text-align: center; }
        h2 { color: #00FF88; margin-bottom: 25px; }
        .btn-menu { display: block; background: #121212; border: 2px solid #00FF88; color: #00FF88; padding: 15px; margin: 15px 0; border-radius: 8px; text-decoration: none; font-weight: bold; font-size: 16px; }
        .btn-menu:hover { background: #00FF88; color: #000; }
    </style>
</head>
<body>
    <h2>📱 Mi Taller Fácil - Móvil</h2>
    <a href="/registro-taller" class="btn-menu">📥 Registrar Orden de Taller</a>
    <a href="/inventario-movil" class="btn-menu">📦 Dar de Alta Producto con Foto</a>
    <a href="/stock-movil" class="btn-menu" style="border-color: #FFB300; color: #FFB300;">⚡ Entrada Rápida de Stock (Escáner)</a>
</body>
</html>
"""

MOBILE_REGISTRO_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MTF - Registro Taller</title>
    <style>
        body { background-color: #080808; color: #00FF88; font-family: sans-serif; margin: 0; padding: 15px; }
        h2 { text-align: center; }
        .form-group { margin-bottom: 12px; }
        label { display: block; margin-bottom: 5px; font-size: 14px; }
        input, select { width: 100%; padding: 10px; background: #121212; border: 1px solid #00FF88; color: #fff; border-radius: 6px; box-sizing: border-box; font-size: 16px; }
        button { width: 100%; padding: 12px; background: #00FF88; color: #000; border: none; font-weight: bold; border-radius: 6px; font-size: 16px; margin-top: 15px; cursor: pointer; }
        .nav-link { display: block; text-align: center; margin-top: 15px; color: #00B0FF; text-decoration: none; }
    </style>
</head>
<body>
    <h2>📥 Recepción de Taller</h2>
    <form method="POST">
        <div class="form-group"><label>Cliente:</label><input type="text" name="cliente" required></div>
        <div class="form-group"><label>Teléfono:</label><input type="tel" name="telefono"></div>
        <div class="form-group"><label>Tipo de Equipo:</label>
            <select name="tipo"><option>CELULAR</option><option>CONSOLA</option><option>LAPTOP / PC</option><option>TABLET / IPAD</option></select>
        </div>
        <div class="form-group"><label>Marca:</label>
            <select name="marca"><option>SAMSUNG</option><option>APPLE</option><option>MOTOROLA</option><option>XIAOMI</option><option>HUAWEI</option><option>OTRO</option></select>
        </div>
        <div class="form-group"><label>Modelo:</label><input type="text" name="modelo" required></div>
        <div class="form-group"><label>Contraseña / PIN:</label><input type="text" name="clave"></div>
        <div class="form-group"><label>Falla:</label><input type="text" name="falla" value="Revision general" required></div>
        <div class="form-group"><label>Costo Total ($):</label><input type="number" step="0.01" name="costo" value="0.00" required></div>
        <div class="form-group"><label>Anticipo ($):</label><input type="number" step="0.01" name="anticipo" value="0.00" required></div>
        <button type="submit">Registrar Orden</button>
    </form>
    <a href="/" class="nav-link">⬅️ Volver al Menú Principal</a>
</body>
</html>
"""

MOBILE_INVENTARIO_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MTF - Alta Inventario</title>
    <style>
        body { background-color: #080808; color: #00FF88; font-family: sans-serif; margin: 0; padding: 15px; }
        h2 { text-align: center; }
        .form-group { margin-bottom: 12px; }
        label { display: block; margin-bottom: 5px; font-size: 14px; }
        input, select { width: 100%; padding: 10px; background: #121212; border: 1px solid #00FF88; color: #fff; border-radius: 6px; box-sizing: border-box; font-size: 16px; }
        button { width: 100%; padding: 12px; background: #00FF88; color: #000; border: none; font-weight: bold; border-radius: 6px; font-size: 16px; margin-top: 10px; cursor: pointer; }
        .nav-link { display: block; text-align: center; margin-top: 15px; color: #00B0FF; text-decoration: none; }
    </style>
</head>
<body>
    <h2>📦 Alta de Inventario</h2>
    <form method="POST" enctype="multipart/form-data">
        <div class="form-group"><label>Código / SKU:</label><input type="text" name="codigo" placeholder="Código principal"></div>
        <div class="form-group"><label>Nombre del Producto:</label><input type="text" name="nombre" required placeholder="Ej. Mica Hidrogel"></div>
        <div class="form-group"><label>Categoría:</label>
            <select name="categoria"><option>MICAS</option><option>FUNDAS</option><option>CARGADORES</option><option>CABLES / AUDIFONOS</option><option>REFACCIONES</option><option>GENERAL</option></select>
        </div>
        <div class="form-group"><label>Costo ($):</label><input type="number" step="0.01" name="costo" value="0.00"></div>
        <div class="form-group"><label>Precio Venta ($):</label><input type="number" step="0.01" name="precio" value="0.00" required></div>
        <div class="form-group"><label>Stock Inicial:</label><input type="number" name="stock" value="1" required></div>
        <div class="form-group">
            <label>Fotografía:</label>
            <input type="file" name="foto" accept="image/*" capture="environment">
        </div>
        <button type="submit">💾 Guardar Producto</button>
    </form>
    <a href="/" class="nav-link">⬅️ Volver al Menú Principal</a>
</body>
</html>
"""

MOBILE_STOCK_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Mi Taller Fácil - Escáner en Vivo</title>
    <script src="https://unpkg.com/html5-qrcode" type="text/javascript"></script>
    <style>
        body { background-color: #080808; color: #FFB300; font-family: sans-serif; margin: 0; padding: 15px; text-align: center; }
        h2 { font-size: 19px; color: #FFB300; margin-bottom: 5px; }
        .subtitulo { font-size: 13px; color: #00B0FF; margin-bottom: 15px; }
        .form-group { margin-bottom: 15px; text-align: left; }
        label { display: block; margin-bottom: 5px; font-size: 14px; color: #fff; }
        select { width: 100%; padding: 12px; background: #121212; border: 1px solid #FFB300; color: #fff; border-radius: 6px; font-size: 16px; box-sizing: border-box; }
        
        #reader { width: 100%; max-width: 360px; min-height: 250px; margin: 0 auto 12px auto; border: 2px solid #00FF88; border-radius: 8px; background: #000; overflow: hidden; display: none; }
        
        .btn-accion { width: 100%; padding: 15px; background: #00B0FF; color: #fff; border: none; font-weight: bold; border-radius: 8px; font-size: 16px; margin-bottom: 10px; cursor: pointer; text-align: center; display: block; box-sizing: border-box; text-decoration: none; }
        .btn-guardar { background: #00FF88; color: #000; margin-top: 15px; }
        .btn-apagar { background: #FF1744; color: #fff; display: none; }
        
        .toast-aviso { background: #1a1a1a; border: 1px solid #00FF88; color: #00FF88; padding: 10px; border-radius: 6px; margin-bottom: 12px; font-size: 14px; font-weight: bold; display: none; }
        .nav-link { display: block; text-align: center; margin-top: 20px; color: #00B0FF; text-decoration: none; font-size: 14px; }
        
        .lista-container { background: #121212; border: 1px solid #333; border-radius: 6px; padding: 10px; margin-top: 8px; max-height: 180px; overflow-y: auto; text-align: left; }
        .codigo-item { display: flex; justify-content: space-between; align-items: center; background: #1a1a1a; padding: 8px 10px; margin-bottom: 5px; border-radius: 4px; font-size: 14px; color: #00FF88; border-left: 4px solid #00FF88; }
        .btn-eliminar { background: #ff5252; color: white; border: none; padding: 4px 8px; border-radius: 4px; cursor: pointer; font-size: 12px; font-weight: bold; }
    </style>
</head>
<body>
    <h2>⚡ Entrada Rápida de Stock</h2>
    <div class="subtitulo">Mi Taller Fácil – Escáner en Vivo</div>

    <div class="form-group">
        <label>Seleccionar Producto del Inventario:</label>
        <select id="producto_id" required>
            {% for p in productos %}
            <option value="{{ p[0] }}">{{ p[1] }} (Stock actual: {{ p[2] }})</option>
            {% endfor %}
        </select>
    </div>

    <div id="toast-msg" class="toast-aviso"></div>

    <button type="button" id="btn-iniciar" class="btn-accion" onclick="iniciarCamaraEnVivo()">📷 Activar Visor de Cámara</button>
    <div id="reader"></div>
    <button type="button" id="btn-apagar" class="btn-accion btn-apagar" onclick="apagarCamaraEnVivo()">⏹️ Detener Cámara</button>

    <div style="margin-top: 15px; text-align: left;">
        <label>Códigos Escaneados en este Lote (<span id="contador-lote">0</span>):</label>
        <div class="lista-container" id="lista-codigos">
            <div style="color: #666; text-align: center; padding: 15px;" id="placeholder-vacio">Aún no hay códigos escaneados</div>
        </div>
    </div>

    <button type="button" class="btn-accion btn-guardar" onclick="enviarLoteStock()">💾 Guardar y Enviar Todo el Lote</button>
    <a href="/" class="nav-link">⬅️ Volver al Menú Principal</a>

    <script>
        let html5QrCode = null;
        let codigosEscaneados = [];
        let ultimoDetectado = "";
        let tiempoUltimo = 0;
        let audioCtx = null;

        function desbloquearAudio() {
            try {
                if (!audioCtx) {
                    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
                }
                if (audioCtx.state === 'suspended') {
                    audioCtx.resume();
                }
            } catch(e) {}
        }

        function reproducirBeep(esError = false) {
            try {
                desbloquearAudio();
                const osc = audioCtx.createOscillator();
                const gain = audioCtx.createGain();
                osc.type = esError ? "sawtooth" : "sine";
                osc.frequency.value = esError ? 280 : 1050; 
                gain.gain.setValueAtTime(0.6, audioCtx.currentTime);
                gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.18);
                osc.connect(gain);
                gain.connect(audioCtx.destination);
                osc.start();
                osc.stop(audioCtx.currentTime + 0.18);
            } catch(e) {}

            if ("vibrate" in navigator) {
                navigator.vibrate(esError ? [100, 50, 100] : 120);
            }
        }

        function mostrarAviso(texto, color = "#00FF88") {
            const toast = document.getElementById('toast-msg');
            toast.style.display = 'block';
            toast.style.borderColor = color;
            toast.style.color = color;
            toast.innerText = texto;
        }

        function iniciarCamaraEnVivo() {
            desbloquearAudio();
            
            const readerDiv = document.getElementById('reader');
            readerDiv.style.display = 'block';
            document.getElementById('btn-iniciar').style.display = 'none';
            document.getElementById('btn-apagar').style.display = 'block';

            if (!html5QrCode) {
                html5QrCode = new Html5Qrcode("reader");
            }

            const config = { 
                fps: 15, 
                qrbox: { width: 250, height: 150 }
            };
            
            html5QrCode.start(
                { facingMode: "environment" }, 
                config,
                (decodedText) => {
                    let ahora = Date.now();
                    if (decodedText === ultimoDetectado && (ahora - tiempoUltimo < 2200)) return;
                    ultimoDetectado = decodedText;
                    tiempoUltimo = ahora;

                    if (codigosEscaneados.includes(decodedText)) {
                        reproducirBeep(true);
                        mostrarAviso("⚠️ Ya escaneado: " + decodedText, "#FFB300");
                        return;
                    }

                    reproducirBeep(false);
                    codigosEscaneados.push(decodedText);
                    actualizarVistaLista();
                    mostrarAviso("✔️ Agregado: " + decodedText, "#00FF88");
                },
                (errorMessage) => {}
            ).catch(err => {
                readerDiv.style.display = 'none';
                document.getElementById('btn-iniciar').style.display = 'block';
                document.getElementById('btn-apagar').style.display = 'none';
                alert("Error al iniciar la cámara: " + err);
            });
        }

        function apagarCamaraEnVivo() {
            if (html5QrCode) {
                html5QrCode.stop().then(() => {
                    document.getElementById('reader').style.display = 'none';
                    document.getElementById('btn-iniciar').style.display = 'block';
                    document.getElementById('btn-apagar').style.display = 'none';
                }).catch(err => {
                    document.getElementById('reader').style.display = 'none';
                    document.getElementById('btn-iniciar').style.display = 'block';
                    document.getElementById('btn-apagar').style.display = 'none';
                });
            } else {
                document.getElementById('reader').style.display = 'none';
                document.getElementById('btn-iniciar').style.display = 'block';
                document.getElementById('btn-apagar').style.display = 'none';
            }
        }

        function eliminarCodigo(index) {
            codigosEscaneados.splice(index, 1);
            actualizarVistaLista();
        }

        function actualizarVistaLista() {
            const contenedor = document.getElementById('lista-codigos');
            let htmlItems = "";
            codigosEscaneados.forEach((cod, idx) => {
                htmlItems += `<div class="codigo-item"><span>📌 ${cod}</span><button type="button" class="btn-eliminar" onclick="eliminarCodigo(${idx})">❌ Quitar</button></div>`;
            });
            contenedor.innerHTML = htmlItems || '<div style="color: #666; text-align: center; padding: 15px;" id="placeholder-vacio">Aún no hay códigos escaneados</div>';
            document.getElementById('contador-lote').innerText = codigosEscaneados.length;
        }

        function enviarLoteStock() {
            if (codigosEscaneados.length === 0) {
                alert("Primero debes escanear al menos un código.");
                return;
            }
            if(html5QrCode) {
                try { html5QrCode.stop(); } catch(e) {}
            }

            const productoId = document.getElementById('producto_id').value;
            const form = document.createElement('form');
            form.method = 'POST';
            form.action = '/stock-movil-lote';

            const inputProd = document.createElement('input');
            inputProd.type = 'hidden';
            inputProd.name = 'producto_id';
            inputProd.value = productoId;
            form.appendChild(inputProd);

            const inputCodigos = document.createElement('input');
            inputCodigos.type = 'hidden';
            inputCodigos.name = 'codigos_json';
            inputCodigos.value = JSON.stringify(codigosEscaneados);
            form.appendChild(inputCodigos);

            document.body.appendChild(form);
            form.submit();
        }
    </script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(MOBILE_INDEX_TEMPLATE)

@app.route("/registro-taller", methods=["GET", "POST"])
def registro_taller():
    if request.method == "POST":
        cliente = request.form.get("cliente")
        telefono = request.form.get("telefono", "")
        tipo = request.form.get("tipo", "CELULAR")
        marca = request.form.get("marca", "SAMSUNG")
        modelo = request.form.get("modelo")
        clave = request.form.get("clave", "")
        falla = request.form.get("falla", "")
        costo = float(request.form.get("costo", 0) or 0)
        anticipo = float(request.form.get("anticipo", 0) or 0)
        restante = costo - anticipo

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO tickets (cliente, telefono, tipo, marca, modelo, clave, falla, costo, anticipo, restante, estado)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Recibido / En Diagnostico')
        """, (cliente, telefono, tipo, marca, modelo, clave, falla, costo, anticipo, restante))
        conn.commit()
        conn.close()
        return "<h2 style='color:#00FF88; background:#080808; text-align:center; padding:50px;'>¡Orden de taller registrada correctamente!</h2><br><a href='/registro-taller' style='color:#00B0FF; text-align:center; display:block;'>Registrar otra</a>"

    return render_template_string(MOBILE_REGISTRO_TEMPLATE)

@app.route("/inventario-movil", methods=["GET", "POST"])
def inventario_movil():
    if request.method == "POST":
        codigo = request.form.get("codigo", "").strip()
        nombre = request.form.get("nombre", "").strip()
        categoria = request.form.get("categoria", "GENERAL")
        costo = float(request.form.get("costo", 0) or 0)
        precio = float(request.form.get("precio", 0) or 0)
        stock = int(request.form.get("stock", 1) or 1)

        foto_path = ""
        if 'foto' in request.files:
            file = request.files['foto']
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                filename = f"{int(time.time())}_{filename}"
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(save_path)
                try:
                    with Image.open(save_path) as img:
                        img = ImageOps.exif_transpose(img)
                        img.save(save_path)
                except:
                    pass
                foto_path = f"uploads/productos/{filename}"

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO inventario (codigo, nombre, categoria, costo_compra, precio, stock, foto_path)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (codigo, nombre, categoria, costo, precio, stock, foto_path))
        conn.commit()
        conn.close()
        return "<h2 style='color:#00FF88; background:#080808; text-align:center; padding:50px;'>¡Producto guardado exitosamente en la PC!</h2><br><a href='/inventario-movil' style='color:#00B0FF; text-align:center; display:block;'>Agregar otro</a>"

    return render_template_string(MOBILE_INVENTARIO_TEMPLATE)

@app.route("/stock-movil", methods=["GET"])
def stock_movil():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT id, nombre, stock FROM inventario ORDER BY nombre ASC")
    productos = cursor.fetchall()
    conn.close()
    return render_template_string(MOBILE_STOCK_TEMPLATE, productos=productos)

@app.route("/stock-movil-lote", methods=["POST"])
def stock_movil_lote():
    prod_id = request.form.get("producto_id")
    codigos_json = request.form.get("codigos_json", "[]")
    
    try:
        codigos = json.loads(codigos_json)
    except:
        codigos = []

    if not codigos:
        return "<h2 style='color:#ff5252; background:#080808; text-align:center; padding:50px;'>No se recibieron códigos válidos.</h2><br><a href='/stock-movil' style='color:#00B0FF; text-align:center; display:block;'>Volver</a>"

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    agregados = 0
    duplicados = 0

    for codigo in codigos:
        codigo = codigo.strip()
        if not codigo:
            continue
        cursor.execute("SELECT id FROM inventario WHERE codigo = ?", (codigo,))
        if cursor.fetchone():
            duplicados += 1
        else:
            cursor.execute("UPDATE inventario SET codigo = ?, stock = stock + 1 WHERE id = ?", (codigo, prod_id))
            conn.commit()
            agregados += 1

    conn.close()

    resultado_html = f"""
    <div style='background:#080808; color:#FFB300; text-align:center; padding:40px; font-family:sans-serif;'>
        <h2 style='color:#00FF88;'>¡Lote Procesado con Éxito!</h2>
        <p style='font-size: 18px; color:#fff;'>Piezas agregadas al stock: <b>{agregados}</b></p>
        <p style='font-size: 16px; color:#ff5252;'>Códigos omitidos por estar duplicados: <b>{duplicados}</b></p>
        <br><a href='/stock-movil' style='color:#00B0FF; font-size:16px; text-decoration:none;'>⚡ Escanear otro lote</a>
        <br><br><a href='/' style='color:#FFB300; font-size:16px; text-decoration:none;'>🏠 Volver al Menú Principal</a>
    </div>
    """
    return resultado_html

@app.route("/qr/<seccion>")
def descargar_qr(seccion):
    ip = obtener_ip_local()
    url_destino = f"http://{ip}:5000/{seccion}"
    nombre_archivo = f"qr_{seccion}.png"
    ruta_qr = generar_qr_url(url_destino, nombre_archivo)
    return send_file(ruta_qr, mimetype='image/png')

def iniciar_servidor():
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)