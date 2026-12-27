"""Traducciones de la interfaz: un archivo JSON por idioma en la carpeta locales/."""
import json
import locale
import os
import re
import sys

LOCALES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "locales")
AUTO = "Auto"
FALLBACK = "en"

_catalogs = {}
_current = FALLBACK


def load():
    """Lee locales/*.json. Un archivo dañado se avisa y se omite, sin romper la extensión."""
    _catalogs.clear()
    for filename in sorted(os.listdir(LOCALES_DIR)):
        if not filename.endswith(".json"):
            continue
        try:
            with open(os.path.join(LOCALES_DIR, filename), encoding="utf-8-sig") as handle:
                _catalogs[filename[:-5].lower()] = json.load(handle)
        except (OSError, ValueError) as error:
            print(f"[CivitAI Publisher] {filename}: {error}", file=sys.stderr)


def choices():
    """Opciones del selector: Auto y el nombre propio de cada idioma disponible."""
    return [AUTO] + [catalog.get("_name", code) for code, catalog in _catalogs.items()]


def _match(name):
    """'es', 'es_ES', 'es-DO' o 'Spanish_Spain' -> 'es', si hay traducción."""
    code = re.split(r"[_\-. ]", (name or "").lower())[0]
    code = {"spanish": "es", "english": "en"}.get(code, code)
    return code if code in _catalogs else None


def _system_language():
    if sys.platform == "win32":
        try:
            import ctypes
            return locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage())
        except (AttributeError, OSError):
            return None
    return next((os.environ[v] for v in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(v)), None)


def set_language(preference, webui_localization=None):
    """Fija el idioma activo.

    En Auto manda la opción Localization de Forge; si está en "None", el idioma del sistema.
    """
    global _current
    for code, catalog in _catalogs.items():
        if preference == catalog.get("_name"):
            _current = code
            return
    if webui_localization and webui_localization != "None":
        _current = _match(webui_localization) or FALLBACK
    else:
        _current = _match(_system_language()) or FALLBACK


def t(key, **values):
    """Texto traducido; si falta en el idioma activo se usa inglés, y si no, la propia clave."""
    text = _catalogs.get(_current, {}).get(key) or _catalogs.get(FALLBACK, {}).get(key) or key
    return text.format(**values) if values else text


load()
