import csv
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from faceauth.database.repository import Repository
from faceauth.ui.design import MINT, button, card, label, layout

HEADERS = ["Time (UTC)", "Profile", "Result", "Liveness", "Reason"]


def table(headers: list[str]) -> QTableWidget:
    view = QTableWidget(0, len(headers))
    view.setHorizontalHeaderLabels(headers)
    view.verticalHeader().hide()
    view.verticalHeader().setDefaultSectionSize(44)
    view.horizontalHeader().setDefaultAlignment(
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    )
    view.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    view.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
    view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    view.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    view.setShowGrid(False)
    view.setAlternatingRowColors(True)
    return view


def fill(view: QTableWidget, rows: list[list[str]]) -> None:
    view.setRowCount(0)
    view.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            item = QTableWidgetItem(value)
            item.setToolTip(value)
            if c == 2:
                good = value in ("Success", "Active")
                item.setForeground(QColor(MINT if good else "#ffacb8"))
            view.setItem(r, c, item)


def events(repo: Repository, limit: int = -1) -> list[list[str]]:
    return [
        [
            r["timestamp"],
            r["username"] or "—",
            r["authentication_status"].title(),
            r["liveness_status"].replace("_", " ").capitalize(),
            r["failure_reason"] or "—",
        ]
        for r in repo.history(limit)
    ]


def export_csv(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(HEADERS)
        for row in rows:
            writer.writerow(
                ["'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s for s in row]
            )


class HistoryPage(QWidget):
    def __init__(self, repo: Repository):
        super().__init__()
        self.repo = repo
        box = layout(self)
        tools = layout(row=True)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Search profile, date or reason")
        self.filter = QComboBox()
        self.filter.addItems(["All results", "Success", "Failure"])
        tools.addWidget(self.query, 1)
        tools.addWidget(self.filter)
        tools.addWidget(button("Export CSV", self.export))
        tools.addWidget(button("Clear history", self.clear, "danger"))
        box.addLayout(tools)
        panel = card()
        self.view = table(HEADERS)
        layout(panel, pad=12).addWidget(self.view)
        box.addWidget(panel, 1)
        self.note = label("", "muted", True)
        box.addWidget(self.note)
        self.query.textChanged.connect(self.apply)
        self.filter.currentIndexChanged.connect(self.apply)
        self.rows = []

    def refresh(self) -> None:
        self.rows = events(self.repo)
        self.apply()

    def apply(self) -> None:
        query = self.query.text().strip().casefold()
        self.visible_rows = [
            r
            for r in self.rows
            if query in " ".join(r).casefold()
            and (not self.filter.currentIndex() or self.filter.currentText() == r[2])
        ]
        fill(self.view, self.visible_rows)
        self.note.setText(
            f"{len(self.visible_rows)} events shown. CSV exports contain "
            "unencrypted aliases and results."
        )

    def export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Save visible events", "activity.csv", "CSV (*.csv)"
        )
        if path:
            try:
                export_csv(Path(path), self.visible_rows)
                self.note.setText("Export saved.")
            except OSError as exc:
                self.note.setText(str(exc))

    def clear(self) -> None:
        if confirm(
            self, "Clear all history?", "All events, including hidden rows, will be deleted."
        ):
            self.repo.clear_history()
            self.refresh()


def confirm(parent: QWidget, title: str, prompt: str) -> bool:
    buttons = QMessageBox.StandardButton
    return (
        QMessageBox.question(parent, title, prompt, buttons.Yes | buttons.No, buttons.No)
        == buttons.Yes
    )
