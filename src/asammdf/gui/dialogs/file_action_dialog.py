from PySide6 import QtWidgets


class FileActionDialog(QtWidgets.QDialog):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setWindowTitle("File Drop Action")

        layout = QtWidgets.QVBoxLayout(self)

        label = QtWidgets.QLabel("What would you like to do with the dropped file?")
        layout.addWidget(label)

        self.selection_layout = QtWidgets.QVBoxLayout()
        layout.addLayout(self.selection_layout)

        self.add_trace_radio = QtWidgets.QRadioButton("Add new trace")
        self.add_trace_radio.setChecked(True)
        self.selection_layout.addWidget(self.add_trace_radio)

        self.replace_radio = QtWidgets.QRadioButton("Replace existing measurement file")
        self.selection_layout.addWidget(self.replace_radio)

        # Add OK/Cancel buttons
        button_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

        self.setMinimumWidth(300)

    def should_replace(self):
        return self.replace_radio.isChecked()
