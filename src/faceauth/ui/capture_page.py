from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QCheckBox,
    QLineEdit,
    QProgressBar,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)

from faceauth.ui.design import button, card, label, layout

ART = Path(__file__).with_name("scan.svg")


class CapturePage(QWidget):
    """Shared live view with separate enrollment and authentication controls."""

    start = Signal()
    cancel = Signal()
    save = Signal()

    def __init__(self, register: bool):
        super().__init__()
        self.register = register
        split = layout(self, row=True, gap=18)
        stage = card()
        left = layout(stage, pad=16)
        self.screen = QStackedWidget()
        self.screen.setMinimumSize(260, 220)
        self.screen.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        idle = card("hero")
        art = QSvgWidget(str(ART))
        art.setMaximumSize(300, 300)
        art.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        layout(idle, pad=12).addWidget(art)
        self.screen.addWidget(idle)
        self.preview = label("", "preview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.screen.addWidget(self.preview)
        left.addWidget(self.screen, 1)
        self.status = label("", "heading", True)
        self.status.setMinimumHeight(52)
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left.addWidget(self.status)
        split.addWidget(stage, 1)
        side = card()
        side.setFixedWidth(304)
        right = layout(side, pad=20, gap=9)
        right.addWidget(label("NEW PROFILE" if register else "FACE CHECK", "caption"))
        if register:
            right.addWidget(label("Profile name", "heading"))
            self.name = QLineEdit()
            self.name.setPlaceholderText("Letters, numbers or _")
            self.name.setMaxLength(24)
            right.addWidget(self.name)
            self.guide = label(
                "Only you should be in view. Slowly vary your head angle.", "muted", True
            )
            right.addWidget(self.guide)
            self.consent = QCheckBox("I consent to face enrollment")
            right.addWidget(self.consent)
            right.addWidget(
                label(
                    "Encrypted face features stay on this device until deletion. "
                    "Names and history are readable locally.",
                    "muted",
                    True,
                )
            )
            self.counter = label("", "accent")
            self.progress = QProgressBar()
            self.progress.setTextVisible(False)
            right.addWidget(self.counter)
            right.addWidget(self.progress)
        else:
            right.addWidget(label("How to verify", "heading"))
            self.face_only = QCheckBox("Face only (demo)")
            right.addWidget(self.face_only)
            self.instructions = label("", "body", True)
            right.addWidget(self.instructions)
            self.face_only.toggled.connect(self.update_instructions)
            self.update_instructions(False)
        right.addStretch()
        self.feedback = label("", "accent", True)
        right.addWidget(self.feedback)
        self.capture = button(
            "Start capture" if register else "Start verification", self.start.emit, "primary"
        )
        self.commit = button("Save profile", self.save.emit, "primary")
        self.stop = button("Cancel", self.cancel.emit)
        for control in (self.capture, self.commit, self.stop):
            right.addWidget(control)
        split.addWidget(side)
        self.reset()

    def update_instructions(self, face_only: bool) -> None:
        self.instructions.setText(
            "Look straight at the camera and hold still in even light.\n\n"
            "No movement check. A photo may pass."
            if face_only
            else "Look straight at the camera in even light. Turn slightly when prompted, "
            "then face forward and hold still.\n\nA replay may still match."
        )

    def reset(self, message: str = "") -> None:
        if not self.register:
            self.face_only.setEnabled(True)
        self.screen.setCurrentIndex(0)
        self.preview.clear()
        self.status.setText("Camera off")
        self.capture.show()
        self.commit.hide()
        self.stop.hide()
        self.stop.setEnabled(True)
        self.stop.setText("Cancel")
        self.feedback.setText(message)
        if self.register:
            self.guide.show()
            self.name.setEnabled(True)
            self.consent.setEnabled(True)
            self.consent.setChecked(False)
            self.progress.setValue(0)
            self.counter.setText("Ready to capture")

    def begin(self, total: int) -> None:
        if not self.register:
            self.face_only.setEnabled(False)
        self.feedback.clear()
        self.status.setText("Starting camera…")
        self.capture.hide()
        self.stop.show()
        if self.register:
            self.name.setEnabled(False)
            self.consent.setEnabled(False)
            self.progress.setRange(0, total)
            self.counter.setText(f"0 of {total} samples")

    def display(self, image: QImage, status: str, count: int) -> None:
        self.screen.setCurrentIndex(1)
        self.preview.setPixmap(
            QPixmap.fromImage(image).scaled(
                self.preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.status.setText(status)
        if self.register:
            self.progress.setValue(count)
            self.counter.setText(f"{count} of {self.progress.maximum()} samples")

    def review(self) -> None:
        self.guide.hide()
        self.preview.clear()
        self.screen.setCurrentIndex(0)
        self.status.setText("Capture complete • Camera off")
        self.progress.setValue(self.progress.maximum())
        self.counter.setText(f"{self.progress.maximum()} samples collected")
        self.feedback.setText("Ready to save. Your profile is still temporary.")
        self.commit.show()
        self.stop.setText("Discard samples")
