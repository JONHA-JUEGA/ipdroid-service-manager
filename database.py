import sqlite3
from datetime import datetime

DB_FILE = "taller.db"

def inicializar_bd():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT DEFAULT (datetime('localtime')),
            cliente TEXT,
            telefono TEXT,
            tipo TEXT,
            marca TEXT,
            modelo TEXT,
            clave TEXT,
            falla TEXT,
            costo REAL,
            anticipo REAL,
            restante REAL,
            estado TEXT
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS inventario (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT,
            nombre TEXT,
            categoria TEXT,
            costo_compra REAL,
            precio REAL,
            stock INTEGER,
            foto_path TEXT DEFAULT ''
        )
    ''')
    
    try:
        cursor.execute("ALTER TABLE inventario ADD COLUMN foto_path TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT DEFAULT (datetime('localtime')),
            productos TEXT,
            monto REAL,
            metodo_pago TEXT
        )
    ''')
    
    conn.commit()
    conn.close()

def guardar_ticket_bd(datos):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO tickets (cliente, telefono, tipo, marca, modelo, clave, falla, costo, anticipo, restante, estado)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Recibido / En Diagnostico')
    ''', (
        datos.get("cliente"),
        datos.get("telefono", ""),
        datos.get("tipo", "CELULAR"),
        datos.get("marca", "SAMSUNG"),
        datos.get("modelo"),
        datos.get("clave", ""),
        datos.get("falla", ""),
        datos.get("costo", 0.0),
        datos.get("anticipo", 0.0),
        datos.get("restante", 0.0)
    ))
    ticket_id = cursor.lastrowid
    
    cursor.execute("SELECT fecha FROM tickets WHERE id = ?", (ticket_id,))
    row = cursor.fetchone()
    fecha_actual = row[0] if row else datetime.now().strftime("%d/%m/%Y %H:%M")
    
    conn.commit()
    conn.close()
    return ticket_id, fecha_actual

def registrar_venta_bd(productos, monto, metodo_pago):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO ventas (productos, monto, metodo_pago)
        VALUES (?, ?, ?)
    ''', (productos, monto, metodo_pago))
    conn.commit()
    conn.close()