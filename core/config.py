"""Central configuration for CADView (paths, ports, defaults)."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

LLM_DIR = PROJECT_ROOT / "llm"
LLM_SERVER_EXE = LLM_DIR / "llama-server.exe"
LLM_MODEL_DIR = LLM_DIR / "model"

# CAD AI runs standalone from the main model_registry (8038) setup,
# so it uses its own port to avoid clashing with other running models.
LLM_HOST = "127.0.0.1"
LLM_PORT = 8090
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
    PROJECT_ROOT / "freecad_macro" / "build_from_json.py"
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
