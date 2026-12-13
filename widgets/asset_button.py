from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QAbstractButton, QWidget
from PySide6.QtSvg import QSvgRenderer

from utils.design import ASSETS, TEXT


class AssetButton(QAbstractButton):
    """Clickable local Figma artwork; no font glyph substitutions."""

    def __init__(
        self, asset: str, label: str, size: int | tuple[int, int], parent: QWidget,
        *, circle: str | None = None, artwork_size: tuple[int, int] | None = None,
        background: str | None = None, radius: int = 8,
    ) -> None:
        super().__init__(parent)
        self._circle = circle
        self._background = background
        self._radius = radius
        self._hovered = False
        self._artwork_size = artwork_size
        self.setFixedSize(*(size if isinstance(size, tuple) else (size, size)))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        # Keyboard users can still Tab to the button; a mouse click does not
        # take focus, so no outline is left behind after clicking.
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._keyboard_focus = False
        self.setAccessibleName(label)
        self.setToolTip(label)
        self.set_asset(asset)

    def set_asset(self, asset: str) -> None:
        if getattr(self, "_asset_name", None) == asset:
            return
        path = ASSETS / asset
        renderer = QSvgRenderer(str(path)) if asset.endswith(".svg") else None
        source = None if renderer else QPixmap(str(path))
        if (renderer is not None and not renderer.isValid()) or (source is not None and source.isNull()):
            raise ValueError(f"Missing or invalid icon: {path}")
        self._asset_name = asset
        self._renderer = renderer
        self._source = source
        self._cache: dict[tuple[int, int, float, bool], QPixmap] = {}
        self.update()

    def _artwork_rect(self) -> QRectF:
        if self._artwork_size:
            width, height = self._artwork_size
            return QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)
        return QRectF(self.rect())

    def _artwork(self, size: QSize, hovered: bool) -> QPixmap:
        """Rasterize the artwork at the screen's device pixel ratio so it stays crisp."""
        ratio = self.devicePixelRatioF()
        key = (size.width(), size.height(), ratio, hovered)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        device_size = QSize(max(1, round(size.width() * ratio)), max(1, round(size.height() * ratio)))
        image = QImage(device_size, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        target = QRectF(0, 0, device_size.width(), device_size.height())
        if self._renderer is not None:
            self._renderer.render(painter, target)
        else:
            painter.drawPixmap(target, self._source, QRectF(self._source.rect()))
        painter.end()
        if hovered:
            # Some exported icons include their colored backing circle. Preserve
            # that artwork while applying the same 10% brightness rule on hover.
            for y in range(image.height()):
                for x in range(image.width()):
                    image.setPixelColor(x, y, image.pixelColor(x, y).lighter(110))
        pixmap = QPixmap.fromImage(image)
        pixmap.setDevicePixelRatio(ratio)
        self._cache[key] = pixmap
        return pixmap

    def focusInEvent(self, event) -> None:
        self._keyboard_focus = event.reason() in (
            Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason,
        )
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        self._keyboard_focus = False
        super().focusOutEvent(event)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def set_label(self, label: str) -> None:
        self.setAccessibleName(label)
        self.setToolTip(label)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        backing = self._circle or self._background
        if backing:
            painter.setPen(Qt.PenStyle.NoPen)
            color = QColor(backing)
            painter.setBrush(color.lighter(110) if self._hovered else color)
            if self._circle:
                painter.drawEllipse(QRectF(self.rect()))
            else:
                painter.drawRoundedRect(QRectF(self.rect()), self._radius, self._radius)
        target = self._artwork_rect()
        artwork = self._artwork(target.size().toSize(), self._hovered and not backing)
        painter.drawPixmap(target.topLeft().toPoint(), artwork)
        focus_ring = self.hasFocus() and self._keyboard_focus
        if focus_ring or self.isChecked():
            painter.setPen(QPen(QColor(TEXT), 1, Qt.PenStyle.SolidLine if self.isChecked() else Qt.PenStyle.DotLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            outline = QRectF(self.rect()).adjusted(1, 1, -1, -1)
            if self._background:
                painter.drawRoundedRect(outline, self._radius, self._radius)
            else:
                painter.drawEllipse(outline)
