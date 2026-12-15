"""Review both documents and the report destination before rendering."""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QLineEdit, QVBoxLayout

from .ui_parts import button, label


class CompareDialog(QDialog):
    def __init__(self, parent, before="", after=""):
        super().__init__(parent)
        self.t = parent.t
        self.setLayoutDirection(parent.layoutDirection())
        self.setWindowTitle(self.t("nav_compare"))
        self.resize(575, 455)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(23, 18, 23, 20)
        layout.setSpacing(10)
        layout.addWidget(label(self.t("nav_compare"), "title"))
        intro = label(self.t("comparison_intro"), "hint")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.fields = []
        for i, (name, initial) in enumerate(
            (("original_file", before), ("fixed_file", after), ("comparison_folder", ""))
        ):
            layout.addWidget(label(self.t(name), "section"))
            row = QHBoxLayout()
            field = QLineEdit(str(initial))
            field.setAccessibleName(self.t(name))
            field.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            field.setPlaceholderText(
                "DOCX / DOCM / PDF" if i < 2 else self.t("choose_compare_output")
            )
            field.setClearButtonEnabled(True)
            self.fields.append(field)
            row.addWidget(field, 1)
            row.addWidget(
                button(
                    self.t("choose_one"), lambda checked=False, n=i: self.browse(n), "", "folder"
                )
            )
            layout.addLayout(row)
        self.note = label("", "subtitle")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        layout.addStretch()
        actions = QHBoxLayout()
        actions.addWidget(button(self.t("cancel"), self.reject, "text"))
        actions.addStretch()
        self.start = button(self.t("compare_start"), self.accept, "primary", "compare")
        actions.addWidget(self.start)
        layout.addLayout(actions)
        for field in self.fields:
            field.textChanged.connect(self.validate)
        self.validate()

    def browse(self, i):
        if i == 2:
            path = QFileDialog.getExistingDirectory(self, self.t("choose_compare_output"))
        else:
            title = self.t("choose_pdf_before" if i == 0 else "choose_pdf_after")
            path, _ = QFileDialog.getOpenFileName(
                self, title, "", "Word / PDF (*.docx *.docm *.pdf)"
            )
        if path:
            self.fields[i].setText(path)

    def validate(self):
        names = [field.text().strip() for field in self.fields]
        a, b, folder = [Path(name) for name in names]
        self.paths = a, b, folder
        identical = bool(names[0] and names[1] and a == b)
        self.note.setText(self.t("different_files" if identical else "comparison_note"))
        self.start.setEnabled(
            bool(
                all(names)
                and not identical
                and all(x.suffix.lower() in {".docx", ".docm", ".pdf"} for x in (a, b))
            )
        )

    def accept(self):
        a, b, folder = self.paths
        for field, path in zip(self.fields, self.paths, strict=True):
            if not (path.is_dir() if field is self.fields[2] else path.is_file()):
                field.setFocus()
                field.selectAll()
                self.note.setText(self.t("invalid_path"))
                return
        if a.resolve() == b.resolve():
            self.note.setText(self.t("different_files"))
            return
        super().accept()
