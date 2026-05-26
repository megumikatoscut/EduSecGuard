import sys
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPixmap
from PyQt5.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


SCUT_COLORS = {
    "primary": "#A61B29",
    "primary_dark": "#7C101D",
    "primary_soft": "#FBEAEC",
    "gold": "#C8A96B",
    "ink": "#1F2430",
    "muted": "#5F6B7A",
    "line": "#E6EAF0",
    "surface": "#FFFFFF",
    "surface_alt": "#F6F8FB",
    "surface_hover": "#F2F5F9",
    "success": "#16876A",
    "warning": "#C57A15",
    "danger": "#D64545",
    "info": "#2C6ECB",
    "brand_grad_start": "#7C101D",
    "brand_grad_end": "#B62334",
}


SCUT_QSS = f"""
QWidget {{
    background: #F4F7FB;
    color: {SCUT_COLORS["ink"]};
    font-family: "Microsoft YaHei UI", "Microsoft YaHei", "Segoe UI", sans-serif;
    font-size: 14px;
}}

QWidget#AppWindow {{
    background: #EEF2F7;
}}

QFrame#LoginHero,
QFrame#TopBanner {{
    border: none;
    border-radius: 28px;
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 1,
        stop: 0 {SCUT_COLORS["brand_grad_start"]},
        stop: 1 {SCUT_COLORS["brand_grad_end"]}
    );
}}

QFrame#SurfaceCard,
QFrame#MetricCard,
QFrame#SectionCard,
QFrame#ToolbarCard,
QFrame#ProfileHighlight {{
    background: {SCUT_COLORS["surface"]};
    border: 1px solid {SCUT_COLORS["line"]};
    border-radius: 22px;
}}

QFrame#MetricCard {{
    min-height: 112px;
}}

QLabel#HeroEyebrow {{
    color: rgba(255, 255, 255, 0.78);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 1px;
    text-transform: uppercase;
    background: transparent;
}}

QLabel#HeroTitle {{
    color: white;
    font-size: 32px;
    font-weight: 700;
    background: transparent;
}}

QLabel#HeroSubtitle {{
    color: rgba(255, 255, 255, 0.86);
    font-size: 14px;
    line-height: 1.6;
    background: transparent;
}}

QLabel#MetaPill {{
    color: white;
    background: rgba(255, 255, 255, 0.14);
    border: 1px solid rgba(255, 255, 255, 0.22);
    border-radius: 16px;
    padding: 8px 14px;
    font-size: 12px;
    font-weight: 600;
}}

QLabel#SectionTitle {{
    color: {SCUT_COLORS["ink"]};
    font-size: 20px;
    font-weight: 700;
    background: transparent;
}}

QLabel#SectionDescription {{
    color: {SCUT_COLORS["muted"]};
    font-size: 13px;
    background: transparent;
}}

QLabel#MetricTitle {{
    color: {SCUT_COLORS["muted"]};
    font-size: 12px;
    font-weight: 600;
    background: transparent;
}}

QLabel#MetricValue {{
    color: {SCUT_COLORS["ink"]};
    font-size: 28px;
    font-weight: 700;
    background: transparent;
}}

QLabel#MetricNote {{
    color: {SCUT_COLORS["muted"]};
    font-size: 12px;
    background: transparent;
}}

QLabel#AccentBar {{
    min-width: 6px;
    max-width: 6px;
    border-radius: 3px;
    background: {SCUT_COLORS["primary"]};
}}

QLabel#SubtleHint {{
    color: {SCUT_COLORS["muted"]};
    font-size: 12px;
    background: transparent;
}}

QGroupBox {{
    background: {SCUT_COLORS["surface"]};
    border: 1px solid {SCUT_COLORS["line"]};
    border-radius: 20px;
    margin-top: 14px;
    padding: 18px 18px 16px 18px;
    font-weight: 700;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 18px;
    padding: 0 8px;
    color: {SCUT_COLORS["ink"]};
    background: {SCUT_COLORS["surface"]};
}}

QTabWidget::pane {{
    border: 1px solid {SCUT_COLORS["line"]};
    border-radius: 22px;
    background: {SCUT_COLORS["surface"]};
    top: -1px;
}}

QTabBar::tab {{
    background: transparent;
    color: {SCUT_COLORS["muted"]};
    border: none;
    padding: 12px 18px;
    margin: 0 6px 0 0;
    border-radius: 14px;
    font-weight: 600;
}}

QTabBar::tab:hover {{
    background: {SCUT_COLORS["surface_hover"]};
}}

QTabBar::tab:selected {{
    background: {SCUT_COLORS["primary_soft"]};
    color: {SCUT_COLORS["primary"]};
}}

QLineEdit,
QComboBox,
QSpinBox,
QDateEdit,
QTextEdit,
QPlainTextEdit {{
    background: white;
    border: 1px solid #D9E0E8;
    border-radius: 14px;
    padding: 10px 14px;
    min-height: 20px;
    selection-background-color: {SCUT_COLORS["primary"]};
}}

QLineEdit:focus,
QComboBox:focus,
QSpinBox:focus,
QDateEdit:focus,
QTextEdit:focus,
QPlainTextEdit:focus {{
    border: 1px solid {SCUT_COLORS["primary"]};
}}

QComboBox::drop-down {{
    width: 28px;
    border: none;
    background: transparent;
}}

QComboBox::down-arrow {{
    image: none;
    width: 0;
    height: 0;
}}

QPushButton {{
    background: {SCUT_COLORS["primary"]};
    color: white;
    border: none;
    border-radius: 14px;
    padding: 10px 18px;
    font-weight: 700;
}}

QPushButton:hover {{
    background: {SCUT_COLORS["primary_dark"]};
}}

QPushButton:pressed {{
    padding-top: 11px;
    padding-bottom: 9px;
}}

QPushButton:disabled {{
    background: #D7DEE8;
    color: #8A94A3;
}}

QPushButton#PrimaryButton {{
    background: {SCUT_COLORS["primary"]};
}}

QPushButton#PrimaryButton:hover {{
    background: {SCUT_COLORS["primary_dark"]};
}}

QPushButton#SecondaryButton {{
    background: #EEF3F8;
    color: {SCUT_COLORS["ink"]};
    border: 1px solid #D6DEE8;
}}

QPushButton#SecondaryButton:hover {{
    background: #E5ECF4;
}}

QPushButton#DangerButton {{
    background: {SCUT_COLORS["danger"]};
}}

QPushButton#DangerButton:hover {{
    background: #BC3131;
}}

QPushButton#SuccessButton {{
    background: {SCUT_COLORS["success"]};
}}

QPushButton#SuccessButton:hover {{
    background: #0D6E56;
}}

QPushButton#WarningButton {{
    background: {SCUT_COLORS["warning"]};
}}

QPushButton#WarningButton:hover {{
    background: #A96711;
}}

QPushButton#GhostButton {{
    background: transparent;
    color: {SCUT_COLORS["primary"]};
    border: 1px solid #E0C6CB;
}}

QPushButton#GhostButton:hover {{
    background: {SCUT_COLORS["primary_soft"]};
}}

QTableWidget {{
    background: white;
    alternate-background-color: #FAFBFD;
    border: 1px solid {SCUT_COLORS["line"]};
    border-radius: 18px;
    gridline-color: transparent;
    padding: 4px;
    selection-background-color: #FBEAEC;
    selection-color: {SCUT_COLORS["primary_dark"]};
}}

QHeaderView::section {{
    background: #F7F9FC;
    color: {SCUT_COLORS["muted"]};
    border: none;
    border-bottom: 1px solid {SCUT_COLORS["line"]};
    padding: 12px 10px;
    font-weight: 700;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 8px 2px 8px 2px;
}}

QScrollBar::handle:vertical {{
    background: #CBD4DF;
    border-radius: 5px;
    min-height: 30px;
}}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical,
QScrollBar:horizontal,
QScrollBar::handle:horizontal,
QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal,
QScrollBar::sub-page:horizontal {{
    background: transparent;
    border: none;
    height: 0;
}}

QCalendarWidget QWidget {{
    alternate-background-color: {SCUT_COLORS["surface_alt"]};
}}

QCalendarWidget QToolButton {{
    color: {SCUT_COLORS["ink"]};
    background: transparent;
    font-weight: 700;
    border-radius: 10px;
    padding: 6px 10px;
}}

QCalendarWidget QToolButton:hover {{
    background: {SCUT_COLORS["surface_hover"]};
}}

QCalendarWidget QAbstractItemView:enabled {{
    background: white;
    selection-background-color: {SCUT_COLORS["primary"]};
    selection-color: white;
}}
"""


