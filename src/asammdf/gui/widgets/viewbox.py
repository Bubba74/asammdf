from functools import partial
import weakref

import numpy as np
import pyqtgraph as pg
import pyqtgraph.functions as fn
from PySide6 import QtCore, QtGui, QtWidgets


class ViewBoxMenu(QtWidgets.QMenu):
    pan = "Pan mode"
    cursor = "Cursor mode"

    def __init__(self, view):
        super().__init__()

        self._settings = QtCore.QSettings()

        self.view = weakref.ref(
            view
        )  ## keep weakref to view to avoid circular reference (don't know why, but this prevents the ViewBox from being collected)
        self.valid = False  ## tells us whether the ui needs to be updated
        self.viewMap = weakref.WeakValueDictionary()  ## weakrefs to all views listed in the link combos

        # mouse mode
        self.mouse_mode_menu = QtWidgets.QMenu("Mouse Mode")
        group = QtGui.QActionGroup(self)

        pan = QtGui.QAction(ViewBoxMenu.pan, self.mouse_mode_menu)
        cursor = QtGui.QAction(ViewBoxMenu.cursor, self.mouse_mode_menu)
        self.mouse_mode_menu.addAction(pan)
        self.mouse_mode_menu.addAction(cursor)
        pan.triggered.connect(partial(self.set_mouse_mode, "pan"))
        cursor.triggered.connect(partial(self.set_mouse_mode, "cursor"))
        pan.setCheckable(True)
        cursor.setCheckable(True)
        pan.setActionGroup(group)
        cursor.setActionGroup(group)
        self.mouseModes = [pan, cursor]
        self.addMenu(self.mouse_mode_menu)

        # X zoom mode
        self.x_zoom_mode_menu = QtWidgets.QMenu("X-axis zoom mode")
        group = QtGui.QActionGroup(self)

        center_on_cursor = QtGui.QAction("Center on cursor", self.x_zoom_mode_menu)
        center_on_cursor.setCheckable(True)
        center_on_cursor.setActionGroup(group)
        self.x_zoom_mode_menu.addAction(center_on_cursor)

        center_on_mouse = QtGui.QAction("Center on mouse position", self.x_zoom_mode_menu)
        center_on_mouse.setCheckable(True)
        center_on_mouse.setActionGroup(group)
        self.x_zoom_mode_menu.addAction(center_on_mouse)

        if self._settings.value("zoom_x_center_on_cursor", True, type=bool):
            center_on_cursor.setChecked(True)
        else:
            center_on_mouse.setChecked(True)
        center_on_cursor.triggered.connect(partial(self.set_x_zoom_mode, True))
        center_on_mouse.triggered.connect(partial(self.set_x_zoom_mode, False))

        self.addMenu(self.x_zoom_mode_menu)

        # Y zoom mode
        self.y_zoom_mode_menu = QtWidgets.QMenu("Y-axis zoom mode")
        group = QtGui.QActionGroup(self)

        center_on_cursor = QtGui.QAction("Center on cursor", self.y_zoom_mode_menu)
        center_on_cursor.setCheckable(True)
        center_on_cursor.setActionGroup(group)
        self.y_zoom_mode_menu.addAction(center_on_cursor)

        center_on_mouse = QtGui.QAction("Center on mouse position", self.y_zoom_mode_menu)
        center_on_mouse.setCheckable(True)
        center_on_mouse.setActionGroup(group)
        self.y_zoom_mode_menu.addAction(center_on_mouse)

        if self._settings.value("zoom_y_center_on_cursor", True, type=bool):
            center_on_cursor.setChecked(True)
        else:
            center_on_mouse.setChecked(True)
        center_on_cursor.triggered.connect(partial(self.set_y_zoom_mode, True))
        center_on_mouse.triggered.connect(partial(self.set_y_zoom_mode, False))

        self.addMenu(self.x_zoom_mode_menu)

        self.addMenu(self.y_zoom_mode_menu)

        self.view().sigStateChanged.connect(self.viewStateChanged)
        self.updateState()

    def viewStateChanged(self):
        self.valid = False
        self.updateState()

    def updateState(self):
        state = self.view().getState(copy=False)
        if state["mouseMode"] == ViewBoxWithCursor.PanMode:
            self.mouseModes[0].setChecked(True)
        elif state["mouseMode"] == ViewBoxWithCursor.CursorMode:
            self.mouseModes[1].setChecked(True)

        self.valid = True

    def popup(self, *args):
        if not self.valid:
            self.updateState()
        QtWidgets.QMenu.popup(self, *args)

    def set_mouse_mode(self, mode):
        self.view().setLeftButtonAction(mode)

    def set_x_zoom_mode(self, on_cursor=True):
        self._settings.setValue("zoom_x_center_on_cursor", on_cursor)

    def set_y_zoom_mode(self, on_cursor=True):
        self._settings.setValue("zoom_y_center_on_cursor", on_cursor)


