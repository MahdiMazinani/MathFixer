from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QPushButton,
    QSpinBox,
)

from .equation_style import EquationStyle


def choose_style(parent, owner=None):
    t = parent.t
    current = parent.equation_style or EquationStyle()
    d = QDialog(owner or parent)
    d.setLayoutDirection(parent.layoutDirection())
    d.setWindowTitle(t("equation_style"))
    layout = QFormLayout(d)
    layout.setContentsMargins(22, 18, 22, 18)
    layout.setSpacing(12)
    enabled = QCheckBox(t("custom_style"))
    enabled.setChecked(True)
    layout.addRow(enabled)
    font = QComboBox()
    font.setEditable(True)
    font.addItems(["Cambria Math", "STIX Two Math", "Latin Modern Math", "XITS Math", "Asana Math"])
    font.setCurrentText(current.font)
    layout.addRow(t("math_font"), font)
    size = QSpinBox()
    size.setRange(6, 96)
    size.setSuffix(" pt")
    size.setValue(current.points)
    layout.addRow(t("math_size"), size)
    color = QPushButton(current.color)

    def pick():
        selected = QColorDialog.getColor(QColor(color.text()), d)
        if selected.isValid():
            color.setText(selected.name())

    color.clicked.connect(pick)
    layout.addRow(t("math_color"), color)
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    buttons.button(QDialogButtonBox.StandardButton.Ok).setObjectName("primary")
    buttons.button(QDialogButtonBox.StandardButton.Ok).setText(t("done"))
    buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(t("cancel"))
    layout.addRow(buttons)
    buttons.rejected.connect(d.reject)

    def accept():
        try:
            parent.equation_style = (
                EquationStyle(font.currentText().strip(), size.value(), color.text())
                if enabled.isChecked()
                else None
            )
        except ValueError:
            font.setFocus()
            font.lineEdit().selectAll()
            return
        d.accept()

    buttons.accepted.connect(accept)
    for widget in (font, size, color):
        enabled.toggled.connect(widget.setEnabled)
    result = d.exec()
    d.deleteLater()
    return result
