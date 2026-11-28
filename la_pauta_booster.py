# -*- coding: utf-8 -*-
"""
LA PAUTA BOOSTER  -  Optimizador "MODO PAPA" para PCs de pocos recursos (Windows)
Solo usa librerias que ya trae Python (no hay que instalar nada extra).
"""
import os
import sys
import re
import csv
import json
import time
import shutil
import ctypes
import queue
import threading
import subprocess
from ctypes import wintypes
import tkinter as tk
from tkinter import filedialog, messagebox

# ----------------------------------------------------------------------
# CONFIGURACION (puedes editar estos valores)
# ----------------------------------------------------------------------
APP_NAME = "LA PAUTA BOOSTER"
RES_ANCHO = 800          # cambia a 640 si quieres aun mas bajo
RES_ALTO = 600           # cambia a 480 si usas 640
NO_WINDOW = 0x08000000
HIGH_PRIORITY = 0x00000080

DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "LaPautaBooster")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")

# Programas que se cierran al activar el MODO PAPA (puedes agregar mas)
APPS_A_CERRAR = [
    "chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe",
    "discord.exe", "WhatsApp.exe", "WhatsApp.Root.exe", "Telegram.exe",
    "Spotify.exe", "Teams.exe", "ms-teams.exe", "OneDrive.exe",
    "Skype.exe", "Zoom.exe",
]

# Ajustes de GTA V (settings.xml) -> todo al minimo
GTA_AJUSTES = {
    "ScreenWidth": str(RES_ANCHO),
    "ScreenHeight": str(RES_ALTO),
    "Windowed": "2",                 # 2 = ventana sin bordes
    "VSync": "0",
    "TextureQuality": "0",
    "ShaderQuality": "0",
    "ShadowQuality": "0",
    "ReflectionQuality": "0",
    "ReflectionMSAA": "0",
    "SSAO": "0",
    "AnisotropicFiltering": "0",
    "MSAA": "0",
    "MSAAFragments": "0",
    "MSAAQuality": "0",
    "PostFX": "0",
    "GrassQuality": "0",
    "ParticleQuality": "0",
    "WaterQuality": "0",
    "Tessellation": "0",
    "ShadowSoftness": "0",
    "DX_Version": "0",
    "FXAA_Enabled": "false",
    "TXAA_Enabled": "false",
    "DoF": "false",
    "Lighting_FogVolumes": "false",
    "Shader_SSA": "false",
    "UltraShadows_Enabled": "false",
    "Shadow_ParticleShadows": "false",
    "Shadow_LongShadows": "false",
    "MotionBlurStrength": "0.000000",
    "CityDensity": "0.000000",           # poblacion y trafico
    "PedVarietyMultiplier": "0.000000",
    "VehicleVarietyMultiplier": "0.000000",
    "LodScale": "0.000000",              # distancia de dibujo
    "PedLodBias": "0.000000",
    "VehicleLodBias": "0.000000",
    "MaxLodScale": "0.000000",
    "Shadow_Distance": "0.000000",
}
GTA_COMMANDLINE = "-lowmemory -nomemrestrict -norestrictions"
GTA_EXES = ("gta5.exe", "playgtav.exe")

# ----------------------------------------------------------------------
# UTILIDADES DE WINDOWS
# ----------------------------------------------------------------------
k32 = psapi = None
if os.name == "nt":
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    psapi.EmptyWorkingSet.argtypes = [wintypes.HANDLE]


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, errors="ignore",
                          creationflags=NO_WINDOW)


def documentos():
    buf = ctypes.create_unicode_buffer(260)
    try:
        ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf)
    except Exception:
        pass
    return buf.value or os.path.join(os.path.expanduser("~"), "Documents")


def cerrar_apps():
    cerradas = []
    for exe in APPS_A_CERRAR:
        r = run(["taskkill", "/F", "/IM", exe])
        if r.returncode == 0:
            cerradas.append(exe)
    return cerradas


