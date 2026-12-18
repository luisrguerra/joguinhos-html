# -*- coding: utf-8 -*-
"""
MacDesk — ambiente desktop com visual inspirado no macOS para Windows 11.

Arquivo único. Execute com:  python macdesk.py
Requisitos: Windows 10/11 e Python 3.10+ (tkinter incluso).
Opcional:   Pillow (pip install pillow) — wallpapers JPG/BMP e redimensionamento de alta qualidade.

Configuração: %AppData%\\MacDesk\\config.json
Log de erros: %AppData%\\MacDesk\\macdesk.log
"""

import sys

if sys.platform != "win32":
    print("O MacDesk funciona somente no Windows.")
    sys.exit(1)

import os
import re
import json
import math
import time
import zlib
import queue
import shutil
import base64
import codecs
import struct
import logging
import datetime
import threading
import subprocess
import winreg
import ctypes
from ctypes import wintypes
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import tkinter.font as tkfont

# Dependência opcional: Pillow (apenas para JPG/BMP e redimensionamento de qualidade no wallpaper)
try:
    from PIL import Image, ImageTk
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

APP_NAME = "MacDesk"
APP_VERSION = "1.0"

# =============================================================================
#  Pastas de dados e log
# =============================================================================
DATA_DIR = Path(os.environ.get("APPDATA") or str(Path.home())) / "MacDesk"
try:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    pass
CONFIG_PATH = DATA_DIR / "config.json"
LOG_PATH = DATA_DIR / "macdesk.log"

log = logging.getLogger("macdesk")
try:
    _handler = logging.FileHandler(str(LOG_PATH), encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(threadName)s: %(message)s"))
    log.addHandler(_handler)
    log.setLevel(logging.INFO)
except OSError:
    log.addHandler(logging.NullHandler())


# =============================================================================
#  DPI awareness (precisa acontecer antes de criar qualquer janela)
# =============================================================================
def _enable_dpi_awareness():
    """Ativa DPI awareness por monitor para a interface ficar nítida com escala."""
    try:
        if ctypes.windll.shcore.SetProcessDpiAwareness(2) == 0:
            return
    except Exception:
        pass
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


_enable_dpi_awareness()

# =============================================================================
#  Win32 via ctypes — bibliotecas, tipos, constantes e estruturas
# =============================================================================
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
ole32 = ctypes.WinDLL("ole32", use_last_error=True)
try:
    winmm = ctypes.WinDLL("winmm")
except OSError:
    winmm = None
try:
    dwmapi = ctypes.WinDLL("dwmapi")
except OSError:
    dwmapi = None

IS_64 = ctypes.sizeof(ctypes.c_void_p) == 8
LONG_PTR = ctypes.c_ssize_t
ULONG_PTR = ctypes.c_size_t
HRESULT = ctypes.c_long
HWND, HICON, HBITMAP, HDC, HANDLE = wintypes.HWND, wintypes.HICON, wintypes.HBITMAP, wintypes.HDC, wintypes.HANDLE
DWORD, UINT, BOOL, WORD, LONG = wintypes.DWORD, wintypes.UINT, wintypes.BOOL, wintypes.WORD, wintypes.LONG
LPCWSTR, LPWSTR = wintypes.LPCWSTR, wintypes.LPWSTR

# Janelas
HWND_BOTTOM = 1
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0010
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = 0x00000080, 0x00040000
GW_OWNER, GA_ROOT = 4, 2
SW_HIDE, SW_SHOW, SW_MINIMIZE, SW_RESTORE = 0, 5, 6, 9
WM_CLOSE = 0x0010
SPI_GETWORKAREA = 0x0030
DWMWA_CLOAKED, DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND = 14, 33, 2
# Teclado
VK_MENU, VK_VOLUME_MUTE, VK_VOLUME_DOWN, VK_VOLUME_UP = 0x12, 0xAD, 0xAE, 0xAF
VK_LWIN, VK_RWIN = 0x5B, 0x5C
KEYEVENTF_KEYUP = 0x0002
# AppBar
ABM_NEW, ABM_REMOVE, ABM_QUERYPOS, ABM_SETPOS = 0, 1, 2, 3
ABE_TOP, ABE_BOTTOM = 1, 3
# Shell
SHGFI_ICON, SHGFI_LARGEICON, SHGFI_PIDL = 0x100, 0x0, 0x8
SHGFI_TYPENAME, SHGFI_USEFILEATTRIBUTES = 0x400, 0x10
FILE_ATTRIBUTE_HIDDEN, FILE_ATTRIBUTE_SYSTEM = 0x2, 0x4
FILE_ATTRIBUTE_DIRECTORY, FILE_ATTRIBUTE_NORMAL = 0x10, 0x80
FO_MOVE, FO_COPY, FO_DELETE = 1, 2, 3
FOF_RENAMEONCOLLISION, FOF_NOCONFIRMATION, FOF_ALLOWUNDO = 0x8, 0x10, 0x40
FOF_NOCONFIRMMKDIR, FOF_WANTNUKEWARNING = 0x200, 0x4000
SEE_MASK_INVOKEIDLIST = 0x0000000C
# Processos
PROCESS_TERMINATE, PROCESS_QUERY_LIMITED_INFORMATION = 0x0001, 0x1000
TH32CS_SNAPPROCESS = 0x2
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
CREATE_NO_WINDOW, DETACHED_PROCESS, CREATE_NEW_PROCESS_GROUP = 0x08000000, 0x00000008, 0x00000200
# COM
COINIT_APARTMENTTHREADED = 0x2
CLSCTX_ALL = 0x17
# Unidades
SEM_FAILCRITICALERRORS = 0x0001
DRIVE_REMOVABLE, DRIVE_FIXED, DRIVE_REMOTE, DRIVE_CDROM = 2, 3, 4, 5
# Som
SND_ASYNC, SND_NODEFAULT, SND_ALIAS = 0x1, 0x2, 0x10000
ERROR_ALREADY_EXISTS = 183

# Ícones do shell32.dll (índices usados no navegador de arquivos e na barra lateral)
SHELL32_DLL = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "shell32.dll")
SI_FILE = 0             # arquivo genérico
SI_DOCUMENT = 1         # documento
SI_APP = 2              # aplicativo / janela
SI_FOLDER = 3           # pasta fechada
SI_FOLDER_OPEN = 4      # pasta aberta
SI_REMOVABLE = 7        # unidade removível
SI_DRIVE = 8            # disco rígido
SI_NETDRIVE = 9         # unidade de rede
SI_CDROM = 11           # unidade de CD/DVD
SI_COMPUTER = 15        # computador
SI_NETWORK = 17         # rede
SI_RECYCLE_EMPTY = 31   # lixeira vazia
SI_RECYCLE_FULL = 32    # lixeira cheia
SI_DESKTOP = 34         # área de trabalho


class RECT(ctypes.Structure):
    _fields_ = [("left", LONG), ("top", LONG), ("right", LONG), ("bottom", LONG)]


class APPBARDATA(ctypes.Structure):
    _fields_ = [("cbSize", DWORD), ("hWnd", HWND), ("uCallbackMessage", UINT),
                ("uEdge", UINT), ("rc", RECT), ("lParam", wintypes.LPARAM)]


class ICONINFO(ctypes.Structure):
    _fields_ = [("fIcon", BOOL), ("xHotspot", DWORD), ("yHotspot", DWORD),
                ("hbmMask", HBITMAP), ("hbmColor", HBITMAP)]


class BITMAP(ctypes.Structure):
    _fields_ = [("bmType", LONG), ("bmWidth", LONG), ("bmHeight", LONG), ("bmWidthBytes", LONG),
                ("bmPlanes", WORD), ("bmBitsPixel", WORD), ("bmBits", ctypes.c_void_p)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", DWORD), ("biWidth", LONG), ("biHeight", LONG), ("biPlanes", WORD),
                ("biBitCount", WORD), ("biCompression", DWORD), ("biSizeImage", DWORD),
                ("biXPelsPerMeter", LONG), ("biYPelsPerMeter", LONG), ("biClrUsed", DWORD),
                ("biClrImportant", DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", DWORD * 3)]


class SHFILEINFOW(ctypes.Structure):
    _fields_ = [("hIcon", HICON), ("iIcon", ctypes.c_int), ("dwAttributes", DWORD),
                ("szDisplayName", ctypes.c_wchar * 260), ("szTypeName", ctypes.c_wchar * 80)]


class SHFILEOPSTRUCTW(ctypes.Structure):
    # Em 32 bits o shellapi.h usa empacotamento de 1 byte
    if not IS_64:
        _pack_ = 1
    _fields_ = [("hwnd", HWND), ("wFunc", UINT), ("pFrom", ctypes.c_void_p), ("pTo", ctypes.c_void_p),
                ("fFlags", WORD), ("fAnyOperationsAborted", BOOL), ("hNameMappings", ctypes.c_void_p),
                ("lpszProgressTitle", LPCWSTR)]


class SHELLEXECUTEINFOW(ctypes.Structure):
    _fields_ = [("cbSize", DWORD), ("fMask", ctypes.c_ulong), ("hwnd", HWND), ("lpVerb", LPCWSTR),
                ("lpFile", LPCWSTR), ("lpParameters", LPCWSTR), ("lpDirectory", LPCWSTR),
                ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE), ("lpIDList", ctypes.c_void_p),
                ("lpClass", LPCWSTR), ("hkeyClass", wintypes.HKEY), ("dwHotKey", DWORD),
                ("hIcon", HANDLE), ("hProcess", HANDLE)]


class SHQUERYRBINFO(ctypes.Structure):
    if not IS_64:
        _pack_ = 1
    _fields_ = [("cbSize", DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", DWORD), ("cntUsage", DWORD), ("th32ProcessID", DWORD),
                ("th32DefaultHeapID", ULONG_PTR), ("th32ModuleID", DWORD), ("cntThreads", DWORD),
                ("th32ParentProcessID", DWORD), ("pcPriClassBase", LONG), ("dwFlags", DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", DWORD), ("Data2", WORD), ("Data3", WORD), ("Data4", ctypes.c_ubyte * 8)]


WNDENUMPROC = ctypes.WINFUNCTYPE(BOOL, HWND, wintypes.LPARAM)


def _fn(dll, name, restype, *argtypes):
    """Obtém uma função da DLL e define restype/argtypes (seguro em 64 bits)."""
    if dll is None:
        return None
    f = getattr(dll, name, None)
    if f is None:
        return None
    f.restype = restype
    f.argtypes = list(argtypes)
    return f


# --- user32 ---
GetSystemMetrics = _fn(user32, "GetSystemMetrics", ctypes.c_int, ctypes.c_int)
SetWindowPos = _fn(user32, "SetWindowPos", BOOL, HWND, HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, UINT)
GetForegroundWindow = _fn(user32, "GetForegroundWindow", HWND)
SetForegroundWindow = _fn(user32, "SetForegroundWindow", BOOL, HWND)
BringWindowToTop = _fn(user32, "BringWindowToTop", BOOL, HWND)
GetWindowTextW = _fn(user32, "GetWindowTextW", ctypes.c_int, HWND, LPWSTR, ctypes.c_int)
GetWindowTextLengthW = _fn(user32, "GetWindowTextLengthW", ctypes.c_int, HWND)
GetClassNameW = _fn(user32, "GetClassNameW", ctypes.c_int, HWND, LPWSTR, ctypes.c_int)
EnumWindows = _fn(user32, "EnumWindows", BOOL, WNDENUMPROC, wintypes.LPARAM)
GetWindowThreadProcessId = _fn(user32, "GetWindowThreadProcessId", DWORD, HWND, ctypes.POINTER(DWORD))
IsWindowVisible = _fn(user32, "IsWindowVisible", BOOL, HWND)
IsWindow = _fn(user32, "IsWindow", BOOL, HWND)
IsIconic = _fn(user32, "IsIconic", BOOL, HWND)
GetWindow = _fn(user32, "GetWindow", HWND, HWND, UINT)
GetAncestor = _fn(user32, "GetAncestor", HWND, HWND, UINT)
GetWindowLongPtrW = (_fn(user32, "GetWindowLongPtrW", LONG_PTR, HWND, ctypes.c_int)
                     or _fn(user32, "GetWindowLongW", LONG, HWND, ctypes.c_int))
SetWindowLongPtrW = (_fn(user32, "SetWindowLongPtrW", LONG_PTR, HWND, ctypes.c_int, LONG_PTR)
                     or _fn(user32, "SetWindowLongW", LONG, HWND, ctypes.c_int, LONG))
ShowWindow = _fn(user32, "ShowWindow", BOOL, HWND, ctypes.c_int)
FindWindowW = _fn(user32, "FindWindowW", HWND, LPCWSTR, LPCWSTR)
FindWindowExW = _fn(user32, "FindWindowExW", HWND, HWND, HWND, LPCWSTR, LPCWSTR)
PostMessageW = _fn(user32, "PostMessageW", BOOL, HWND, UINT, wintypes.WPARAM, wintypes.LPARAM)
LockWorkStation = _fn(user32, "LockWorkStation", BOOL)
keybd_event = _fn(user32, "keybd_event", None, ctypes.c_ubyte, ctypes.c_ubyte, DWORD, ULONG_PTR)
DestroyIcon = _fn(user32, "DestroyIcon", BOOL, HICON)
GetIconInfo = _fn(user32, "GetIconInfo", BOOL, HICON, ctypes.POINTER(ICONINFO))
GetDC = _fn(user32, "GetDC", HDC, HWND)
ReleaseDC = _fn(user32, "ReleaseDC", ctypes.c_int, HWND, HDC)
PrivateExtractIconsW = _fn(user32, "PrivateExtractIconsW", UINT, LPCWSTR, ctypes.c_int, ctypes.c_int,
                           ctypes.c_int, ctypes.POINTER(HICON), ctypes.POINTER(UINT), UINT, UINT)
SystemParametersInfoW = _fn(user32, "SystemParametersInfoW", BOOL, UINT, UINT, ctypes.c_void_p, UINT)
GetDpiForSystem = _fn(user32, "GetDpiForSystem", UINT)
# --- gdi32 ---
GetObjectW = _fn(gdi32, "GetObjectW", ctypes.c_int, HANDLE, ctypes.c_int, ctypes.c_void_p)
GetDIBits = _fn(gdi32, "GetDIBits", ctypes.c_int, HDC, HBITMAP, UINT, UINT, ctypes.c_void_p,
                ctypes.POINTER(BITMAPINFO), UINT)
DeleteObject = _fn(gdi32, "DeleteObject", BOOL, HANDLE)
GetDeviceCaps = _fn(gdi32, "GetDeviceCaps", ctypes.c_int, HDC, ctypes.c_int)
# --- shell32 ---
SHAppBarMessage = _fn(shell32, "SHAppBarMessage", ULONG_PTR, DWORD, ctypes.POINTER(APPBARDATA))
ExtractIconExW = _fn(shell32, "ExtractIconExW", UINT, LPCWSTR, ctypes.c_int, ctypes.POINTER(HICON),
                     ctypes.POINTER(HICON), UINT)
SHGetFileInfoW = _fn(shell32, "SHGetFileInfoW", ULONG_PTR, ctypes.c_void_p, DWORD,
                     ctypes.POINTER(SHFILEINFOW), UINT, UINT)
SHFileOperationW = _fn(shell32, "SHFileOperationW", ctypes.c_int, ctypes.POINTER(SHFILEOPSTRUCTW))
ShellExecuteExW = _fn(shell32, "ShellExecuteExW", BOOL, ctypes.POINTER(SHELLEXECUTEINFOW))
SHGetKnownFolderPath = _fn(shell32, "SHGetKnownFolderPath", HRESULT, ctypes.POINTER(GUID), DWORD,
                           HANDLE, ctypes.POINTER(ctypes.c_void_p))
SHParseDisplayName = _fn(shell32, "SHParseDisplayName", HRESULT, LPCWSTR, ctypes.c_void_p,
                         ctypes.POINTER(ctypes.c_void_p), ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong))
SHQueryRecycleBinW = _fn(shell32, "SHQueryRecycleBinW", HRESULT, LPCWSTR, ctypes.POINTER(SHQUERYRBINFO))
SHEmptyRecycleBinW = _fn(shell32, "SHEmptyRecycleBinW", HRESULT, HWND, LPCWSTR, DWORD)
# --- kernel32 ---
OpenProcess = _fn(kernel32, "OpenProcess", HANDLE, DWORD, BOOL, DWORD)
QueryFullProcessImageNameW = _fn(kernel32, "QueryFullProcessImageNameW", BOOL, HANDLE, DWORD, LPWSTR,
                                 ctypes.POINTER(DWORD))
CloseHandle = _fn(kernel32, "CloseHandle", BOOL, HANDLE)
TerminateProcess = _fn(kernel32, "TerminateProcess", BOOL, HANDLE, UINT)
GetLogicalDrives = _fn(kernel32, "GetLogicalDrives", DWORD)
GetDriveTypeW = _fn(kernel32, "GetDriveTypeW", UINT, LPCWSTR)
GetVolumeInformationW = _fn(kernel32, "GetVolumeInformationW", BOOL, LPCWSTR, LPWSTR, DWORD,
                            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, LPWSTR, DWORD)
SetErrorMode = _fn(kernel32, "SetErrorMode", UINT, UINT)
CreateToolhelp32Snapshot = _fn(kernel32, "CreateToolhelp32Snapshot", HANDLE, DWORD, DWORD)
Process32FirstW = _fn(kernel32, "Process32FirstW", BOOL, HANDLE, ctypes.POINTER(PROCESSENTRY32W))
Process32NextW = _fn(kernel32, "Process32NextW", BOOL, HANDLE, ctypes.POINTER(PROCESSENTRY32W))
CreateMutexW = _fn(kernel32, "CreateMutexW", HANDLE, ctypes.c_void_p, BOOL, LPCWSTR)
GetOEMCP = _fn(kernel32, "GetOEMCP", UINT)
# --- ole32 ---
CoInitializeEx = _fn(ole32, "CoInitializeEx", HRESULT, ctypes.c_void_p, DWORD)
CoCreateInstance = _fn(ole32, "CoCreateInstance", HRESULT, ctypes.POINTER(GUID), ctypes.c_void_p, DWORD,
                       ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))
CoTaskMemFree = _fn(ole32, "CoTaskMemFree", None, ctypes.c_void_p)
CLSIDFromString = _fn(ole32, "CLSIDFromString", HRESULT, LPCWSTR, ctypes.POINTER(GUID))
# --- dwmapi / winmm ---
DwmGetWindowAttribute = _fn(dwmapi, "DwmGetWindowAttribute", HRESULT, HWND, DWORD, ctypes.c_void_p, DWORD)
DwmSetWindowAttribute = _fn(dwmapi, "DwmSetWindowAttribute", HRESULT, HWND, DWORD, ctypes.c_void_p, DWORD)
PlaySoundW = _fn(winmm, "PlaySoundW", BOOL, LPCWSTR, HANDLE, DWORD)


def com_init():
    """Inicializa COM (STA) na thread atual; ignora se já estiver inicializado."""
    try:
        CoInitializeEx(None, COINIT_APARTMENTTHREADED)
    except Exception:
        pass


def make_guid(text):
    g = GUID()
    if CLSIDFromString(text, ctypes.byref(g)) < 0:
        raise OSError("GUID inválido: " + text)
    return g


def _dpi_scale():
    try:
        if GetDpiForSystem:
            return max(1.0, GetDpiForSystem() / 96.0)
    except Exception:
        pass
    try:
        hdc = GetDC(None)
        v = GetDeviceCaps(hdc, 88)  # LOGPIXELSX
        ReleaseDC(None, hdc)
        return max(1.0, v / 96.0)
    except Exception:
        return 1.0


DPI_SCALE = _dpi_scale()


def S(v):
    """Converte medidas lógicas (96 DPI) para pixels físicos."""
    return int(round(v * DPI_SCALE))


def hex_to_rgb(h):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def shade(color, f):
    """Clareia (f > 0) ou escurece (f < 0) uma cor hexadecimal."""
    r, g, b = hex_to_rgb(color)
    if f >= 0:
        r, g, b = (int(v + (255 - v) * f) for v in (r, g, b))
    else:
        r, g, b = (int(v * (1 + f)) for v in (r, g, b))
    return "#%02x%02x%02x" % (r, g, b)


def ellipsis(text, n):
    return text if len(text) <= n else text[: n - 1] + "…"


def fmt_size(n):
    if n is None:
        return "—"
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return (f"{n} {unit}" if unit == "bytes" else f"{n:.1f} {unit}").replace(".", ",")
        n /= 1024.0
    return str(n)


# =============================================================================
#  Funções Win32 de alto nível
# =============================================================================
class Win:
    """Agrupa as chamadas Win32 usadas pelo MacDesk."""

    _proc_cache = {}
    _type_cache = {}

    @staticmethod
    def hwnd_of(widget):
        """HWND da janela de nível superior (wrapper) de um widget Tk."""
        try:
            child = int(widget.winfo_id())
            root = GetAncestor(child, GA_ROOT)
            return int(root or child)
        except Exception:
            return 0

    @staticmethod
    def screen_size():
        return GetSystemMetrics(0), GetSystemMetrics(1)

    @staticmethod
    def work_area():
        r = RECT()
        if SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(r), 0):
            return r.left, r.top, r.right, r.bottom
        w, h = Win.screen_size()
        return 0, 0, w, h

    @staticmethod
    def send_to_bottom(hwnd):
        if hwnd:
            SetWindowPos(hwnd, HWND_BOTTOM, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)

    @staticmethod
    def round_corners(hwnd):
        """Cantos arredondados do Windows 11 (ignorado em versões anteriores)."""
        if hwnd and DwmSetWindowAttribute:
            v = ctypes.c_int(DWMWCP_ROUND)
            DwmSetWindowAttribute(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, ctypes.byref(v), 4)

    @staticmethod
    def make_appwindow(hwnd):
        """Faz uma janela sem bordas aparecer na barra de tarefas e no Alt+Tab."""
        ex = GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        ex = (ex & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
        SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex)

    @staticmethod
    def window_text(hwnd):
        n = GetWindowTextLengthW(hwnd)
        if n <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(n + 1)
        GetWindowTextW(hwnd, buf, n + 1)
        return buf.value

    @staticmethod
    def class_name(hwnd):
        buf = ctypes.create_unicode_buffer(256)
        GetClassNameW(hwnd, buf, 256)
        return buf.value

    @staticmethod
    def window_pid(hwnd):
        pid = DWORD()
        GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value

    @staticmethod
    def is_cloaked(hwnd):
        if not DwmGetWindowAttribute:
            return False
        v = ctypes.c_int(0)
        if DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(v), 4) >= 0:
            return v.value != 0
        return False

    @staticmethod
    def process_path(pid):
        if pid in Win._proc_cache:
            return Win._proc_cache[pid]
        path = ""
        h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if h:
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = DWORD(1024)
                if QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    path = buf.value
            finally:
                CloseHandle(h)
        if len(Win._proc_cache) > 2000:
            Win._proc_cache.clear()
        Win._proc_cache[pid] = path
        return path

    IGNORED_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                       "Windows.UI.Core.CoreWindow", "TopLevelWindowForOverflowXamlIsland",
                       "XamlExplorerHostIslandWindow", "ThumbnailDeviceHelperWnd"}

    @staticmethod
    def enum_app_windows(own_pid):
        """Lista janelas visíveis de aplicativos (EnumWindows + PID + caminho do executável)."""
        result = []

        def callback(hwnd, _lp):
            try:
                if not IsWindowVisible(hwnd) or GetWindow(hwnd, GW_OWNER):
                    return True
                if GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & WS_EX_TOOLWINDOW:
                    return True
                title = Win.window_text(hwnd)
                if not title or Win.class_name(hwnd) in Win.IGNORED_CLASSES or Win.is_cloaked(hwnd):
                    return True
                pid = Win.window_pid(hwnd)
                if pid == own_pid:
                    return True
                result.append({"hwnd": int(hwnd), "pid": pid, "exe": Win.process_path(pid),
                               "title": title, "iconic": bool(IsIconic(hwnd))})
            except Exception:
                pass
            return True

        proc = WNDENUMPROC(callback)
        EnumWindows(proc, 0)
        return result

    @staticmethod
    def activate(hwnd):
        """Traz uma janela para a frente, restaurando-a se estiver minimizada."""
        if not hwnd or not IsWindow(hwnd):
            return
        ShowWindow(hwnd, SW_RESTORE if IsIconic(hwnd) else SW_SHOW)
        if not SetForegroundWindow(hwnd):
            # Contorna o bloqueio de primeiro plano simulando ALT
            keybd_event(VK_MENU, 0, 0, 0)
            keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
            SetForegroundWindow(hwnd)
        BringWindowToTop(hwnd)

    @staticmethod
    def close_window(hwnd):
        PostMessageW(hwnd, WM_CLOSE, 0, 0)

    @staticmethod
    def known_folder(guid_text, fallback):
        try:
            g = make_guid(guid_text)
            p = ctypes.c_void_p()
            if SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) >= 0 and p.value:
                try:
                    return ctypes.wstring_at(p.value)
                finally:
                    CoTaskMemFree(p)
        except Exception:
            log.debug("known_folder falhou", exc_info=True)
        return fallback

    @staticmethod
    def drives():
        """Unidades via GetLogicalDrives + GetVolumeInformationW: (raiz, rótulo, índice de ícone)."""
        res = []
        old = SetErrorMode(SEM_FAILCRITICALERRORS)
        try:
            mask = GetLogicalDrives()
            for i in range(26):
                if not mask & (1 << i):
                    continue
                root = f"{chr(65 + i)}:\\"
                dtype = GetDriveTypeW(root)
                buf = ctypes.create_unicode_buffer(261)
                label = ""
                if GetVolumeInformationW(root, buf, 261, None, None, None, None, 0):
                    label = buf.value
                icon = {DRIVE_REMOVABLE: SI_REMOVABLE, DRIVE_REMOTE: SI_NETDRIVE,
                        DRIVE_CDROM: SI_CDROM}.get(dtype, SI_DRIVE)
                default = {DRIVE_REMOVABLE: "Unidade removível", DRIVE_REMOTE: "Unidade de rede",
                           DRIVE_CDROM: "Unidade de CD/DVD"}.get(dtype, "Disco Local")
                res.append((root, f"{label or default} ({root[:2]})", icon))
        finally:
            SetErrorMode(old)
        return res

    @staticmethod
    def type_name(ext, is_dir=False):
        key = "<dir>" if is_dir else ext
        if key in Win._type_cache:
            return Win._type_cache[key]
        value = ""
        try:
            sfi = SHFILEINFOW()
            attrs = FILE_ATTRIBUTE_DIRECTORY if is_dir else FILE_ATTRIBUTE_NORMAL
            if SHGetFileInfoW("pasta" if is_dir else "arquivo" + ext, attrs, ctypes.byref(sfi),
                              ctypes.sizeof(sfi), SHGFI_TYPENAME | SHGFI_USEFILEATTRIBUTES):
                value = sfi.szTypeName
        except Exception:
            pass
        if not value:
            value = "Pasta" if is_dir else (f"Arquivo {ext[1:].upper()}" if ext else "Arquivo")
        Win._type_cache[key] = value
        return value

    @staticmethod
    def file_op(func, paths, dest=None, flags=FOF_ALLOWUNDO):
        """SHFileOperationW (copiar/mover/lixeira). Strings duplamente terminadas em nulo."""
        src_bytes = ("\0".join(paths)).encode("utf-16-le") + b"\0\0\0\0"
        src = ctypes.create_string_buffer(src_bytes, len(src_bytes))
        op = SHFILEOPSTRUCTW()
        op.hwnd = None
        op.wFunc = func
        op.pFrom = ctypes.addressof(src)
        dst = None
        if dest:
            dst_bytes = dest.encode("utf-16-le") + b"\0\0\0\0"
            dst = ctypes.create_string_buffer(dst_bytes, len(dst_bytes))
            op.pTo = ctypes.addressof(dst)
        op.fFlags = flags
        r = SHFileOperationW(ctypes.byref(op))
        return r == 0 and not op.fAnyOperationsAborted

    @staticmethod
    def move_to_trash(paths):
        # FOF_ALLOWUNDO envia para a Lixeira; FOF_WANTNUKEWARNING avisa se a exclusão fosse definitiva
        return Win.file_op(FO_DELETE, paths, None, FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_WANTNUKEWARNING)

    @staticmethod
    def properties(path):
        sei = SHELLEXECUTEINFOW()
        sei.cbSize = ctypes.sizeof(sei)
        sei.fMask = SEE_MASK_INVOKEIDLIST
        sei.lpVerb = "properties"
        sei.lpFile = path
        sei.nShow = SW_SHOW
        return bool(ShellExecuteExW(ctypes.byref(sei)))

    @staticmethod
    def open_with(path):
        subprocess.Popen(["rundll32.exe", "shell32.dll,OpenAs_RunDLL", path], close_fds=True)

    @staticmethod
    def recycle_bin_items():
        info = SHQUERYRBINFO()
        info.cbSize = ctypes.sizeof(info)
        if SHQueryRecycleBinW(None, ctypes.byref(info)) >= 0:
            return int(info.i64NumItems)
        return 0

    @staticmethod
    def process_table():
        rows = []
        snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snap or snap == INVALID_HANDLE_VALUE:
            return rows
        try:
            pe = PROCESSENTRY32W()
            pe.dwSize = ctypes.sizeof(pe)
            ok = Process32FirstW(snap, ctypes.byref(pe))
            while ok:
                rows.append((pe.th32ProcessID, pe.th32ParentProcessID, pe.szExeFile.lower()))
                ok = Process32NextW(snap, ctypes.byref(pe))
        finally:
            CloseHandle(snap)
        return rows

    @staticmethod
    def descendants(pid, skip=("conhost.exe",)):
        """PIDs descendentes (mais profundos primeiro), ignorando o host de console."""
        table = Win.process_table()
        children = {}
        for p, parent, exe in table:
            children.setdefault(parent, []).append((p, exe))
        out, stack = [], [pid]
        while stack:
            cur = stack.pop()
            for p, exe in children.get(cur, []):
                if p == cur or p in out:
                    continue
                if exe not in skip:
                    out.append(p)
                stack.append(p)
        return list(reversed(out))

    @staticmethod
    def terminate(pid):
        h = OpenProcess(PROCESS_TERMINATE, False, pid)
        if h:
            try:
                TerminateProcess(h, 1)
            finally:
                CloseHandle(h)

    @staticmethod
    def kill_tree(pid):
        for p in Win.descendants(pid, skip=()):
            Win.terminate(p)
        Win.terminate(pid)

    @staticmethod
    def press_key(vk):
        keybd_event(vk, 0, 0, 0)
        keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)