class ViewBoxWithCursor(pg.ViewBox):
    PanMode = 3
    CursorMode = 2
    RectMode = 1

    sigCursorMoved = QtCore.Signal(object)
    sigZoomChanged = QtCore.Signal(object)
    sigZoomFinished = QtCore.Signal(object)
    hover_at = QtCore.Signal(object)

    X_zoom = QtCore.QKeyCombination(
        QtCore.Qt.KeyboardModifier.ShiftModifier,
        QtCore.Qt.Key.Key_Shift,
    ).toCombined()

    Y_zoom = QtCore.QKeyCombination(
        QtCore.Qt.KeyboardModifier.AltModifier,
        QtCore.Qt.Key.Key_Alt,
    ).toCombined()

    XY_zoom = (
        QtCore.QKeyCombination(
            QtCore.Qt.KeyboardModifier.ShiftModifier | QtCore.Qt.KeyboardModifier.AltModifier,
            QtCore.Qt.Key.Key_Alt,
        ).toCombined(),
        QtCore.QKeyCombination(
            QtCore.Qt.KeyboardModifier.ShiftModifier | QtCore.Qt.KeyboardModifier.AltModifier,
            QtCore.Qt.Key.Key_Shift,
        ).toCombined(),
    )

    def __init__(self, plot, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.setAcceptHoverEvents(True)

        self.menu.setParent(None)
        self.menu.deleteLater()
        self.menu = None
        self.menu = ViewBoxMenu(self)

        self.zoom = None
        self.zoom_start = None
        self.zoom_start_scene_pos = None  # Store scene position for delta calculation
        self._matrixNeedsUpdate = True
        self.updateMatrix()

        self.cursor = None
        self.plot = plot

        self._settings = QtCore.QSettings()

        # Set default mouse mode to cursor for drag-to-zoom functionality
        self.setMouseMode(ViewBoxWithCursor.CursorMode)

    def __repr__(self):
        return "ASAM ViewBox"

    def hoverMoveEvent(self, event):
        self.hover_at.emit(self.mapSceneToView(event.scenePos()))

    def setMouseMode(self, mode):
        """
        Set the mouse interaction mode. *mode* must be either ViewBoxWithCursor.PanMode, ViewBoxWithCursor.CursorMode or ViewBoxWithCursor.RectMode.
        In PanMode, the left mouse button pans the view and the right button scales.
        In RectMode, the left button draws a rectangle which updates the visible region (this mode is more suitable for single-button mice)
        """
        if mode not in [
            ViewBoxWithCursor.PanMode,
            ViewBoxWithCursor.CursorMode,
            ViewBoxWithCursor.RectMode,
        ]:
            raise Exception(
                "Mode must be ViewBoxWithCursor.PanMode, ViewBoxWithCursor.RectMode or ViewBoxWithCursor.CursorMode"
            )
        self.state["mouseMode"] = mode
        self.sigStateChanged.emit(self)

    def setLeftButtonAction(self, mode="rect"):  ## for backward compatibility
        if mode.lower() == "rect":
            self.setMouseMode(ViewBoxWithCursor.RectMode)
        elif mode.lower() == "pan":
            self.setMouseMode(ViewBoxWithCursor.PanMode)
        elif mode.lower() == "cursor":
            self.setMouseMode(ViewBoxWithCursor.CursorMode)
        else:
            raise Exception(
                f'graphicsItems:ViewBox:setLeftButtonAction: unknown mode = {mode} (Options are "pan", "cursor" and "rect")'
            )

    def mouseDragEvent(self, ev, axis=None, ignore_cursor=False):
        ## if axis is specified, event will only affect that axis.
        ev.accept()  ## we accept all buttons

        pos = ev.scenePos()
        dif = pos - ev.lastScenePos()
        dif = dif * -1

        ## Ignore axes if mouse is disabled
        mask = np.array(self.state["mouseEnabled"], dtype=np.float64)
        if axis is not None:
            mask[1 - axis] = 0.0

        if self.state["mouseMode"] == ViewBoxWithCursor.CursorMode and not ignore_cursor:
            if ev.button() == QtCore.Qt.MouseButton.LeftButton:
                self.sigCursorMoved.emit(ev)

                # Determine zoom mode based on drag direction
                if self.zoom_start is not None:
                    # Calculate the drag delta in scene coordinates
                    delta_x = abs(pos.x() - self.zoom_start_scene_pos.x())
                    delta_y = abs(pos.y() - self.zoom_start_scene_pos.y())

                    # Determine zoom mode based on drag direction
                    # Primarily X-axis: Y change < 20 pixels
                    # Primarily Y-axis: X change < 20 pixels
                    # Both axes: significant change in both
                    if delta_y < 20:
                        # X-axis zoom only
                        current_zoom = self.X_zoom
                    elif delta_x < 20:
                        # Y-axis zoom only
                        current_zoom = self.Y_zoom
                    else:
                        # Both axes zoom
                        current_zoom = self.XY_zoom[0]

                    end = self.mapSceneToView(ev.scenePos())
                    self.sigZoomChanged.emit((self.zoom_start, end, current_zoom))

                    if ev.isFinish():
                        self.sigZoomFinished.emit((self.zoom_start, end, current_zoom))
                        self.zoom_start = None
                        self.zoom_start_scene_pos = None
                        self.sigZoomChanged.emit(None)

            else:
                tr = self.childGroup.transform()
                tr = fn.invertQTransform(tr)
                tr = tr.map(dif * mask) - tr.map(pg.Point(0, 0))

                x = tr.x() if mask[0] == 1 else None

                self._resetTarget()
                if x is not None:
                    self.translateBy(x=x, y=0)
                self.sigRangeChangedManually.emit(mask)

        else:
            ## Scale or translate based on mouse button
            if ev.button() in [
                QtCore.Qt.MouseButton.LeftButton,
                QtCore.Qt.MouseButton.MiddleButton,
            ]:
                tr = self.childGroup.transform()
                tr = fn.invertQTransform(tr)
                tr = tr.map(dif * mask) - tr.map(pg.Point(0, 0))

                x = tr.x() if mask[0] == 1 else None
                y = tr.y() if mask[1] == 1 else None

                self._resetTarget()
                if x is not None or y is not None:
                    self.translateBy(x=x, y=y)
                self.sigRangeChangedManually.emit(mask)

            elif ev.button() & QtCore.Qt.MouseButton.RightButton:
                if self.state["aspectLocked"] is not False:
                    mask[0] = 0

                dif = ev.screenPos() - ev.lastScreenPos()
                dif = np.array([dif.x(), dif.y()])
                dif[0] *= -1
                s = ((mask * 0.02) + 1) ** dif

                tr = self.childGroup.transform()
                tr = fn.invertQTransform(tr)

                x = s[0] if mask[0] == 1 else None
                y = s[1] if mask[1] == 1 else None

                center = pg.Point(tr.map(ev.buttonDownPos(QtCore.Qt.MouseButton.RightButton)))
                self._resetTarget()
                self.scaleBy(x=x, y=y, center=center)
                self.sigRangeChangedManually.emit(mask)

    def keyPressEvent(self, ev):
        # Zoom mode is now determined by drag direction, not keyboard modifiers
        ev.ignore()

    def keyReleaseEvent(self, ev):
        # Zoom mode is now determined by drag direction, not keyboard modifiers
        ev.ignore()

    def mousePressEvent(self, ev):
        if self.state["mouseMode"] == ViewBoxWithCursor.CursorMode:
            # Always start zoom mode in cursor mode, direction will be determined during drag
            self.zoom_start = self.mapSceneToView(ev.scenePos())
            self.zoom_start_scene_pos = ev.scenePos()

        ev.ignore()

    def setXRange(self, min, max, padding=None, update=True):
        min = round(min, 12)
        max = round(max, 12)
        return super().setXRange(min, max, padding, update)

    def updateScaleBox(self, p1, p2):
        r = QtCore.QRectF(p1, p2)
        r = self.childGroup.mapRectFromScene(r)
        self.rbScaleBox.setPos(r.topLeft())
        tr = QtGui.QTransform.fromScale(r.width(), r.height())
        self.rbScaleBox.setTransform(tr)
        self.rbScaleBox.show()

    def wheelEvent(self, ev, axis=None):
        if self.state["mouseMode"] == ViewBoxWithCursor.CursorMode:
            mask = [True, False]
        else:
            if axis in (0, 1):
                mask = [False, False]
                mask[axis] = self.state["mouseEnabled"][axis]
            else:
                mask = self.state["mouseEnabled"][:]

        pos = ev.pos()

        s = 1.02 ** (ev.delta() * self.state["wheelScaleFactor"])  # actual scaling factor

        s = [(None if m is False else s) for m in mask]
        if any(np.isnan(v) for v in s if v is not None):
            return

        center = pg.Point(fn.invertQTransform(self.childGroup.transform()).map(pos))

        self._resetTarget()

        if s is not None:
            x, y = s[0], s[1]

        affect = [x is not None, y is not None]
        if not any(affect):
            return

        scale = pg.Point([1.0 if x is None else x, 1.0 if y is None else y])

        if self.state["aspectLocked"] is not False:
            scale[0] = scale[1]

        vr = self.targetRect()
        if center is None:
            center = pg.Point(vr.center())
        else:
            center = pg.Point(center)

        tl = center + (vr.topLeft() - center) * scale
        br = center + (vr.bottomRight() - center) * scale

        x_range = tl.x(), br.x()
        y_range = br.y(), tl.y()

        if (
            self._settings.value("zoom_x_center_on_cursor", True, type=bool)
            and self.cursor is not None
            and self.cursor.isVisible()
        ):
            delta = x_range[1] - x_range[0]

            pos = self.cursor.value()
            x_range = pos - delta / 2, pos + delta / 2

        if self._settings.value("zoom_y_center_on_cursor", True, type=bool):
            y_pos_val, sig_y_top, sig_y_bottom = self.plot.value_at_cursor()
            if isinstance(y_pos_val, (int, float)):
                delta = y_range[1] - y_range[0]
                y_range = y_pos_val - delta / 2, y_pos_val + delta / 2

        if not mask[0]:
            x_range = None

        if not mask[1]:
            y_range = None

        self.setRange(xRange=x_range, yRange=y_range, padding=0)

        ev.accept()
        self.sigRangeChangedManually.emit(mask)
