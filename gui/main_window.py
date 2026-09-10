"""PyQt6 main window for CADView."""
from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.freecad_bridge import FreeCADBridgeError, build_model
from core.llm_client import LLMError, parse_shape_request


class BuildWorker(QThread):
    """Runs the LLM parse + FreeCAD build off the UI thread."""

    succeeded = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, user_text: str):
        super().__init__()
        self._user_text = user_text

    def run(self) -> None:
        try:
            params = parse_shape_request(self._user_text)
            output_path = build_model(params)
        except (LLMError, FreeCADBridgeError) as exc:
            self.failed.emit(str(exc))
            return
        self.succeeded.emit(str(output_path))


class MainWindow(QMainWindow):
    """CADView main window: text input -> generated FreeCAD model."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("CADView - 로컬 AI CAD 생성기")
        self.resize(640, 420)

        self._worker: BuildWorker | None = None

        self._input = QPlainTextEdit()
        self._input.setPlaceholderText(
            "예: 길이 120mm 너비 80mm 두께 10mm 판 만들어줘"
        )

        self._generate_btn = QPushButton("생성")
        self._generate_btn.clicked.connect(self._on_generate_clicked)

        self._status = QLabel("대기 중")

        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("자연어로 형상을 설명하세요:"))
        layout.addWidget(self._input)
        layout.addWidget(self._generate_btn)
        layout.addWidget(self._status)
        layout.addWidget(self._log)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

    def _on_generate_clicked(self) -> None:
        user_text = self._input.toPlainText().strip()
        if not user_text:
            self._status.setText("입력이 비어 있습니다.")
            return

        self._generate_btn.setEnabled(False)
        self._status.setText("로컬 모델 호출 중...")

        self._worker = BuildWorker(user_text)
        self._worker.succeeded.connect(self._on_success)
        self._worker.failed.connect(self._on_failure)
        self._worker.start()

    def _on_success(self, output_path: str) -> None:
        self._status.setText("완료")
        self._log.appendPlainText(f"생성됨: {output_path}")
        self._generate_btn.setEnabled(True)

    def _on_failure(self, message: str) -> None:
        self._status.setText("실패")
        self._log.appendPlainText(f"오류: {message}")
        self._generate_btn.setEnabled(True)