def limpiar_ram():
    arr = (wintypes.DWORD * 4096)()
    needed = wintypes.DWORD()
    if not psapi.EnumProcesses(arr, ctypes.sizeof(arr), ctypes.byref(needed)):
        return 0
    n = needed.value // ctypes.sizeof(wintypes.DWORD)
    limpios = 0
    for i in range(n):
        pid = arr[i]
        if pid == 0:
            continue
        h = k32.OpenProcess(0x0500, False, pid)  # QUERY_INFO | SET_QUOTA
        if h:
            if psapi.EmptyWorkingSet(h):
                limpios += 1
            k32.CloseHandle(h)
    return limpios


def pids_de(nombre_exe):
    r = run(["tasklist", "/FI", "IMAGENAME eq " + nombre_exe, "/FO", "CSV", "/NH"])
    pids = []
    for fila in csv.reader(r.stdout.splitlines()):
        if len(fila) >= 2 and fila[0].lower() == nombre_exe.lower():
            try:
                pids.append(int(fila[1]))
            except ValueError:
                pass
    return pids


def poner_prioridad_alta(pid):
    h = k32.OpenProcess(0x0200, False, pid)  # SET_INFORMATION
    if not h:
        return False
    ok = k32.SetPriorityClass(h, HIGH_PRIORITY)
    k32.CloseHandle(h)
    return bool(ok)


class DEVMODE(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", ctypes.c_wchar * 32),
        ("dmSpecVersion", wintypes.WORD),
        ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD),
        ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        ("dmPositionX", wintypes.LONG),
        ("dmPositionY", wintypes.LONG),
        ("dmDisplayOrientation", wintypes.DWORD),
        ("dmDisplayFixedOutput", wintypes.DWORD),
        ("dmColor", ctypes.c_short),
        ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short),
        ("dmFormName", ctypes.c_wchar * 32),
        ("dmLogPixels", wintypes.WORD),
        ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD),
        ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD),
        ("dmDisplayFrequency", wintypes.DWORD),
        ("dmICMMethod", wintypes.DWORD),
        ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD),
        ("dmDitherType", wintypes.DWORD),
        ("dmReserved1", wintypes.DWORD),
        ("dmReserved2", wintypes.DWORD),
        ("dmPanningWidth", wintypes.DWORD),
        ("dmPanningHeight", wintypes.DWORD),
    ]


def bajar_resolucion_windows(w, h):
    """Baja la resolucion de TODO Windows (sirve para cualquier juego). No se guarda
    en el registro: al reiniciar o con 'Restaurar todo' vuelve a la normal."""
    u = ctypes.windll.user32
    dm = DEVMODE()
    dm.dmSize = ctypes.sizeof(DEVMODE)
    if not u.EnumDisplaySettingsW(None, -1, ctypes.byref(dm)):
        return False
    dm.dmPelsWidth = w
    dm.dmPelsHeight = h
    dm.dmFields = 0x80000 | 0x100000
    if u.ChangeDisplaySettingsW(ctypes.byref(dm), 2) != 0:   # prueba
        return False
    return u.ChangeDisplaySettingsW(ctypes.byref(dm), 0) == 0


def restaurar_resolucion_windows():
    ctypes.windll.user32.ChangeDisplaySettingsW(None, 0)


def plan_energia_actual():
    r = run(["powercfg", "/getactivescheme"])
    m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F-]{27})", r.stdout)
    return m.group(1) if m else None


# ----------------------------------------------------------------------
# CONFIGURACION GUARDADA
# ----------------------------------------------------------------------
def cargar_config():
    base = {"juegos": [], "estado": {"respaldos": [], "creados": [], "plan": None, "resolucion": False}}
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        base.update(data)
        base["estado"] = {**{"respaldos": [], "creados": [], "plan": None, "resolucion": False},
                          **base.get("estado", {})}
    except Exception:
        pass
    return base