# =============================================================================
#  AppBar (reserva de espaço na tela para a barra superior e o Dock)
# =============================================================================
class AppBar:
    CALLBACK_MSG = 0x0400 + 0x0101

    def __init__(self, hwnd, edge, thickness):
        self.hwnd, self.edge, self.thickness = hwnd, edge, thickness
        self.registered = False

    def _abd(self):
        abd = APPBARDATA()
        abd.cbSize = ctypes.sizeof(APPBARDATA)
        abd.hWnd = self.hwnd
        abd.uCallbackMessage = self.CALLBACK_MSG
        abd.uEdge = self.edge
        return abd

    def register(self):
        """ABM_NEW + ABM_QUERYPOS + ABM_SETPOS. Retorna o retângulo final."""
        abd = self._abd()
        if not SHAppBarMessage(ABM_NEW, ctypes.byref(abd)):
            return None
        self.registered = True
        sw, sh = Win.screen_size()
        abd.rc.left, abd.rc.top, abd.rc.right, abd.rc.bottom = 0, 0, sw, sh
        if self.edge == ABE_TOP:
            abd.rc.bottom = self.thickness
        else:
            abd.rc.top = sh - self.thickness
        SHAppBarMessage(ABM_QUERYPOS, ctypes.byref(abd))
        if self.edge == ABE_TOP:
            abd.rc.bottom = abd.rc.top + self.thickness
        else:
            abd.rc.top = abd.rc.bottom - self.thickness
        SHAppBarMessage(ABM_SETPOS, ctypes.byref(abd))
        return abd.rc.left, abd.rc.top, abd.rc.right, abd.rc.bottom

    def remove(self):
        if self.registered:
            try:
                SHAppBarMessage(ABM_REMOVE, ctypes.byref(self._abd()))
            except Exception:
                log.exception("ABM_REMOVE falhou")
            self.registered = False


# =============================================================================
#  Configuração (config.json)
# =============================================================================
class Config:
    DEFAULTS = {"pinned": [], "wallpaper": "", "wallpaper_mode": "fill", "theme": "auto",
                "launchpad_theme": "auto",
                "show_hidden": False, "finder_view": "icons", "dock_magnify": True,
                "dock_icon_size": 32, "launchpad_icon_size": 48, "dock_autohide": True}

    def __init__(self):
        self.data = json.loads(json.dumps(self.DEFAULTS))
        try:
            if CONFIG_PATH.exists():
                loaded = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.data.update(loaded)
        except Exception:
            log.exception("Falha ao ler config.json; usando padrões")

    def __getitem__(self, key):
        return self.data.get(key, self.DEFAULTS.get(key))

    def __setitem__(self, key, value):
        self.data[key] = value
        self.save()

    def save(self):
        try:
            tmp = CONFIG_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, CONFIG_PATH)
        except Exception:
            log.exception("Falha ao salvar config.json")


# =============================================================================
#  Tema claro/escuro (detectado no registro do Windows)
# =============================================================================
class Theme:
    PALETTES = {
        "light": dict(
            window="#F6F6F8", titlebar="#ECECEF", sidebar="#E8E8EC", text="#1D1D1F", subtext="#6E6E73",
            border="#C9C9CF", hover="#DCDCE1", select="#CFE1FB", accent="#0A6CDB", accent_text="#FFFFFF",
            entry="#FFFFFF", bar="#F2F2F4", dock="#E4E4E9", dock_border="#C4C4CB", tip_bg="#2B2B2E",
            tip_fg="#F5F5F7", lp_bg="#D5DAE2", wall_top="#EEF1F5", wall_bottom="#C3CDDA", wall_a="#B7C5D8",
            wall_b="#DDE4EE", wall_c="#8FA6C6", wall_line="#A9B7CA"),
        "dark": dict(
            window="#1F2023", titlebar="#2A2B2F", sidebar="#26272B", text="#ECECEE", subtext="#9A9AA2",
            border="#3A3B40", hover="#37383D", select="#29456E", accent="#4A8CFF", accent_text="#FFFFFF",
            entry="#323338", bar="#25262A", dock="#2E2F34", dock_border="#4A4B52", tip_bg="#EDEDF0",
            tip_fg="#1D1D1F", lp_bg="#1A1C21", wall_top="#1A1D24", wall_bottom="#363B47", wall_a="#2B3344",
            wall_b="#232833", wall_c="#3D5A86", wall_line="#3A4152"),
    }

    def __init__(self, mode="auto"):
        self.mode = mode
        self.name = ""
        self.c = {}
        self.refresh()

    @staticmethod
    def system_is_light():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                value, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
                return bool(value)
        except OSError:
            return True

    def refresh(self):
        """Recalcula o tema; retorna True se mudou."""
        if self.mode in ("light", "dark"):
            name = self.mode
        else:
            name = "light" if self.system_is_light() else "dark"
        changed = name != self.name
        self.name = name
        self.c = self.PALETTES[name]
        return changed