def asset_base_dir():
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS).resolve()
    return Path(__file__).resolve().parent


def asset_path(filename):
    return str((asset_base_dir() / filename).resolve())


def apply_shadow(widget, blur_radius=40, x_offset=0, y_offset=10, color=QColor(17, 25, 40, 28)):
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(blur_radius)
    shadow.setOffset(x_offset, y_offset)
    shadow.setColor(color)
    widget.setGraphicsEffect(shadow)
    return shadow


def set_button_variant(button, variant="primary"):
    mapping = {
        "primary": "PrimaryButton",
        "secondary": "SecondaryButton",
        "danger": "DangerButton",
        "success": "SuccessButton",
        "warning": "WarningButton",
        "ghost": "GhostButton",
    }
    button.setObjectName(mapping.get(variant, "PrimaryButton"))
    button.style().unpolish(button)
    button.style().polish(button)


def create_surface_card(object_name="SurfaceCard", padding=24):
    card = QFrame()
    card.setObjectName(object_name)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(padding, padding, padding, padding)
    layout.setSpacing(16)
    apply_shadow(card)
    return card, layout


def create_section_header(title, description=""):
    wrapper = QWidget()
    layout = QVBoxLayout(wrapper)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(4)

    title_label = QLabel(title)
    title_label.setObjectName("SectionTitle")
    layout.addWidget(title_label)

    if description:
        desc_label = QLabel(description)
        desc_label.setObjectName("SectionDescription")
        desc_label.setWordWrap(True)
        layout.addWidget(desc_label)

    return wrapper


