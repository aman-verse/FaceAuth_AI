import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QAbstractSpinBox, QDoubleSpinBox, QSpinBox, QWidget

from faceauth.database.repository import Repository
from faceauth.ui.design import button, card, label, layout
from faceauth.ui.history_page import confirm
from faceauth.utils.config_loader import (
    DEFAULT_CONFIG,
    load_auth,
    load_confidence,
    load_recognition,
    load_settings,
)


def write_config(path: Path, data: dict) -> None:
    """Validate the entire new file before replacing the last working settings."""
    with NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp = Path(out.name)
    try:
        temp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        for read in (load_auth, load_recognition, load_settings, load_confidence):
            read(temp)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


class SettingsPage(QWidget):
    saved = Signal()

    def __init__(self, repo: Repository, path: Path = DEFAULT_CONFIG):
        super().__init__()
        self.repo, self.path = repo, path
        self.fields = {}
        box = layout(self)
        columns = layout(row=True)
        box.addLayout(columns)
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        for heading, fields in [
            (
                "Camera",
                [
                    ("Device index", "camera", "index", 0),
                    ("Width in pixels", "camera", "width", 1),
                    ("Height in pixels", "camera", "height", 1),
                    ("Frames per second", "camera", "fps", 1),
                ],
            ),
            (
                "Matching & privacy",
                [
                    ("Cosine threshold", "recognition", "similarity_threshold", 0.001),
                    ("Scan timeout (seconds)", "authentication", "timeout_seconds", 1),
                    ("Head turn (seconds)", "liveness", "timeout_seconds", 1),
                    ("Keep history (days)", "privacy", "log_retention_days", 1),
                ],
            ),
        ]:
            panel = card()
            columns.addWidget(panel, 1)
            content = layout(panel, pad=17, gap=7)
            content.addWidget(label(heading, "heading"))
            for title, section, key, low in fields:
                content.addWidget(label(title, "muted"))
                if key == "similarity_threshold":
                    control = QDoubleSpinBox()
                    control.setDecimals(4)
                    control.setRange(low, 1)
                    control.setSingleStep(0.01)
                else:
                    control = QSpinBox()
                    control.setRange(low, 86400 if section != "camera" else 2**31 - 1)
                control.setValue(data[section][key])
                control.setAccessibleName(title)
                control.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.PlusMinus)
                self.fields[section, key] = control
                content.addWidget(control)
        self.message = label(
            "Camera 0 is usually the built-in camera. Lower thresholds may "
            "increase false matches. Raw photos are never saved.",
            "muted",
            True,
        )
        box.addWidget(self.message)
        box.addWidget(button("Save settings", self.save, "primary"))
        box.addStretch()

    def save(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8-sig"))
            for (section, key), control in self.fields.items():
                data[section][key] = control.value()
            if data["privacy"]["log_retention_days"] < self.repo.settings.log_retention_days:
                if not confirm(
                    self, "Shorten retention?", "Older history will be deleted now."
                ):
                    return
            write_config(self.path, data)
            self.repo.settings = load_auth(self.path)
            self.repo.prune()
            self.message.setText("Settings saved. Changes apply to the next scan.")
            self.saved.emit()
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.message.setText(str(exc))
