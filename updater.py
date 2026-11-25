import os
import sys
import json
import urllib.request
import subprocess
from tkinter import messagebox

# Cambia esto por tu usuario y repositorio real en GitHub
URL_VERSION_REMOTA = "https://raw.githubusercontent.com/JONHA-JUEGA/ipdroid-service-manager/main/version.json"
VERSION_LOCAL = "1.0"  # Recuerda actualizar este número cada vez que compiles una nueva versión local

def verificar_actualizacion_automatica():
    try:
        req = urllib.request.Request(URL_VERSION_REMOTA, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read().decode('utf-8'))
            version_remota = data.get("version")
            changelog = data.get("changelog", "Mejoras generales y correcciones.")
            url_descarga = data.get("url_exe")
            
            if version_remota and version_remota != VERSION_LOCAL:
                if messagebox.askyesno("Actualización Automática - MiTaFá", 
                                       f"¡Hay una nueva versión ({version_remota}) disponible!\n\nNovedades:\n{changelog}\n\n¿Deseas actualizar e instalar ahora?"):
                    descargar_e_instalar_exe(url_descarga)
    except Exception:
        pass # Si no hay internet o servidor remoto, la aplicación abre offline sin interrumpir

def descargar_e_instalar_exe(url_exe):
    try:
        exe_temporal = "update_temp.exe"
        # Descarga el nuevo .exe de GitHub en segundo plano
        urllib.request.urlretrieve(url_exe, exe_temporal)
        
        # Script de Windows por lotes para reemplazar el ejecutable anterior de forma limpia al cerrar
        batch_script = f"""
        @echo off
        timeout /t 2 /nobreak > nul
        move /y "{exe_temporal}" "{sys.executable}"
        start "" "{sys.executable}"
        del "%~f0"
        """
        with open("update.bat", "w", encoding="utf-8") as b:
            b.write(batch_script)
        
        # Ejecuta el script de reemplazo y cierra la aplicación actual
        subprocess.Popen("update.bat", shell=True)
        sys.exit()
    except Exception as e:
        messagebox.showerror("Error de Actualización", f"No se pudo completar la actualización automática:\n{e}")