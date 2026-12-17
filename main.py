"""CADView entry point."""
from datetime import datetime
import logging
from pathlib import Path
import sys

from PyQt6.QtWidgets import QApplication

from gui.main_window import MainWindow


def _setup_logging() -> None:
    root_dir = (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent
    )
    log_dir = root_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"app_{datetime.now():%Y%m%d}.log"
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    handlers: list[logging.Handler] = [logging.FileHandler(log_file, encoding="utf-8")]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler(sys.stderr))
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


def _selftest() -> int:
    import requests  # noqa: F401
    from core.config import FREECAD_MACRO, PROJECT_ROOT

    if not FREECAD_MACRO.is_file():
        raise RuntimeError(f"Missing macro: {FREECAD_MACRO}")
    app = QApplication(sys.argv)
    window = MainWindow()
    try:
        if getattr(sys, "frozen", False):
            expected = Path(sys.executable).resolve().parent
            if PROJECT_ROOT != expected or window._settings_path != expected / "settings.json":
                raise RuntimeError(f"Root path mismatch: {PROJECT_ROOT}")
    finally:
        window.close()
        app.quit()
    print("SELFTEST OK")
    return 0


def main() -> None:
    _setup_logging()
    log = logging.getLogger("CADView")
    if "--selftest" in sys.argv:
        try:
            sys.exit(_selftest())
        except Exception:
            log.exception("CADView selftest failed")
            sys.exit(1)
    log.info("CADView started")
    app = QApplication(sys.argv)
    try:
        window = MainWindow()
        window.show()
        window.raise_()
        window.activateWindow()
        sys.exit(app.exec())
    except Exception:
        log.exception("CADView failed")
        raise


if __name__ == "__main__":
    main()
