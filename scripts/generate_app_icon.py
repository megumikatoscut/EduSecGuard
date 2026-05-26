from pathlib import Path

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QFont,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "build_assets"
PNG_PATH = OUT_DIR / "app_icon.png"
ICO_PATH = OUT_DIR / "app_icon.ico"


def draw_icon(size=1024):
    image = QImage(size, size, QImage.Format_ARGB32)
    image.fill(Qt.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)

    outer_rect = QRectF(36, 36, size - 72, size - 72)
    outer_gradient = QLinearGradient(outer_rect.topLeft(), outer_rect.bottomRight())
    outer_gradient.setColorAt(0.0, QColor("#7C101D"))
    outer_gradient.setColorAt(0.55, QColor("#A61B29"))
    outer_gradient.setColorAt(1.0, QColor("#C23A43"))
    painter.setBrush(QBrush(outer_gradient))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(outer_rect, 220, 220)

    painter.setPen(QPen(QColor(255, 255, 255, 45), 6))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(outer_rect.adjusted(10, 10, -10, -10), 200, 200)

    glow_rect = QRectF(120, 120, size - 240, size - 240)
    glow_gradient = QLinearGradient(glow_rect.topLeft(), glow_rect.bottomRight())
    glow_gradient.setColorAt(0.0, QColor(255, 255, 255, 48))
    glow_gradient.setColorAt(1.0, QColor(255, 255, 255, 8))
    painter.setBrush(QBrush(glow_gradient))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(glow_rect, 160, 160)

    orbit_pen = QPen(QColor("#D8BC7A"), 18)
    orbit_pen.setCapStyle(Qt.RoundCap)
    painter.setPen(orbit_pen)
    painter.drawArc(QRectF(210, 180, 610, 610), 28 * 16, 284 * 16)

    painter.setBrush(QColor("#F8E6B5"))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(QRectF(745, 212, 42, 42))

    panel_rect = QRectF(220, 240, 584, 544)
    painter.setBrush(QColor(255, 255, 255, 238))
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(panel_rect, 72, 72)

    painter.setBrush(QColor("#A61B29"))
    painter.drawRoundedRect(QRectF(274, 300, 476, 42), 21, 21)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#F6F8FB"))

    left_page = QPainterPath()
    left_page.moveTo(318, 410)
    left_page.quadTo(400, 360, 498, 390)
    left_page.lineTo(498, 650)
    left_page.quadTo(412, 622, 334, 664)
    left_page.quadTo(308, 678, 292, 656)
    left_page.lineTo(292, 448)
    left_page.quadTo(294, 424, 318, 410)
    painter.drawPath(left_page)

    right_page = QPainterPath()
    right_page.moveTo(706, 410)
    right_page.quadTo(624, 360, 526, 390)
    right_page.lineTo(526, 650)
    right_page.quadTo(612, 622, 690, 664)
    right_page.quadTo(716, 678, 732, 656)
    right_page.lineTo(732, 448)
    right_page.quadTo(730, 424, 706, 410)
    painter.drawPath(right_page)

    painter.setPen(QPen(QColor("#D9E0E8"), 10, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.drawLine(QPointF(512, 388), QPointF(512, 668))
    painter.drawLine(QPointF(344, 482), QPointF(470, 454))
    painter.drawLine(QPointF(344, 548), QPointF(470, 520))
    painter.drawLine(QPointF(554, 454), QPointF(680, 482))
    painter.drawLine(QPointF(554, 520), QPointF(680, 548))

    shield = QPainterPath()
    shield.moveTo(512, 356)
    shield.lineTo(594, 392)
    shield.lineTo(578, 510)
    shield.quadTo(564, 590, 512, 628)
    shield.quadTo(460, 590, 446, 510)
    shield.lineTo(430, 392)
    shield.closeSubpath()
    painter.setBrush(QColor("#A61B29"))
    painter.setPen(QPen(QColor("#F8E6B5"), 10, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.drawPath(shield)

    painter.setPen(QPen(QColor("#F8E6B5"), 16, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.drawLine(QPointF(512, 408), QPointF(512, 522))
    painter.drawLine(QPointF(476, 468), QPointF(548, 468))

    painter.setPen(QColor("#7C101D"))
    painter.setFont(QFont("Segoe UI", 60, QFont.Bold))
    painter.drawText(QRectF(0, 776, size, 92), Qt.AlignCenter, "SCUT")

    painter.setPen(QColor(255, 255, 255, 150))
    painter.setFont(QFont("Segoe UI", 28, QFont.DemiBold))
    painter.drawText(QRectF(0, 850, size, 54), Qt.AlignCenter, "Academic Platform")

    painter.end()
    return image


def main():
    app = QGuiApplication.instance() or QGuiApplication([])
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    image = draw_icon()
    if not image.save(str(PNG_PATH)):
        raise RuntimeError(f"Failed to save PNG icon to {PNG_PATH}")
    if not image.save(str(ICO_PATH)):
        raise RuntimeError(f"Failed to save ICO icon to {ICO_PATH}")
    print(PNG_PATH)
    print(ICO_PATH)
    app.quit()


if __name__ == "__main__":
    main()
