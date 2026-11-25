import sqlite3
from datetime import datetime

DB_FILE = "mitafa_taller.db"

def inicializar_bd():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT,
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
            pago_anticipo TEXT,
            estado TEXT
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS inventario (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT DEFAULT '',
            nombre TEXT,
            categoria TEXT DEFAULT 'GENERAL',
            costo_compra REAL DEFAULT 0.0,
            precio REAL,
            stock INTEGER
        )
    ''')
    
    # Migración segura por si la tabla inventario ya existía sin las nuevas columnas
    cursor.execute("PRAGMA table_info(inventario)")
    cols_existentes = [col[1] for col in cursor.fetchall()]
    if "codigo" not in cols_existentes:
        cursor.execute("ALTER TABLE inventario ADD COLUMN codigo TEXT DEFAULT ''")
    if "categoria" not in cols_existentes:
        cursor.execute("ALTER TABLE inventario ADD COLUMN categoria TEXT DEFAULT 'GENERAL'")
    if "costo_compra" not in cols_existentes:
        cursor.execute("ALTER TABLE inventario ADD COLUMN costo_compra REAL DEFAULT 0.0")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT,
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
    fecha_actual = datetime.now().strftime("%d/%m/%Y %I:%M %p")
    estado_inicial = "Recibido / En Diagnostico"
    cursor.execute('''
        INSERT INTO tickets (fecha, cliente, telefono, tipo, marca, modelo, clave, falla, costo, anticipo, restante, pago_anticipo, estado)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        fecha_actual,
        datos['cliente'],
        datos['telefono'],
        datos['tipo'],
        datos['marca'],
        datos['modelo'],
        datos['clave'],
        datos['falla'],
        datos['costo'],
        datos['anticipo'],
        datos['restante'],
        datos.get('pago_anticipo', 'EFECTIVO'),
        estado_inicial
    ))
    ticket_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return ticket_id, fecha_actual

def registrar_venta_bd(productos_texto, total, metodo):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    fecha_actual = datetime.now().strftime("%d/%m/%Y %I:%M %p")
    cursor.execute("INSERT INTO ventas (fecha, productos, monto, metodo_pago) VALUES (?, ?, ?, ?)",
                   (fecha_actual, productos_texto, total, metodo))
    conn.commit()
    conn.close()