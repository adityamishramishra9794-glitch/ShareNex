from __future__ import annotations

import socket
import sys
import threading

import uvicorn
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QLabel, QLineEdit, QMessageBox,
    QPushButton, QVBoxLayout, QWidget
)

from filebridge import server


def local_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 1))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


class FileBridgeWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FileBridge")
        self.setMinimumWidth(520)
        self.folder = ""
        self.server_instance = None
        self.server_thread = None

        layout = QVBoxLayout(self)
        title = QLabel("FileBridge")
        title.setStyleSheet("font-size: 27px; font-weight: 700;")
        layout.addWidget(title)
        layout.addWidget(QLabel("Share a selected folder with a paired device on your trusted LAN."))

        self.folder_label = QLabel("No folder selected")
        self.folder_label.setWordWrap(True)
        layout.addWidget(self.folder_label)

        choose = QPushButton("Choose folder")
        choose.clicked.connect(self.choose_folder)
        layout.addWidget(choose)

        self.start_button = QPushButton("Start sharing")
        self.start_button.clicked.connect(self.start_sharing)
        layout.addWidget(self.start_button)

        layout.addWidget(QLabel("LAN address:"))
        self.url_field = QLineEdit()
        self.url_field.setReadOnly(True)
        layout.addWidget(self.url_field)

        layout.addWidget(QLabel("Single-use pairing code (10-minute expiry):"))
        self.code_field = QLineEdit()
        self.code_field.setReadOnly(True)
        layout.addWidget(self.code_field)

        self.stop_button = QPushButton("Stop sharing and revoke access")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_sharing)
        layout.addWidget(self.stop_button)

        warning = QLabel("Only the selected folder is shared. Use a trusted private network.")
        warning.setWordWrap(True)
        layout.addWidget(warning)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select folder to share")
        if folder:
            self.folder = folder
            self.folder_label.setText(folder)

    def start_sharing(self):
        if not self.folder:
            QMessageBox.information(self, "Select folder", "Choose a folder first.")
            return
        try:
            code = server.configure_share(self.folder)
        except ValueError as error:
            QMessageBox.warning(self, "Folder error", str(error))
            return
        config = uvicorn.Config(server.app, host="0.0.0.0", port=8765, log_level="warning")
        self.server_instance = uvicorn.Server(config)
        self.server_thread = threading.Thread(target=self.server_instance.run, daemon=True)
        self.server_thread.start()
        self.url_field.setText(f"http://{local_ip()}:8765")
        self.code_field.setText(code)
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)

    def stop_sharing(self):
        server.stop_share()
        if self.server_instance is not None:
            self.server_instance.should_exit = True
            self.server_instance = None
        self.url_field.clear()
        self.code_field.clear()
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)

    def closeEvent(self, event):
        self.stop_sharing()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = FileBridgeWindow()
    window.show()
    sys.exit(app.exec())
