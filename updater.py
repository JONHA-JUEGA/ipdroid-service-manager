import os
import sys
import json
import urllib.request
import subprocess
from tkinter import messagebox

URL_VERSION_REMOTA = "https://raw.githubusercontent.com/JONHA-JUEGA/ipdroid-service-manager/main/version.json"
VERSION_LOCAL = "1.1"  # Debe coincidir exactamente con la versión actual de tu version.json

def verificar_actualizacion_automatica():
    try:
        req = urllib.request.Request(URL_VERSION_REMOTA, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=3) as response:
            data = json.loads(response.read().decode('utf-8'))
            version_remota = data.get("version")
            changelog = data.get("changelog", "Mejoras generales y correcciones.")
            url_descarga = data.get("url_exe")
            
            # Solo avisa si la versión remota es estrictamente MAYOR a la local
            if version_remota and version_remota > VERSION_LOCAL:
                if messagebox.askyesno("Actualización Automática - MTF", 
                                       f"¡Hay una nueva versión ({version_remota}) disponible!\n\nNovedades:\n{changelog}\n\n¿Deseas descargarla e instalar ahora?"):
                    descargar_e_instalar_exe(url_descarga)
    except Exception:
        pass

def descargar_e_instalar_exe(url_exe):
    try:
        exe_temporal = "update_temp.exe"
        urllib.request.urlretrieve(url_exe, exe_temporal)
        
        batch_script = f"""
        @echo off
        timeout /t 2 /nobreak > nul
        move /y "{exe_temporal}" "{sys.executable}"
        start "" "{sys.executable}"
        del "%~f0"
        """
        with open("update.bat", "w", encoding="utf-8") as b:
            b.write(batch_script)
        
        subprocess.Popen("update.bat", shell=True)
        sys.exit()
    except Exception as e:
        messagebox.showerror("Error de Actualización", f"No se pudo completar la actualización automática:\n{e}")