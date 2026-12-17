"""Central configuration for CADView (paths, ports, defaults)."""
import os
from pathlib import Path
import socket
import sys
from urllib.error import URLError
from urllib.request import Request, urlopen

PROJECT_ROOT = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
)
_BUNDLE_ROOT = (
    Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))
    if getattr(sys, "frozen", False)
    else PROJECT_ROOT
)

LLM_DIR = PROJECT_ROOT / "llm"
LLM_SERVER_EXE = LLM_DIR / "llama-server.exe"
LLM_MODEL_DIR = LLM_DIR / "model"


def _probe_llm_port(port: int) -> bool:
    """Return True when an OpenAI-compatible local llama.cpp server is listening.
    Uses a fast 50ms localhost socket check before HTTP probe so startup stays instant.
    """
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.05):
            pass
    except OSError:
        return False
    try:
        request = Request(f"http://127.0.0.1:{port}/v1/models", method="GET")
        with urlopen(request, timeout=0.5) as response:
            return response.status < 500
    except (URLError, TimeoutError, ValueError):
        return False


def _detect_llm_port() -> int:
    """Prefer an explicit environment override, otherwise probe common local ports."""
    explicit_port_value = os.getenv("CADVIEW_LLM_PORT") or os.getenv("LLM_PORT")
    explicit_port: int | None = None
    if explicit_port_value:
        try:
            explicit_port = int(explicit_port_value)
            if _probe_llm_port(explicit_port):
                return explicit_port
        except ValueError:
            pass

    for port in (8038, 8067, 8066, 8065, 8045, 8049, 8050, 8053, 8054, 8060, 8061):
        if _probe_llm_port(port):
            return port

    if explicit_port is not None:
        return explicit_port

    return 8038


LLM_HOST = "127.0.0.1"
LLM_PORT = _detect_llm_port()
LLM_BASE_URL = f"http://{LLM_HOST}:{LLM_PORT}/v1"

FREECAD_PORTABLE_DIR = (
    PROJECT_ROOT / "FreeCAD_1.1.3-Windows-x86_64-py311"
)
FREECAD_AI_ADDON_DIR = (
    PROJECT_ROOT / "freecad_user" / "Mod" / "freecad-ai"
)

FREECAD_CMD_EXE_CANDIDATES = [
    # Portable FreeCAD bundled inside this project (preferred -
    # makes the whole CADView folder work with no install step).
    str(FREECAD_PORTABLE_DIR / "bin" / "FreeCADCmd.exe"),
    # Fallback: a normal installed FreeCAD on this PC.
    r"C:\Program Files\FreeCAD 1.0\bin\FreeCADCmd.exe",
    r"C:\Program Files\FreeCAD 0.21\bin\FreeCADCmd.exe",
]

FREECAD_MACRO = (
    _BUNDLE_ROOT / "freecad_macro" / "build_from_json.py"
)

OUTPUT_DIR = PROJECT_ROOT / "output"
TEMP_DIR = PROJECT_ROOT / "temp"

REQUEST_TIMEOUT_SEC = 120


def find_freecad_cmd() -> str | None:
    """Return the first existing FreeCADCmd.exe path, or None."""
    for candidate in FREECAD_CMD_EXE_CANDIDATES:
        if Path(candidate).exists():
            return candidate
    return None


def ensure_dirs() -> None:
    """Create runtime folders if missing."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
