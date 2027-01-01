"""Capture the Claude Desktop profile form, list and details with the DevTools choice enabled."""

import shutil
import sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import QItemSelectionModel
from PySide6.QtWidgets import QApplication

from capture_ui import DEMO_CLIENT, capture, save_profile
from profile_switch.services import Availability, ProfileService
from profile_switch.store import Store
from profile_switch.ui import Launcher


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else Path('dist/evidence/ui-devtools')
    output.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    app.setStyle('Fusion')
    fixture = Path('dist') / f'visual-fixture-{uuid4().hex}'
    try:
        store = Store(fixture)
        store.save_setting('theme', 'Dark')
        service = ProfileService(store)
        with (patch.object(service, 'inspect', return_value=Availability(True, 'Client available', DEMO_CLIENT)),
              patch.object(service, 'running_profiles', return_value=set())):
            window = Launcher(store, service=service)
            window.resize(1360, 700)
            window.move(QApplication.primaryScreen().availableGeometry().topLeft())
            window.show()
            window.new_profile()
            editor = window.editor
            editor.product.setCurrentIndex(editor.product.findData('claude'))
            editor.target.setCurrentIndex(editor.target.findData('desktop'))
            editor.name.setText('Claude DevTools')
            editor.devtools.setChecked(True)
            capture(window, output, 'new-claude-desktop-profile-dark.png')
            save_profile(window)
            window.new_profile()
            editor = window.editor
            editor.product.setCurrentIndex(editor.product.findData('claude'))
            editor.target.setCurrentIndex(editor.target.findData('desktop'))
            editor.name.setText('Claude Work')
            save_profile(window)
            window.resize(1360, 700)
            window.table.setColumnWidth(0, 176)
            window.table.setColumnWidth(1, 160)
            window.table.setColumnWidth(2, 266)
            selection = window.table.selectionModel()
            selection.clearSelection()
            for row in range(window.proxy.rowCount()):
                index = window.proxy.index(row, 0)
                if index.data() == 'Claude DevTools':
                    selection.select(index, QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
                    selection.setCurrentIndex(index, QItemSelectionModel.SelectionFlag.NoUpdate)
            window.inspection_finished(window.inspect_generation, Availability(True, 'Client available', DEMO_CLIENT))
            capture(window, output, 'profiles-devtools-dark.png')
            capture(window, output, 'profile-details-devtools-dark.png')
            window.close()
    finally:
        shutil.rmtree(fixture, ignore_errors=True)


if __name__ == '__main__':
    main()
