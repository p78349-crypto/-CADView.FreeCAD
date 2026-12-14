"""CADView entry point."""
from datetime import datetime
import logging
from pathlib import Path
import sys

from PyQt6.QtWidgets import QApplication

from gui.main_window import MainWindow


def _setup_logging() -> None:
    log_dir = Path(__file__).resolve().parent / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / f"app_{datetime.now():%Y%m%d}.log"
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    handlers: list[logging.Handler] = [logging.FileHandler(log_file, encoding="utf-8")]
    if sys.stderr is not None:
        handlers.append(logging.StreamHandler(sys.stderr))
    logging.basicConfig(level=logging.INFO, format=fmt, handlers=handlers)


def main() -> None:
    _setup_logging()
    log = logging.getLogger("CADView")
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
