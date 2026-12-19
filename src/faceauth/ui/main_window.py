import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtGui import QCloseEvent, QImage
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QApplication,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QWidget,
)

from faceauth.database.connection import connect, database_path
from faceauth.database.crypto import unlock
from faceauth.database.repository import Repository
from faceauth.services.enrollment_service import Enrollment
from faceauth.ui.capture_page import ART, CapturePage
from faceauth.ui.design import STYLE, brand, button, card, icon, label, layout
from faceauth.ui.history_page import HistoryPage, confirm
from faceauth.ui.overview import Dashboard, ProfilesPage
from faceauth.ui.settings_page import SettingsPage
from faceauth.ui.worker import CaptureWorker
from faceauth.utils.config_loader import (
    load_auth,
    load_confidence,
    load_recognition,
    load_settings,
)


class Welcome(QWidget):
    opened = Signal(object)

    def __init__(self, db: sqlite3.Connection):
        super().__init__()
        self.db = db
        self.fresh = not db.execute("SELECT 1 FROM vault").fetchone()
        outer = layout(self, pad=16)
        container = card()
        container.setFixedSize(842, 510)
        outer.addWidget(container, 0, Qt.AlignmentFlag.AlignCenter)
        row = layout(container, row=True, pad=10, gap=0)
        artwork = card("hero")
        artwork.setFixedWidth(370)
        left = layout(artwork, pad=26)
        left.addLayout(brand())
        left.addStretch()
        art = QSvgWidget(str(ART))
        art.setFixedSize(308, 308)
        left.addWidget(art, 0, Qt.AlignmentFlag.AlignCenter)
        left.addStretch()
        left.addWidget(label("ON DEVICE    /    CAMERA OFF", "caption"))
        row.addWidget(artwork)
        form = layout(pad=38, gap=12)
        row.addLayout(form, 1)
        form.addStretch()
        form.addWidget(label("LOCAL WORKSPACE", "accent"))
        form.addWidget(label("Get started" if self.fresh else "Welcome back", "title"))
        form.addWidget(
            label(
                "Choose a separate app passphrase of at least 12 characters. "
                "Keep it safe. There is no recovery option."
                if self.fresh
                else "Enter your FaceAuth passphrase to open your saved profiles.",
                "muted",
                True,
            )
        )
        self.password = QLineEdit()
        self.repeat = QLineEdit()
        for field, text in [
            (self.password, "App passphrase"),
            (self.repeat, "Repeat passphrase"),
        ]:
            field.setEchoMode(QLineEdit.EchoMode.Password)
            field.setPlaceholderText(text)
            field.setAccessibleName(text)
            form.addWidget(field)
        self.repeat.setVisible(self.fresh)
        self.password.returnPressed.connect(self.repeat.setFocus if self.fresh else self.submit)
        self.repeat.returnPressed.connect(self.submit)
        self.error = label("", "error", True)
        self.error.hide()
        form.addWidget(self.error)
        self.enter = button(
            "Create workspace" if self.fresh else "Open workspace", self.submit, "primary"
        )
        self.enter.setMinimumHeight(46)
        form.addWidget(self.enter)
        form.addWidget(
            label(
                "Use a different passphrase from your Windows PIN or password.", "muted", True
            )
        )
        form.addStretch()

    def submit(self) -> None:
        if self.fresh and self.password.text() != self.repeat.text():
            self.error.setText("The passphrases do not match.")
            self.error.show()
            return
        try:
            settings = load_auth()
            load_settings()
            load_recognition()
            load_confidence()
            cipher = unlock(self.db, self.password.text())
            self.password.clear()
            self.repeat.clear()
            self.opened.emit(Repository(self.db, cipher, settings))
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.error.setText(str(exc))
            self.error.show()