def create_metric_card(title, value="--", note="", accent=None):
    card, layout = create_surface_card("MetricCard", padding=20)
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(14)

    accent_bar = QLabel()
    accent_bar.setObjectName("AccentBar")
    if accent:
        accent_bar.setStyleSheet(
            f"QLabel#AccentBar {{ min-width: 6px; max-width: 6px; border-radius: 3px; background: {accent}; }}"
        )
    row.addWidget(accent_bar)

    content = QVBoxLayout()
    content.setContentsMargins(0, 0, 0, 0)
    content.setSpacing(2)

    title_label = QLabel(title)
    title_label.setObjectName("MetricTitle")
    content.addWidget(title_label)

    value_label = QLabel(str(value))
    value_label.setObjectName("MetricValue")
    content.addWidget(value_label)

    note_label = QLabel(note)
    note_label.setObjectName("MetricNote")
    note_label.setWordWrap(True)
    note_label.setVisible(bool(note))
    content.addWidget(note_label)

    row.addLayout(content, 1)
    layout.addLayout(row)
    return card, value_label, note_label


def create_scut_logo_lockup(on_dark=True, compact=False):
    logo_asset = "华南理工大学_白色logo.png" if on_dark else "华南理工大学_logo2.jpg"
    logo = QPixmap(asset_path(logo_asset))

    wrapper = QFrame()
    wrapper.setStyleSheet("background: transparent;")
    layout = QVBoxLayout(wrapper)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8 if compact else 10)

    eyebrow = QLabel("SCUT IDENTITY")
    eyebrow.setStyleSheet(
        "background: transparent; "
        f"color: {'rgba(255,255,255,0.72)' if on_dark else SCUT_COLORS['muted']}; "
        f"font-size: {'10px' if compact else '11px'}; font-weight: 700; letter-spacing: 1px;"
    )
    layout.addWidget(eyebrow, 0, Qt.AlignLeft)

    plaque = QFrame()
    plaque.setStyleSheet(
        "background: rgba(255,255,255,0.12);"
        "border: 1px solid rgba(255,255,255,0.18);"
        "border-radius: 22px;"
        if on_dark
        else f"background: {SCUT_COLORS['surface']}; border: 1px solid {SCUT_COLORS['line']}; border-radius: 22px;"
    )
    plaque_layout = QVBoxLayout(plaque)
    plaque_layout.setContentsMargins(16 if compact else 18, 14, 16 if compact else 18, 14)
    plaque_layout.setSpacing(10)

    accent = QLabel()
    accent.setFixedHeight(4)
    accent.setStyleSheet(f"background: {SCUT_COLORS['gold']}; border-radius: 2px;")
    accent.setFixedWidth(48 if compact else 56)
    plaque_layout.addWidget(accent, 0, Qt.AlignLeft)

    logo_label = QLabel()
    logo_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    logo_label.setStyleSheet("background: transparent;")
    logo_label.setMinimumWidth(250 if compact else 320)
    if not logo.isNull():
        logo_label.setPixmap(
            logo.scaled(
                250 if compact else 340,
                56 if compact else 74,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )
        )
    else:
        logo_label.setText("华南理工大学")
        logo_label.setStyleSheet(
            f"background: transparent; color: {'white' if on_dark else SCUT_COLORS['ink']}; font-size: 22px; font-weight: 700;"
        )
    plaque_layout.addWidget(logo_label, 0, Qt.AlignLeft)
    layout.addWidget(plaque, 0, Qt.AlignLeft)
    return wrapper


def create_banner(title, subtitle, badge_text="", logo_widget=None):
    banner, layout = create_surface_card("TopBanner", padding=28)
    layout.setSpacing(18)

    top_row = QHBoxLayout()
    top_row.setContentsMargins(0, 0, 0, 0)
    top_row.setSpacing(16)

    if logo_widget is not None:
        logo_widget.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        top_row.addWidget(logo_widget, 0, Qt.AlignLeft | Qt.AlignVCenter)

    copy_layout = QVBoxLayout()
    copy_layout.setContentsMargins(0, 0, 0, 0)
    copy_layout.setSpacing(6)

    eyebrow = QLabel("SCUT DIGITAL CAMPUS")
    eyebrow.setObjectName("HeroEyebrow")
    copy_layout.addWidget(eyebrow)

    title_label = QLabel(title)
    title_label.setObjectName("HeroTitle")
    title_label.setWordWrap(True)
    copy_layout.addWidget(title_label)

    subtitle_label = QLabel(subtitle)
    subtitle_label.setObjectName("HeroSubtitle")
    subtitle_label.setWordWrap(True)
    copy_layout.addWidget(subtitle_label)

    top_row.addLayout(copy_layout, 1)

    if badge_text:
        pill = QLabel(badge_text)
        pill.setObjectName("MetaPill")
        top_row.addWidget(pill)

    layout.addLayout(top_row)
    return banner
