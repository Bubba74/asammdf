from PySide6 import QtWidgets


class FileActionDialog(QtWidgets.QDialog):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setWindowTitle("File Drop Action")
        self._should_replace = False

        layout = QtWidgets.QVBoxLayout(self)

        label = QtWidgets.QLabel("What would you like to do with the dropped file?")
        layout.addWidget(label)

        # Add buttons directly
        button_layout = QtWidgets.QHBoxLayout()
        layout.addLayout(button_layout)

        self.add_trace_button = QtWidgets.QPushButton("Open in new window")
        self.add_trace_button.clicked.connect(self._on_add_trace)
        button_layout.addWidget(self.add_trace_button)

        self.replace_button = QtWidgets.QPushButton("Replace current trace")
        self.replace_button.clicked.connect(self._on_replace)
        button_layout.addWidget(self.replace_button)

        self.setMinimumWidth(400)

    def _on_add_trace(self):
        self._should_replace = False
        self.accept()

    def _on_replace(self):
        self._should_replace = True
        self.accept()

    def should_replace(self):
        return self._should_replace