class Workspace(QWidget):
    locked = Signal()
    ended = Signal()

    def __init__(self, path: Path, repo: Repository):
        super().__init__()
        self.path, self.repo = path, repo
        self.worker: CaptureWorker | None = None
        self.pending: Enrollment | None = None
        self.closing = False
        self.canceling = False
        self.verified = False
        self.message = ""
        self.availability = "Not tested"
        root = layout(self, row=True, gap=0)
        self.side = card("sidebar")
        self.side.setFixedWidth(205)
        root.addWidget(self.side)
        nav = layout(self.side, pad=15, gap=7)
        nav.addSpacing(8)
        nav.addLayout(brand())
        nav.addSpacing(32)
        nav.addWidget(label("  WORKSPACE", "caption"))
        nav.addSpacing(4)
        content = layout(pad=22, gap=16)
        root.addLayout(content, 1)
        top = layout(row=True)
        self.title = label("", "title")
        self.camera = label("●   Camera off", "camera")
        top.addWidget(self.title, 1)
        top.addWidget(self.camera)
        content.addLayout(top)
        self.stack = QStackedWidget()
        content.addWidget(self.stack, 1)
        self.verify = CapturePage(False)
        self.enroll = CapturePage(True)
        self.dashboard = Dashboard(repo)
        self.users = ProfilesPage(repo)
        self.history = HistoryPage(repo)
        self.settings = SettingsPage(repo)
        self.settings.saved.connect(self.settings_saved)
        self.links = {}
        pages = {
            "Dashboard": self.dashboard,
            "Authenticate": self.verify,
            "Enrollment": self.enroll,
            "Profiles": self.users,
            "History": self.history,
            "Settings": self.settings,
        }
        self.pages = pages
        for name, page in pages.items():
            self.stack.addWidget(page)
            link = button("  " + name, lambda checked=False, key=name: self.go(key), "nav")
            link.setIcon(icon(name, "#9cc9cd"))
            link.setIconSize(QSize(19, 19))
            link.setMinimumHeight(44)
            link.setCheckable(True)
            nav.addWidget(link)
            self.links[name] = link
        nav.addStretch()
        nav.addWidget(label("  OFFLINE  /  LOCAL", "caption"))
        lock = button("  Lock app", self.locked.emit, "nav")
        lock.setIcon(icon("Lock"))
        nav.addWidget(lock)
        for page in (self.verify, self.enroll):
            page.start.connect(self.start)
            page.cancel.connect(self.cancel)
        self.enroll.save.connect(self.save)
        self.go("Authenticate" if repo.users() else "Enrollment")

    def settings_saved(self) -> None:
        self.availability = "Not tested with current settings"
        self.verified = False

    def go(self, name: str) -> None:
        if self.worker or self.pending:
            return
        if name == "Dashboard" and not self.verified:
            name = "Authenticate"
            self.verify.feedback.setText("Verify your face to open the dashboard.")
        self.title.setText(name)
        self.stack.setCurrentWidget(self.pages[name])
        for key, link in self.links.items():
            link.setChecked(name == key)
        if name == "Dashboard":
            self.dashboard.refresh(self.message, self.availability)
        elif name == "History":
            self.history.refresh()
        elif name == "Profiles":
            self.verified = False
            self.verify.feedback.clear()
            self.users.refresh()
        elif name == "Enrollment":
            self.enroll.consent.setChecked(False)
        elif name == "Authenticate" and not any(row["is_active"] for row in self.repo.users()):
            self.verify.feedback.setText("Enroll or enable a profile first.")

    def start(self) -> None:
        if self.worker or self.pending:
            return
        page = self.stack.currentWidget()
        register = page is self.enroll
        if register:
            name = self.enroll.name.text().strip()
            if not re.fullmatch("[A-Za-z0-9_]{1,24}", name):
                page.feedback.setText("Enter 1–24 letters, digits or underscores.")
                return
            taken = {r["username"].casefold() for r in self.repo.users()}
            if name.casefold() in taken | {"unknown", "checking"}:
                page.feedback.setText("Please choose a different profile name.")
                return
            if not page.consent.isChecked():
                page.feedback.setText("Consent is required before capture.")
                return
        elif not any(row["is_active"] for row in self.repo.users()):
            page.feedback.setText("Enroll or enable a profile first.")
            return
        elif self.repo.cooldown():
            page.feedback.setText(f"Try again in {self.repo.cooldown()} seconds.")
            return
        try:
            total = load_recognition().sample_count
        except (OSError, ValueError) as exc:
            page.feedback.setText(str(exc))
            return
        self.verified = False
        self.side.setEnabled(False)
        page.begin(total)
        self.camera.setText("●   Starting camera")
        self.canceling = False
        self.worker = CaptureWorker(
            self.path,
            self.repo,
            register,
            face_only=not register and self.verify.face_only.isChecked(),
        )
        self.worker.frame.connect(self.frame)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def frame(self, image: QImage, status: str, count: int) -> None:
        if self.worker and not self.worker.isInterruptionRequested():
            self.camera.setText("●   Camera active")
            self.stack.currentWidget().display(image, status, count)

    def cancel(self) -> None:
        if self.worker:
            self.canceling = True
            self.worker.requestInterruption()
            self.stack.currentWidget().stop.setEnabled(False)
            self.camera.setText("●   Stopping camera")
        elif self.pending:
            self.pending = None
            self.enroll.reset("Samples discarded.")
            self.side.setEnabled(True)

    def finished(self) -> None:
        job = self.worker
        self.worker = None
        job.deleteLater()
        self.camera.setText("●   Camera off")
        if self.closing:
            self.ended.emit()
            return
        if job.camera_state:
            self.availability = job.camera_state
        if self.canceling:
            self.side.setEnabled(True)
            self.stack.currentWidget().reset("Scan canceled.")
            return
        if job.pending:
            self.pending = job.pending
            self.enroll.review()
            return
        self.side.setEnabled(True)
        self.stack.currentWidget().reset(job.message)
        if job.success:
            self.message = job.message
            self.verified = True
            self.go("Dashboard")

    def save(self) -> None:
        if not self.pending:
            return
        name = self.enroll.name.text().strip()
        try:
            profiles = self.repo.profiles(include_disabled=True)
            self.pending.commit(name, profiles)
            self.repo.register(name, profiles[name])
            result = f"Enrollment successful. {name} is saved. Choose Authenticate to try it."
            self.enroll.name.clear()
            self.verify.feedback.clear()
        except (ValueError, sqlite3.Error) as exc:
            result = f"Profile not saved. {exc}"
        self.pending = None
        self.enroll.reset(result)
        self.side.setEnabled(True)