# =============================================================================
#  Desenho geométrico (Canvas)
# =============================================================================
def round_rect(c, x1, y1, x2, y2, r, **kw):
    """Retângulo de cantos arredondados (polígono suavizado)."""
    r = max(0.0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    pts = (x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r,
           x2, y2 - r, x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2,
           x1, y2, x1, y2 - r, x1, y2 - r, x1, y1 + r, x1, y1 + r, x1, y1)
    return c.create_polygon(pts, smooth=True, **kw)


def draw_finder_icon(c, cx, cy, s):
    """Finder: quadrado azul com rosto formado por linhas."""
    x1, y1, x2, y2 = cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2
    round_rect(c, x1, y1, x2, y2, s * 0.23, fill="#3D8BE8", outline="")
    round_rect(c, cx + s * 0.02, y1, x2, y2, s * 0.23, fill="#8CC6F7", outline="")
    c.create_rectangle(cx + s * 0.02, y1 + s * 0.02, cx + s * 0.2, y2 - s * 0.02, fill="#8CC6F7", outline="")
    w = max(1, s * 0.045)
    c.create_line(cx + s * 0.06, y1 + s * 0.08, cx - s * 0.06, cy + s * 0.1, cx + s * 0.04, cy + s * 0.1,
                  cx + s * 0.02, y2 - s * 0.08, fill="#1E2A3A", width=w)
    c.create_line(cx - s * 0.2, cy - s * 0.18, cx - s * 0.2, cy - s * 0.04, fill="#1E2A3A", width=w)
    c.create_line(cx + s * 0.22, cy - s * 0.18, cx + s * 0.22, cy - s * 0.04, fill="#1E2A3A", width=w)
    c.create_arc(cx - s * 0.3, cy - s * 0.05, cx + s * 0.3, cy + s * 0.32, start=200, extent=140,
                 style="arc", outline="#1E2A3A", width=w)


def draw_launchpad_icon(c, cx, cy, s):
    """Launchpad: base escura simples com uma grade de nove quadrados coloridos."""
    x1, y1, x2, y2 = cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2
    round_rect(c, x1, y1, x2, y2, s * 0.28, fill="#1B1D20", outline="#55585B",
               width=max(1, s * 0.018))
    colors = ("#45C95B", "#E7BD39", "#E78632",
              "#D94D43", "#AAB8BD", "#D8465A",
              "#963AC5", "#36BBD4", "#38B98D")
    tile = s * 0.19
    spacing = s * 0.07
    for row in range(3):
        for col in range(3):
            x = cx + (col - 1) * (tile + spacing)
            y = cy + (row - 1) * (tile + spacing)
            color = colors[row * 3 + col]
            left, top = x - tile / 2, y - tile / 2
            right, bottom = x + tile / 2, y + tile / 2
            c.create_rectangle(left, top, right, bottom, fill=color, outline="")



def draw_prefs_icon(c, cx, cy, s):
    x1, y1, x2, y2 = cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2
    round_rect(c, x1, y1, x2, y2, s * 0.22, fill="#8A8F98", outline="")
    ro, ri = s * 0.34, s * 0.25
    pts = []
    for k in range(8):
        a = k * math.pi / 4
        for ang, rad in ((a - 0.2, ro), (a + 0.2, ro), (a + 0.36, ri), (a + math.pi / 4 - 0.36, ri)):
            pts += [cx + rad * math.cos(ang), cy + rad * math.sin(ang)]
    c.create_polygon(pts, fill="#ECEEF1", outline="")
    c.create_oval(cx - s * 0.11, cy - s * 0.11, cx + s * 0.11, cy + s * 0.11, fill="#8A8F98", outline="")


def draw_trash_icon(c, cx, cy, s, full=False):
    if full:
        c.create_polygon(cx - s * 0.2, cy - s * 0.26, cx - s * 0.06, cy - s * 0.42, cx + s * 0.04, cy - s * 0.28,
                         fill="#FFFFFF", outline="#B8BDC5")
        c.create_polygon(cx + s * 0.0, cy - s * 0.26, cx + s * 0.16, cy - s * 0.4, cx + s * 0.22, cy - s * 0.26,
                         fill="#F3F4F6", outline="#B8BDC5")
    c.create_polygon(cx - s * 0.3, cy - s * 0.24, cx + s * 0.3, cy - s * 0.24, cx + s * 0.24, cy + s * 0.46,
                     cx - s * 0.24, cy + s * 0.46, fill="#D9DDE3", outline="#8E949D")
    for dx in (-0.12, 0.0, 0.12):
        c.create_line(cx + s * dx * 1.1, cy - s * 0.14, cx + s * dx, cy + s * 0.38, fill="#A7ADB6",
                      width=max(1, s * 0.03))
    round_rect(c, cx - s * 0.36, cy - s * 0.32, cx + s * 0.36, cy - s * 0.22, s * 0.03, fill="#C5CAD2",
               outline="#8E949D")


def draw_fallback_icon(c, cx, cy, s, text="?"):
    """Ícone geométrico usado quando a extração do ícone real falha."""
    palette = ["#5B8DEF", "#E86F5A", "#4DB6AC", "#9575CD", "#F0A04B", "#6C7A89"]
    col = palette[sum(map(ord, text or "?")) % len(palette)]
    round_rect(c, cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2, s * 0.22, fill=col, outline="")
    c.create_oval(cx - s * 0.3, cy - s * 0.3, cx + s * 0.3, cy + s * 0.3, fill=shade(col, 0.22), outline="")
    c.create_text(cx, cy, text=((text or "?").strip()[:1] or "?").upper(), fill="#FFFFFF",
                  font=("Segoe UI", -max(6, int(s * 0.34)), "bold"))


def draw_folder_glyph(c, cx, cy, s, color="#5AA9F0"):
    x1, y1 = cx - s / 2, cy - s * 0.36
    c.create_polygon(x1, y1, x1 + s * 0.38, y1, x1 + s * 0.46, y1 + s * 0.1, x1 + s, y1 + s * 0.1,
                     x1 + s, cy + s * 0.38, x1, cy + s * 0.38, fill=color, outline=shade(color, -0.2))


def draw_file_glyph(c, cx, cy, s):
    x1, y1, x2, y2 = cx - s * 0.36, cy - s / 2, cx + s * 0.36, cy + s / 2
    f = s * 0.22
    c.create_polygon(x1, y1, x2 - f, y1, x2, y1 + f, x2, y2, x1, y2, fill="#FFFFFF", outline="#9AA0A8")
    c.create_line(x2 - f, y1, x2 - f, y1 + f, x2, y1 + f, fill="#9AA0A8")


def draw_glyph(c, name, cx, cy, s, color):
    """Glifos de barra de ferramentas desenhados com linhas."""
    w = max(1.5, S(1.6))
    if name in ("back", "forward"):
        d = -1 if name == "back" else 1
        c.create_line(cx - d * s * 0.18, cy - s * 0.36, cx + d * s * 0.18, cy, cx - d * s * 0.18, cy + s * 0.36,
                      fill=color, width=w, capstyle="round", joinstyle="round")
    elif name == "grid":
        q = s * 0.3
        for dx in (-1, 1):
            for dy in (-1, 1):
                x, y = cx + dx * s * 0.2, cy + dy * s * 0.2
                round_rect(c, x - q / 2, y - q / 2, x + q / 2, y + q / 2, q * 0.25, outline=color, fill="", width=w)
    elif name == "list":
        for dy in (-0.3, 0, 0.3):
            c.create_oval(cx - s * 0.42, cy + dy * s - S(1.5), cx - s * 0.42 + S(3), cy + dy * s + S(1.5),
                          fill=color, outline="")
            c.create_line(cx - s * 0.2, cy + dy * s, cx + s * 0.45, cy + dy * s, fill=color, width=w)
    elif name in ("eye", "eye_off"):
        c.create_oval(cx - s * 0.45, cy - s * 0.25, cx + s * 0.45, cy + s * 0.25, outline=color, width=w)
        c.create_oval(cx - s * 0.12, cy - s * 0.12, cx + s * 0.12, cy + s * 0.12, fill=color, outline="")
        if name == "eye_off":
            c.create_line(cx - s * 0.42, cy + s * 0.38, cx + s * 0.42, cy - s * 0.38, fill=color, width=w)
    elif name == "search":
        r = s * 0.28
        c.create_oval(cx - r - s * 0.08, cy - r - s * 0.08, cx + r - s * 0.08, cy + r - s * 0.08, outline=color, width=w)
        c.create_line(cx + s * 0.14, cy + s * 0.14, cx + s * 0.4, cy + s * 0.4, fill=color, width=w)


def draw_speaker(c, x, y, s, level, muted, color):
    """Ícone de volume: mudo, baixo, médio ou alto."""
    c.create_rectangle(x, y + s * 0.36, x + s * 0.2, y + s * 0.64, fill=color, outline="")
    c.create_polygon(x + s * 0.18, y + s * 0.36, x + s * 0.44, y + s * 0.14, x + s * 0.44, y + s * 0.86,
                     x + s * 0.18, y + s * 0.64, fill=color, outline="")
    w = max(1, S(1.4))
    if muted or level <= 0:
        c.create_line(x + s * 0.58, y + s * 0.36, x + s * 0.86, y + s * 0.64, fill=color, width=w)
        c.create_line(x + s * 0.58, y + s * 0.64, x + s * 0.86, y + s * 0.36, fill=color, width=w)
        return
    waves = 1 if level < 34 else (2 if level < 67 else 3)
    cx, cy = x + s * 0.4, y + s * 0.5
    for i in range(waves):
        r = s * (0.18 + 0.15 * i)
        c.create_arc(cx - r, cy - r, cx + r, cy + r, start=-45, extent=90, style="arc", outline=color, width=w)


OWN_ICONS = {"finder": draw_finder_icon, "launchpad": draw_launchpad_icon,
             "prefs": draw_prefs_icon}


# =============================================================================
#  Ícones: HICON -> pixels BGRA -> composição -> PNG em memória -> tk.PhotoImage
# =============================================================================
def hicon_to_rgba(hicon):
    """Lê os pixels de um HICON com GetIconInfo + GetDIBits. Retorna (w, h, RGBA)."""
    ii = ICONINFO()
    if not GetIconInfo(hicon, ctypes.byref(ii)):
        return None
    hdc = None
    try:
        if not ii.hbmColor:
            return None
        bm = BITMAP()
        if not GetObjectW(ii.hbmColor, ctypes.sizeof(bm), ctypes.byref(bm)):
            return None
        w, h = bm.bmWidth, abs(bm.bmHeight)
        if w <= 0 or h <= 0 or w > 512 or h > 512:
            return None

        def make_bmi():
            bmi = BITMAPINFO()
            hdr = bmi.bmiHeader
            hdr.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            hdr.biWidth, hdr.biHeight = w, -h  # altura negativa = de cima para baixo
            hdr.biPlanes, hdr.biBitCount, hdr.biCompression = 1, 32, 0
            return bmi

        hdc = GetDC(None)
        buf = ctypes.create_string_buffer(w * h * 4)
        bmi = make_bmi()
        if GetDIBits(hdc, ii.hbmColor, 0, h, buf, ctypes.byref(bmi), 0) != h:
            return None
        raw = bytearray(buf.raw)
        if not any(raw[3::4]):
            # Ícone sem canal alfa: usa a máscara AND (branco = transparente)
            mbuf = ctypes.create_string_buffer(w * h * 4)
            bmi2 = make_bmi()
            if ii.hbmMask and GetDIBits(hdc, ii.hbmMask, 0, h, mbuf, ctypes.byref(bmi2), 0) == h:
                m = mbuf.raw
                raw[3::4] = bytes(0 if m[i * 4] else 255 for i in range(w * h))
            else:
                raw[3::4] = b"\xff" * (w * h)
        rgba = bytearray(len(raw))
        rgba[0::4], rgba[1::4], rgba[2::4], rgba[3::4] = raw[2::4], raw[1::4], raw[0::4], raw[3::4]
        return w, h, bytes(rgba)
    finally:
        if hdc:
            ReleaseDC(None, hdc)
        if ii.hbmColor:
            DeleteObject(ii.hbmColor)
        if ii.hbmMask:
            DeleteObject(ii.hbmMask)


def resample(w, h, data, nw, nh):
    """Redimensiona RGBA pré-multiplicado: média por área ao reduzir, bilinear ao ampliar."""
    if (w, h) == (nw, nh):
        return bytearray(data)
    out = bytearray(nw * nh * 4)
    if nw <= w and nh <= h:
        for oy in range(nh):
            y0 = oy * h // nh
            y1 = max(y0 + 1, (oy + 1) * h // nh)
            for ox in range(nw):
                x0 = ox * w // nw
                x1 = max(x0 + 1, (ox + 1) * w // nw)
                n = (y1 - y0) * (x1 - x0)
                r = g = b = a = 0
                for yy in range(y0, y1):
                    j = (yy * w + x0) * 4
                    for _ in range(x1 - x0):
                        r += data[j]; g += data[j + 1]; b += data[j + 2]; a += data[j + 3]
                        j += 4
                o = (oy * nw + ox) * 4
                out[o], out[o + 1], out[o + 2], out[o + 3] = r // n, g // n, b // n, a // n
        return out
    for oy in range(nh):
        fy = (oy + 0.5) * h / nh - 0.5
        y0 = int(math.floor(fy)); dy = fy - y0
        ya, yb = min(max(y0, 0), h - 1), min(max(y0 + 1, 0), h - 1)
        for ox in range(nw):
            fx = (ox + 0.5) * w / nw - 0.5
            x0 = int(math.floor(fx)); dx = fx - x0
            xa, xb = min(max(x0, 0), w - 1), min(max(x0 + 1, 0), w - 1)
            p00, p01 = (ya * w + xa) * 4, (ya * w + xb) * 4
            p10, p11 = (yb * w + xa) * 4, (yb * w + xb) * 4
            o = (oy * nw + ox) * 4
            for ch in range(4):
                top = data[p00 + ch] * (1 - dx) + data[p01 + ch] * dx
                bot = data[p10 + ch] * (1 - dx) + data[p11 + ch] * dx
                out[o + ch] = int(top * (1 - dy) + bot * dy + 0.5)
    return out


def png_rgb(w, h, rgb):
    """Monta um PNG RGB 8 bits em memória (zlib + struct)."""
    stride = w * 3
    raw = b"".join(b"\x00" + bytes(rgb[y * stride:(y + 1) * stride]) for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def png_rgba(w, h, rgba):
    """Monta um PNG RGBA 8 bits em memória."""
    stride = w * 4
    raw = b"".join(b"\x00" + bytes(rgba[y * stride:(y + 1) * stride]) for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


class IconManager:
    """
    Extrai ícones em threads de segundo plano e entrega tk.PhotoImage na thread da UI.
    Especificações (spec) suportadas, sempre tuplas:
      ("file", caminho, índice)  -> PrivateExtractIconsW / ExtractIconExW (exe, dll, ico)
      ("shinfo", caminho)        -> SHGetFileInfoW do próprio arquivo (atalhos, etc.)
      ("ext", ".txt")            -> SHGetFileInfoW por extensão (SHGFI_USEFILEATTRIBUTES)
      ("appid", AppUserModelID)  -> ícone de app UWP via shell:AppsFolder
    Cache em memória: pixels por (spec, tamanho) e imagens por (spec, tamanho, fundo).
    """

    def __init__(self, app, workers=2):
        self.app = app
        self.q = queue.LifoQueue()
        self.raw = {}
        self.raw_lock = threading.Lock()
        self.photos = {}
        self.pending = {}
        self.alive = True
        for i in range(workers):
            threading.Thread(target=self._worker, daemon=True, name=f"icones-{i}").start()

    def get(self, spec, size, bg, callback=None, key=None, key_rows=0, transparent=False):
        """Retorna a PhotoImage em cache ou None (e agenda a extração, chamando callback depois)."""
        if not spec:
            return None
        k = (tuple(spec), int(size), bg, key, int(key_rows), bool(transparent))
        if k in self.photos:
            return self.photos[k]
        first = k not in self.pending
        lst = self.pending.setdefault(k, [])
        if callback:
            lst.append(callback)
        if first:
            self.q.put(k)
        return None

    def shutdown(self):
        self.alive = False
        for _ in range(4):
            self.q.put(None)
        self.photos.clear()
        self.raw.clear()

    # ---------- thread de trabalho ----------
    def _worker(self):
        com_init()
        while self.alive:
            k = self.q.get()
            if k is None:
                break
            data = None
            try:
                spec, size, bg, key, key_rows, transparent = k
                raw = self._raw(spec, size)
                if raw:
                    data = self._encode(raw, size, bg, key, key_rows, transparent)
            except Exception:
                log.debug("Falha ao gerar ícone %r", k, exc_info=True)
            self.app.post(lambda k=k, d=data: self._deliver(k, d))

    def _deliver(self, k, data):
        photo = None
        if data:
            try:
                photo = tk.PhotoImage(master=self.app.root, data=data)
            except tk.TclError:
                photo = None
        self.photos[k] = photo
        for cb in self.pending.pop(k, []):
            try:
                cb(photo)
            except Exception:
                log.exception("Erro no callback de ícone")

    def _raw(self, spec, px):
        rk = (spec, px)
        with self.raw_lock:
            if rk in self.raw:
                return self.raw[rk]
        res = None
        kind = spec[0]
        try:
            if kind == "file":
                res = self._from_file(spec[1], spec[2], px) or self._from_shinfo(spec[1], False)
            elif kind == "shinfo":
                res = self._from_shinfo(spec[1], False)
            elif kind == "ext":
                res = self._from_shinfo("arquivo" + spec[1], True)
            elif kind == "folder":
                res = self._from_shinfo("folder", "directory")
            elif kind == "appid":
                res = self._from_appid(spec[1])
            elif kind == "shell":
                res = self._from_shell(spec[1])
        except Exception:
            log.debug("Extração falhou: %r", spec, exc_info=True)
        with self.raw_lock:
            self.raw[rk] = res
        return res

    @staticmethod
    def _convert(hicon):
        try:
            return hicon_to_rgba(hicon)
        finally:
            DestroyIcon(hicon)

    def _from_file(self, path, idx, px):
        if not path or not os.path.exists(path):
            return None
        hicon, iid = HICON(), UINT()
        n = PrivateExtractIconsW(path, int(idx), px, px, ctypes.byref(hicon), ctypes.byref(iid), 1, 0)
        if n and n != 0xFFFFFFFF and hicon.value:
            return self._convert(hicon.value)
        large = HICON()
        if ExtractIconExW(path, int(idx), ctypes.byref(large), None, 1) and large.value:
            return self._convert(large.value)
        return None

    def _from_shinfo(self, path, use_attrs):
        sfi = SHFILEINFOW()
        flags = SHGFI_ICON | SHGFI_LARGEICON
        attrs = 0
        if use_attrs:
            flags |= SHGFI_USEFILEATTRIBUTES
            attrs = FILE_ATTRIBUTE_DIRECTORY if use_attrs == "directory" else FILE_ATTRIBUTE_NORMAL
        if SHGetFileInfoW(path, attrs, ctypes.byref(sfi), ctypes.sizeof(sfi), flags) and sfi.hIcon:
            return self._convert(sfi.hIcon)
        return None

    def _from_appid(self, appid):
        pidl = ctypes.c_void_p()
        if SHParseDisplayName("shell:AppsFolder\\" + appid, None, ctypes.byref(pidl), 0, None) < 0 or not pidl.value:
            return None
        try:
            sfi = SHFILEINFOW()
            if SHGetFileInfoW(pidl.value, 0, ctypes.byref(sfi), ctypes.sizeof(sfi),
                              SHGFI_ICON | SHGFI_LARGEICON | SHGFI_PIDL) and sfi.hIcon:
                return self._convert(sfi.hIcon)
        finally:
            CoTaskMemFree(pidl)
        return None

    def _from_shell(self, name):
        pidl = ctypes.c_void_p()
        if SHParseDisplayName(name, None, ctypes.byref(pidl), 0, None) < 0 or not pidl.value:
            return None
        try:
            sfi = SHFILEINFOW()
            if SHGetFileInfoW(pidl.value, 0, ctypes.byref(sfi), ctypes.sizeof(sfi),
                              SHGFI_ICON | SHGFI_LARGEICON | SHGFI_PIDL) and sfi.hIcon:
                return self._convert(sfi.hIcon)
        finally:
            CoTaskMemFree(pidl)
        return None

    @staticmethod
    def _encode(raw, size, bg, key, key_rows, transparent=False):
        """Pré-multiplica, redimensiona, compõe o alfa sobre o fundo e gera PNG base64."""
        w, h, px = raw
        pm = bytearray(px)
        if transparent:
            if (w, h) != (size, size):
                pm = resample(w, h, pm, size, size)
                w = h = size
            return base64.b64encode(png_rgba(w, h, pm))
        for i in range(0, len(pm), 4):
            a = pm[i + 3]
            if a != 255:
                pm[i] = pm[i] * a // 255
                pm[i + 1] = pm[i + 1] * a // 255
                pm[i + 2] = pm[i + 2] * a // 255
        if (w, h) != (size, size):
            pm = resample(w, h, pm, size, size)
            w = h = size
        br, bgg, bb = hex_to_rgb(bg)
        kr, kg, kb = hex_to_rgb(key) if key else (0, 0, 0)
        out = bytearray(w * h * 3)
        limit = w * key_rows if key else 0
        for p in range(w * h):
            i, o = p * 4, p * 3
            a = pm[i + 3]
            if p < limit and a < 128:
                # Linhas acima da barra do Dock: pixels transparentes viram a cor-chave (vazada)
                out[o], out[o + 1], out[o + 2] = kr, kg, kb
                continue
            inv = 255 - a
            out[o] = min(255, pm[i] + br * inv // 255)
            out[o + 1] = min(255, pm[i + 1] + bgg * inv // 255)
            out[o + 2] = min(255, pm[i + 2] + bb * inv // 255)
        return base64.b64encode(png_rgb(w, h, out))


# =============================================================================
#  Atalhos .lnk (leitura binária do formato Shell Link com struct)
# =============================================================================
def _read_cstr(data, pos, wide):
    if wide:
        end = pos
        while end + 1 < len(data) and data[end:end + 2] != b"\0\0":
            end += 2
        return data[pos:end].decode("utf-16-le", "replace")
    end = data.find(b"\0", pos)
    if end < 0:
        end = len(data)
    try:
        return data[pos:end].decode("mbcs", "replace")
    except LookupError:
        return data[pos:end].decode("latin-1")


def parse_lnk(path):
    """Extrai alvo, argumentos e IconLocation de um arquivo .lnk."""
    with open(path, "rb") as f:
        data = f.read(1 << 20)
    if len(data) < 0x4C or data[:4] != b"\x4c\x00\x00\x00":
        return None
    flags = struct.unpack_from("<I", data, 0x14)[0]
    icon_index = struct.unpack_from("<i", data, 0x38)[0]
    pos = 0x4C
    if flags & 0x01:  # HasLinkTargetIDList
        pos += 2 + struct.unpack_from("<H", data, pos)[0]
    target = ""
    if flags & 0x02:  # HasLinkInfo
        li_size, li_hsize, li_flags, _vol, lbp, _cnr, cps = struct.unpack_from("<7I", data, pos)
        if li_flags & 0x1:
            if li_hsize >= 0x24:
                lbpu = struct.unpack_from("<I", data, pos + 28)[0]
                target = _read_cstr(data, pos + lbpu, True)
            else:
                target = _read_cstr(data, pos + lbp, False)
            if cps:
                target += _read_cstr(data, pos + cps, False)
        pos += li_size
    wide = bool(flags & 0x80)  # IsUnicode
    fields = {}
    for flag, name in ((0x04, "name"), (0x08, "rel"), (0x10, "workdir"), (0x20, "args"), (0x40, "icon")):
        if flags & flag:
            n = struct.unpack_from("<H", data, pos)[0]
            pos += 2
            size = n * 2 if wide else n
            raw = data[pos:pos + size]
            fields[name] = raw.decode("utf-16-le", "replace") if wide else raw.decode("latin-1")
            pos += size
    # Blocos extras: EnvironmentVariableDataBlock / IconEnvironmentDataBlock
    while pos + 8 <= len(data):
        size, sig = struct.unpack_from("<II", data, pos)
        if size < 8:
            break
        if sig in (0xA0000001, 0xA0000007) and size >= 0x314:
            value = data[pos + 8 + 260:pos + 8 + 260 + 520].decode("utf-16-le", "replace").split("\0")[0]
            if sig == 0xA0000001 and not target:
                target = value
            elif sig == 0xA0000007 and (not fields.get("icon") or "%" in fields.get("icon", "")):
                fields["icon"] = value
        pos += size
    if not target and fields.get("rel"):
        target = os.path.normpath(os.path.join(os.path.dirname(path), fields["rel"]))
    return {"target": os.path.expandvars(target), "args": fields.get("args", ""),
            "icon": os.path.expandvars(fields.get("icon", "")), "icon_index": icon_index}


# =============================================================================
#  Aplicativos (menu Iniciar + UWP)
# =============================================================================
class AppEntry:
    __slots__ = ("key", "name", "kind", "path", "appid", "target", "icon")

    def __init__(self, key, name, kind, path="", appid="", target="", icon=None):
        self.key, self.name, self.kind = key, name, kind
        self.path, self.appid, self.target = path, appid, target
        self.icon = tuple(icon) if icon else None

    def to_dict(self):
        return {"key": self.key, "name": self.name, "kind": self.kind, "path": self.path,
                "appid": self.appid, "target": self.target, "icon": list(self.icon) if self.icon else None}

    @classmethod
    def from_dict(cls, d):
        return cls(d.get("key", ""), d.get("name", "?"), d.get("kind", "lnk"), d.get("path", ""),
                   d.get("appid", ""), d.get("target", ""), d.get("icon"))

    def launch(self, app):
        """Abre o app desanexado; o MacDesk continua em execução."""
        try:
            if self.kind == "uwp":
                subprocess.Popen(["explorer.exe", "shell:AppsFolder\\" + self.appid], close_fds=True,
                                 creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP)
            else:
                app.open_path(self.path)
        except Exception as ex:
            log.exception("Falha ao abrir %s", self.name)
            app.error(f"Não foi possível abrir {self.name}.\n\n{ex}")


class AppScanner(threading.Thread):
    """Varre o menu Iniciar e o Get-StartApps em segundo plano, entregando lotes à UI."""
    JUNK = re.compile(r"(uninstall|desinstal|\bunins|leia[- ]?me|read ?me|\bhelp\b|ajuda|manual|documenta|"
                      r"website|web site|\blicen[sçc]|release notes|notas de vers|\bfaq\b|support|suporte|"
                      r"changelog|what'?s new|novidades)", re.I)
    JUNK_EXT = (".url", ".chm", ".txt", ".pdf", ".htm", ".html", ".rtf", ".hlp", ".md", ".log", ".ini", ".xml")

    def __init__(self, app):
        super().__init__(daemon=True, name="scanner")
        self.app = app
        self.names, self.targets, self.batch = set(), set(), []

    def _flush(self):
        if self.batch:
            items, self.batch = self.batch, []
            self.app.post(lambda: self.app.add_apps(items))

    def _add(self, entry, target_key=""):
        nk = entry.name.casefold()
        if nk in self.names or (target_key and target_key in self.targets):
            return
        self.names.add(nk)
        if target_key:
            self.targets.add(target_key)
        self.batch.append(entry)
        if len(self.batch) >= 25:
            self._flush()

    def run(self):
        com_init()
        try:
            roots = [Path(os.environ.get("ProgramData", r"C:\ProgramData")) / r"Microsoft\Windows\Start Menu\Programs",
                     Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs"]
            for root in roots:
                for dirpath, _dirs, files in os.walk(root):
                    for fname in files:
                        if fname.lower().endswith(".lnk"):
                            self._scan_lnk(os.path.join(dirpath, fname))
            self._flush()
            self._scan_uwp()
            self._flush()
        except Exception:
            log.exception("Falha na varredura de aplicativos")
        self.app.post(self.app.scan_finished)

    def _scan_lnk(self, path):
        name = Path(path).stem
        if self.JUNK.search(name):
            return
        try:
            info = parse_lnk(path) or {}
        except Exception:
            log.debug("lnk inválido: %s", path, exc_info=True)
            info = {}
        target = info.get("target", "")
        tl = target.lower()
        if tl.endswith(self.JUNK_EXT) or os.path.basename(tl).startswith("unins"):
            return
        if info.get("icon"):
            icon = ("file", info["icon"], info.get("icon_index", 0))
        elif tl.endswith((".exe", ".ico", ".dll")) and os.path.exists(target):
            icon = ("file", target, 0)
        else:
            icon = ("shinfo", path)
        entry = AppEntry("lnk:" + path.lower(), name, "lnk", path=path, target=target, icon=icon)
        self._add(entry, (tl + "|" + info.get("args", "").lower()) if tl else "")

    def _scan_uwp(self):
        cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
               "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"]
        try:
            res = subprocess.run(cmd, capture_output=True, timeout=90, creationflags=CREATE_NO_WINDOW)
            text = res.stdout.decode("utf-8", "replace").strip().lstrip("\ufeff")
            data = json.loads(text) if text else []
        except Exception:
            log.exception("Get-StartApps falhou")
            return
        if isinstance(data, dict):
            data = [data]
        for d in data:
            name, appid = (d.get("Name") or "").strip(), (d.get("AppID") or "").strip()
            if not name or not appid or self.JUNK.search(name) or appid.lower().startswith(("http:", "https:")):
                continue
            self._add(AppEntry("uwp:" + appid.lower(), name, "uwp", appid=appid, icon=("appid", appid)))


# =============================================================================
#  Volume mestre (IAudioEndpointVolume via vtable manual)
# =============================================================================
class VolumeController:
    CLSID_ENUM = "{BCDE0395-E52F-467C-8E3D-C4579291692E}"   # MMDeviceEnumerator
    IID_ENUM = "{A95664D2-9614-4F35-A746-DE8DB63617E6}"     # IMMDeviceEnumerator
    IID_VOL = "{5CDF2C82-841E-4546-9722-0CF74078229A}"      # IAudioEndpointVolume

    def __init__(self):
        self.com_ok = True
        self.est_level, self.est_muted = 50, False
        try:
            self.clsid, self.iid_enum, self.iid_vol = (make_guid(self.CLSID_ENUM), make_guid(self.IID_ENUM),
                                                       make_guid(self.IID_VOL))
        except Exception:
            self.com_ok = False

    @staticmethod
    def _vcall(ptr, index, argtypes, *args):
        """Chama o método `index` da vtable de um ponteiro de interface COM."""
        vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        fn = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, *argtypes)(vtbl[index])
        hr = fn(ptr, *args)
        if hr < 0:
            raise OSError(f"HRESULT 0x{hr & 0xFFFFFFFF:08X}")
        return hr

    @staticmethod
    def _release(ptr):
        if ptr:
            vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])(ptr)

    def _endpoint(self):
        enum, dev, vol = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        hr = CoCreateInstance(ctypes.byref(self.clsid), None, CLSCTX_ALL, ctypes.byref(self.iid_enum),
                              ctypes.byref(enum))
        if hr < 0 or not enum.value:
            raise OSError("MMDeviceEnumerator indisponível")
        try:
            # IMMDeviceEnumerator::GetDefaultAudioEndpoint(eRender=0, eMultimedia=1, &dev)
            self._vcall(enum.value, 4, [ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)],
                        0, 1, ctypes.byref(dev))
            # IMMDevice::Activate(IID_IAudioEndpointVolume, CLSCTX_ALL, NULL, &vol)
            self._vcall(dev.value, 3, [ctypes.POINTER(GUID), DWORD, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)],
                        ctypes.byref(self.iid_vol), CLSCTX_ALL, None, ctypes.byref(vol))
        finally:
            self._release(dev.value)
            self._release(enum.value)
        return vol.value

    def get(self):
        """(nível 0–100, mudo)."""
        if self.com_ok:
            vol = None
            try:
                vol = self._endpoint()
                f, m = ctypes.c_float(), BOOL()
                self._vcall(vol, 9, [ctypes.POINTER(ctypes.c_float)], ctypes.byref(f))   # GetMasterVolumeLevelScalar
                self._vcall(vol, 15, [ctypes.POINTER(BOOL)], ctypes.byref(m))           # GetMute
                self.est_level, self.est_muted = int(round(f.value * 100)), bool(m.value)
            except Exception:
                log.warning("IAudioEndpointVolume indisponível; usando teclas de volume", exc_info=True)
                self.com_ok = False
            finally:
                self._release(vol)
        return self.est_level, self.est_muted

    def set_level(self, value):
        value = max(0, min(100, int(round(value))))
        if self.com_ok:
            vol = None
            try:
                vol = self._endpoint()
                self._vcall(vol, 7, [ctypes.c_float, ctypes.c_void_p], ctypes.c_float(value / 100.0), None)
                self.est_level = value
                return
            except Exception:
                log.warning("SetMasterVolumeLevelScalar falhou", exc_info=True)
                self.com_ok = False
            finally:
                self._release(vol)
        # Fallback: cada tecla de volume altera cerca de 2%
        steps = int(round((value - self.est_level) / 2.0))
        vk = VK_VOLUME_UP if steps > 0 else VK_VOLUME_DOWN
        for _ in range(abs(steps)):
            Win.press_key(vk)
        self.est_level = max(0, min(100, self.est_level + steps * 2))

    def set_mute(self, muted):
        if self.com_ok:
            vol = None
            try:
                vol = self._endpoint()
                self._vcall(vol, 14, [BOOL, ctypes.c_void_p], bool(muted), None)   # SetMute
                self.est_muted = bool(muted)
                return
            except Exception:
                log.warning("SetMute falhou", exc_info=True)
                self.com_ok = False
            finally:
                self._release(vol)
        if bool(muted) != self.est_muted:
            Win.press_key(VK_VOLUME_MUTE)
            self.est_muted = bool(muted)

    @staticmethod
    def feedback():
        if PlaySoundW:
            try:
                PlaySoundW("SystemDefault", None, SND_ALIAS | SND_ASYNC | SND_NODEFAULT)
            except Exception:
                pass


# =============================================================================
#  Janela de fundo (desktop + wallpaper)
# =============================================================================
class DesktopWindow:
    MODES = {"fill": "Preencher", "fit": "Ajustar", "center": "Centralizar", "tile": "Lado a lado"}

    def __init__(self, app):
        self.app = app
        self.hwnd = 0
        self._refs = []
        sw, sh = app.screen
        self.top = tk.Toplevel(app.root)
        self.top.overrideredirect(True)  # sem bordas; nunca topmost
        self.top.geometry(f"{sw}x{sh}+0+0")
        self.canvas = tk.Canvas(self.top, highlightthickness=0, bd=0, width=sw, height=sh)
        self.canvas.pack(fill="both", expand=True)
        self.menu = tk.Menu(self.top, tearoff=0)
        self.menu.add_command(label="Nova janela do Finder", command=lambda: app.open_finder(new=True))
        self.menu.add_command(label="Launchpad", command=app.toggle_launchpad)
        self.menu.add_separator()
        self.menu.add_command(label="Alterar wallpaper…", command=app.choose_wallpaper)
        self.menu.add_command(label="Preferências do Desktop…", command=app.open_prefs)
        self.canvas.bind("<Button-3>", self._on_menu)
        self.canvas.bind("<Button-1>", self.to_bottom)
        self.top.bind("<FocusIn>", self.to_bottom)
        self.top.after(50, self._init_hwnd)

    def _init_hwnd(self):
        self.hwnd = Win.hwnd_of(self.top)
        self.app.own_hwnds[self.hwnd] = "Finder"
        self.to_bottom()

    def to_bottom(self, *_):
        """Reaplica HWND_BOTTOM: o desktop fica sempre atrás das outras janelas."""
        try:
            Win.send_to_bottom(self.hwnd)
        except Exception:
            pass

    def _on_menu(self, e):
        self.to_bottom()
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    def render(self):
        c = self.canvas
        c.delete("all")
        self._refs.clear()
        path, mode = self.app.config["wallpaper"], self.app.config["wallpaper_mode"]
        if path and os.path.isfile(path):
            try:
                if self._render_image(path, mode):
                    return
            except Exception:
                log.exception("Falha ao carregar wallpaper %s", path)
        self._render_default()

    def _render_default(self):
        """Wallpaper padrão: apenas um gradiente."""
        c, t = self.canvas, self.app.theme.c
        sw, sh = self.app.screen
        top, bot = hex_to_rgb(t["wall_top"]), hex_to_rgb(t["wall_bottom"])
        band = max(2, S(3))
        for y in range(0, sh, band):
            f = y / max(1, sh)
            col = "#%02x%02x%02x" % tuple(int(top[i] + (bot[i] - top[i]) * f) for i in range(3))
            c.create_rectangle(0, y, sw, y + band, fill=col, outline="")

    def _render_image(self, path, mode):
        c = self.canvas
        sw, sh = self.app.screen
        bg = self.app.theme.c["wall_bottom"]
        c.configure(bg=bg)
        ext = os.path.splitext(path)[1].lower()
        if HAS_PIL:
            im = Image.open(path).convert("RGB")
            iw, ih = im.size
            if mode == "tile":
                canvas_im = Image.new("RGB", (sw, sh))
                for x in range(0, sw, iw):
                    for y in range(0, sh, ih):
                        canvas_im.paste(im, (x, y))
                im = canvas_im
            elif mode in ("fill", "fit"):
                f = max(sw / iw, sh / ih) if mode == "fill" else min(sw / iw, sh / ih)
                # Arredondar para cima evita deixar uma faixa sem cobertura nas bordas.
                nw, nh = max(1, math.ceil(iw * f)), max(1, math.ceil(ih * f))
                im = im.resize((nw, nh), Image.LANCZOS)
            photo = ImageTk.PhotoImage(im, master=self.app.root)
            self._refs.append(photo)
            c.create_image(sw // 2, sh // 2, image=photo)
            return True
        if ext not in (".png", ".gif"):
            return False
        img = tk.PhotoImage(master=self.app.root, file=path)
        iw, ih = img.width(), img.height()
        if mode == "tile":
            self._refs.append(img)
            for x in range(0, sw, iw):
                for y in range(0, sh, ih):
                    c.create_image(x, y, image=img, anchor="nw")
            return True
        if mode in ("fill", "fit"):
            f = max(sw / iw, sh / ih) if mode == "fill" else min(sw / iw, sh / ih)
            img = self._scale_photo(img, f, cover=(mode == "fill"))
        self._refs.append(img)
        c.create_image(sw // 2, sh // 2, image=img)
        return True

    @staticmethod
    def _scale_photo(img, factor, cover=False):
        """Sem Pillow: aproxima a escala por uma fração a/b (zoom inteiro + subsample)."""
        iw, ih = img.width(), img.height()
        best, err = (1, 1), 1e9
        for a in range(1, 9):
            if max(iw, ih) * a > 6000:
                break
            for b in range(1, 9):
                scale = a / b
                if cover and scale < factor:
                    continue
                e = abs(scale - factor)
                if e < err:
                    best, err = (a, b), e
        a, b = best
        if a > 1:
            img = img.zoom(a)
        if b > 1:
            img = img.subsample(b)
        return img


# =============================================================================
#  Barra de menu superior
# =============================================================================
class TopBar:
    def __init__(self, app):
        self.app = app
        self.h = S(30)
        self.level, self.muted = 50, False
        self.popover = None
        self.logo_icon = None
        sw, _ = app.screen
        self.top = tk.Toplevel(app.root)
        self.top.overrideredirect(True)
        self.top.attributes("-topmost", True)
        self.top.attributes("-alpha", 0.95)
        self.top.geometry(f"{sw}x{self.h}+0+0")
        self.bar = tk.Frame(self.top)
        self.bar.pack(fill="both", expand=True)
        self.logo = tk.Canvas(self.bar, width=S(44), height=self.h, highlightthickness=0, cursor="hand2")
        self.logo.pack(side="left")
        self.app_lbl = tk.Label(self.bar, text="Finder", font=("Segoe UI", 10, "bold"), anchor="w")
        self.app_lbl.pack(side="left", padx=(S(2), 0))
        self.clock = tk.Label(self.bar, font=("Segoe UI", 10))
        self.clock.pack(side="right", padx=(S(6), S(16)))
        self.vol = tk.Canvas(self.bar, width=S(34), height=self.h, highlightthickness=0, cursor="hand2")
        self.vol.pack(side="right")
        self.menu = tk.Menu(self.top, tearoff=0)
        self.menu.add_command(label="Sobre o MacDesk", command=app.about)
        self.menu.add_separator()
        self.menu.add_command(label="Preferências do Desktop…", command=app.open_prefs)
        self.menu.add_separator()
        self.menu.add_command(label="Bloquear tela", command=lambda: LockWorkStation())
        self.menu.add_command(label="Reiniciar…", command=lambda: app.power("restart"))
        self.menu.add_command(label="Desligar…", command=lambda: app.power("shutdown"))
        self.menu.add_separator()
        self.menu.add_command(label="Sair do MacDesk", command=app.quit)
        self.logo.bind("<Button-1>", self._open_menu)
        self.logo.bind("<Enter>", lambda e: self._draw_logo(True))
        self.logo.bind("<Leave>", lambda e: self._draw_logo(False))
        self.vol.bind("<Button-1>", lambda e: self.toggle_volume())
        self.apply_theme()
        self._tick_clock()
        self.top.after(60, lambda: app.own_hwnds.__setitem__(Win.hwnd_of(self.top), "Finder"))

    def apply_theme(self):
        c = self.app.theme.c
        for w in (self.top, self.bar, self.logo, self.vol):
            w.configure(bg=c["bar"])
        for w in (self.app_lbl, self.clock):
            w.configure(bg=c["bar"], fg=c["text"])
        self._draw_logo(False)
        self.draw_volume()

    def _draw_logo(self, hover):
        c, t = self.logo, self.app.theme.c
        c.delete("all")
        if hover:
            round_rect(c, S(6), S(4), S(38), self.h - S(4), S(6), fill=t["hover"], outline="")
        if self.logo_icon:
            c.create_image(S(22), self.h / 2, image=self.logo_icon)
        else:
            self.logo_icon = self.app.icons.get(
                ("shell", "shell:Desktop"), S(16), t["bar"], callback=self._desktop_icon_ready,
                transparent=True)
            if self.logo_icon:
                c.create_image(S(22), self.h / 2, image=self.logo_icon)

    def _desktop_icon_ready(self, image):
        if image:
            self.logo_icon = image
            self._draw_logo(False)

    def _open_menu(self, _e=None):
        x, y = self.logo.winfo_rootx(), self.top.winfo_rooty() + self.h
        try:
            self.menu.tk_popup(x, y)
        finally:
            self.menu.grab_release()

    def set_app_name(self, name):
        self.app_lbl.configure(text=ellipsis(name or "Finder", 80))

    def _tick_clock(self):
        # Somente hora (HH:MM). Clicar no relógio não abre nada.
        self.clock.configure(text=datetime.datetime.now().strftime("%H:%M"))
        self.top.after(1000, self._tick_clock)

    def set_volume_state(self, level, muted):
        if (level, muted) != (self.level, self.muted):
            self.level, self.muted = level, muted
            self.draw_volume()

    def draw_volume(self):
        c = self.vol
        c.delete("all")
        s = S(18)
        draw_speaker(c, (S(34) - s) / 2, (self.h - s) / 2, s, self.level, self.muted, self.app.theme.c["text"])

    def toggle_volume(self):
        if self.popover and self.popover.alive:
            self.popover.close()
            return
        self.popover = VolumePopover(self.app, self)


class VolumePopover:
    def __init__(self, app, bar):
        self.app, self.bar, self.alive = app, bar, True
        t = app.theme.c
        level, muted = app.volume.get()
        self.top = tk.Toplevel(app.root)
        self.top.overrideredirect(True)
        self.top.attributes("-topmost", True)
        self.top.configure(bg=t["border"])
        w, h = S(290), S(128)
        x = min(app.screen[0] - w - S(8), bar.vol.winfo_rootx() - w + S(40))
        self.top.geometry(f"{w}x{h}+{x}+{bar.h + S(6)}")
        f = tk.Frame(self.top, bg=t["window"])
        f.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Label(f, text="Som", bg=t["window"], fg=t["text"], font=("Segoe UI", 10, "bold")).pack(
            anchor="w", padx=S(16), pady=(S(12), S(4)))
        row = tk.Frame(f, bg=t["window"])
        row.pack(fill="x", padx=S(16))
        self.var = tk.DoubleVar(value=level)
        self.scale = ttk.Scale(row, from_=0, to=100, variable=self.var, command=self._on_slide, style="Mac.Horizontal.TScale")
        self.scale.pack(side="left", fill="x", expand=True)
        self.val_lbl = tk.Label(row, text=f"{level}%", width=5, bg=t["window"], fg=t["subtext"], font=("Segoe UI", 9))
        self.val_lbl.pack(side="right")
        bottom = tk.Frame(f, bg=t["window"])
        bottom.pack(fill="x", padx=S(16), pady=(S(8), 0))
        self.muted = muted
        self.mute_btn = ttk.Button(bottom, text="", command=self._toggle_mute, style="Mac.TButton")
        self.mute_btn.pack(side="left")
        if not app.volume.com_ok:
            tk.Label(bottom, text="Modo aproximado (teclas de volume)", bg=t["window"], fg=t["subtext"],
                     font=("Segoe UI", 8)).pack(side="left", padx=S(8))
        self._update_mute_text()
        self.scale.bind("<ButtonRelease-1>", lambda e: app.volume.feedback())
        self.top.bind("<Escape>", lambda e: self.close())
        self.top.bind("<FocusOut>", lambda e: self.top.after(120, self._check_focus))
        self.top.after(30, self.top.focus_force)

    def _check_focus(self):
        if not self.alive:
            return
        try:
            w = self.top.focus_get()
        except (KeyError, tk.TclError):
            w = None
        if w is None or w.winfo_toplevel() is not self.top:
            self.close()

    def _on_slide(self, _v):
        v = int(round(self.var.get()))
        self.val_lbl.configure(text=f"{v}%")
        self.app.volume.set_level(v)
        if self.muted and v > 0:
            self.app.volume.set_mute(False)
            self.muted = False
            self._update_mute_text()
        self.bar.set_volume_state(v, self.muted)

    def _toggle_mute(self):
        self.muted = not self.muted
        self.app.volume.set_mute(self.muted)
        self._update_mute_text()
        self.bar.set_volume_state(int(self.var.get()), self.muted)

    def _update_mute_text(self):
        self.mute_btn.configure(text="Ativar som" if self.muted else "Silenciar")

    def close(self):
        if self.alive:
            self.alive = False
            self.top.destroy()


# =============================================================================
#  Dock
# =============================================================================
class DockItem:
    __slots__ = ("kind", "key", "name", "spec", "drawer", "entry", "windows", "running", "exe", "full")

    def __init__(self, kind, key, name, spec=None, drawer=None, entry=None, windows=None, running=False,
                 exe="", full=False):
        self.kind, self.key, self.name, self.spec, self.drawer = kind, key, name, spec, drawer
        self.entry, self.windows, self.running, self.exe, self.full = entry, windows or [], running, exe, full


class Dock:
    KEY = "#FE01FE"  # cor-chave transparente (área vazada e clicável por baixo)

    def __init__(self, app):
        self.app = app
        self.base, self.maxs, self.step = S(32), S(48), S(4)
        self.pad, self.dot, self.gap, self.margin, self.tip = S(7), S(3.5), S(9), S(6), S(40)
        self.side = S(10)
        self.bar_h = self.base + 2 * self.pad + self.dot
        self.reserve = self.bar_h + self.margin
        self.win_h = self.tip + (self.maxs - self.base) + self.bar_h + self.margin
        self.items, self.sizes, self.targets, self.rects = [], [], [], []
        self.mouse_x, self.hover, self.animating, self._sig = None, None, False, None
        self._hide_after = None
        self._win_key_down = False
        self.appbar = None
        self.visible = not app.config["dock_autohide"]
        sw, sh = app.screen
        self.bottom = sh
        self.top = tk.Toplevel(app.root)
        self.top.overrideredirect(True)
        self.top.attributes("-topmost", True)
        self.top.configure(bg=self.KEY)
        self.top.attributes("-transparentcolor", self.KEY)
        self.top.geometry(f"{sw}x{self.win_h}+0+{sh - self.win_h}")
        self.canvas = tk.Canvas(self.top, bg=self.KEY, highlightthickness=0, bd=0, width=sw, height=self.win_h)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", self._on_leave)
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Button-3>", self._on_menu)
        self.top.after(60, lambda: app.own_hwnds.__setitem__(Win.hwnd_of(self.top), "Finder"))
        if not self.visible:
            self.top.geometry(f"{sw}x2+0+{sh - 2}")
        self.top.after(100, self._watch_bottom_edge)
        self.refresh(force=True)

    def place(self, bottom):
        sw, _ = self.app.screen
        self.bottom = bottom
        if self.visible:
            self.top.geometry(f"{sw}x{self.win_h}+0+{bottom - self.win_h}")
        else:
            self.top.geometry(f"{sw}x2+0+{self.app.screen[1] - 2}")

    def set_autohide(self, enabled):
        self.visible = not enabled
        if self.appbar:
            self.appbar.remove()
            self.app.appbars.remove(self.appbar)
            self.appbar = None
            self.app._register_dock_appbar()
        else:
            self.place(self.app.screen[1])

    def _show(self):
        if self._hide_after:
            self.top.after_cancel(self._hide_after)
            self._hide_after = None
        if not self.visible:
            self.visible = True
            self.place(self.app.screen[1])

    def _schedule_hide(self):
        if self.app.config["dock_autohide"]:
            if self._hide_after:
                self.top.after_cancel(self._hide_after)
            self._hide_after = self.top.after(350, self._hide)

    def _hide(self):
        self._hide_after = None
        if self.app.config["dock_autohide"] and self.visible:
            point = wintypes.POINT()
            _, spans = self._layout([self.base] * len(self.items))
            if (user32.GetCursorPos(ctypes.byref(point)) and spans and
                    spans[0][0] <= point.x <= spans[-1][1] and
                    self.bottom - self.margin - self.bar_h <= point.y <= self.bottom):
                self._hide_after = self.top.after(350, self._hide)
                return
            self.visible = False
            self.place(self.app.screen[1])

    def _watch_bottom_edge(self):
        win_key_down = bool(user32.GetAsyncKeyState(VK_LWIN) & 0x8000 or
                            user32.GetAsyncKeyState(VK_RWIN) & 0x8000)
        if win_key_down and not self._win_key_down and self.app.config["dock_autohide"]:
            self._show()
            self._hide_after = self.top.after(3000, self._hide)
        self._win_key_down = win_key_down
        if self.app.config["dock_autohide"] and not self.visible:
            point = wintypes.POINT()
            if user32.GetCursorPos(ctypes.byref(point)) and point.y >= self.app.screen[1] - 2:
                self._show()
        if self.app.running:
            self.top.after(100, self._watch_bottom_edge)

    def set_icon_size(self, size):
        self.base = S(size)
        self.maxs = self.base + S(16)
        self.bar_h = self.base + 2 * self.pad + self.dot
        self.win_h = self.tip + (self.maxs - self.base) + self.bar_h + self.margin
        self.sizes = [self.base] * len(self.items)
        self.targets = list(self.sizes)
        self.place(self.bottom)
        self.refresh(force=True)

    # ---------- composição dos itens ----------
    def _build_items(self):
        app = self.app
        items = []
        running = {"finder": bool(app.finders),
                   "prefs": bool(app.prefs and app.prefs.alive), "launchpad": False}
        for k, name in (("finder", "Finder"), ("launchpad", "Launchpad"),
                        ("prefs", "Preferências do Desktop")):
            if k == "finder":
                items.append(DockItem("own", k, name, spec=("folder",), running=running[k]))
            elif k == "prefs":
                items.append(DockItem("own", k, name,
                                      spec=("file", SHELL32_DLL, 314),
                                      running=running[k]))
            else:
                items.append(DockItem("own", k, name, drawer=OWN_ICONS[k], running=running[k]))
        groups = app.window_groups()
        matched = set()
        for entry in app.pinned_entries():
            wins = app.match_windows(entry, groups, matched)
            items.append(DockItem("app", entry.key, entry.name, spec=entry.icon, entry=entry, windows=wins,
                                  running=bool(wins)))
        items.append(DockItem("sep", "sep1", ""))
        extra = [(k, ws) for k, ws in groups.items() if k not in matched]
        for k, ws in extra:
            entry = app.entry_for_group(k, ws)
            exe = ws[0]["exe"]
            spec = entry.icon if entry else (("file", exe, 0) if exe else None)
            name = entry.name if entry else app.name_for_exe(exe, ws)
            items.append(DockItem("running", "run:" + k, name, spec=spec, entry=entry,
                                  windows=[w["hwnd"] for w in ws], running=True, exe=exe))
        if extra:
            items.append(DockItem("sep", "sep2", ""))
        full = app.recycle_count > 0
        items.append(DockItem("trash", "trash", "Lixeira", full=full,
                              spec=("shell", "shell:RecycleBinFolder")))
        return items

    def refresh(self, force=False):
        items = self._build_items()
        sig = tuple((it.kind, it.key, it.name, it.running, it.full) for it in items)
        if not force and sig == self._sig:
            self.items = items  # atualiza listas de janelas sem redesenhar
            return
        self._sig = sig
        old = {it.key: s for it, s in zip(self.items, self.sizes)}
        self.items = items
        self.sizes = [old.get(it.key, self.base) for it in items]
        self.targets = list(self.sizes)
        bg = self.app.theme.c["dock"]
        for it in items:  # pré-carrega os tamanhos da ampliação
            if it.spec:
                for s in range(self.base, self.maxs + 1, self.step):
                    self.app.icons.get(it.spec, s, bg, callback=self._icon_ready, key=self.KEY,
                                       key_rows=max(0, s - self.base - self.pad))
        self._compute_targets()
        self.redraw()

    def _icon_ready(self, _photo):
        if not self.animating:
            self.top.after_idle(self.redraw)

    # ---------- geometria ----------
    def _width(self, it, size):
        return S(14) if it.kind == "sep" else size

    def _layout(self, sizes):
        widths = [self._width(it, s) for it, s in zip(self.items, sizes)]
        total = sum(widths) + self.gap * max(0, len(widths) - 1) + 2 * self.side
        x = (self.app.screen[0] - total) / 2 + self.side
        spans = []
        for w in widths:
            spans.append((x, x + w))
            x += w + self.gap
        return total, spans

    def _compute_targets(self):
        if self.mouse_x is None or not self.app.config["dock_magnify"]:
            self.targets = [self.base] * len(self.items)
            return
        _, spans = self._layout([self.base] * len(self.items))
        rng = self.base * 2.6
        self.targets = []
        for (a, b), it in zip(spans, self.items):
            if it.kind == "sep":
                self.targets.append(self.base)
                continue
            d = abs(self.mouse_x - (a + b) / 2)
            f = (1 + math.cos(math.pi * min(d / rng, 1.0))) / 2
            self.targets.append(self.base + (self.maxs - self.base) * f)

    def _animate(self):
        if not self.animating:
            self.animating = True
            self._tick()

    def _tick(self):
        done = True
        for i, t in enumerate(self.targets):
            c = self.sizes[i]
            n = c + (t - c) * 0.32
            if abs(t - n) < 0.6:
                n = t
            else:
                done = False
            self.sizes[i] = n
        self.redraw()
        if done:
            self.animating = False
        else:
            self.top.after(16, self._tick)

    # ---------- desenho ----------
    def redraw(self):
        c, t = self.canvas, self.app.theme.c
        c.delete("all")
        total, spans = self._layout(self.sizes)
        x0 = (self.app.screen[0] - total) / 2
        bar_bot = self.win_h - self.margin
        bar_top = bar_bot - self.bar_h
        icon_bot = bar_bot - self.pad - self.dot
        round_rect(c, x0, bar_top, x0 + total, bar_bot, S(18), fill=t["dock"], outline=t["dock_border"])
        self.rects = []
        for i, it in enumerate(self.items):
            a, b = spans[i]
            if it.kind == "sep":
                c.create_line((a + b) / 2, bar_top + S(12), (a + b) / 2, bar_bot - S(12), fill=t["dock_border"],
                              width=max(1, S(1)))
                self.rects.append(None)
                continue
            s = self.sizes[i]
            cx = (a + b) / 2
            drawn = False
            if it.spec:
                q = int(self.base + round((s - self.base) / self.step) * self.step)
                photo = self.app.icons.get(it.spec, q, t["dock"], key=self.KEY, key_rows=max(0, q - self.base - self.pad))
                if photo is None and q != self.base:
                    photo = self.app.icons.get(it.spec, self.base, t["dock"], key=self.KEY, key_rows=0)
                    if photo:
                        s = self.base
                if photo:
                    c.create_image(cx, icon_bot, anchor="s", image=photo)
                    drawn = True
            if not drawn:
                if it.drawer:
                    it.drawer(c, cx, icon_bot - s / 2, s * 0.94)
                else:
                    draw_fallback_icon(c, cx, icon_bot - s / 2, s * 0.9, it.name)
            if it.running:
                r = S(1.1)
                dy = icon_bot + self.dot / 2 + S(1)
                c.create_oval(cx - r, dy - r, cx + r, dy + r, fill=t["text"], outline="")
            self.rects.append((a, icon_bot - s, b, bar_bot))
        if self.hover is not None and self.hover < len(self.items) and self.rects[self.hover]:
            a, top_y, b, _ = self.rects[self.hover]
            name = self.items[self.hover].name
            fnt = ("Segoe UI", 9)
            tx = (a + b) / 2
            ty = top_y - S(16)
            tid = c.create_text(tx, ty, text=name, fill=t["tip_fg"], font=fnt)
            x1, y1, x2, y2 = c.bbox(tid)
            rid = round_rect(c, x1 - S(9), y1 - S(4), x2 + S(9), y2 + S(4), S(7), fill=t["tip_bg"], outline="")
            c.tag_raise(tid, rid)

    # ---------- eventos ----------
    def _hit(self, x, y):
        for i, r in enumerate(self.rects):
            if r and r[0] - self.gap / 2 <= x <= r[2] + self.gap / 2 and y >= r[1] - S(4):
                return i
        return None

    def _on_motion(self, e):
        self._show()
        bar_top = self.win_h - self.margin - self.bar_h
        if e.y < bar_top - (self.maxs - self.base) and self.mouse_x is None:
            return
        self.mouse_x = e.x
        self.hover = self._hit(e.x, e.y)
        self._compute_targets()
        self._animate()

    def _on_leave(self, _e):
        self.mouse_x, self.hover = None, None
        self._compute_targets()
        self._animate()
        self._schedule_hide()

    def _on_click(self, e):
        i = self._hit(e.x, e.y)
        if i is not None:
            self.app.dock_click(self.items[i])

    def _on_menu(self, e):
        i = self._hit(e.x, e.y)
        if i is None:
            return
        it, app = self.items[i], self.app
        m = tk.Menu(self.top, tearoff=0)
        if it.kind == "own":
            m.add_command(label="Abrir", command=lambda: app.dock_click(it))
            if it.key == "finder":
                m.add_command(label="Nova janela", command=lambda: app.open_finder(new=True))
        elif it.kind in ("app", "running"):
            m.add_command(label="Abrir" if not it.running else "Mostrar", command=lambda: app.dock_click(it))
            if it.kind == "app" and it.running and it.entry:
                m.add_command(label="Nova instância", command=lambda: it.entry.launch(app))
            m.add_separator()
            if it.kind == "app":
                m.add_command(label="Remover do Dock", command=lambda: app.unpin(it.key))
            else:
                m.add_command(label="Manter no Dock", command=lambda: app.pin_running(it))
            target = (it.entry.target if it.entry else "") or it.exe
            if target and os.path.exists(target):
                m.add_command(label="Mostrar no Finder",
                              command=lambda: app.open_finder(os.path.dirname(target), new=True))
            if it.running:
                m.add_separator()
                m.add_command(label="Fechar", command=lambda: [Win.close_window(h) for h in it.windows])
        elif it.kind == "trash":
            m.add_command(label="Abrir", command=lambda: app.dock_click(it))
            m.add_command(label="Esvaziar Lixeira…", command=app.empty_trash)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()


# =============================================================================
#  Launchpad (grade de aplicativos em tela cheia)
# =============================================================================
class Launchpad:
    def __init__(self, app):
        self.app = app
        self.top = None
        self.visible = False
        self.theme_name = ""
        self.gen = 0
        self.hits, self.filtered = [], []
        self._pending_render = None

    def _build(self):
        if self.top is not None:
            try:
                self.top.destroy()
            except tk.TclError:
                pass
        t = self.app.launchpad_theme.c
        self.theme_name = self.app.launchpad_theme.name
        sw, sh = self.app.screen
        self.top = tk.Toplevel(self.app.root)
        self.top.withdraw()
        self.top.overrideredirect(True)
        self.top.attributes("-topmost", True)
        self.top.attributes("-alpha", 0.97)
        self.top.geometry(f"{sw}x{sh}+0+0")
        self.top.configure(bg=t["lp_bg"])
        head = tk.Frame(self.top, bg=t["lp_bg"], height=S(96))
        head.pack(fill="x")
        head.pack_propagate(False)
        box = tk.Frame(head, bg=t["entry"], highlightthickness=1, highlightbackground=t["border"],
                       highlightcolor=t["accent"])
        box.place(relx=0.5, rely=0.55, anchor="center", width=S(320), height=S(34))
        g = tk.Canvas(box, width=S(28), height=S(30), bg=t["entry"], highlightthickness=0)
        g.pack(side="left")
        draw_glyph(g, "search", S(15), S(16), S(14), t["subtext"])
        self.search = tk.StringVar()
        self.entry = tk.Entry(box, textvariable=self.search, relief="flat", bd=0, bg=t["entry"], fg=t["text"],
                              insertbackground=t["text"], font=("Segoe UI", 11))
        self.entry.pack(side="left", fill="both", expand=True, padx=(0, S(8)))
        self.search.trace_add("write", lambda *_: self.render())
        self.canvas = tk.Canvas(self.top, bg=t["lp_bg"], highlightthickness=0, bd=0, yscrollincrement=S(30))
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Button-3>", self._on_menu)
        head.bind("<Button-1>", lambda e: self.hide())
        self.top.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120) * 2, "units"))
        self.top.bind("<Escape>", lambda e: self.hide())
        self.entry.bind("<Return>", lambda e: self.filtered and self.launch(self.filtered[0]))
        self.top.after(80, lambda: self.app.own_hwnds.__setitem__(Win.hwnd_of(self.top), "Launchpad"))

    def show(self):
        if self.top is None or self.theme_name != self.app.launchpad_theme.name:
            self._build()
        self.visible = True
        self.search.set("")
        self.top.deiconify()
        self.top.lift()
        self.top.update_idletasks()
        self.render()
        self.top.after(30, lambda: (self.top.focus_force(), self.entry.focus_set()))

    def apply_theme(self):
        if not self.visible:
            return
        query = self.search.get() if self.top is not None else ""
        self._build()
        self.search.set(query)
        self.top.deiconify()
        self.top.lift()
        self.render()

    def hide(self):
        if self.top is not None and self.visible:
            self.visible = False
            self.top.withdraw()

    def toggle(self):
        self.hide() if self.visible else self.show()

    def schedule_render(self):
        if self.visible and self._pending_render is None:
            self._pending_render = self.top.after(300, self._delayed_render)

    def _delayed_render(self):
        self._pending_render = None
        self.render()

    def render(self):
        if not self.visible:
            return
        cv, t = self.canvas, self.app.launchpad_theme.c
        cv.delete("all")
        self.hits = []
        self.gen += 1
        gen = self.gen
        q = self.search.get().strip().casefold()
        apps = sorted(self.app.apps, key=lambda a: a.name.casefold())
        if q:
            apps = [a for a in apps if q in a.name.casefold()]
        self.filtered = apps
        W = max(cv.winfo_width(), S(400))
        ic = S(self.app.config["launchpad_icon_size"])
        cell_w, cell_h = max(S(116), ic + S(92)), max(S(112), ic + S(84))
        cols = max(3, min(10, (W - S(160)) // cell_w))
        x0, y0 = (W - cols * cell_w) // 2, S(20)
        for i, a in enumerate(apps):
            r, col = divmod(i, cols)
            x, y = x0 + col * cell_w, y0 + r * cell_h
            cx, cy = x + cell_w / 2, y + S(10) + ic / 2
            photo = self.app.icons.get(a.icon, ic, t["lp_bg"],
                                       callback=lambda p, cx=cx, cy=cy, g=gen: self._icon_ready(p, cx, cy, g))
            if photo:
                cv.create_image(cx, cy, image=photo)
            else:
                draw_fallback_icon(cv, cx, cy, ic * 0.86, a.name)
            cv.create_text(cx, cy + ic / 2 + S(8), text=ellipsis(a.name, 34), width=cell_w - S(16), anchor="n",
                           justify="center", fill=t["text"], font=("Segoe UI", 9))
            self.hits.append((x + S(6), y, x + cell_w - S(6), y + cell_h - S(6), a))
        if not apps and (q or self.app.scan_done):
            cv.create_text(W / 2, S(120), text="Nenhum aplicativo encontrado", fill=t["subtext"],
                           font=("Segoe UI", 12))
        rows = (len(apps) + cols - 1) // cols
        cv.configure(scrollregion=(0, 0, W, max(cv.winfo_height(), y0 + rows * cell_h + S(60))))
        cv.yview_moveto(0)

    def _icon_ready(self, photo, cx, cy, gen):
        if photo and gen == self.gen and self.visible:
            self.canvas.create_image(cx, cy, image=photo)

    def _hit(self, e):
        x, y = self.canvas.canvasx(e.x), self.canvas.canvasy(e.y)
        for x1, y1, x2, y2, a in self.hits:
            if x1 <= x <= x2 and y1 <= y <= y2:
                return a
        return None

    def _on_click(self, e):
        a = self._hit(e)
        if a:
            self.launch(a)
        else:
            self.hide()  # clique fora dos ícones fecha

    def launch(self, entry):
        self.hide()
        entry.launch(self.app)

    def _on_menu(self, e):
        a = self._hit(e)
        if not a:
            return
        app = self.app
        m = tk.Menu(self.top, tearoff=0)
        m.add_command(label="Abrir", command=lambda: self.launch(a))
        if app.is_pinned(a.key):
            m.add_command(label="Remover do Dock", command=lambda: app.unpin(a.key))
        else:
            m.add_command(label="Fixar no Dock", command=lambda: app.pin(a))
        if a.kind == "lnk" and a.path:
            m.add_command(label="Mostrar no Finder",
                          command=lambda: (self.hide(), app.open_finder(os.path.dirname(a.path), new=True)))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()


# =============================================================================
#  Janelas próprias do MacDesk (com botões "semáforo")
# =============================================================================
class GlyphButton(tk.Canvas):
    """Botão desenhado com glifo geométrico."""

    def __init__(self, parent, glyph, command, colors, bg_key="titlebar", size=None):
        size = size or S(28)
        super().__init__(parent, width=size, height=size, bg=colors[bg_key], highlightthickness=0, bd=0,
                         cursor="hand2")
        self.glyph, self.command, self.colors, self.size = glyph, command, colors, size
        self.active, self.enabled, self.hover = False, True, False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", lambda e: self.enabled and self.command())
        self.draw()

    def _set_hover(self, v):
        self.hover = v
        self.draw()

    def set(self, glyph=None, active=None, enabled=None):
        if glyph is not None:
            self.glyph = glyph
        if active is not None:
            self.active = active
        if enabled is not None:
            self.enabled = enabled
        self.draw()

    def draw(self):
        self.delete("all")
        s = self.size
        if (self.hover and self.enabled) or self.active:
            round_rect(self, 1, 1, s - 1, s - 1, S(6), fill=self.colors["hover"], outline="")
        col = self.colors["text"] if self.enabled else self.colors["border"]
        draw_glyph(self, self.glyph, s / 2, s / 2, s * 0.5, col)


class MacWindow:
    """Janela sem bordas com barra de título própria, semáforo, arrasto e redimensionamento."""
    show_title = True

    def __init__(self, app, title, width, height, palette=None, title_h=40, min_size=(420, 260)):
        self.app = app
        self.c = palette or app.theme.c
        self.title = title
        self.alive, self.hwnd, self.maximized = True, 0, False
        self._normal_geom, self._drag, self._pressed, self._lights_hover = None, None, None, False
        self.min_w, self.min_h = S(min_size[0]), S(min_size[1])
        self.top = tk.Toplevel(app.root)
        self.top.withdraw()
        self.top.overrideredirect(True)
        self.top.title(title)
        self.top.configure(bg=self.c["border"])
        self.frame = tk.Frame(self.top, bg=self.c["window"])
        self.frame.pack(fill="both", expand=True, padx=1, pady=1)
        self.title_h = S(title_h)
        self.titlebar = tk.Canvas(self.frame, height=self.title_h, bg=self.c["titlebar"], highlightthickness=0, bd=0)
        self.titlebar.pack(fill="x")
        self.body = tk.Frame(self.frame, bg=self.c["window"])
        self.body.pack(fill="both", expand=True)
        tb = self.titlebar
        tb.bind("<Configure>", lambda e: self._draw_titlebar())
        tb.bind("<ButtonPress-1>", self._press)
        tb.bind("<B1-Motion>", self._motion)
        tb.bind("<ButtonRelease-1>", self._release)
        tb.bind("<Double-Button-1>", lambda e: None if self._light_at(e) else self.toggle_maximize())
        tb.bind("<Motion>", self._title_motion)
        tb.bind("<Leave>", lambda e: self._set_lights_hover(False))
        self.grip = tk.Canvas(self.frame, width=S(14), height=S(14), bg=self.c["window"], highlightthickness=0,
                              cursor="size_nw_se")
        for i in (4, 8, 12):
            self.grip.create_line(S(i), S(14), S(14), S(i), fill=self.c["border"])
        self.grip.place(relx=1.0, rely=1.0, anchor="se")
        self.grip.bind("<ButtonPress-1>", self._grip_press)
        self.grip.bind("<B1-Motion>", self._grip_drag)
        l, t, r, b = Win.work_area()
        w, h = min(S(width), r - l - S(40)), min(S(height), b - t - S(40))
        off = S(26) * (len(app.own_windows) % 6)
        x = max(l, l + (r - l - w) // 2 + off - S(60))
        y = max(t, t + (b - t - h) // 2 + off - S(40))
        self.top.geometry(f"{w}x{h}+{x}+{y}")
        app.own_windows.append(self)
        self.top.after(0, self._map_native)

    def _map_native(self):
        try:
            self.top.deiconify()
            self.top.update_idletasks()
            self.hwnd = Win.hwnd_of(self.top)
            if self.hwnd:
                Win.make_appwindow(self.hwnd)
                self.top.withdraw()
                self.top.deiconify()
                Win.round_corners(self.hwnd)
                self.app.own_hwnds[self.hwnd] = self.title
            self.grip.lift()
            self.top.lift()
            self.top.focus_force()
            self.app.dock.refresh()
        except Exception:
            log.exception("Falha ao mapear janela %s", self.title)

    # ---------- barra de título ----------
    def _draw_titlebar(self):
        c = self.titlebar
        c.delete("chrome")
        cy = self.title_h / 2
        for i, (col, name) in enumerate((("#FF5F57", "close"), ("#FEBC2E", "min"), ("#28C840", "max"))):
            cx, r = S(20) + i * S(20), S(6)
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=col, outline=shade(col, -0.15),
                          tags=("chrome", "light_" + name))
            if self._lights_hover:
                g, gc, w = r * 0.5, "#4A1A10" if name == "close" else "#5A3A00" if name == "min" else "#0B4A12", max(1, S(1.2))
                if name == "close":
                    c.create_line(cx - g, cy - g, cx + g, cy + g, fill=gc, width=w, tags=("chrome", "light_" + name))
                    c.create_line(cx - g, cy + g, cx + g, cy - g, fill=gc, width=w, tags=("chrome", "light_" + name))
                elif name == "min":
                    c.create_line(cx - g, cy, cx + g, cy, fill=gc, width=w, tags=("chrome", "light_" + name))
                else:
                    c.create_polygon(cx - g, cy + g * 0.2, cx - g, cy - g, cx + g * 0.2, cy - g, fill=gc,
                                     tags=("chrome", "light_" + name))
                    c.create_polygon(cx + g, cy - g * 0.2, cx + g, cy + g, cx - g * 0.2, cy + g, fill=gc,
                                     tags=("chrome", "light_" + name))
        if self.show_title:
            c.create_text(c.winfo_width() / 2, cy, text=self.title, fill=self.c["text"],
                          font=("Segoe UI", 10, "bold"), tags="chrome")

    def _light_at(self, e):
        for item in self.titlebar.find_overlapping(e.x - 1, e.y - 1, e.x + 1, e.y + 1):
            for tag in self.titlebar.gettags(item):
                if tag.startswith("light_"):
                    return tag[6:]
        return None

    def _set_lights_hover(self, v):
        if v != self._lights_hover:
            self._lights_hover = v
            self._draw_titlebar()

    def _title_motion(self, e):
        self._set_lights_hover(e.x < S(76) and abs(e.y - self.title_h / 2) < S(12))

    def _press(self, e):
        self._pressed = self._light_at(e)
        self._drag = None if (self._pressed or self.maximized) else (e.x_root - self.top.winfo_x(),
                                                                     e.y_root - self.top.winfo_y())

    def _motion(self, e):
        if self._drag:
            _, t, _, _ = Win.work_area()
            self.top.geometry(f"+{e.x_root - self._drag[0]}+{max(t, e.y_root - self._drag[1])}")

    def _release(self, e):
        light = self._light_at(e)
        if self._pressed and light == self._pressed:
            {"close": self.close, "min": self.minimize, "max": self.toggle_maximize}[light]()
        self._pressed, self._drag = None, None

    def _grip_press(self, e):
        self._gs = (e.x_root, e.y_root, self.top.winfo_width(), self.top.winfo_height())

    def _grip_drag(self, e):
        x0, y0, w0, h0 = self._gs
        self.top.geometry(f"{max(self.min_w, w0 + e.x_root - x0)}x{max(self.min_h, h0 + e.y_root - y0)}")

    # ---------- ações do semáforo ----------
    def minimize(self):
        if self.hwnd:
            ShowWindow(self.hwnd, SW_MINIMIZE)
        else:
            self.top.withdraw()

    def toggle_maximize(self):
        if self.maximized:
            self.top.geometry(self._normal_geom)
            self.maximized = False
        else:
            self._normal_geom = self.top.geometry()
            l, t, r, b = Win.work_area()
            self.top.geometry(f"{r - l}x{b - t}+{l}+{t}")
            self.maximized = True

    def show(self):
        if not self.alive:
            return
        if self.hwnd and IsIconic(self.hwnd):
            ShowWindow(self.hwnd, SW_RESTORE)
        if self.top.state() == "withdrawn":
            self.top.deiconify()
        self.top.lift()
        self.top.focus_force()

    def on_close(self):
        """Gancho para subclasses."""

    def close(self):
        if not self.alive:
            return
        self.alive = False
        try:
            self.on_close()
        except Exception:
            log.exception("Erro ao fechar %s", self.title)
        self.app.own_hwnds.pop(self.hwnd, None)
        if self in self.app.own_windows:
            self.app.own_windows.remove(self)
        try:
            self.top.destroy()
        except tk.TclError:
            pass
        self.app.dock.refresh()


# =============================================================================
#  Finder (navegador de arquivos)
# =============================================================================
COMPUTER = "::computer"
IMAGE_EXTS = (".png", ".gif", ".jpg", ".jpeg", ".bmp")


def file_icon_spec(item):
    if item.get("icon_idx") is not None:
        return ("file", SHELL32_DLL, item["icon_idx"])
    if item["dir"]:
        return ("shinfo", item["path"])
    ext = item["ext"]
    if ext in (".exe", ".ico", ".scr", ".cpl"):
        return ("file", item["path"], 0)
    if ext in (".lnk", ".url", ".appref-ms"):
        return ("shinfo", item["path"])
    return ("ext", ext or ".")


class FinderWindow(MacWindow):
    show_title = False

    def __init__(self, app, path=None):
        super().__init__(app, "Finder", 1000, 640, title_h=52, min_size=(600, 360))
        c = self.c
        self.history, self.hidx, self.cur = [], -1, None
        self.items, self.filtered, self.selected = [], [], set()
        self.view = app.config["finder_view"]
        self.gen, self.hits, self.sort = 0, [], ("name", False)
        self.tree_specs = {}
        self._side_pending = self._render_pending = None
        self._last_w = 0
        home = str(Path.home())
        fav = [("Mesa", Win.known_folder("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}", os.path.join(home, "Desktop")), SI_DESKTOP),
               ("Documentos", Win.known_folder("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}", os.path.join(home, "Documents")), SI_FOLDER),
               ("Downloads", Win.known_folder("{374DE290-123F-4565-9164-39C4925E467B}", os.path.join(home, "Downloads")), SI_FOLDER),
               ("Imagens", Win.known_folder("{33E28130-4E1E-4676-835A-98395C3BC3BB}", os.path.join(home, "Pictures")), SI_FOLDER),
               ("Música", Win.known_folder("{4BD8D571-6D19-48D3-BE97-422220080E43}", os.path.join(home, "Music")), SI_FOLDER),
               ("Vídeos", Win.known_folder("{18989B1D-99B5-455B-841C-AB7C74E4DDFC}", os.path.join(home, "Videos")), SI_FOLDER),
               (os.path.basename(home), home, SI_FOLDER)]
        self.sections = [("Favoritos", [{"label": l, "path": p, "icon": i} for l, p, i in fav]),
                         ("Locais", [{"label": "Computador", "path": COMPUTER, "icon": SI_COMPUTER},
                                     {"label": "Rede", "action": lambda: app.open_shell_folder("shell:NetworkPlacesFolder"), "icon": SI_NETWORK},
                                     {"label": "Lixeira", "action": lambda: app.open_shell_folder("shell:RecycleBinFolder"), "icon": SI_RECYCLE_EMPTY}])]
        # ----- barra de ferramentas (na barra de título) -----
        th = self.title_h
        self.btn_back = GlyphButton(self.titlebar, "back", self.go_back, c)
        self.btn_fwd = GlyphButton(self.titlebar, "forward", self.go_forward, c)
        self.lbl_title = tk.Label(self.titlebar, text="", bg=c["titlebar"], fg=c["text"], font=("Segoe UI", 11, "bold"))
        self.titlebar.create_window(S(84), th / 2, window=self.btn_back, anchor="w")
        self.titlebar.create_window(S(114), th / 2, window=self.btn_fwd, anchor="w")
        self.titlebar.create_window(S(152), th / 2, window=self.lbl_title, anchor="w")
        right = tk.Frame(self.titlebar, bg=c["titlebar"])
        self.btn_icons = GlyphButton(right, "grid", lambda: self.set_view("icons"), c)
        self.btn_list = GlyphButton(right, "list", lambda: self.set_view("list"), c)
        self.btn_hidden = GlyphButton(right, "eye_off", self.toggle_hidden, c)
        for b in (self.btn_icons, self.btn_list, self.btn_hidden):
            b.pack(side="left", padx=S(2))
        sbox = tk.Frame(right, bg=c["entry"], highlightthickness=1, highlightbackground=c["border"],
                        highlightcolor=c["accent"])
        sbox.pack(side="left", padx=(S(10), 0))
        sg = tk.Canvas(sbox, width=S(24), height=S(26), bg=c["entry"], highlightthickness=0)
        sg.pack(side="left")
        draw_glyph(sg, "search", S(13), S(14), S(12), c["subtext"])
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(sbox, textvariable=self.search_var, width=18, relief="flat", bd=0,
                                     bg=c["entry"], fg=c["text"], insertbackground=c["text"], font=("Segoe UI", 10))
        self.search_entry.pack(side="left", padx=(0, S(6)), ipady=S(3))
        self.search_var.trace_add("write", lambda *_: self._apply_filter())
        self.right_id = self.titlebar.create_window(S(600), th / 2, window=right, anchor="e")
        self.titlebar.bind("<Configure>", lambda e: self.titlebar.coords(self.right_id, e.width - S(14), th / 2), add="+")
        # ----- corpo: barra lateral + conteúdo -----
        self.sidebar = tk.Canvas(self.body, width=S(200), bg=c["sidebar"], highlightthickness=0, bd=0)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.bind("<Button-1>", self._side_click)
        area = tk.Frame(self.body, bg=c["window"])
        area.pack(side="left", fill="both", expand=True)
        self.crumb = tk.Frame(area, bg=c["window"], height=S(32))
        self.crumb.pack(fill="x", padx=S(10), pady=(S(4), 0))
        self.status = tk.Label(area, text="", anchor="w", bg=c["window"], fg=c["subtext"], font=("Segoe UI", 9))
        self.status.pack(side="bottom", fill="x", padx=S(12), pady=(0, S(4)))
        self.content = tk.Frame(area, bg=c["window"])
        self.content.pack(fill="both", expand=True)
        # visualização em ícones
        self.icon_frame = tk.Frame(self.content, bg=c["window"])
        self.canvas = tk.Canvas(self.icon_frame, bg=c["window"], highlightthickness=0, bd=0, yscrollincrement=S(20))
        vsb = ttk.Scrollbar(self.icon_frame, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.canvas.bind("<Button-1>", self._icon_click)
        self.canvas.bind("<Control-Button-1>", lambda e: self._icon_click(e, toggle=True))
        self.canvas.bind("<Double-Button-1>", self._icon_double)
        self.canvas.bind("<Button-3>", self._icon_menu)
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120) * 3, "units"))
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        # visualização em lista
        self.list_frame = tk.Frame(self.content, bg=c["window"])
        self.tree = ttk.Treeview(self.list_frame, columns=("date", "size", "type"), show="tree headings",
                                 style="Mac.Treeview", selectmode="extended")
        for col, label, w, anchor in (("#0", "Nome", 340, "w"), ("date", "Data de modificação", 160, "w"),
                                      ("size", "Tamanho", 100, "e"), ("type", "Tipo", 170, "w")):
            self.tree.heading(col, text=label, anchor=anchor, command=lambda k=col: self._sort_by(k))
            self.tree.column(col, width=S(w), anchor=anchor, stretch=(col == "#0"))
        tsb = ttk.Scrollbar(self.list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tsb.set)
        tsb.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._tree_select())
        self.tree.bind("<Double-1>", lambda e: self.open_selected())
        self.tree.bind("<Button-3>", self._tree_menu)
        # atalhos de teclado
        for seq, fn in (("<Delete>", self.trash_selected), ("<F2>", self.rename_selected), ("<F5>", self.refresh),
                        ("<Return>", self.open_selected), ("<BackSpace>", self.go_back), ("<Alt-Left>", self.go_back),
                        ("<Alt-Right>", self.go_forward), ("<Control-c>", lambda: self.copy_selected(False)),
                        ("<Control-x>", lambda: self.copy_selected(True)), ("<Control-v>", self.paste),
                        ("<Control-f>", lambda: self.search_entry.focus_set())):
            self.top.bind(seq, lambda e, f=fn: self._key(e, f))
        self.set_view(self.view, initial=True)
        self._update_hidden_btn()
        self._draw_sidebar()
        threading.Thread(target=self._load_drives, daemon=True).start()
        self.navigate(path if path and os.path.isdir(path) else home)

    # ---------- barra lateral ----------
    def _load_drives(self):
        try:
            drives = Win.drives()
        except Exception:
            log.exception("Falha ao listar unidades")
            drives = []
        self.app.post(lambda: self._set_drives(drives))

    def _set_drives(self, drives):
        if not self.alive:
            return
        locais = self.sections[1][1]
        base = [locais[0]] + [{"label": lbl, "path": root, "icon": idx} for root, lbl, idx in drives] + locais[-2:]
        self.sections[1] = ("Locais", base)
        self._draw_sidebar()

    def _draw_sidebar(self):
        self._side_pending = None
        if not self.alive:
            return
        cv, c = self.sidebar, self.c
        cv.delete("all")
        self.side_hits = []
        y = S(12)
        for section, entries in self.sections:
            cv.create_text(S(16), y, text=section, anchor="nw", fill=c["subtext"], font=("Segoe UI", 8, "bold"))
            y += S(22)
            for it in entries:
                y1, y2 = y, y + S(28)
                active = it.get("path") == self.cur
                bg = c["select"] if active else c["sidebar"]
                if active:
                    round_rect(cv, S(8), y1, S(192), y2, S(6), fill=bg, outline="")
                if it["label"] == "Lixeira":
                    icon_idx = SI_RECYCLE_FULL if self.app.recycle_count else it["icon"]
                    spec = ("file", SHELL32_DLL, icon_idx)
                elif it.get("path") and it["icon"] in (SI_FOLDER, SI_DESKTOP):
                    spec = ("shinfo", it["path"])
                else:
                    spec = ("file", SHELL32_DLL, it["icon"])
                photo = self.app.icons.get(spec, S(18), bg, callback=self._side_icon_ready)
                if photo:
                    cv.create_image(S(28), (y1 + y2) / 2, image=photo)
                else:
                    draw_folder_glyph(cv, S(28), (y1 + y2) / 2, S(16), c["accent"])
                cv.create_text(S(44), (y1 + y2) / 2, text=ellipsis(it["label"], 22), anchor="w", fill=c["text"],
                               font=("Segoe UI", 10))
                self.side_hits.append((y1, y2, it))
                y = y2 + S(2)
            y += S(12)

    def _side_icon_ready(self, _p):
        if self.alive and self._side_pending is None:
            self._side_pending = self.top.after(60, self._draw_sidebar)

    def _side_click(self, e):
        for y1, y2, it in getattr(self, "side_hits", []):
            if y1 <= e.y <= y2:
                if "action" in it:
                    it["action"]()
                else:
                    self.navigate(it["path"])
                return

    # ---------- navegação ----------
    def navigate(self, path, push=True):
        if path != COMPUTER:
            path = os.path.abspath(path)
            if len(path) == 2 and path[1] == ":":
                path += "\\"
            if not os.path.isdir(path):
                self.app.error(f"A pasta não existe:\n{path}")
                return
        if push:
            self.history = self.history[: self.hidx + 1] + [path]
            self.hidx = len(self.history) - 1
        self.cur = path
        self.selected.clear()
        self.search_var.set("")
        self.lbl_title.configure(text=ellipsis("Computador" if path == COMPUTER else (os.path.basename(path.rstrip("\\")) or path), 40))
        self.btn_back.set(enabled=self.hidx > 0)
        self.btn_fwd.set(enabled=self.hidx < len(self.history) - 1)
        self._draw_crumbs()
        self._draw_sidebar()
        self.gen += 1
        gen = self.gen
        show_hidden = self.app.config["show_hidden"]
        threading.Thread(target=self._list_worker, args=(path, gen, show_hidden), daemon=True).start()

    def _list_worker(self, path, gen, show_hidden):
        com_init()
        items, err = [], None
        try:
            if path == COMPUTER:
                for root, label, idx in Win.drives():
                    items.append({"name": label, "path": root, "dir": True, "size": None, "mtime": None,
                                  "ext": "", "type": "Unidade", "icon_idx": idx})
            else:
                with os.scandir(path) as it:
                    for e in it:
                        try:
                            st = e.stat(follow_symlinks=False)
                            attrs = getattr(st, "st_file_attributes", 0)
                            if not show_hidden and (attrs & (FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM)
                                                    or e.name.startswith(".")):
                                continue
                            is_dir = e.is_dir()
                            ext = "" if is_dir else os.path.splitext(e.name)[1].lower()
                            items.append({"name": e.name, "path": e.path, "dir": is_dir,
                                          "size": None if is_dir else st.st_size, "mtime": st.st_mtime,
                                          "ext": ext, "type": Win.type_name(ext, is_dir), "icon_idx": None})
                        except OSError:
                            continue
        except PermissionError:
            err = "Você não tem permissão para ver o conteúdo desta pasta."
        except FileNotFoundError:
            err = "Pasta não encontrada."
        except OSError as ex:
            err = f"Não foi possível abrir a pasta.\n{ex.strerror or ex}"
        self.app.post(lambda: self._on_listing(path, gen, items, err))

    def _on_listing(self, path, gen, items, err):
        if not self.alive or gen != self.gen:
            return
        self.items, self.error = items, err
        self._apply_filter()

    def go_back(self):
        if self.hidx > 0:
            self.hidx -= 1
            self.navigate(self.history[self.hidx], push=False)

    def go_forward(self):
        if self.hidx < len(self.history) - 1:
            self.hidx += 1
            self.navigate(self.history[self.hidx], push=False)

    def refresh(self):
        if self.cur:
            self.navigate(self.cur, push=False)

    def _draw_crumbs(self):
        c = self.c
        for w in self.crumb.winfo_children():
            w.destroy()
        parts = [("Computador", COMPUTER)]
        if self.cur != COMPUTER:
            acc = None
            for part in Path(self.cur).parts:
                acc = Path(part) if acc is None else acc / part
                parts.append((part.rstrip("\\") or part, str(acc)))
        if len(parts) > 7:
            parts = parts[:1] + [("…", None)] + parts[-5:]
        for i, (label, p) in enumerate(parts):
            if i:
                tk.Label(self.crumb, text="›", bg=c["window"], fg=c["subtext"], font=("Segoe UI", 10)).pack(side="left")
            last = i == len(parts) - 1
            lb = tk.Label(self.crumb, text=label, bg=c["window"], fg=c["text"] if last else c["subtext"],
                          font=("Segoe UI", 9, "bold" if last else "normal"), padx=S(4),
                          cursor="hand2" if p else "arrow")
            lb.pack(side="left")
            if p:
                lb.bind("<Button-1>", lambda e, p=p: self.navigate(p))
                lb.bind("<Enter>", lambda e, w=lb: w.configure(fg=c["accent"]))
                lb.bind("<Leave>", lambda e, w=lb, l=last: w.configure(fg=c["text"] if l else c["subtext"]))

    # ---------- filtro, ordenação e visualização ----------
    def _apply_filter(self):
        q = self.search_var.get().strip().casefold()
        key, rev = self.sort
        items = [i for i in self.items if q in i["name"].casefold()] if q else list(self.items)
        if key == "name" or key == "#0":
            items.sort(key=lambda i: i["name"].casefold(), reverse=rev)
        elif key == "date":
            items.sort(key=lambda i: i["mtime"] or 0, reverse=rev)
        elif key == "size":
            items.sort(key=lambda i: i["size"] or 0, reverse=rev)
        else:
            items.sort(key=lambda i: i["type"].casefold(), reverse=rev)
        items.sort(key=lambda i: not i["dir"])  # pastas primeiro (ordenação estável)
        self.filtered = items
        self.selected &= {i["path"] for i in items}
        self._render()
        n = len(items)
        text = f"{n} {'item' if n == 1 else 'itens'}"
        if q:
            text += f" correspondentes a “{self.search_var.get().strip()}”"
        if self.cur and self.cur != COMPUTER:
            try:
                text += f"  ·  {fmt_size(shutil.disk_usage(self.cur).free)} disponíveis"
            except OSError:
                pass
        self.status.configure(text=text)

    def _sort_by(self, key):
        k, rev = self.sort
        self.sort = (key, not rev if k == key else False)
        self._apply_filter()

    def set_view(self, view, initial=False):
        self.view = view
        if not initial:
            self.app.config["finder_view"] = view
        self.btn_icons.set(active=view == "icons")
        self.btn_list.set(active=view == "list")
        self.icon_frame.pack_forget()
        self.list_frame.pack_forget()
        (self.icon_frame if view == "icons" else self.list_frame).pack(fill="both", expand=True)
        if not initial:
            self._render()

    def toggle_hidden(self):
        self.app.config["show_hidden"] = not self.app.config["show_hidden"]
        self._update_hidden_btn()
        self.refresh()

    def _update_hidden_btn(self):
        self.btn_hidden.set(glyph="eye" if self.app.config["show_hidden"] else "eye_off")

    def _render(self):
        self._render_pending = None
        if self.view == "icons":
            self._render_icons()
        else:
            self._render_list()

    def _on_canvas_resize(self, e):
        if abs(e.width - self._last_w) > S(20) and self.view == "icons":
            self._last_w = e.width
            if self._render_pending:
                self.top.after_cancel(self._render_pending)
            self._render_pending = self.top.after(80, self._render)

    def _render_icons(self):
        cv, c = self.canvas, self.c
        cv.delete("all")
        self.hits = []
        gen = self.gen
        W = max(cv.winfo_width(), S(200))
        if getattr(self, "error", None):
            cv.create_text(W / 2, S(80), text=self.error, fill=c["subtext"], font=("Segoe UI", 10), justify="center")
            cv.configure(scrollregion=(0, 0, W, S(200)))
            return
        cw, ch, ic = S(108), S(104), S(48)
        cols = max(1, (W - S(16)) // cw)
        for idx, it in enumerate(self.filtered):
            r, col = divmod(idx, cols)
            x, y = S(8) + col * cw, S(8) + r * ch
            cx, cy = x + cw / 2, y + S(8) + ic / 2
            spec = file_icon_spec(it)
            photo = self.app.icons.get(spec, ic, c["window"],
                                       callback=lambda p, cx=cx, cy=cy, g=gen: self._icon_ready(p, cx, cy, g))
            if photo:
                cv.create_image(cx, cy, image=photo)
            elif it["dir"]:
                draw_folder_glyph(cv, cx, cy, ic * 0.8)
            else:
                draw_file_glyph(cv, cx, cy, ic * 0.8)
            sel = it["path"] in self.selected
            tid = cv.create_text(cx, cy + ic / 2 + S(6), text=ellipsis(it["name"], 30), width=cw - S(10), anchor="n",
                                 justify="center", fill=c["accent_text"] if sel else c["text"], font=("Segoe UI", 9))
            if sel:
                x1, y1, x2, y2 = cv.bbox(tid)
                rid = round_rect(cv, x1 - S(4), y1 - S(1), x2 + S(4), y2 + S(1), S(5), fill=c["accent"], outline="")
                cv.tag_raise(tid, rid)
            self.hits.append((x + S(4), y, x + cw - S(4), y + ch - S(4), it))
        rows = (len(self.filtered) + cols - 1) // cols
        cv.configure(scrollregion=(0, 0, W, max(cv.winfo_height(), S(16) + rows * ch)))

    def _icon_ready(self, photo, cx, cy, gen):
        if photo and self.alive and gen == self.gen and self.view == "icons":
            self.canvas.create_image(cx, cy, image=photo)

    def _render_list(self):
        tr, c = self.tree, self.c
        tr.delete(*tr.get_children())
        self.tree_specs.clear()
        if getattr(self, "error", None):
            tr.insert("", "end", iid="__err__", text=self.error)
            return
        for it in self.filtered:
            spec = file_icon_spec(it)
            photo = self.app.icons.get(spec, S(16), c["window"], callback=lambda p, s=spec: self._tree_icon_ready(p, s))
            date = datetime.datetime.fromtimestamp(it["mtime"]).strftime("%d/%m/%Y %H:%M") if it["mtime"] else "—"
            size = "—" if it["dir"] else fmt_size(it["size"])
            kw = {"image": photo} if photo else {}
            tr.insert("", "end", iid=it["path"], text="  " + it["name"], values=(date, size, it["type"]), **kw)
            self.tree_specs.setdefault(spec, []).append(it["path"])
        if self.selected:
            tr.selection_set([p for p in self.selected if tr.exists(p)])

    def _tree_icon_ready(self, photo, spec):
        if photo and self.alive and self.view == "list":
            for iid in self.tree_specs.get(spec, []):
                if self.tree.exists(iid):
                    self.tree.item(iid, image=photo)

    # ---------- seleção e eventos ----------
    def _item_at(self, e):
        x, y = self.canvas.canvasx(e.x), self.canvas.canvasy(e.y)
        for x1, y1, x2, y2, it in self.hits:
            if x1 <= x <= x2 and y1 <= y <= y2:
                return it
        return None

    def _icon_click(self, e, toggle=False):
        self.canvas.focus_set()
        it = self._item_at(e)
        if it is None:
            if not toggle:
                self.selected.clear()
        elif toggle:
            self.selected ^= {it["path"]}
        else:
            self.selected = {it["path"]}
        self._render_icons()

    def _icon_double(self, e):
        it = self._item_at(e)
        if it:
            self.open_item(it)

    def _icon_menu(self, e):
        it = self._item_at(e)
        if it and it["path"] not in self.selected:
            self.selected = {it["path"]}
            self._render_icons()
        elif it is None:
            self.selected.clear()
            self._render_icons()
        self._popup_menu(e)

    def _tree_select(self):
        self.selected = {i for i in self.tree.selection() if i != "__err__"}

    def _tree_menu(self, e):
        iid = self.tree.identify_row(e.y)
        if iid and iid not in self.tree.selection():
            self.tree.selection_set(iid)
        elif not iid:
            self.tree.selection_set(())
        self._tree_select()
        self._popup_menu(e)

    def _key(self, e, fn):
        if isinstance(e.widget, (tk.Entry, ttk.Entry)):
            return None
        fn()
        return "break"

    def _selected_items(self):
        return [i for i in self.filtered if i["path"] in self.selected]

    # ---------- ações ----------
    def open_item(self, it):
        if it["dir"]:
            self.navigate(it["path"])
        else:
            self.app.open_path(it["path"])

    def open_selected(self):
        sel = self._selected_items()
        if len(sel) == 1:
            self.open_item(sel[0])
        else:
            for it in sel:
                if not it["dir"]:
                    self.app.open_path(it["path"])

    def _run_op(self, fn):
        def work():
            com_init()
            try:
                fn()
            except Exception:
                log.exception("Operação de arquivo falhou")
            self.app.post(lambda: self.alive and self.refresh())
        threading.Thread(target=work, daemon=True).start()

    def trash_selected(self):
        paths = [i["path"] for i in self._selected_items()]
        if paths and self.cur != COMPUTER:
            self._run_op(lambda: Win.move_to_trash(paths))

    def rename_selected(self):
        sel = self._selected_items()
        if len(sel) != 1 or self.cur == COMPUTER:
            return
        it = sel[0]
        new = simpledialog.askstring("Renomear", "Novo nome:", initialvalue=it["name"], parent=self.top)
        if new and new.strip() and new != it["name"]:
            try:
                os.rename(it["path"], os.path.join(os.path.dirname(it["path"]), new.strip()))
                self.refresh()
            except OSError as ex:
                self.app.error(f"Não foi possível renomear.\n\n{ex.strerror or ex}")

    def new_folder(self):
        if self.cur == COMPUTER:
            return
        base, n = "Nova pasta", 1
        path = os.path.join(self.cur, base)
        while os.path.exists(path):
            n += 1
            path = os.path.join(self.cur, f"{base} ({n})")
        try:
            os.mkdir(path)
            self.selected = {path}
            self.refresh()
        except OSError as ex:
            self.app.error(f"Não foi possível criar a pasta.\n\n{ex.strerror or ex}")

    def copy_selected(self, cut=False):
        paths = [i["path"] for i in self._selected_items()]
        if paths and self.cur != COMPUTER:
            self.app.file_clip = ("cut" if cut else "copy", paths)

    def paste(self):
        clip = self.app.file_clip
        if not clip or self.cur == COMPUTER:
            return
        mode, paths = clip
        dest = self.cur
        same = any(os.path.dirname(p).lower() == dest.lower() for p in paths)
        flags = FOF_ALLOWUNDO | FOF_NOCONFIRMMKDIR | (FOF_RENAMEONCOLLISION if same else 0)
        func = FO_MOVE if mode == "cut" else FO_COPY
        if mode == "cut":
            self.app.file_clip = None
        self._run_op(lambda: Win.file_op(func, paths, dest, flags))

    def copy_path(self):
        paths = [i["path"] for i in self._selected_items()] or ([self.cur] if self.cur != COMPUTER else [])
        if paths:
            self.top.clipboard_clear()
            self.top.clipboard_append("\n".join(paths))

    def _popup_menu(self, e):
        sel = self._selected_items()
        m = tk.Menu(self.top, tearoff=0)
        in_pc = self.cur == COMPUTER
        if sel:
            m.add_command(label="Abrir", command=self.open_selected)
            if len(sel) == 1 and not sel[0]["dir"]:
                m.add_command(label="Abrir com…", command=lambda: Win.open_with(sel[0]["path"]))
            if not in_pc:
                m.add_separator()
                if len(sel) == 1:
                    m.add_command(label="Renomear", command=self.rename_selected)
                m.add_command(label="Copiar", command=lambda: self.copy_selected(False))
                m.add_command(label="Recortar", command=lambda: self.copy_selected(True))
                if self.app.file_clip:
                    m.add_command(label="Colar", command=self.paste)
                m.add_command(label="Mover para a Lixeira", command=self.trash_selected)
            m.add_separator()
            m.add_command(label="Copiar caminho", command=self.copy_path)
            if len(sel) == 1 and sel[0]["ext"] in IMAGE_EXTS:
                m.add_command(label="Definir como wallpaper", command=lambda: self.app.set_wallpaper(sel[0]["path"]))
            if len(sel) == 1 and sel[0]["dir"]:
                m.add_command(label="Propriedades", command=lambda: Win.properties(sel[0]["path"]))
        else:
            if not in_pc:
                m.add_command(label="Nova pasta", command=self.new_folder)
                if self.app.file_clip:
                    m.add_command(label="Colar", command=self.paste)
                m.add_command(label="Copiar caminho", command=self.copy_path)
                m.add_separator()
            m.add_command(label=("Ocultar" if self.app.config["show_hidden"] else "Mostrar") + " arquivos ocultos",
                          command=self.toggle_hidden)
            m.add_command(label="Atualizar", command=self.refresh)
            if not in_pc:
                m.add_command(label="Propriedades", command=lambda: Win.properties(self.cur))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()


# =============================================================================
#  Preferências do Desktop
# =============================================================================
class PreferencesWindow(MacWindow):
    def __init__(self, app):
        super().__init__(app, "Preferências do Desktop", 560, 640, min_size=(460, 540))
        c, b = self.c, self.body
        pad = S(24)

        def heading(text):
            tk.Label(b, text=text, bg=c["window"], fg=c["text"], font=("Segoe UI", 11, "bold")).pack(
                anchor="w", padx=pad, pady=(S(16), S(6)))

        heading("Wallpaper")
        self.wp_lbl = tk.Label(b, bg=c["window"], fg=c["subtext"], font=("Segoe UI", 9), anchor="w", justify="left",
                               wraplength=S(480))
        self.wp_lbl.pack(anchor="w", padx=pad)
        row = tk.Frame(b, bg=c["window"])
        row.pack(anchor="w", padx=pad, pady=S(8))
        ttk.Button(row, text="Escolher imagem…", style="Mac.TButton", command=self._choose).pack(side="left")
        ttk.Button(row, text="Usar padrão", style="Mac.TButton", command=self._default).pack(side="left", padx=S(8))
        note = ("Formatos: PNG, GIF, JPG, JPEG e BMP." if HAS_PIL else
                "Formatos suportados: PNG e GIF. Instale o Pillow (pip install pillow) para JPG e BMP.")
        tk.Label(b, text=note, bg=c["window"], fg=c["subtext"], font=("Segoe UI", 8)).pack(anchor="w", padx=pad)
        heading("Ajuste da imagem")
        self.mode = tk.StringVar(value=app.config["wallpaper_mode"])
        row = tk.Frame(b, bg=c["window"])
        row.pack(anchor="w", padx=pad)
        for key, label in DesktopWindow.MODES.items():
            ttk.Radiobutton(row, text=label, value=key, variable=self.mode, style="Mac.TRadiobutton",
                            command=lambda: app.set_wallpaper_mode(self.mode.get())).pack(side="left", padx=(0, S(14)))
        heading("Aparência")
        self.theme = tk.StringVar(value=app.config["theme"])
        row = tk.Frame(b, bg=c["window"])
        row.pack(anchor="w", padx=pad)
        for key, label in (("auto", "Automático (Windows)"), ("light", "Claro"), ("dark", "Escuro")):
            ttk.Radiobutton(row, text=label, value=key, variable=self.theme, style="Mac.TRadiobutton",
                            command=lambda: app.set_theme_mode(self.theme.get())).pack(side="left", padx=(0, S(14)))
        heading("Aparência do Launchpad")
        self.launchpad_theme = tk.StringVar(value=app.config["launchpad_theme"])
        row = tk.Frame(b, bg=c["window"])
        row.pack(anchor="w", padx=pad)
        for key, label in (("auto", "Automático (Windows)"), ("light", "Claro"), ("dark", "Escuro")):
            ttk.Radiobutton(row, text=label, value=key, variable=self.launchpad_theme, style="Mac.TRadiobutton",
                            command=lambda: app.set_launchpad_theme_mode(self.launchpad_theme.get())).pack(
                                side="left", padx=(0, S(14)))
        heading("Dock")
        self.dock_size = tk.StringVar(value=str(app.config["dock_icon_size"]))
        row = tk.Frame(b, bg=c["window"])
        row.pack(anchor="w", padx=pad, pady=(0, S(6)))
        tk.Label(row, text="Tamanho dos ícones:", bg=c["window"], fg=c["text"],
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, S(8)))
        ttk.Combobox(row, textvariable=self.dock_size, values=("24", "32", "40", "48", "56", "64"),
                     state="readonly", width=5).pack(side="left")
        self.dock_size.trace_add("write", lambda *_: app.set_option("dock_icon_size", int(self.dock_size.get())))
        self.magnify = tk.BooleanVar(value=app.config["dock_magnify"])
        ttk.Checkbutton(b, text="Ampliar ícones ao passar o mouse", variable=self.magnify, style="Mac.TCheckbutton",
                        command=lambda: app.set_option("dock_magnify", self.magnify.get())).pack(anchor="w", padx=pad)
        self.dock_autohide = tk.BooleanVar(value=app.config["dock_autohide"])
        ttk.Checkbutton(b, text="Ocultar Dock automaticamente", variable=self.dock_autohide,
                        style="Mac.TCheckbutton",
                        command=lambda: app.set_option("dock_autohide", self.dock_autohide.get())).pack(
                            anchor="w", padx=pad)
        heading("Launchpad")
        self.launchpad_size = tk.StringVar(value=str(app.config["launchpad_icon_size"]))
        row = tk.Frame(b, bg=c["window"])
        row.pack(anchor="w", padx=pad)
        tk.Label(row, text="Tamanho dos ícones:", bg=c["window"], fg=c["text"],
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, S(8)))
        ttk.Combobox(row, textvariable=self.launchpad_size, values=("24", "32", "40", "48", "56", "64"),
                     state="readonly", width=5).pack(side="left")
        self.launchpad_size.trace_add("write",
                                      lambda *_: app.set_option("launchpad_icon_size", int(self.launchpad_size.get())))
        tk.Label(b, text="Atalho: Ctrl+Espaço abre a busca do Launchpad",
                 bg=c["window"], fg=c["subtext"], font=("Segoe UI", 8)).pack(anchor="w", padx=pad, pady=(S(20), 0))
        tk.Label(b, text=f"Configurações: {CONFIG_PATH}", bg=c["window"], fg=c["subtext"],
                 font=("Segoe UI", 8)).pack(anchor="w", padx=pad, pady=(S(4), 0))
        self.refresh_label()

    def refresh_label(self):
        p = self.app.config["wallpaper"]
        self.wp_lbl.configure(text=p if p else "Padrão (gerado pelo MacDesk)")

    def _choose(self):
        self.app.choose_wallpaper(parent=self.top)
        self.refresh_label()

    def _default(self):
        self.app.config["wallpaper"] = ""
        self.app.desktop.render()
        self.refresh_label()

    def on_close(self):
        self.app.prefs = None


# =============================================================================
#  Monitor em segundo plano (janela ativa, janelas abertas, lixeira)
# =============================================================================
class Monitor(threading.Thread):
    def __init__(self, app):
        super().__init__(daemon=True, name="monitor")
        self.app = app

    def run(self):
        com_init()
        n = 0
        while self.app.running:
            try:
                hwnd = int(GetForegroundWindow() or 0)
                name = None
                if hwnd:
                    pid = Win.window_pid(hwnd)
                    if pid == self.app.own_pid:
                        name = self.app.own_hwnds.get(hwnd, "Finder")
                    elif Win.class_name(hwnd) not in Win.IGNORED_CLASSES:
                        name = Win.window_text(hwnd) or None
                wins = Win.enum_app_windows(self.app.own_pid) if n % 3 == 0 else None
                rb = Win.recycle_bin_items() if n % 10 == 0 else None
                self.app.post(lambda nm=name, w=wins, r=rb, t=n: self.app.on_monitor(nm, w, r, t))
            except Exception:
                log.exception("Erro no monitor")
            n += 1
            time.sleep(0.5)


# =============================================================================
#  Aplicação principal
# =============================================================================
class App:
    def __init__(self):
        com_init()
        self.running = True
        self.own_pid = os.getpid()
        self.config = Config()
        self.theme = Theme(self.config["theme"])
        self.launchpad_theme = Theme(self.config["launchpad_theme"])
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.title(APP_NAME)
        self.root.report_callback_exception = self._tk_error
        self.uiq = queue.Queue()
        self.screen = Win.screen_size()
        self.own_hwnds, self.own_windows = {}, []
        self.apps, self.apps_by_target, self.scan_done = [], {}, False
        self.windows, self.recycle_count, self.file_clip, self.prefs = [], 0, None, None
        self.appbars = []
        self.taskbar_hidden = False
        self._setup_styles()
        self.icons = IconManager(self)
        self.volume = VolumeController()
        self.desktop = DesktopWindow(self)
        self.desktop.render()
        self.topbar = TopBar(self)
        self.dock = Dock(self)
        self.launchpad = Launchpad(self)
        self.root.after(150, self._register_appbars)
        self.root.bind_all("<Control-space>", lambda e: (self.toggle_launchpad(), "break")[1])
        self.root.after(15, self._pump)
        self.root.after(400, self._refresh_volume)
        self.root.after(5000, self._watch_theme)
        AppScanner(self).start()
        Monitor(self).start()

    # ---------- infraestrutura ----------
    def post(self, fn):
        """Agenda uma função para rodar na thread da UI (queue + root.after)."""
        self.uiq.put(fn)

    def _pump(self):
        t0 = time.perf_counter()
        try:
            while time.perf_counter() - t0 < 0.03:
                fn = self.uiq.get_nowait()
                try:
                    fn()
                except Exception:
                    log.exception("Erro em callback da UI")
        except queue.Empty:
            pass
        if self.running:
            self.root.after(15, self._pump)

    def _tk_error(self, exc, val, tb):
        log.error("Exceção no Tk", exc_info=(exc, val, tb))

    def _setup_styles(self):
        c = self.theme.c
        st = ttk.Style(self.root)
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("Mac.Treeview", background=c["window"], fieldbackground=c["window"], foreground=c["text"],
                     rowheight=S(26), borderwidth=0, font=("Segoe UI", 10))
        st.map("Mac.Treeview", background=[("selected", c["select"])], foreground=[("selected", c["text"])])
        st.configure("Mac.Treeview.Heading", background=c["sidebar"], foreground=c["subtext"], relief="flat",
                     font=("Segoe UI", 9))
        st.map("Mac.Treeview.Heading", background=[("active", c["hover"])])
        st.configure("Vertical.TScrollbar", background=c["hover"], troughcolor=c["window"], bordercolor=c["window"],
                     arrowcolor=c["subtext"], relief="flat")
        st.configure("Mac.TButton", background=c["entry"], foreground=c["text"], bordercolor=c["border"],
                     focusthickness=0, padding=(S(10), S(4)), font=("Segoe UI", 9))
        st.map("Mac.TButton", background=[("active", c["hover"])])
        for name in ("Mac.TRadiobutton", "Mac.TCheckbutton"):
            st.configure(name, background=c["window"], foreground=c["text"], font=("Segoe UI", 9))
            st.map(name, background=[("active", c["window"])])
        st.configure("Mac.Horizontal.TScale", background=c["accent"], troughcolor=c["hover"], bordercolor=c["window"])

    def _set_taskbar_visible(self, visible):
        """Oculta/mostra a barra de tarefas do Windows (principal e secundárias)."""
        handles, h = [], FindWindowW("Shell_TrayWnd", None)
        if h:
            handles.append(h)
        h = None
        while True:
            h = FindWindowExW(None, h, "Shell_SecondaryTrayWnd", None)
            if not h:
                break
            handles.append(h)
        for h in handles:
            ShowWindow(h, SW_SHOW if visible else SW_HIDE)
        self.taskbar_hidden = not visible and bool(handles)

    def _enforce_taskbar(self):
        """Oculta a barra de tarefas e repete a cada 1s: o Explorer pode reexibi-la."""
        if not self.running:
            return
        try:
            self._set_taskbar_visible(False)
        except Exception:
            log.exception("Falha ao ocultar a barra de tarefas")
        self.root.after(1000, self._enforce_taskbar)

    def _register_appbars(self):
        """Registra barra superior e Dock como AppBars (espaço reservado na tela)."""
        try:
            self.root.update_idletasks()
            sw, sh = self.screen
            ab = AppBar(Win.hwnd_of(self.topbar.top), ABE_TOP, self.topbar.h)
            rect = ab.register()
            if rect:
                self.appbars.append(ab)
                self.topbar.top.geometry(f"{rect[2] - rect[0]}x{self.topbar.h}+{rect[0]}+{rect[1]}")
            self._register_dock_appbar()
        except Exception:
            log.exception("Falha ao registrar AppBars")

    def _register_dock_appbar(self):
        thickness = 2 if self.config["dock_autohide"] else self.dock.reserve
        ab = AppBar(Win.hwnd_of(self.dock.top), ABE_BOTTOM, thickness)
        rect = ab.register()
        if rect:
            self.appbars.append(ab)
            self.dock.appbar = ab
            self.dock.place(rect[3])
        else:
            self.dock.place(self.screen[1])

    def _refresh_volume(self):
        try:
            self.topbar.set_volume_state(*self.volume.get())
        except Exception:
            log.debug("Leitura de volume falhou", exc_info=True)
        if self.running:
            self.root.after(3000, self._refresh_volume)

    def _watch_theme(self):
        if self.theme.refresh():
            self.apply_theme()
        if self.launchpad_theme.refresh():
            self.launchpad.apply_theme()
        if self.running:
            self.root.after(5000, self._watch_theme)

    def apply_theme(self):
        """Aplica o tema à barra, Dock, desktop e Launchpad (novas janelas já usam o tema novo)."""
        self._setup_styles()
        self.topbar.apply_theme()
        self.desktop.render()
        self.dock.refresh(force=True)
        self.launchpad.apply_theme()

    def on_monitor(self, name, wins, rb, tick):
        if name:
            self.topbar.set_app_name(name)
        changed = False
        if wins is not None:
            self.windows = wins
            changed = True
        if rb is not None and (rb > 0) != (self.recycle_count > 0):
            changed = True
        if rb is not None:
            self.recycle_count = rb
        if changed:
            self.dock.refresh()

        if tick % 4 == 0:
            self.desktop.to_bottom()

    # ---------- aplicativos ----------
    def add_apps(self, items):
        self.apps.extend(items)
        for a in items:
            if a.target:
                self.apps_by_target.setdefault(a.target.lower(), a)
        self.launchpad.schedule_render()
        self.dock.refresh()

    def scan_finished(self):
        self.scan_done = True
        log.info("Varredura concluída: %d aplicativos", len(self.apps))
        self.launchpad.schedule_render()

    def pinned_entries(self):
        out = []
        for d in self.config["pinned"]:
            try:
                out.append(AppEntry.from_dict(d))
            except Exception:
                log.exception("Item fixado inválido")
        return out

    def is_pinned(self, key):
        return any(d.get("key") == key for d in self.config["pinned"])

    def pin(self, entry):
        if not self.is_pinned(entry.key):
            self.config["pinned"] = self.config["pinned"] + [entry.to_dict()]
            self.dock.refresh(force=True)

    def unpin(self, key):
        self.config["pinned"] = [d for d in self.config["pinned"] if d.get("key") != key]
        self.dock.refresh(force=True)

    def pin_running(self, item):
        entry = item.entry
        if entry is None and item.exe:
            entry = AppEntry("exe:" + item.exe.lower(), item.name, "exe", path=item.exe, target=item.exe,
                             icon=("file", item.exe, 0))
        if entry:
            self.pin(entry)

    def window_groups(self):
        groups = {}
        for w in self.windows:
            exe = (w["exe"] or "").lower()
            if exe.endswith("\\applicationframehost.exe"):
                key = "afh:" + w["title"].lower()
            else:
                key = exe or f"pid:{w['pid']}"
            groups.setdefault(key, []).append(w)
        return groups

    def match_windows(self, entry, groups, matched):
        res = []
        if entry.kind in ("lnk", "exe") and entry.target:
            k = entry.target.lower()
            if k in groups:
                matched.add(k)
                res += groups[k]
        elif entry.kind == "uwp":
            short = entry.appid.split("!")[0].split("_")[0].lower()
            for k, ws in groups.items():
                if k in matched:
                    continue
                if (k.startswith("afh:") and entry.name.lower() in k) or ("\\windowsapps\\" in k and short and short in k):
                    matched.add(k)
                    res += ws
        return [w["hwnd"] for w in res]

    def entry_for_group(self, key, ws):
        if key.startswith("afh:"):
            title = key[4:]
            for a in self.apps:
                if a.kind == "uwp" and a.name.lower() in title:
                    return a
            return None
        return self.apps_by_target.get(key)

    def name_for_exe(self, exe, ws):
        if not exe:
            return ws[0]["title"]
        a = self.apps_by_target.get(exe.lower())
        return a.name if a else Path(exe).stem.replace("_", " ").title()

    # ---------- ações ----------
    @property
    def finders(self):
        return [w for w in self.own_windows if isinstance(w, FinderWindow) and w.alive]

    def activate_windows(self, hwnds):
        hwnds = [h for h in hwnds if IsWindow(h)]
        if not hwnds:
            return False
        fg = int(GetForegroundWindow() or 0)
        target = hwnds[(hwnds.index(fg) + 1) % len(hwnds)] if fg in hwnds and len(hwnds) > 1 else hwnds[0]
        Win.activate(target)
        return True

    def dock_click(self, it):
        if self.launchpad.visible and it.key != "launchpad":
            self.launchpad.hide()
        if it.kind == "own":
            {"finder": lambda: self.open_finder(), "launchpad": self.toggle_launchpad,
             "prefs": self.open_prefs}[it.key]()
        elif it.kind in ("app", "running"):
            if not (it.windows and self.activate_windows(it.windows)) and it.entry:
                it.entry.launch(self)
        elif it.kind == "trash":
            self.open_shell_folder("shell:RecycleBinFolder")

    def open_finder(self, path=None, new=False):
        if not new and path is None and self.finders:
            self.finders[-1].show()
            return
        try:
            FinderWindow(self, path)
        except Exception:
            log.exception("Falha ao abrir o Finder")

    def open_prefs(self):
        if self.prefs and self.prefs.alive:
            self.prefs.show()
        else:
            self.prefs = PreferencesWindow(self)

    def toggle_launchpad(self):
        self.launchpad.toggle()

    def open_path(self, path):
        def run():
            com_init()
            try:
                os.startfile(path)
            except OSError as ex:
                log.warning("Falha ao abrir %s: %s", path, ex)
                self.post(lambda: self.error(f"Não foi possível abrir:\n{path}\n\n{ex.strerror or ex}"))
        threading.Thread(target=run, daemon=True).start()

    def open_shell_folder(self, target):
        try:
            subprocess.Popen(["explorer.exe", target], close_fds=True)
        except OSError:
            log.exception("Falha ao abrir %s", target)

    def empty_trash(self):
        def run():
            com_init()
            SHEmptyRecycleBinW(None, None, 0)  # o Windows pede confirmação
        threading.Thread(target=run, daemon=True).start()

    def error(self, msg):
        self.launchpad.hide()
        messagebox.showerror(APP_NAME, msg)

    def about(self):
        messagebox.showinfo(f"Sobre o {APP_NAME}",
                            f"{APP_NAME} {APP_VERSION}\nAmbiente desktop inspirado no macOS para Windows.\n\n"
                            f"Python {sys.version.split()[0]} · Tk {tk.TkVersion}\n"
                            f"Pillow: {'disponível' if HAS_PIL else 'não instalado'}\n"
                            f"Volume: {'IAudioEndpointVolume' if self.volume.com_ok else 'teclas de volume'}")

    def power(self, action):
        self.launchpad.hide()
        msg = "Deseja reiniciar o computador agora?" if action == "restart" else "Deseja desligar o computador agora?"
        if messagebox.askyesno(APP_NAME, msg, icon="warning"):
            flag = "/r" if action == "restart" else "/s"
            subprocess.Popen(["shutdown", flag, "/t", "0"], creationflags=CREATE_NO_WINDOW)

    def choose_wallpaper(self, parent=None):
        path = filedialog.askopenfilename(
            parent=parent, title="Escolher wallpaper",
            filetypes=[("Imagens", "*.png *.gif *.jpg *.jpeg *.bmp"), ("PNG", "*.png"), ("GIF", "*.gif"),
                       ("JPEG", "*.jpg *.jpeg"), ("BMP", "*.bmp")])
        if path:
            self.set_wallpaper(path)

    def set_wallpaper(self, path):
        ext = os.path.splitext(path)[1].lower()
        if ext not in IMAGE_EXTS:
            self.error("Formato de imagem não suportado.")
            return False
        if ext in (".jpg", ".jpeg", ".bmp") and not HAS_PIL:
            self.error("Sem o Pillow, somente imagens PNG e GIF são suportadas como wallpaper.\n\n"
                       "Converta a imagem para PNG ou instale o Pillow com:\n    pip install pillow")
            return False
        self.config["wallpaper"] = os.path.abspath(path)
        self.desktop.render()
        if self.prefs and self.prefs.alive:
            self.prefs.refresh_label()
        return True

    def set_wallpaper_mode(self, mode):
        self.config["wallpaper_mode"] = mode
        self.desktop.render()

    def set_theme_mode(self, mode):
        self.config["theme"] = mode
        self.theme.mode = mode
        if self.theme.refresh():
            self.apply_theme()

    def set_launchpad_theme_mode(self, mode):
        self.config["launchpad_theme"] = mode
        self.launchpad_theme.mode = mode
        if self.launchpad_theme.refresh():
            self.launchpad.apply_theme()

    def set_option(self, key, value):
        self.config[key] = value
        if key == "dock_icon_size":
            self.dock.set_icon_size(value)
        elif key == "dock_autohide":
            self.dock.set_autohide(value)
        elif key == "launchpad_icon_size":
            self.launchpad.render()
        else:
            self.dock.refresh(force=True)

    # ---------- ciclo de vida ----------
    def cleanup(self):
        """Remove AppBars, restaura a barra de tarefas e libera recursos."""
        if self.taskbar_hidden:
            try:
                self._set_taskbar_visible(True)
            except Exception:
                log.exception("Falha ao restaurar a barra de tarefas")
        if not self.running and not self.appbars and not self.own_windows:
            return
        self.running = False
        for ab in self.appbars:
            ab.remove()
        self.appbars = []
        try:
            self.icons.shutdown()
        except Exception:
            pass

    def quit(self):
        log.info("Encerrando o MacDesk")
        self.cleanup()
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def run(self):
        log.info("MacDesk iniciado (escala %.2f, Pillow=%s)", DPI_SCALE, HAS_PIL)
        self._enforce_taskbar()
        try:
            self.root.mainloop()
        finally:
            self.cleanup()


def main():
    # Instância única: evita registrar AppBars duplicados
    mutex = CreateMutexW(None, False, "Local\\MacDeskSingleInstance")
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo(APP_NAME, "O MacDesk já está em execução.")
        r.destroy()
        return
    try:
        app = App()
    except Exception:
        log.exception("Falha fatal ao iniciar")
        raise
    try:
        app.run()
    finally:
        if mutex:
            CloseHandle(mutex)


if __name__ == "__main__":
    main()
