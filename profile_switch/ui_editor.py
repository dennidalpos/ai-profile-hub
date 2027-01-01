"""Profile editor form."""

from pathlib import Path


from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame,
    QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout, QWidget)

from .app import ERRORS
from .catalog import SERVICES, TARGETS
from .launch import resolve_executable, resolve_workdir
from .qt_support import (scaled)


from .ui_widgets import NoteLabel, announce, button, label

NOT_SAVED_MESSAGE = "Profile not saved."


class ProfileEditor(QWidget):
    def __init__(self, launcher, profile):
        super().__init__()
        self.launcher, self.profile = launcher, profile
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = self.content = QWidget()
        outer.addWidget(scroll)
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(16)
        layout.addWidget(label("Edit profile" if profile else "New profile", heading=True))
        layout.addWidget(label("Create a new profile to use a different product or client." if profile else
                               "Create one profile for each account you want to use.", muted=True))
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(16)
        self.product = QComboBox()
        self.product.setAccessibleName("Product")
        for key, value in SERVICES.items():
            self.product.addItem(value, key)
        self.target = QComboBox()
        self.target.setAccessibleName("Client")
        self.name = QLineEdit(profile.name if profile else "")
        self.name.setAccessibleName("Profile name")
        self.name.setMaxLength(48)
        self.name.setPlaceholderText("For example, Work or Personal")
        for field in (self.product, self.target, self.name):
            field.setMaximumWidth(scaled(480))
        form.addRow("Product", self.product)
        client = QWidget()
        client_layout = QVBoxLayout(client)
        client_layout.setContentsMargins(0, 0, 0, 0)
        client_layout.setSpacing(6)
        client_layout.addWidget(self.target)
        self.hint = NoteLabel()
        client_layout.addWidget(self.hint)
        client.setMaximumWidth(scaled(480))
        form.addRow("Client", client)
        form.addRow("Name", self.name)
        layout.addLayout(form)
        self.developer = QCheckBox("Developer (third-party inference)")
        self.developer.setAccessibleName("Developer (third-party inference)")
        layout.addWidget(self.developer)
        self.developer_hint = NoteLabel()
        self.developer_hint.setText("For a local proxy or another provider. In this mode Claude Desktop uses one "
                                    "shared instance and one account for the whole OS user. Hub switches the mode when "
                                    "it opens a profile; quit Claude Desktop before changing between the two kinds.")
        layout.addWidget(self.developer_hint)
        self.developer.setAccessibleDescription(self.developer_hint.text())
        self.devtools = QCheckBox("Developer tools (DevTools)")
        self.devtools.setAccessibleName("Developer tools (DevTools)")
        layout.addWidget(self.devtools)
        self.devtools_hint = NoteLabel()
        self.devtools_hint.setText("Turns the developer tools of Claude Desktop on or off for this profile. Hub applies "
                                   "the choice when the profile opens; quit and reopen the app to see the change.")
        layout.addWidget(self.devtools_hint)
        self.devtools.setAccessibleDescription(self.devtools_hint.text())
        self.advanced = QCheckBox("Advanced settings")
        layout.addWidget(self.advanced)
        self.local = QWidget()
        local_form = QFormLayout(self.local)
        local_form.setContentsMargins(0, 0, 0, 0)
        local_form.setHorizontalSpacing(16)
        local_form.setVerticalSpacing(16)
        self.binary = QLineEdit(profile.executable if profile else "")
        self.binary.setAccessibleName("Local executable")
        self.binary.setPlaceholderText("Auto-detect installed client")
        self.workdir = QLineEdit(profile.workdir if profile else "")
        self.workdir.setAccessibleName("Working directory")
        self.workdir.setPlaceholderText("Use your home directory")
        local_form.addRow("Executable", self.path_control(self.binary, False))
        local_form.addRow("Working directory", self.path_control(self.workdir, True))
        layout.addWidget(self.local)
        labels = [group.labelForField(group.itemAt(row, QFormLayout.ItemRole.FieldRole).widget())
                  for group in (form, local_form) for row in range(group.rowCount())]
        for text in labels:
            text.ensurePolished()
        width = max(text.sizeHint().width() for text in labels)
        self.target.ensurePolished()
        caption = form.labelForField(client)
        caption.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        # Level with the box, not with the middle of the box and its hint.
        caption.setContentsMargins(0, (self.target.sizeHint().height() - caption.sizeHint().height()) // 2, 0, 0)
        for text in labels:
            text.setMinimumWidth(width)  # The fields of both groups share one left edge.
        self.error = label("")
        self.error.setProperty("error", True)
        self.error.hide()
        self.invalid_field = None
        layout.addWidget(self.error)
        actions = QHBoxLayout()
        self.save_button = button("Save profile", self.save, True)
        actions.addWidget(self.save_button)
        actions.addWidget(button("Cancel", launcher.show_profiles))
        actions.addStretch()
        layout.addLayout(actions)
        layout.addStretch()
        self.product.currentIndexChanged.connect(self.update_products)
        self.target.currentIndexChanged.connect(self.update_target)
        self.advanced.toggled.connect(self.update_target)
        if profile:
            self.product.setCurrentIndex(self.product.findData(profile.service))
        self.update_products()
        if profile:
            self.target.setCurrentIndex(self.target.findData(profile.mode))
            self.product.setEnabled(False)
            self.target.setEnabled(False)
        self.advanced.setChecked(bool(profile and (profile.executable or profile.workdir)))
        self.developer.setChecked(bool(profile and profile.developer))
        self.devtools.setChecked(bool(profile and profile.devtools))
        self.update_target()
        self.mark_saved()

    def values(self):
        return (self.product.currentData(), self.target.currentData(), self.name.text().strip(),
                self.binary.text().strip(), self.workdir.text().strip(), self.developer.isChecked(),
                self.devtools.isChecked())

    def mark_saved(self):
        self.baseline = self.values()

    def modified(self):
        return self.values() != self.baseline

    def path_control(self, entry, directory):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(entry, 1)
        def browse():
            value = (QFileDialog.getExistingDirectory(self, "Choose working directory") if directory else
                     QFileDialog.getOpenFileName(self, "Choose client executable")[0])
            if value:
                entry.setText(value)
        row.setMaximumWidth(scaled(720))
        browse_button = button("Browse…", browse)
        browse_button.setAccessibleName("Browse for working directory" if directory else "Browse for executable")
        layout.addWidget(browse_button)
        return row

    def update_products(self):
        self.target.blockSignals(True)
        self.target.clear()
        for mode, target in TARGETS[self.product.currentData()].items():
            self.target.addItem(target.display, mode)
        self.target.blockSignals(False)
        self.update_target()

    def update_target(self):
        mode = self.target.currentData()
        if mode is None:
            return
        target = TARGETS[self.product.currentData()][mode]
        developer_target = (self.product.currentData(), mode) == ("claude", "desktop")
        for box in (self.developer, self.devtools):
            if not developer_target and box.isChecked():
                box.blockSignals(True)
                box.setChecked(False)
                box.blockSignals(False)
            box.setVisible(developer_target)
        self.developer_hint.setVisible(developer_target)
        self.devtools_hint.setVisible(developer_target)
        self.advanced.setVisible(target.kind != "web")
        self.local.setVisible(target.kind != "web" and self.advanced.isChecked())
        self.hint.setText("Opens in its own Chrome or Chromium session. Sign in on the website." if target.kind == "web" else
                          "Opens in a terminal with its own settings." if target.kind == "cli" else
                          "Opens the desktop app with its own data folder. Quit other instances before you sign in, then check the account in the app.")
        self.target.setAccessibleDescription(self.hint.text())
        # Qt passes a new note height up one layout per event pass, and a frame drawn in between cuts the note.
        for widget in (self.hint.parentWidget(), self.content):
            widget.layout().activate()

    def save(self):
        if self.launcher.busy:
            return
        if self.invalid_field is not None:
            self.invalid_field.setAccessibleDescription("")
            self.invalid_field = None
        self.error.clear()
        self.error.hide()
        name = self.name.text().strip()
        if not name or not name.isprintable():
            self.show_error("Enter a name between 1 and 48 characters.", self.name)
            return
        service, mode = self.product.currentData(), self.target.currentData()
        local = TARGETS[service][mode].kind != "web"
        binary = self.binary.text().strip() if local else ""
        workdir = self.workdir.text().strip() if local else ""
        def save():
            for field, value, title, resolver in (("binary", binary, "Executable", resolve_executable),
                                                   ("workdir", workdir, "Working directory", resolve_workdir)):
                if value:
                    try:
                        if not Path(value).expanduser().is_absolute():
                            raise ValueError(f"{title}: enter an absolute path.")
                        resolver(value)
                    except ERRORS as error:
                        return None, str(error), field
            try:
                identifier = self.launcher.store.save(service, name, mode, executable=binary, workdir=workdir,
                                                      developer=self.developer.isChecked(),
                                                      devtools=self.devtools.isChecked(), previous=self.profile)
                return identifier, None, None
            except ERRORS as error:
                return None, str(error), None
        def finished(result):
            identifier, error, field = result
            if error:
                if field:
                    self.advanced.setChecked(True)
                self.show_error(error, getattr(self, field) if field else None)
            else:
                self.launcher.saved(identifier)
        self.launcher.mutate("Saving profile…", save, finished)

    def show_error(self, message, field=None):
        self.error.setText(message)
        self.error.show()
        self.invalid_field = field
        if field is not None:
            field.setAccessibleDescription(message)
        if self.launcher.pages.currentWidget() != self:
            self.launcher.report_error(message)
            return
        self.launcher.statusBar().showMessage(NOT_SAVED_MESSAGE)
        # A screen reader reads the description, which is the message, when the field takes the focus.
        spoken = field is not None and not field.hasFocus()
        if field is not None:
            field.setFocus()
        if not spoken:
            announce(self.error, message)