class MainWindow(QMainWindow):
    def __init__(self, path: Path, db: sqlite3.Connection):
        super().__init__()
        self.path, self.db = path, db
        self.setWindowTitle("FaceAuth AI")
        self.setWindowIcon(icon("FaceAuth AI"))
        self.setStyleSheet(STYLE)
        self.setMinimumSize(900, 550)
        self.resize(
            QSize(1120, 720).boundedTo(self.screen().availableGeometry().size() - QSize(20, 48))
        )
        self.welcome()

    def install(self, widget: QWidget) -> None:
        widget.setObjectName("base")
        widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setCentralWidget(widget)

    def welcome(self) -> None:
        page = Welcome(self.db)
        page.opened.connect(self.open_workspace)
        self.install(page)

    def open_workspace(self, repo: Repository) -> None:
        page = Workspace(self.path, repo)
        page.locked.connect(self.welcome)
        page.ended.connect(self.close)
        self.install(page)

    def closeEvent(self, event: QCloseEvent) -> None:
        page = self.centralWidget()
        if isinstance(page, Workspace):
            if page.worker:
                event.ignore()
                page.closing = True
                page.cancel()
                return
            if page.pending and not confirm(self, "Discard samples?", "Quit without saving?"):
                event.ignore()
                return
        event.accept()

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and self.isMinimized():
            page = self.centralWidget()
            if isinstance(page, Workspace) and page.worker:
                page.cancel()


def run() -> int:
    # Linux OpenCV wheels may point Qt at their own incompatible platform plugins.
    for variable in ("QT_QPA_PLATFORM_PLUGIN_PATH", "QT_QPA_FONTDIR"):
        if "/cv2/qt/" in os.environ.get(variable, ""):
            del os.environ[variable]
    if os.name == "nt":
        import ctypes

        # Keep verification controls reachable on small virtual displays.
        if ctypes.windll.user32.GetSystemMetrics(0) <= 1024:
            os.environ.setdefault("QT_SCALE_FACTOR", "0.8")
    app = QApplication([])
    app.setStyle("Fusion")
    path = database_path()
    try:
        with closing(connect(path)) as db:
            window = MainWindow(path, db)
            window.show()
            return app.exec()
    except sqlite3.Error as exc:
        QMessageBox.critical(None, "Cannot open FaceAuth", str(exc))
        return 1
