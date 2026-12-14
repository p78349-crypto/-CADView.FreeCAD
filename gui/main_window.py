"""PyQt6 main window for CADView (3-tier Word/Excel layout)."""
from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.cad_loader import summarize_cad_file
from core.change_execution import build_freecad_edit_plan
from core.change_plan import build_change_plan
from core.config import LLM_BASE_URL, PROJECT_ROOT, find_freecad_cmd
from core.freecad_bridge import (
    FreeCADBridgeError,
    build_edit_model,
    build_model,
    build_rollback_model,
    compare_history_entries,
    delete_history_file,
    describe_history_detail,
    get_history_compare_pair,
    list_change_history,
    summarize_history_item,
)
from core.llm_client import LLMError, parse_shape_request
from gui.cad_preview import CadPreviewWidget
from gui.qt_i18n import SUPPORTED_LANGUAGES, t as tr
from gui.qt_themes import THEMES, build_qss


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
    """CADView main window: 3-tier layout, isometric viewer, AI edit & history."""

    def __init__(self):
        super().__init__()
        self._settings_path = PROJECT_ROOT / "settings.json"
        self._ui_lang = "ko"
        self._ui_theme = "다크"
        self._load_ui_settings()

        self.resize(960, 680)
        self.setMinimumSize(760, 560)

        self._worker: BuildWorker | None = None
        self._selected_path: str | None = None
        self._last_plan: dict | None = None
        self._is_fullscreen = False
        self._nav_buttons: dict[int, QPushButton] = {}

        self._build_ui()
        self._install_shortcuts()
        self._apply_theme(self._ui_theme)
        self._apply_language()
        self._switch_page(0)

    def _build_ui(self) -> None:
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(10, 10, 10, 8)
        outer.setSpacing(8)

        # Row 1: Main navigation + language / theme / fullscreen
        nav_row = QHBoxLayout()
        nav_row.setSpacing(6)
        for idx, key in enumerate(("nav_dash", "nav_viewer", "nav_ai", "nav_history", "nav_logs")):
            btn = QPushButton(tr(self._ui_lang, key))
            btn.clicked.connect(lambda _c=False, i=idx: self._switch_page(i))
            nav_row.addWidget(btn)
            self._nav_buttons[idx] = btn
        nav_row.addStretch(1)

        self._lang_combo = QComboBox()
        for code, name in SUPPORTED_LANGUAGES:
            self._lang_combo.addItem(name, code)
        idx = self._lang_combo.findData(self._ui_lang)
        if idx >= 0:
            self._lang_combo.setCurrentIndex(idx)
        self._lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        nav_row.addWidget(self._lang_combo)

        self._theme_combo = QComboBox()
        for tname in THEMES:
            self._theme_combo.addItem(tname)
        self._theme_combo.setCurrentText(self._ui_theme)
        self._theme_combo.currentTextChanged.connect(self._on_theme_changed)
        nav_row.addWidget(self._theme_combo)

        self._fs_btn = QPushButton(tr(self._ui_lang, "btn_fullscreen"))
        self._fs_btn.clicked.connect(self._toggle_fullscreen)
        nav_row.addWidget(self._fs_btn)
        outer.addLayout(nav_row)

        # Row 2: Context sub-action bar
        self._sub_stack = QStackedWidget()
        self._sub_stack.setFixedHeight(42)
        outer.addWidget(self._sub_stack)

        # Row 3: Content card area
        card = QFrame()
        card.setObjectName("cardPanel")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 12, 12, 12)
        self._page_stack = QStackedWidget()
        card_layout.addWidget(self._page_stack)
        outer.addWidget(card, 1)

        # Core widgets preserved for compatibility
        self._file_btn = QPushButton()
        self._file_btn.clicked.connect(self._on_select_file_clicked)
        self._inspect_btn = QPushButton()
        self._inspect_btn.clicked.connect(self._refresh_viewer_summary)
        self._analyze_btn = QPushButton()
        self._analyze_btn.clicked.connect(self._on_analyze_clicked)
        self._generate_btn = QPushButton()
        self._generate_btn.setProperty("btnPrimary", "true")
        self._generate_btn.clicked.connect(self._on_generate_clicked)
        self._execute_btn = QPushButton()
        self._execute_btn.setProperty("btnPrimary", "true")
        self._execute_btn.clicked.connect(self._on_execute_clicked)
        self._refresh_hist_btn = QPushButton()
        self._refresh_hist_btn.clicked.connect(self._refresh_history_combo)
        self._compare_btn = QPushButton()
        self._compare_btn.clicked.connect(self._on_compare_clicked)
        self._rollback_btn = QPushButton()
        self._rollback_btn.clicked.connect(self._on_rollback_clicked)
        self._delete_btn = QPushButton()
        self._delete_btn.clicked.connect(self._on_delete_clicked)

        # Sub-bars per page
        self._sub_stack.addWidget(self._make_bar([self._file_btn]))
        self._sub_stack.addWidget(self._make_bar([self._file_btn, self._inspect_btn]))
        self._sub_stack.addWidget(self._make_bar([self._analyze_btn, self._generate_btn, self._execute_btn]))
        self._sub_stack.addWidget(self._make_bar([self._refresh_hist_btn, self._compare_btn, self._rollback_btn, self._delete_btn]))
        self._sub_stack.addWidget(self._make_bar([]))

        # Pages
        self._dash_summary = QPlainTextEdit()
        self._dash_summary.setReadOnly(True)
        self._page_stack.addWidget(self._dash_summary)

        viewer_page = QWidget()
        v_layout = QHBoxLayout(viewer_page)
        v_layout.setContentsMargins(0, 0, 0, 0)
        v_split = QSplitter(Qt.Orientation.Horizontal)
        self._preview = CadPreviewWidget()
        self._viewer_summary = QPlainTextEdit()
        self._viewer_summary.setReadOnly(True)
        v_split.addWidget(self._preview)
        v_split.addWidget(self._viewer_summary)
        v_split.setSizes([480, 380])
        v_layout.addWidget(v_split)
        self._page_stack.addWidget(viewer_page)

        ai_page = QWidget()
        ai_layout = QVBoxLayout(ai_page)
        ai_layout.setContentsMargins(0, 0, 0, 0)
        self._prompt_label = QLabel()
        self._candidate_combo = QComboBox()
        self._candidate_combo.setEnabled(False)
        self._candidate_combo.addItem("분석 후 후보 선택")
        self._input = QPlainTextEdit()
        self._input.setPlaceholderText(
            "예: 길이 120mm 너비 80mm 두께 10mm 판 만들어줘\n"
            "또는: 오른쪽 상단 브라켓 구멍을 X축 방향으로 15mm 이동해줘"
        )
        ai_layout.addWidget(self._prompt_label)
        ai_layout.addWidget(self._candidate_combo)
        ai_layout.addWidget(self._input, 1)
        self._page_stack.addWidget(ai_page)

        hist_page = QWidget()
        h_layout = QVBoxLayout(hist_page)
        h_layout.setContentsMargins(0, 0, 0, 0)
        self._history_combo = QComboBox()
        self._history_combo.setEnabled(False)
        self._history_combo.addItem("이력 선택")
        self._history_combo.currentIndexChanged.connect(self._on_history_selected)
        self._history_detail = QPlainTextEdit()
        self._history_detail.setReadOnly(True)
        self._history_detail.setPlaceholderText("선택한 이력의 상세 내용이 여기에 표시됩니다.")
        h_layout.addWidget(self._history_combo)
        h_layout.addWidget(self._history_detail, 1)
        self._page_stack.addWidget(hist_page)

        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._page_stack.addWidget(self._log)

        # Bottom status row
        bot = QHBoxLayout()
        self._status = QLabel()
        self._file_label = QLabel()
        self._file_label.setObjectName("mutedLabel")
        bot.addWidget(self._status, 1)
        bot.addWidget(self._file_label)
        outer.addLayout(bot)

        self.setCentralWidget(root)

    def _make_bar(self, widgets: list[QWidget]) -> QWidget:
        bar = QWidget()
        row = QHBoxLayout(bar)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        for w in widgets:
            row.addWidget(w)
        row.addStretch(1)
        return bar

    def _install_shortcuts(self) -> None:
        QShortcut(QKeySequence(Qt.Key.Key_F11), self, self._toggle_fullscreen)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, self._exit_fullscreen)

    def _toggle_fullscreen(self) -> None:
        if self._is_fullscreen:
            self.showNormal()
            self._is_fullscreen = False
        else:
            self.showFullScreen()
            self._is_fullscreen = True

    def _exit_fullscreen(self) -> None:
        if self._is_fullscreen:
            self.showNormal()
            self._is_fullscreen = False

    def _switch_page(self, idx: int) -> None:
        self._page_stack.setCurrentIndex(idx)
        # Page 0 shares sub-bar 0, others match 1:1
        self._sub_stack.setCurrentIndex(idx if idx < self._sub_stack.count() else 0)
        for i, btn in self._nav_buttons.items():
            btn.setProperty("navActive", "true" if i == idx else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if idx == 0:
            self._update_dashboard()

    def _update_dashboard(self) -> None:
        fc = find_freecad_cmd() or "(미감지 — FreeCAD 폴더 또는 설치 확인)"
        hist_count = len(list_change_history(Path.cwd()))
        lines = [
            "■ CADView 상태 요약",
            f"  - FreeCADCmd: {fc}",
            f"  - LLM 서버: {LLM_BASE_URL}",
            f"  - 선택된 CAD 파일: {self._selected_path or '(없음)'}",
            f"  - 저장된 변경 이력: {hist_count}건",
            "",
            "■ 사용 안내",
            "  - [CAD 뷰어]: LLM 없이도 CAD 파일의 부품 요약과 등각 와이어프레임을 확인합니다.",
            "  - [AI 생성/수정]: 자연어 입력으로 새 형상을 생성하거나 기존 부품을 수정합니다.",
            "  - [이력/롤백]: 수정 이력 비교 및 이전 상태 복원을 수행합니다.",
        ]
        self._dash_summary.setPlainText("\n".join(lines))

    def _load_ui_settings(self) -> None:
        if not self._settings_path.is_file():
            return
        try:
            data = json.loads(self._settings_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if data.get("language"):
                    self._ui_lang = str(data["language"])
                if data.get("theme") in THEMES:
                    self._ui_theme = str(data["theme"])
        except Exception:
            pass

    def _save_ui_settings(self) -> None:
        try:
            data = {"language": self._ui_lang, "theme": self._ui_theme}
            self._settings_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _on_theme_changed(self, name: str) -> None:
        if name in THEMES:
            self._ui_theme = name
            self._apply_theme(name)
            self._save_ui_settings()

    def _apply_theme(self, name: str) -> None:
        self.setStyleSheet(build_qss(name))
        self._preview.set_theme(name)

    def _on_lang_changed(self) -> None:
        code = self._lang_combo.currentData()
        if code:
            self._ui_lang = str(code)
            self._apply_language()
            self._save_ui_settings()

    def _apply_language(self) -> None:
        self.setWindowTitle(tr(self._ui_lang, "win_title"))
        for idx, key in enumerate(("nav_dash", "nav_viewer", "nav_ai", "nav_history", "nav_logs")):
            self._nav_buttons[idx].setText(tr(self._ui_lang, key))
        self._fs_btn.setText(tr(self._ui_lang, "btn_fullscreen"))
        self._file_btn.setText(tr(self._ui_lang, "btn_select"))
        self._inspect_btn.setText(tr(self._ui_lang, "btn_inspect"))
        self._analyze_btn.setText(tr(self._ui_lang, "btn_analyze"))
        self._generate_btn.setText(tr(self._ui_lang, "btn_generate"))
        self._execute_btn.setText(tr(self._ui_lang, "btn_execute"))
        self._refresh_hist_btn.setText(tr(self._ui_lang, "btn_refresh_hist"))
        self._compare_btn.setText(tr(self._ui_lang, "btn_compare"))
        self._rollback_btn.setText(tr(self._ui_lang, "btn_rollback"))
        self._delete_btn.setText(tr(self._ui_lang, "btn_delete"))
        self._prompt_label.setText(tr(self._ui_lang, "lbl_prompt"))
        self._preview.set_empty_text(tr(self._ui_lang, "lbl_preview_empty"))
        if not self._selected_path:
            self._file_label.setText(tr(self._ui_lang, "file_none"))
        self._status.setText(tr(self._ui_lang, "status_ready"))

    def _refresh_viewer_summary(self) -> None:
        if not self._selected_path:
            self._preview.set_summary(None)
            self._viewer_summary.clear()
            return
        try:
            summary = summarize_cad_file(self._selected_path)
            self._preview.set_summary(summary)
            self._viewer_summary.setPlainText(json.dumps(summary, ensure_ascii=False, indent=2))
        except Exception as exc:
            self._viewer_summary.setPlainText(f"요약 실패: {exc}")

    def _on_select_file_clicked(self) -> None:
        file_filter = (
            "CAD files (*.json *.dxf *.dwg *.sldprt *.sldasm *.slddrw "
            "*.step *.stp *.iges *.igs *.stl *.obj "
            "*.fcstd *.catpart *.catproduct);;All files (*)"
        )
        file_path, _ = QFileDialog.getOpenFileName(
            self, "CAD 파일 선택", str(Path.cwd()), file_filter
        )
        if not file_path:
            return
        self._selected_path = file_path
        self._file_label.setText(f"선택된 파일: {Path(file_path).name}")
        self._log.appendPlainText(f"파일 로드: {file_path}")
        self._refresh_viewer_summary()
        self._update_dashboard()
        self._switch_page(1)

    def _build_plan_for_selected_candidate(
        self,
        summary: dict,
        user_text: str,
    ) -> dict:
        plan = build_change_plan(summary, user_text)
        selected = self._candidate_combo.currentText().strip()
        if selected and selected != "분석 후 후보 선택":
            target_name = selected
        else:
            target_name = plan["best_candidate"].get("part_name")

        self._last_plan = build_freecad_edit_plan(
            summary,
            user_text,
            target_part_name=target_name,
            source_path=self._selected_path,
        )
        return plan

    def _on_analyze_clicked(self) -> None:
        user_text = self._input.toPlainText().strip()
        if not user_text:
            self._status.setText("분석할 요청이 비어 있습니다.")
            return
        if not self._selected_path:
            self._status.setText("먼저 CAD 파일을 선택하세요.")
            return

        try:
            summary = summarize_cad_file(self._selected_path)
            plan = self._build_plan_for_selected_candidate(summary, user_text)
            self._candidate_combo.clear()
            for item in plan.get("candidates", [])[:5]:
                item_name = str(item.get("part_name", "unknown"))
                self._candidate_combo.addItem(item_name)
            if plan.get("best_candidate"):
                best_name = str(
                    plan["best_candidate"].get("part_name", "unknown")
                )
                self._candidate_combo.setCurrentText(best_name)
            self._candidate_combo.setEnabled(True)
        except Exception as exc:  # pragma: no cover
            self._status.setText("분석 실패")
            self._log.appendPlainText(f"오류: {exc}")
            return

        self._status.setText("분석 완료")
        self._log.appendPlainText(f"파일: {Path(self._selected_path).name}")
        self._log.appendPlainText(f"요청: {user_text}")
        target_name = plan["best_candidate"].get("part_name", "unknown")
        self._log.appendPlainText(f"예상 수정 대상: {target_name}")
        self._log.appendPlainText(f"신뢰도: {plan['confidence']}")
        self._log.appendPlainText(
            f"실행 형식: {self._last_plan['operation']} / "
            f"{self._last_plan['reference_frame']} / "
            f"{self._last_plan['translation']}"
        )
        self._log.appendPlainText("후보 목록:")
        for idx, item in enumerate(plan.get("candidates", [])[:5], start=1):
            self._log.appendPlainText(
                f"{idx}. {item.get('part_name')} "
                f"({item.get('part_type')}) score={item.get('score')}"
            )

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

    def _on_execute_clicked(self) -> None:
        if not self._selected_path:
            self._status.setText("먼저 CAD 파일을 선택하세요.")
            return

        user_text = self._input.toPlainText().strip()
        if not user_text:
            self._status.setText("수정 요청이 비어 있습니다.")
            return

        try:
            summary = summarize_cad_file(self._selected_path)
            plan = self._build_plan_for_selected_candidate(summary, user_text)
            target_name = (
                self._candidate_combo.currentText().strip()
                or plan["best_candidate"].get("part_name")
            )
            self._last_plan = build_freecad_edit_plan(
                summary,
                user_text,
                target_part_name=target_name,
                source_path=self._selected_path,
            )
        except Exception as exc:  # pragma: no cover
            self._status.setText("실행 준비 실패")
            self._log.appendPlainText(f"오류: {exc}")
            return

        self._execute_btn.setEnabled(False)
        self._status.setText("수정 실행 중...")
        try:
            output_path = build_edit_model(self._last_plan)
        except (FreeCADBridgeError, Exception) as exc:  # pragma: no cover
            self._status.setText("수정 실행 실패")
            self._log.appendPlainText(f"오류: {exc}")
            self._execute_btn.setEnabled(True)
            return

        self._status.setText("수정 실행 완료")
        self._log.appendPlainText(f"대상: {self._last_plan['target_part']}")
        self._log.appendPlainText(f"수정 결과 저장됨: {output_path}")
        self._execute_btn.setEnabled(True)
        self._refresh_history_combo()

    def _refresh_history_combo(self) -> None:
        history_items = list_change_history(Path.cwd())
        self._history_combo.clear()
        if not history_items:
            self._history_combo.addItem("이력 선택")
            self._history_combo.setEnabled(False)
            self._history_detail.clear()
            return

        self._history_combo.setEnabled(True)
        for item in history_items:
            label = summarize_history_item(item)
            self._history_combo.addItem(label)
            self._history_combo.setItemData(
                self._history_combo.count() - 1,
                item.get("history_path"),
            )
        if self._history_combo.count() > 0:
            self._history_combo.setCurrentIndex(0)

    def _on_history_selected(self) -> None:
        history_items = list_change_history(Path.cwd())
        if not history_items:
            self._history_detail.clear()
            return

        selected_history = self._history_combo.currentData()
        for item in history_items:
            if item.get("history_path") == selected_history:
                self._history_detail.setPlainText(describe_history_detail(item))
                return

        self._history_detail.setPlainText(describe_history_detail(history_items[0]))

    def _on_compare_clicked(self) -> None:
        history_items = list_change_history(Path.cwd())
        if len(history_items) < 2:
            self._status.setText("비교할 이력은 최소 2개 이상이어야 합니다.")
            self._log.appendPlainText("비교할 이력이 부족합니다.")
            return

        selected_history = self._history_combo.currentData()
        current_item, previous_item = get_history_compare_pair(history_items, selected_history)
        comparison = compare_history_entries(current_item, previous_item)
        self._history_detail.setPlainText(
            f"{describe_history_detail(current_item)}\n\n비교 대상:\n{describe_history_detail(previous_item)}\n\n변경 값:\n{comparison}"
        )
        self._status.setText("비교 완료")

    def _on_delete_clicked(self) -> None:
        history_items = list_change_history(Path.cwd())
        if not history_items:
            self._status.setText("삭제할 이력이 없습니다.")
            self._log.appendPlainText("삭제할 이력이 없습니다.")
            return

        selected_history = self._history_combo.currentData()
        target = next((item for item in history_items if item.get("history_path") == selected_history), history_items[0])
        if delete_history_file(target["history_path"]):
            self._status.setText("이력 삭제 완료")
            self._log.appendPlainText(f"삭제됨: {target['history_path']}")
            self._refresh_history_combo()
        else:
            self._status.setText("이력 삭제 실패")
            self._log.appendPlainText(f"삭제 실패: {target['history_path']}")

    def _on_rollback_clicked(self) -> None:
        history_items = list_change_history(Path.cwd())
        if not history_items:
            self._status.setText("되돌릴 이력이 없습니다.")
            self._log.appendPlainText("저장된 변경 이력이 없습니다.")
            return

        selected_history = self._history_combo.currentData()
        if not selected_history:
            selected_history = history_items[0]["history_path"]

        try:
            result = build_rollback_model(selected_history)
            self._status.setText("되돌리기 완료")
            self._log.appendPlainText(f"이력 복원됨: {selected_history}")
            self._log.appendPlainText(f"결과: {result}")
            self._refresh_history_combo()
        except Exception as exc:  # pragma: no cover
            self._status.setText("되돌리기 실패")
            self._log.appendPlainText(f"오류: {exc}")

    def _on_success(self, output_path: str) -> None:
        self._status.setText("완료")
        self._log.appendPlainText(f"생성됨: {output_path}")
        self._generate_btn.setEnabled(True)

    def _on_failure(self, message: str) -> None:
        self._status.setText("실패")
        self._log.appendPlainText(f"오류: {message}")
        self._generate_btn.setEnabled(True)