def guardar_config(cfg):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


# ----------------------------------------------------------------------
# PROGRAMA
# ----------------------------------------------------------------------
class Booster(tk.Tk):
    BG = "#14161a"
    NARANJA = "#ff8a00"

    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("560x720")
        self.minsize(520, 680)
        self.configure(bg=self.BG)
        self.cfg = cargar_config()
        self.q = queue.Queue()
        self.ocupado = False
        self.bajar_res = tk.BooleanVar(value=True)
        self._ui()
        self._refrescar_lista()
        self.after(150, self._poll)

    # ---------------- interfaz ----------------
    def _ui(self):
        tk.Label(self, text=APP_NAME, font=("Segoe UI", 26, "bold"),
                 bg=self.BG, fg=self.NARANJA).pack(pady=(14, 0))
        tk.Label(self, text="Haz clic en tu juego y luego en MODO PAPA",
                 font=("Segoe UI", 11), bg=self.BG, fg="#cccccc").pack(pady=(0, 8))

        marco = tk.Frame(self, bg=self.BG)
        marco.pack(fill="both", expand=True, padx=16)
        self.lista = tk.Listbox(marco, font=("Segoe UI", 15), height=7, bg="#1f2228", fg="white",
                                selectbackground=self.NARANJA, selectforeground="black",
                                activestyle="none", bd=0, highlightthickness=0)
        sb = tk.Scrollbar(marco, command=self.lista.yview)
        self.lista.config(yscrollcommand=sb.set)
        self.lista.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.lista.bind("<Double-Button-1>", lambda e: self.modo_papa())

        tk.Checkbutton(self, text="Bajar tambien la resolucion de Windows a %dx%d mientras juego" % (RES_ANCHO, RES_ALTO),
                       variable=self.bajar_res, bg=self.BG, fg="white", selectcolor="#1f2228",
                       activebackground=self.BG, activeforeground="white",
                       font=("Segoe UI", 10)).pack(pady=(8, 4))

        self._boton("MODO PAPA", self.modo_papa, self.NARANJA, "black", 22, 2)
        fila = tk.Frame(self, bg=self.BG)
        fila.pack(fill="x", padx=16, pady=4)
        self._boton("+ Agregar Juego", self.agregar_juego, "#2d8cff", "white", 13, 2, fila, "left")
        self._boton("Quitar Juego", self.quitar_juego, "#555a63", "white", 13, 2, fila, "right")
        self._boton("RESTAURAR TODO", self.restaurar_todo, "#2fa84f", "white", 16, 2)

        self.log_box = tk.Text(self, height=8, bg="#0d0e11", fg="#9fe3a8", font=("Consolas", 9),
                               bd=0, state="disabled", wrap="word")
        self.log_box.pack(fill="x", padx=16, pady=(6, 14))

    def _boton(self, texto, cmd, bg, fg, size, pady, parent=None, side=None):
        b = tk.Button(parent or self, text=texto, command=cmd, bg=bg, fg=fg,
                      activebackground=bg, font=("Segoe UI", size, "bold"),
                      bd=0, cursor="hand2", pady=pady)
        if side:
            b.pack(side=side, expand=True, fill="x", padx=3)
        else:
            b.pack(fill="x", padx=16, pady=4)
        return b

    # ---------------- log ----------------
    def log(self, msg):
        self.q.put(msg)

    def _poll(self):
        try:
            while True:
                m = self.q.get_nowait()
                self.log_box.config(state="normal")
                self.log_box.insert("end", m + "\n")
                self.log_box.see("end")
                self.log_box.config(state="disabled")
        except queue.Empty:
            pass
        self.after(150, self._poll)

    # ---------------- lista de juegos ----------------
    def _refrescar_lista(self):
        self.lista.delete(0, "end")
        for j in self.cfg["juegos"]:
            self.lista.insert("end", "  " + j["nombre"])

    def agregar_juego(self):
        ruta = filedialog.askopenfilename(title="Elige el .exe del juego o programa",
                                          filetypes=[("Programas", "*.exe"), ("Todos", "*.*")])
        if not ruta:
            return
        ruta = os.path.normpath(ruta)
        if any(j["ruta"].lower() == ruta.lower() for j in self.cfg["juegos"]):
            messagebox.showinfo(APP_NAME, "Ese juego ya esta en la lista.")
            return
        nombre = os.path.splitext(os.path.basename(ruta))[0]
        self.cfg["juegos"].append({"nombre": nombre, "ruta": ruta})
        guardar_config(self.cfg)
        self._refrescar_lista()
        self.log("Agregado: " + nombre)

    def quitar_juego(self):
        sel = self.lista.curselection()
        if not sel:
            return
        j = self.cfg["juegos"].pop(sel[0])
        guardar_config(self.cfg)
        self._refrescar_lista()
        self.log("Quitado: " + j["nombre"])

    # ---------------- MODO PAPA ----------------
    def modo_papa(self):
        if self.ocupado:
            return
        sel = self.lista.curselection()
        if not sel:
            messagebox.showinfo(APP_NAME, "Primero haz clic en un juego de la lista.\n"
                                          "Si no hay ninguno, usa '+ Agregar Juego'.")
            return
        juego = self.cfg["juegos"][sel[0]]
        if not os.path.exists(juego["ruta"]):
            messagebox.showerror(APP_NAME, "No encuentro este archivo:\n" + juego["ruta"])
            return
        if not messagebox.askyesno(APP_NAME, "Se van a CERRAR Chrome, Discord, WhatsApp y otros programas "
                                             "para liberar RAM.\n\nGuarda tu trabajo antes. ¿Continuar?"):
            return
        self.ocupado = True
        threading.Thread(target=self._trabajo_papa, args=(juego,), daemon=True).start()

    def _respaldar(self, ruta):
        bak = ruta + ".pauta_backup"
        est = self.cfg["estado"]
        if os.path.exists(ruta) and not os.path.exists(bak):
            shutil.copy2(ruta, bak)
        if os.path.exists(bak) and ruta not in est["respaldos"]:
            est["respaldos"].append(ruta)

    def _ajustar_gta(self, exe_ruta):
        est = self.cfg["estado"]
        # 1) settings.xml
        settings = os.path.join(documentos(), "Rockstar Games", "GTA V", "settings.xml")
        if os.path.exists(settings):
            self._respaldar(settings)
            with open(settings, "r", encoding="utf-8-sig", errors="ignore") as f:
                txt = f.read()
            cambios = 0
            for clave, valor in GTA_AJUSTES.items():
                patron = r'(<%s\s+value=")[^"]*(")' % re.escape(clave)
                txt, n = re.subn(patron, lambda m: m.group(1) + valor + m.group(2), txt)
                cambios += n
            with open(settings, "w", encoding="utf-8") as f:
                f.write(txt)
            self.log("GTA V: settings.xml en bajo (%d ajustes)." % cambios)
        else:
            self.log("GTA V: no encontre settings.xml (abre el juego una vez normal y vuelve a intentar).")
        # 2) commandline.txt
        cmd = os.path.join(os.path.dirname(exe_ruta), "commandline.txt")
        try:
            if os.path.exists(cmd):
                self._respaldar(cmd)
            elif cmd not in est["creados"]:
                est["creados"].append(cmd)
            with open(cmd, "w", encoding="utf-8") as f:
                f.write(GTA_COMMANDLINE)
            self.log("GTA V: commandline.txt creado.")
        except PermissionError:
            self.log("No pude crear commandline.txt (ejecuta el programa como Administrador).")

    def _trabajo_papa(self, juego):
        try:
            est = self.cfg["estado"]
            self.log("=== MODO PAPA: " + juego["nombre"] + " ===")

            cerradas = cerrar_apps()
            self.log("Cerrados: " + (", ".join(cerradas) if cerradas else "nada que cerrar"))

            if est.get("plan") is None:
                est["plan"] = plan_energia_actual()
            run(["powercfg", "/setactive", "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"])
            self.log("Plan de energia: Alto rendimiento.")

            exe = os.path.basename(juego["ruta"]).lower()
            if exe in GTA_EXES:
                self._ajustar_gta(juego["ruta"])

            if self.bajar_res.get():
                if bajar_resolucion_windows(RES_ANCHO, RES_ALTO):
                    est["resolucion"] = True
                    self.log("Resolucion de Windows: %dx%d." % (RES_ANCHO, RES_ALTO))
                else:
                    self.log("Tu pantalla no acepto %dx%d, la dejo como esta." % (RES_ANCHO, RES_ALTO))
            guardar_config(self.cfg)

            time.sleep(1.5)
            self.log("RAM limpiada en %d procesos." % limpiar_ram())

            carpeta = os.path.dirname(juego["ruta"])
            try:
                subprocess.Popen([juego["ruta"]], cwd=carpeta, creationflags=HIGH_PRIORITY)
            except OSError:
                os.startfile(juego["ruta"])   # por si pide permisos de administrador
            self.log("Juego abierto. Poniendo prioridad alta...")

            nombres = [os.path.basename(juego["ruta"])]
            if exe in GTA_EXES:
                nombres.append("GTA5.exe")
            hechos = set()
            for _ in range(40):                 # vigila ~2 minutos
                for n in nombres:
                    for pid in pids_de(n):
                        if pid not in hechos and poner_prioridad_alta(pid):
                            hechos.add(pid)
                            self.log("Prioridad ALTA: %s (PID %d)" % (n, pid))
                if hechos and (exe not in GTA_EXES or any(True for _ in pids_de("GTA5.exe"))):
                    break
                time.sleep(3)
            self.log("Listo. Cuando termines pulsa RESTAURAR TODO.")
        except Exception as e:
            self.log("ERROR: %s" % e)
        finally:
            self.ocupado = False

    # ---------------- RESTAURAR ----------------
    def restaurar_todo(self):
        if self.ocupado:
            return
        self.ocupado = True
        threading.Thread(target=self._trabajo_restaurar, daemon=True).start()

    def _trabajo_restaurar(self):
        try:
            est = self.cfg["estado"]
            self.log("=== RESTAURANDO ===")
            for ruta in list(est["respaldos"]):
                bak = ruta + ".pauta_backup"
                try:
                    if os.path.exists(bak):
                        shutil.copy2(bak, ruta)
                        os.remove(bak)
                        self.log("Restaurado: " + os.path.basename(ruta))
                except Exception as e:
                    self.log("No pude restaurar %s (%s)" % (ruta, e))
            est["respaldos"] = []
            for ruta in list(est["creados"]):
                try:
                    if os.path.exists(ruta):
                        os.remove(ruta)
                        self.log("Eliminado: " + os.path.basename(ruta))
                except Exception as e:
                    self.log("No pude borrar %s (%s)" % (ruta, e))
            est["creados"] = []
            restaurar_resolucion_windows()
            est["resolucion"] = False
            self.log("Resolucion de Windows restaurada.")
            if est.get("plan"):
                run(["powercfg", "/setactive", est["plan"]])
                self.log("Plan de energia restaurado.")
            est["plan"] = None
            guardar_config(self.cfg)
            self.log("Todo volvio a la normalidad. (Los programas que se cerraron los abres tu.)")
        except Exception as e:
            self.log("ERROR: %s" % e)
        finally:
            self.ocupado = False


if __name__ == "__main__":
    if os.name != "nt":
        print("LA PAUTA BOOSTER solo funciona en Windows.")
        sys.exit(1)
    Booster().mainloop()
