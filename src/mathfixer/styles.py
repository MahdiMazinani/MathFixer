from __future__ import annotations

DARK_STYLE = """
QWidget { background: #0b1220; color: #dbe7f4; font-family: "Segoe UI", "Vazirmatn", "Tahoma"; font-size: 10pt; }
QMainWindow { background: #07101d; }
QFrame#card { background: #101c2d; border: 1px solid #21344b; border-radius: 14px; }
QFrame#metric { background: #101c2d; border: 1px solid #21344b; border-radius: 12px; }
QLabel#metricValue { color: #5eead4; font-size: 20pt; font-weight: 750; }
QFrame#dropzone { background: #0d1a2a; border: 2px dashed #3b82f6; border-radius: 16px; }
QFrame#dropzone[drag="true"] { background: #102b46; border-color: #5eead4; }
QLabel#title { font-size: 23pt; font-weight: 700; color: #f8fbff; }
QLabel#subtitle { color: #8fa6bf; font-size: 10.5pt; }
QLabel#section { color: #f8fbff; font-size: 12pt; font-weight: 650; }
QLabel#badge { background: #132b46; color: #7dd3fc; border-radius: 8px; padding: 4px 9px; }
QPushButton { background: #17263a; border: 1px solid #2c415a; border-radius: 9px; padding: 9px 15px; font-weight: 600; }
QPushButton:hover { background: #213753; border-color: #4a6a8e; }
QPushButton#primary { background: #2563eb; border-color: #3b82f6; color: white; }
QPushButton#primary:hover { background: #3478f6; }
QPushButton:disabled { color: #5f7388; background: #101a28; border-color: #1b2939; }
QLineEdit, QComboBox { background: #0c1725; border: 1px solid #29405a; border-radius: 8px; padding: 8px; selection-background-color: #2563eb; }
QComboBox::drop-down { border: 0; width: 24px; }
QTableWidget { background: #0c1725; alternate-background-color: #0f1d2e; border: 1px solid #243850; border-radius: 10px; gridline-color: #1d3045; }
QHeaderView::section { background: #142238; color: #a9bdd1; padding: 8px; border: 0; border-right: 1px solid #263a51; font-weight: 650; }
QProgressBar { background: #0c1725; border: 1px solid #263b52; border-radius: 7px; text-align: center; min-height: 14px; }
QProgressBar::chunk { background: #2dd4bf; border-radius: 6px; }
QCheckBox { spacing: 8px; background: transparent; }
QLabel { background: transparent; }
QPlainTextEdit { border: 1px solid #536781; border-radius: 6px; padding: 6px; }
QTableWidget::item:selected { background: #1d5ca6; color: white; }
QScrollBar:vertical { width: 10px; background: transparent; }
QScrollBar::handle:vertical { background: #67809b; border-radius: 4px; min-height: 36px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QSplitter::handle { background: #1d3045; width: 1px; }
"""

LIGHT_STYLE = """
QWidget { background: #f4f7fb; color: #172033; font-family: "Segoe UI", "Vazirmatn", "Tahoma"; font-size: 10pt; }
QMainWindow { background: #edf2f8; }
QFrame#card { background: #ffffff; border: 1px solid #d6e0eb; border-radius: 14px; }
QFrame#metric { background: #ffffff; border: 1px solid #d6e0eb; border-radius: 12px; }
QLabel#metricValue { color: #1559c1; font-size: 20pt; font-weight: 750; }
QFrame#dropzone { background: #f8fbff; border: 2px dashed #3b82f6; border-radius: 16px; }
QFrame#dropzone[drag="true"] { background: #e6f3ff; border-color: #0f766e; }
QLabel#title { font-size: 23pt; font-weight: 700; color: #10213a; }
QLabel#subtitle { color: #5d7188; font-size: 10.5pt; }
QLabel#section { color: #10213a; font-size: 12pt; font-weight: 650; }
QLabel#badge { background: #e1efff; color: #135f9c; border-radius: 8px; padding: 4px 9px; }
QPushButton { background: #ffffff; border: 1px solid #c9d6e4; border-radius: 9px; padding: 9px 15px; font-weight: 600; }
QPushButton:hover { background: #eaf2fb; border-color: #7e9bb8; }
QPushButton#primary { background: #2563eb; border-color: #1d4ed8; color: white; }
QPushButton#primary:hover { background: #3478f6; }
QPushButton:disabled { color: #9aa9b8; background: #eef2f6; border-color: #dce4ec; }
QLineEdit, QComboBox { background: #ffffff; border: 1px solid #c9d6e4; border-radius: 8px; padding: 8px; selection-background-color: #2563eb; }
QComboBox::drop-down { border: 0; width: 24px; }
QTableWidget { background: #ffffff; alternate-background-color: #f6f9fc; border: 1px solid #d5dfea; border-radius: 10px; gridline-color: #e2e8f0; }
QHeaderView::section { background: #eaf1f8; color: #41566d; padding: 8px; border: 0; border-right: 1px solid #d2dde8; font-weight: 650; }
QProgressBar { background: #e5edf5; border: 1px solid #c9d6e4; border-radius: 7px; text-align: center; min-height: 14px; }
QProgressBar::chunk { background: #0f9f8f; border-radius: 6px; }
QCheckBox { spacing: 8px; background: transparent; }
QLabel { background: transparent; }
QPlainTextEdit { border: 1px solid #536781; border-radius: 6px; padding: 6px; }
QTableWidget::item:selected { background: #1d5ca6; color: white; }
QScrollBar:vertical { width: 10px; background: transparent; }
QScrollBar::handle:vertical { background: #67809b; border-radius: 4px; min-height: 36px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QSplitter::handle { background: #d5dfea; width: 1px; }
"""
