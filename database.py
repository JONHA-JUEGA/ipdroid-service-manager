import sqlite3
import os
from datetime import datetime

DB_FILE = "ipdroid_taller.db"

def inicializar_bd():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    # Tabla principal de tickets con control financiero y estados
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT,
            cliente TEXT,
            telefono TEXT,
            tipo TEXT,
            modelo TEXT,
            clave TEXT,
            falla TEXT,
            estado TEXT,
            costo REAL DEFAULT 0.0,
            anticipo REAL DEFAULT 0.0,
            restante REAL DEFAULT 0.0
        )
    ''')
    
    # Migración automática por si la tabla ya existía sin columnas financieras
    columnas_nuevas = [
        ("costo", "REAL DEFAULT 0.0"),
        ("anticipo", "REAL DEFAULT 0.0"),
        ("restante", "REAL DEFAULT 0.0")
    ]
    for col_nombre, col_tipo in columnas_nuevas:
        try:
            cursor.execute(f"ALTER TABLE tickets ADD COLUMN {col_nombre} {col_tipo}")
        except sqlite3.OperationalError:
            pass  # La columna ya existe

    # Tabla para ventas rápidas de accesorios
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT,
            producto TEXT,
            monto REAL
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
        INSERT INTO tickets (fecha, cliente, telefono, tipo, modelo, clave, falla, estado, costo, anticipo, restante)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        fecha_actual, 
        datos['cliente'], 
        datos['telefono'], 
        datos['tipo'], 
        datos['modelo'], 
        datos['clave'], 
        datos['falla'], 
        estado_inicial, 
        datos['costo'], 
        datos['anticipo'], 
        datos['restante']
    ))
    conn.commit()
    ticket_id = cursor.lastrowid
    conn.close()
    return ticket_id, fecha_actual

def registrar_venta_bd(producto, monto):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    fecha_actual = datetime.now().strftime("%d/%m/%Y %I:%M %p")
    cursor.execute("INSERT INTO ventas (fecha, producto, monto) VALUES (?, ?, ?)", (fecha_actual, producto, monto))
    conn.commit()
    conn.close()