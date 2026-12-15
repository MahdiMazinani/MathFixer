"""Shared desktop palette and controls for both display modes."""

from __future__ import annotations


def stylesheet(dark):
    bg, card, tint, edge, ink, muted, blue, hover, focus, drop, mint = (
        (
            "#0E1728",
            "#162237",
            "#1B2F50",
            "#2C3F5A",
            "#F1F6FF",
            "#A6B8D1",
            "#94B8FF",
            "#203657",
            "#365383",
            "#14243E",
            "#173F42",
        )
        if dark
        else (
            "#F5F7FC",
            "#FFFFFF",
            "#EAF0FF",
            "#DDE4EF",
            "#142546",
            "#5D6F8B",
            "#245BD1",
            "#F0F5FF",
            "#DCEAFF",
            "#FBFDFF",
            "#E0F7F1",
        )
    )
    from pathlib import Path

    root = Path(__file__).parent / "resources"
    tick = (root / "tick.svg").as_posix()
    chevron = (root / "chevron.svg").as_posix()
    return f"""
    QWidget {{color:{ink};font-family:"Vazirmatn","Segoe UI","Tahoma";font-size:14px;}}
    QMainWindow, QDialog, QMessageBox, QWidget#canvas {{background:{bg};}}
    QLabel,QCheckBox,QScrollArea,QWidget#clear {{background:transparent;}}
    QFrame#rail {{background:#101E39;}}
    QLabel#ready {{color:{"#5EDBC6" if dark else "#087E70"};font-size:13px;font-weight:600;}}
    QLabel#error {{color:{"#FDA4AF" if dark else "#BB3153"};font-size:13px;font-weight:600;}}
    QLabel#brand {{font-size:23px;font-weight:800;color:#F7FAFF;}}
    QLabel#version {{color:#8FA9CD;font-size:12px;}}
    QLabel#navTitle {{font-weight:550;color:#D2DFF3;font-size:15px;}}
    QPushButton#navActive QLabel#navTitle {{color:white;font-weight:700;}}
    QPushButton#nav,QPushButton#navActive {{border:1px solid transparent; background:transparent;border-radius:10px;padding:0;}}
    QPushButton#nav:hover,QPushButton#nav:focus {{background:#1B3154;border-color:#39618E;}}
    QPushButton#navActive {{background:#295EE2;}}
    QFrame#navLine {{background:#263A5A;}}
    QFrame#line {{background:{edge};}}
    QLabel#title {{font-size:26px;font-weight:800;}}
    QLabel#section,QLabel#tileTitle {{font-size:16px;font-weight:700;}}
    QLabel#hero {{font-size:21px;font-weight:750;}}
    QLabel#subtitle,QLabel#hint {{color:{muted};font-size:13px;}}
    QLabel#hint {{font-size:14px;}}
    QLabel#metricValue {{color:{blue};font-size:21px;font-weight:750;}}
    QLabel#badge {{background:{tint};color:{blue};border-radius:8px;padding:3px 10px;font-weight:600;}}
    QLabel#mint {{background:{mint};border-radius:13px;}}
    QLabel#blue {{background:{tint};border-radius:13px;}}
    QFrame#dropzone {{background:{drop};border:2px dashed {"#456899" if dark else "#B3C9F7"};border-radius:20px;}}
    QFrame#dropzone[drag="true"] {{background:{focus};border-color:#447AF0;}}
    QFrame#card,QFrame#metric,QPushButton#shortcut {{background:{card};border:1px solid {edge};border-radius:14px;}}
    QPushButton#shortcut {{padding:0;}}
    QPushButton#shortcut:hover,QPushButton#shortcut:focus {{background:{hover};border-color:#7B9EF2;}}
    QPushButton {{background:{card};border:1px solid {edge};border-radius:8px;padding:6px 13px;font-weight:600;}}
    QPushButton:hover {{background:{hover};border-color:#8EADE4;}}
    QPushButton:pressed {{background:{focus};}}
    QPushButton#primary {{background:#295EE2;border:1px solid #295EE2;color:white;}}
    QPushButton#primary:hover {{background:#1E51CA;}}
    QPushButton#primary:pressed {{background:#133FA8;}}
    QPushButton#text {{background:transparent;border-color:transparent;color:{blue};padding:3px 8px;}}
    QPushButton#text:hover {{background:{tint};}}
    QPushButton#danger {{color:{"#FDA4AF" if dark else "#C03750"};}}
    QPushButton:disabled,QPushButton#primary:disabled,QPushButton#text:disabled {{color:{"#7689A4" if dark else "#8898B2"};background:{bg};border-color:{edge};}}
    QPushButton:focus,QPushButton#text:focus,QPushButton#primary:focus,QComboBox:focus,QLineEdit:focus,QPlainTextEdit:focus {{border:1px solid #6192F8;}}
    QComboBox,QLineEdit,QPlainTextEdit,QSpinBox {{background:{card};border:1px solid {edge};border-radius:8px;padding:6px 10px;selection-background-color:#295EE2;selection-color:white;}}
    QComboBox,QLineEdit,QSpinBox {{min-height:22px;}}
    QComboBox::drop-down {{border:0;width:22px;}}
    QComboBox QAbstractItemView,QMenu {{background:{card};border:1px solid {edge};selection-background-color:{focus};selection-color:{ink};padding:5px;}}
    QMenu::item {{padding:7px 20px;}}
    QMenu::item:selected {{background:{focus};border-radius:5px;}}
    QMenu::item:disabled {{color:{muted};}}
    QCheckBox {{spacing:8px;}}
    QCheckBox::indicator {{width:15px;height:15px;border:1px solid #879EBE;border-radius:4px;background:{card};}}
    QCheckBox::indicator:checked {{background:#295EE2;border-color:#295EE2;image:url("{tick}");}}
    QCheckBox::indicator:hover,QCheckBox::indicator:focus {{border-color:#447AF0;}}
    QComboBox::down-arrow,QPushButton::menu-indicator {{image:url("{chevron}");width:12px;height:12px;}}
    QPushButton::menu-indicator {{subcontrol-position:center right;right:7px;}}
    QPushButton#menu {{padding-right:26px;}}
    QTableWidget {{background:{card};alternate-background-color:{drop};border:1px solid {edge};border-radius:11px;gridline-color:{edge};outline:0;}}
    QTableWidget::item {{padding:5px;border-bottom:1px solid {edge};}}
    QTableWidget::item:selected {{background:{focus};color:{ink};}}
    QHeaderView::section {{background:{tint};color:{muted};font-weight:650;padding:7px;border:0;}}
    QHeaderView {{background:transparent;}}
    QProgressBar {{background:{edge};border:0;border-radius:3px;max-height:6px;}}
    QProgressBar::chunk {{background:#3273F1;border-radius:3px;}}
    QScrollBar:vertical {{width:9px;background:transparent;}}
    QScrollBar::handle:vertical {{background:#8197B3;border-radius:4px;min-height:32px;}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QTabWidget::pane {{background:{card};border:1px solid {edge};border-radius:10px;}}
    QTabBar::tab {{color:{muted};padding:9px 16px;border-bottom:2px solid transparent;}}
    QTabBar::tab:selected {{color:{blue};border-color:#4478EC;font-weight:700;}}
    QToolTip {{color:white;background:#193056;border:1px solid #486287;padding:4px;}}
    """


DARK_STYLE = stylesheet(True)
LIGHT_STYLE = stylesheet(False)
