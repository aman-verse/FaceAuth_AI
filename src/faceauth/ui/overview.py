from PySide6.QtWidgets import QWidget

from faceauth.database.repository import Repository
from faceauth.ui.design import button, card, label, layout
from faceauth.ui.history_page import HEADERS, confirm, events, fill, table


class ProfilesPage(QWidget):
    def __init__(self, repo: Repository):
        super().__init__()
        self.repo = repo
        box = layout(self)
        panel = card()
        self.view = table(["Profile", "Enrolled (UTC)", "Status"])
        layout(panel, pad=14).addWidget(self.view)
        box.addWidget(panel, 1)
        row = layout(row=True)
        self.note = label("Select a profile to manage it.", "muted", True)
        row.addWidget(self.note, 1)
        self.toggle = button("Disable", self.change)
        self.delete = button("Delete profile", self.remove, "danger")
        row.addWidget(self.toggle)
        row.addWidget(self.delete)
        box.addLayout(row)
        self.view.itemSelectionChanged.connect(self.select)
        self.rows = []

    def refresh(self) -> None:
        self.rows = self.repo.users()
        fill(
            self.view,
            [
                [u["username"], u["created_at"], "Active" if u["is_active"] else "Disabled"]
                for u in self.rows
            ],
        )
        self.select()
        self.note.setText(
            "Select a profile to manage it."
            if self.rows
            else "Use Enrollment to register your first profile."
        )

    def select(self) -> None:
        selected = self.view.selectionModel().selectedRows()
        self.current = self.rows[selected[0].row()] if selected else None
        self.toggle.setEnabled(self.current is not None)
        self.delete.setEnabled(self.current is not None)
        self.toggle.setText(
            "Enable" if self.current and not self.current["is_active"] else "Disable"
        )

    def change(self) -> None:
        self.repo.set_active(self.current["username"], not self.current["is_active"])
        self.refresh()

    def remove(self) -> None:
        name = self.current["username"]
        if confirm(self, "Delete profile?", f"Delete {name} and all their saved face samples?"):
            self.repo.delete(name)
            self.refresh()


class Dashboard(QWidget):
    def __init__(self, repo: Repository):
        super().__init__()
        self.repo = repo
        box = layout(self, gap=18)
        self.result = label("", "accent")
        box.addWidget(self.result)
        row = layout(row=True)
        self.metrics = []
        for heading in ["Profiles", "Successful scans", "Failed scans"]:
            panel = card()
            column = layout(panel, pad=18, gap=5)
            column.addWidget(label(heading, "muted"))
            number = label("0", "title")
            column.addWidget(number)
            self.metrics.append(number)
            row.addWidget(panel, 1)
        box.addLayout(row)
        panel = card()
        content = layout(panel, pad=14)
        content.addWidget(label("Recent activity", "heading"))
        self.view = table(HEADERS)
        content.addWidget(self.view)
        box.addWidget(panel, 1)
        self.camera = label("", "muted")
        box.addWidget(self.camera)

    def refresh(self, message: str, state: str) -> None:
        rows = events(self.repo)
        passed = sum(r[2] == "Success" for r in rows)
        for widget, value in zip(
            self.metrics, [len(self.repo.users()), passed, len(rows) - passed], strict=True
        ):
            widget.setText(str(value))
        fill(self.view, rows[:5])
        self.result.setText(message)
        self.camera.setText(f"Camera   /   {state}   •   Counts reflect retained history.")
