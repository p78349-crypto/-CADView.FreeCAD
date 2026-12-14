"""Lightweight QPainter isometric wireframe preview for CAD summaries."""
from __future__ import annotations

import math
from typing import Any

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from gui.qt_themes import THEMES


def _iso(x: float, y: float, z: float) -> tuple[float, float]:
    angle = math.radians(30.0)
    sx = (x - y) * math.cos(angle)
    sy = (x + y) * math.sin(angle) - z
    return sx, sy


class CadPreviewWidget(QWidget):
    """Draws bounding boxes and object points in isometric projection."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(280, 260)
        self._boxes: list[tuple[tuple[float, float, float], tuple[float, float, float], str]] = []
        self._segments: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
        self._empty_text = "CAD 파일을 선택하면 미리보기가 표시됩니다."
        self._theme_name = "다크"

    def set_theme(self, name: str) -> None:
        self._theme_name = name
        self.update()

    def set_empty_text(self, text: str) -> None:
        self._empty_text = text
        self.update()

    def set_summary(self, summary: dict[str, Any] | None) -> None:
        self._boxes.clear()
        self._segments.clear()
        if summary:
            for seg in summary.get("preview_segments", []):
                if len(seg) == 2:
                    self._segments.append((tuple(seg[0]), tuple(seg[1])))
            for obj in summary.get("objects", []):
                name = str(obj.get("name", "part"))
                pos = obj.get("position") or [0.0, 0.0, 0.0]
                dims = obj.get("dimensions") or {}
                w = float(dims.get("width", dims.get("length", dims.get("radius", 20.0) * 2)) or 20.0)
                d = float(dims.get("depth", dims.get("height_y", w)) or w)
                h = float(dims.get("height", dims.get("thickness", 15.0)) or 15.0)
                px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
                self._boxes.append(((px, py, pz), (px + w, py + d, pz + h), name))
            if not self._boxes and not self._segments:
                for part in summary.get("parts", []):
                    name = str(part.get("name", "part"))
                    loc = part.get("location") or {}
                    px = float(loc.get("x_mm", 0.0))
                    py = float(loc.get("y_mm", 0.0))
                    pz = float(loc.get("z_mm", 0.0))
                    self._boxes.append(((px, py, pz), (px + 25.0, py + 25.0, pz + 15.0), name))
        self.update()

    def paintEvent(self, _event) -> None:
        c = THEMES.get(self._theme_name, THEMES["다크"])
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(c["input"]))

        pen_border = QPen(QColor(c["border"]), 1)
        painter.setPen(pen_border)
        painter.drawRoundedRect(1, 1, self.width() - 2, self.height() - 2, 8, 8)

        if not self._boxes and not self._segments:
            painter.setPen(QColor(c["muted"]))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self._empty_text)
            return

        projected: list[tuple[float, float]] = []
        seg_2d: list[tuple[tuple[float, float], tuple[float, float]]] = []
        for a, b in self._segments:
            pa, pb = _iso(*a), _iso(*b)
            projected.extend((pa, pb))
            seg_2d.append((pa, pb))

        corners_list: list[tuple[list[tuple[float, float]], str]] = []
        for (x0, y0, z0), (x1, y1, z1), name in self._boxes:
            pts3d = [
                (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
            ]
            pts2d = [_iso(*p) for p in pts3d]
            projected.extend(pts2d)
            corners_list.append((pts2d, name))

        xs = [p[0] for p in projected]
        ys = [p[1] for p in projected]
        span_x = max(1e-3, max(xs) - min(xs))
        span_y = max(1e-3, max(ys) - min(ys))
        scale = min((self.width() - 64) / span_x, (self.height() - 64) / span_y)
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        ox, oy = self.width() / 2, self.height() / 2

        painter.setPen(QPen(QColor(c["accent"]), 1.6))
        for pa, pb in seg_2d:
            painter.drawLine(
                QPointF(ox + (pa[0] - cx) * scale, oy + (pa[1] - cy) * scale),
                QPointF(ox + (pb[0] - cx) * scale, oy + (pb[1] - cy) * scale),
            )

        edges = [
            (0, 1), (1, 2), (2, 3), (3, 0),
            (4, 5), (5, 6), (6, 7), (7, 4),
            (0, 4), (1, 5), (2, 6), (3, 7),
        ]
        for pts2d, name in corners_list:
            screen = [QPointF(ox + (px - cx) * scale, oy + (py - cy) * scale) for px, py in pts2d]
            for a, b in edges:
                painter.drawLine(screen[a], screen[b])
            painter.drawText(screen[4], name)
