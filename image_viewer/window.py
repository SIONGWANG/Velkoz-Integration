# window.py — 独立图片查看器窗口
"""负责：原图加载（不 resize）、Fit、100%、滚轮缩放（以光标为中心）、右键平移、
图片切换、状态栏、工具栏与快捷键；v1.22.0 起支持单图 / 双图并排（左右独立面板）。
本窗口为独立 QMainWindow，运行在 subprocess 中，不依赖主程序 / 现有 viewer/ 的任何 UI 状态。
"""
import os
import math
import time

from PySide6.QtCore import Qt, QRectF, QRect, QSize, QPointF, QPoint, QEvent
from PySide6.QtGui import (QPixmap, QPainter, QKeySequence, QColor, QBrush, QIcon,
                           QAction, QPen, QTransform, QFontMetrics, QPainterPath,
                           QPolygonF, QFont)
from PySide6.QtWidgets import (
    QMainWindow, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem,
    QGraphicsRectItem, QStatusBar, QLabel, QToolBar, QApplication,
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QMessageBox, QFileDialog, QInputDialog, QComboBox, QSpinBox,
    QWidget, QToolButton, QSizePolicy,
)

from . import protocol
from . import config as viewer_config
from . import branding
from .image_loader import ImageLoader
from .annotation import Annotation, TOOL_ARROW, TOOL_RECT, TOOL_ELLIPSE, TOOL_PEN, TOOL_TEXT, TOOL_SELECT, ALL_TOOLS

RESOLUTION = (".jpg", ".jpeg", ".png", ".bmp", ".webp")

# 标注工具的中文显示名（状态栏/提示用，避免直接显示英文 key）
TOOL_LABELS = {
    "select": "选择",
    "arrow": "箭头",
    "rect": "矩形",
    "ellipse": "椭圆",
    "pen": "画笔",
    "text": "文字",
}

_UNSET = object()


# ── 工具栏图标：全部用 QPainter 现画，避免依赖主题图标（主题图标常常语义不对）──
def _icon_pen(p, color="#e8e8e8", width=2.0, dashed=False):
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    if dashed:
        pen.setDashPattern([2.2, 2.0])
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)


def _icon_head(p, tip, dx, dy, size=5.0):
    """在 tip 处按 (dx, dy) 方向画一个箭头头部。"""
    ang = math.atan2(dy, dx)
    for a in (ang + 2.45, ang - 2.45):
        p.drawLine(tip, QPointF(tip.x() + math.cos(a) * size,
                                tip.y() + math.sin(a) * size))


def _draw_icon(p, kind):
    """在 24×24 的逻辑坐标里绘制图标。"""
    _icon_pen(p)
    if kind == "undo":
        path = QPainterPath(QPointF(19, 18))
        path.cubicTo(20.5, 9, 12, 4.5, 6, 8.5)
        p.drawPath(path)
        _icon_head(p, QPointF(6, 8.5), -6, 3.5, 5.2)
    elif kind == "redo":
        path = QPainterPath(QPointF(5, 18))
        path.cubicTo(3.5, 9, 12, 4.5, 18, 8.5)
        p.drawPath(path)
        _icon_head(p, QPointF(18, 8.5), 6, 3.5, 5.2)
    elif kind == "select":
        p.setBrush(QColor("#e8e8e8"))
        p.drawPolygon(QPolygonF([
            QPointF(6, 4), QPointF(18, 12), QPointF(12.8, 13.2),
            QPointF(15.6, 19.4), QPointF(13.2, 20.6), QPointF(10.4, 14.3),
            QPointF(6, 18),
        ]))
    elif kind == "arrow":
        p.drawLine(QPointF(5, 19), QPointF(17.5, 6.5))
        _icon_head(p, QPointF(17.5, 6.5), 12.5, -12.5, 6.0)
    elif kind == "rect":
        p.drawRoundedRect(QRectF(4, 5.5, 16, 13), 1.5, 1.5)
    elif kind == "ellipse":
        p.drawEllipse(QRectF(4, 5.5, 16, 13))
    elif kind == "pen":
        p.setBrush(QColor("#e8e8e8"))
        p.drawPolygon(QPolygonF([
            QPointF(5, 19), QPointF(6.4, 14.6), QPointF(16.2, 4.8),
            QPointF(19.2, 7.8), QPointF(9.4, 17.6),
        ]))
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(14.8, 6.2), QPointF(17.8, 9.2))
    elif kind == "text":
        # 用笔画 T，避免不同系统字体差异
        p.drawLine(QPointF(5, 5.5), QPointF(19, 5.5))
        p.drawLine(QPointF(12, 5.5), QPointF(12, 19))
    elif kind == "capture":
        p.drawRoundedRect(QRectF(3.5, 7, 17, 12), 2, 2)
        p.drawEllipse(QRectF(8.7, 10.2, 6.6, 6.6))
        p.drawLine(QPointF(7.5, 7), QPointF(9.0, 4.5))
        p.drawLine(QPointF(9.0, 4.5), QPointF(12.0, 4.5))
        p.drawLine(QPointF(12.0, 4.5), QPointF(13.2, 7))
    elif kind == "fit":
        for x, y, sx, sy in ((4, 4, 1, 1), (20, 4, -1, 1), (4, 20, 1, -1), (20, 20, -1, -1)):
            p.drawLine(QPointF(x, y), QPointF(x + 5 * sx, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + 5 * sy))
        p.drawRect(QRectF(9, 9, 6, 6))
    elif kind == "oneone":
        # 用字体画 “1:1”，比细线更清楚
        f = QFont("Segoe UI", 11)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#e8e8e8"))
        p.drawText(QRectF(0, 0, 24, 24), Qt.AlignCenter, "1:1")
    elif kind in ("zoom_in", "zoom_out"):
        p.drawEllipse(QRectF(4, 4, 12, 12))
        p.drawLine(QPointF(15, 15), QPointF(20, 20))
        p.drawLine(QPointF(7.2, 10), QPointF(12.8, 10))
        if kind == "zoom_in":
            p.drawLine(QPointF(10, 7.2), QPointF(10, 12.8))
    elif kind in ("rot_left", "rot_right"):
        rect = QRectF(4.5, 4.5, 15, 15)
        if kind == "rot_left":
            p.drawArc(rect, 40 * 16, 270 * 16)
            _icon_head(p, QPointF(4.8, 12.0), -1.2, -7.0, 5.0)
        else:
            p.drawArc(rect, 140 * 16, -270 * 16)
            _icon_head(p, QPointF(19.2, 12.0), 1.2, -7.0, 5.0)
    elif kind == "mirror":
        _icon_pen(p, "#e8e8e8", 1.6, dashed=True)
        p.drawLine(QPointF(12, 3), QPointF(12, 21))
        _icon_pen(p, "#e8e8e8", 1.8)
        p.setBrush(QColor("#e8e8e8"))
        p.drawPolygon(QPolygonF([QPointF(9.6, 6.5), QPointF(4.5, 12), QPointF(9.6, 17.5)]))
        p.drawPolygon(QPolygonF([QPointF(14.4, 6.5), QPointF(19.5, 12), QPointF(14.4, 17.5)]))
    elif kind == "lock":
        p.drawRoundedRect(QRectF(6, 10.5, 12, 9), 1.6, 1.6)
        p.drawArc(QRectF(8, 4.5, 8, 9), 0, 180 * 16)
        p.setBrush(QColor("#e8e8e8"))
        p.drawEllipse(QRectF(10.6, 13.4, 2.8, 3.6))
    elif kind == "sync":
        p.drawArc(QRectF(4, 4, 16, 16), 30 * 16, 150 * 16)
        _icon_head(p, QPointF(18.9, 8.0), 4.5, -1.2, 5.0)
        p.drawArc(QRectF(4, 4, 16, 16), 210 * 16, 150 * 16)
        _icon_head(p, QPointF(5.1, 16.0), -4.5, 1.2, 5.0)
    elif kind == "dual":
        p.drawRoundedRect(QRectF(3, 5, 8, 14), 1.2, 1.2)
        p.drawRoundedRect(QRectF(13, 5, 8, 14), 1.2, 1.2)
    elif kind == "delete":
        p.drawLine(QPointF(4.5, 7), QPointF(19.5, 7))
        p.drawLine(QPointF(9, 4.2), QPointF(15, 4.2))
        p.drawLine(QPointF(9, 4.2), QPointF(8.6, 7))
        p.drawLine(QPointF(15, 4.2), QPointF(15.4, 7))
        path = QPainterPath(QPointF(6.4, 8.2))
        path.lineTo(7.2, 20)
        path.lineTo(16.8, 20)
        path.lineTo(17.6, 8.2)
        p.drawPath(path)
        p.drawLine(QPointF(10, 11), QPointF(10.4, 17))
        p.drawLine(QPointF(14, 11), QPointF(13.6, 17))
    elif kind == "close":
        p.drawLine(QPointF(6, 6), QPointF(18, 18))
        p.drawLine(QPointF(18, 6), QPointF(6, 18))
    elif kind == "prev":
        p.drawLine(QPointF(16, 4), QPointF(8, 12))
        p.drawLine(QPointF(8, 12), QPointF(16, 20))
    elif kind == "next":
        p.drawLine(QPointF(8, 4), QPointF(16, 12))
        p.drawLine(QPointF(16, 12), QPointF(8, 20))


def _make_icon(kind, color="#e8e8e8"):
    """生成 24×24 逻辑尺寸、4 倍超采样的 QIcon（高分屏不发虚）。"""
    dpr = 4
    pm = QPixmap(24 * dpr, 24 * dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(dpr, dpr)
    p.setPen(QPen(QColor(color), 2.0))
    _draw_icon(p, kind)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return QIcon(pm)


class ViewState:
    """锁定视图状态：以图片宽高归一化的中心点 + 相对 Fit 的缩放倍数。

    u/v ∈ [0,1] 表示视口中心在图片中的相对位置；zoom=1 表示正好适应窗口。
    相同宽高比的图片切换时能精确保持同一区域；宽高比不同时保留相对位置与相对缩放。
    """

    __slots__ = ("u", "v", "zoom", "fit")

    def __init__(self, u=0.5, v=0.5, zoom=1.0, fit=True):
        self.u = float(u)
        self.v = float(v)
        self.zoom = float(zoom)
        self.fit = bool(fit)



def _relative_source(path):
    """返回源图片的显示名（相对路径），用于来源关系记录。"""
    if not path:
        return ""
    # 尽量转为项目相对路径；否则返回文件名
    try:
        from utils import BASE_DIR
        rel = os.path.relpath(path, BASE_DIR)
        if not rel.startswith(".."):
            return rel
    except Exception:
        pass
    return os.path.basename(path)

# 缩放上下限（相对 100%）与每档步进
ZOOM_MIN = 0.05
ZOOM_MAX = 8.0
ZOOM_STEP_IN = 1.25
ZOOM_STEP_OUT = 1 / 1.25

CANVAS_BG = QColor(30, 30, 32)


class ImageCanvas(QGraphicsView):
    """承载原图的画布：缩放、右键平移、状态回调。
    owner 为 ImagePanel（每侧一个），所有状态访问经 panel 路由到活动面板。
    """

    def __init__(self, owner):
        super().__init__()
        self._owner = owner
        self._image_size = (0, 0)
        self._img_path = None
        self._panning = False
        # 自适应模式：为 True 时跟随窗口尺寸重新 Fit（打开/最大化/调整窗口时图像铺满）
        self._fit_mode = True
        # 当前绝对缩放（1.0 == 100%）；旋转/镜像不再依赖 m11 取缩放值
        self._zoom = 1.0
        # 用户旋转（0/90/180/270）与水平镜像；仅影响显示，不修改原图
        self._rotation = 0
        self._flip = False
        # 当前是否已加载全分辨率原图（False 时可能只有预览或仍在加载）
        self._full_loaded = False
        # 最近一次锁定视图状态（用于窗口/分栏尺寸变化后按新视口重新套用）
        self._resize_state = None
        self._resize_guard = False
        # 用户是否手动调整过视图（缩放/1:1/平移/Fit）；用于区分“用户视图”与“套用锁定视图”，
        # 避免宽高比变化导致视图被夹紧后又把夹紧后的结果写回锁定状态。
        self._view_dirty = False

        self.setRenderHints(
            QPainter.Antialiasing | QPainter.SmoothPixmapTransform
        )
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setBackgroundBrush(QBrush(CANVAS_BG))

        self._scene = QGraphicsScene(self)
        self._item = QGraphicsPixmapItem()
        self._scene.addItem(self._item)
        # 截图框选覆盖层（虚线高亮）
        self._sel_item = QGraphicsRectItem()
        pen = QPen(QColor("#8b5cf6"), 2, Qt.DashLine)
        self._sel_item.setPen(pen)
        self._sel_item.setBrush(QBrush(QColor(99, 102, 241, 50)))
        self._sel_item.setZValue(100)
        self._sel_item.setVisible(False)
        self._scene.addItem(self._sel_item)
        self.setScene(self._scene)
        self.setAcceptDrops(False)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)

        # 大图异步加载时的占位提示（不阻塞、不响应鼠标）
        self._loading_label = QLabel("正在加载图片…", self.viewport())
        self._loading_label.setStyleSheet(
            "QLabel{color:#c7c9ff;background:rgba(35,35,42,0.88);"
            "border:1px solid #4f46e5;border-radius:8px;padding:10px 18px;"
            "font-size:14px;font-weight:600;}"
        )
        self._loading_label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._loading_label.hide()

        # 模式状态：view / capture / draw / select
        self._mode = "view"
        self._sel_start = None       # 视图/场景坐标起点
        self._sel_rect = None        # 框选/标注构建结果
        self._capture_dragged = False  # 截图时是否真的拖动过（区分"点击截全图/拖动截选区"）
        # 标注实时预览（场景坐标，用 ImageCanvas 绘制）
        self._draw_preview = None    # (type, points) 进行中的标注
        # 自适应渲染质量，初始为平滑（缩小时）
        self._apply_quality()

    # ── 自适应渲染质量 ──
    def _apply_quality(self):
        """渲染质量策略：
        - 自适应(Fit)模式：始终平滑 —— 铺满时无论放大或缩小，观感更佳（避免放大后发糊/发块）
        - 手动模式：缩小(<100%)平滑；放大到 >=100% 关闭平滑，像素级清晰
        始终使用原图像素，不做永久缩放，仅改变显示插值方式。"""
        z = self._zoom
        smooth = self._fit_mode or (z < 0.98)
        self.setRenderHint(QPainter.SmoothPixmapTransform, smooth)
        self.setRenderHint(QPainter.Antialiasing, True)

    # ── 视图变换（缩放 + 旋转 + 镜像） ──
    def _apply_view_transform(self):
        """把缩放/旋转/镜像组合后一次性套用到视图。

        旋转/镜像作用在“视图”而不是原图上：标注、框选、截图都用
        mapToScene 反算，仍落在原图坐标系，导出的结果不受影响。
        """
        t = QTransform()
        t.rotate(self._rotation)
        t.scale(self._zoom, self._zoom)
        if self._flip:
            # 屏幕坐标系水平镜像（在旋转之后应用，符合“镜像当前画面”的直觉）
            f = QTransform()
            f.scale(-1.0, 1.0)
            t = f * t
        self.setTransform(t)

    def zoom(self):
        return self._zoom

    def rotation(self):
        return self._rotation

    def is_flipped(self):
        return self._flip

    def set_orientation(self, rotation, flip):
        """恢复某张图片保存的旋转/镜像状态（加载图片前调用）。"""
        try:
            self._rotation = int(rotation) % 360
        except Exception:
            self._rotation = 0
        if self._rotation not in (0, 90, 180, 270):
            self._rotation = 0
        self._flip = bool(flip)

    def rotate_left(self):
        self._rotate_view(-90)

    def rotate_right(self):
        self._rotate_view(90)

    def _rotate_view(self, degrees):
        if not self.can_load():
            return
        # 记住当前视图中心，旋转后尽量保持同一观察位置
        center = self.mapToScene(self.viewport().rect().center())
        self._rotation = (self._rotation + int(degrees)) % 360
        if self._fit_mode:
            self._fit_transform()
        else:
            self._apply_view_transform()
            self.centerOn(center)
        self._notify_status()
        self._remember_view()
        self._save_orientation()

    def toggle_mirror(self):
        if not self.can_load():
            return
        center = self.mapToScene(self.viewport().rect().center())
        self._flip = not self._flip
        if self._fit_mode:
            self._fit_transform()
        else:
            self._apply_view_transform()
            self.centerOn(center)
        self._notify_status()
        self._remember_view()
        self._save_orientation()
        try:
            self._owner.statusBar().showMessage(
                "镜像：已开启（再次点击恢复）" if self._flip else "镜像：已关闭", 3000)
        except Exception:
            pass

    def _save_orientation(self):
        try:
            self._owner.remember_orientation(self._rotation, self._flip)
        except Exception:
            pass

    # ── 图片加载 ──
    def load_image(self, path):
        """同步加载（清空/兼容兜底用）。正常切换走 begin_load + 异步加载。"""
        if not path or not os.path.isfile(path):
            return False, f"图片不存在或无法读取：{path}"
        from .image_loader import _open_reader
        reader = _open_reader(path)
        img = reader.read()
        pm = QPixmap.fromImage(img) if img is not None and not img.isNull() else QPixmap()
        if pm.isNull():
            return False, f"无法解码图片：{path}"
        self._img_path = path
        self._set_item_pixmap(pm, (pm.width(), pm.height()), preview=False)
        self.fit_to_window()
        return True, ""

    def clear_image(self):
        """彻底清空画布（无图/占位状态）。"""
        self._item.setPixmap(QPixmap())
        self._item.setTransform(QTransform())
        self._item.setPos(0, 0)
        self._img_path = None
        self._image_size = (0, 0)
        self._full_loaded = False
        self._zoom = 1.0
        self._rotation = 0
        self._flip = False
        self._scene.setSceneRect(QRectF())
        self._loading_label.hide()
        self.resetTransform()
        self._notify_status()

    def begin_load(self, path, size, preview_pm=None, full_pm=None, state=None):
        """开始显示一张图：优先用缓存全图，其次缓存预览，否则显示加载占位。

        `size` 为原图真实尺寸（QImageReader 快速读取），预览图会按该尺寸拉伸到
        场景坐标，因此标注、截图与视图状态始终以原图坐标系为准。
        """
        self._img_path = path
        w, h = (int(size[0]), int(size[1])) if size else (0, 0)
        if full_pm is not None and not full_pm.isNull():
            self._set_item_pixmap(full_pm, (full_pm.width(), full_pm.height()), preview=False)
            self._apply_state_or_fit(state)
            return True
        if preview_pm is not None and not preview_pm.isNull() and w > 0 and h > 0:
            self._set_item_pixmap(preview_pm, (w, h), preview=True)
            self._apply_state_or_fit(state)
            return True
        # 没有缓存：清空旧图，显示占位，避免误把上一张图当成新图
        self._item.setPixmap(QPixmap())
        self._item.setTransform(QTransform())
        self._item.setPos(0, 0)
        self._image_size = (w, h)
        self._full_loaded = False
        self._scene.setSceneRect(QRectF(0, 0, w, h) if w > 0 and h > 0 else QRectF())
        self._apply_state_or_fit(state)
        self._loading_label.show()
        self._position_loading_label()
        return True

    def set_preview_pixmap(self, path, pm):
        """工作线程预览解码完成：无缝替换占位/旧图。"""
        if path != self._img_path or pm is None or pm.isNull() or self._full_loaded:
            return
        w, h = self._image_size
        if w <= 0 or h <= 0:
            w, h = pm.width(), pm.height()
        self._set_item_pixmap(pm, (w, h), preview=True)

    def set_full_pixmap(self, path, pm):
        """工作线程全图解码完成：替换预览，保持当前视图不跳动。"""
        if path != self._img_path or pm is None or pm.isNull():
            return
        new_size = (pm.width(), pm.height())
        old_size = self._image_size
        if old_size == new_size:
            self._set_item_pixmap(pm, new_size, preview=False)
            self._notify_status()
            return
        state = self.capture_view_state()
        self._set_item_pixmap(pm, new_size, preview=False)
        self._apply_state_or_fit(state)

    def _set_item_pixmap(self, pm, size, preview):
        """preview=True 时用 item 变换把预览图拉伸到原图尺寸，场景坐标无需改变。"""
        w, h = int(size[0]), int(size[1])
        self._item.setPixmap(pm)
        if preview and pm.width() > 0 and pm.height() > 0:
            self._item.setTransform(
                QTransform().scale(w / pm.width(), h / pm.height())
            )
        else:
            self._item.setTransform(QTransform())
        self._item.setPos(0, 0)
        self._image_size = (w, h)
        self._full_loaded = not preview
        self._scene.setSceneRect(QRectF(0, 0, w, h) if w > 0 and h > 0 else QRectF())
        self._loading_label.hide()

    def _position_loading_label(self):
        try:
            self._loading_label.adjustSize()
            vp = self.viewport()
            x = max(0, (vp.width() - self._loading_label.width()) // 2)
            y = max(0, (vp.height() - self._loading_label.height()) // 2)
            self._loading_label.move(x, y)
            self._loading_label.raise_()
        except Exception:
            pass

    def original_pixmap(self):
        """返回用于截图裁剪的全分辨率原图（必要时同步解码）。"""
        if self._full_loaded:
            pm = self._item.pixmap()
            if not pm.isNull():
                return pm
        if not self._img_path:
            return QPixmap()
        return self._owner.window._loader.load_synchronous(self._img_path)

    def is_full_resolution(self):
        return bool(self._full_loaded)

    def can_load(self):
        return self._img_path is not None

    def image_size(self):
        return self._image_size

    def fit_scale(self):
        """当前视口下 1:1 适应窗口的缩放倍数（智能补回滚动条占用的空间，保持稳定）。"""
        w, h = self._image_size
        if w <= 0 or h <= 0:
            return 1.0
        # 旋转 90/270 时按交换后的显示宽高计算适应比例
        if self._rotation % 180:
            w, h = h, w
        vw = max(1, self.viewport().width())
        vh = max(1, self.viewport().height())
        # 手动放大出现滚动条时，补回滚动条宽度/高度，得到“无滚动条时”的 Fit 比例。
        # 这样反复采集/套用视图不会因为滚动条出现而逐次漂移。
        vb = self.verticalScrollBar()
        hb = self.horizontalScrollBar()
        if vb is not None and vb.isVisible():
            vw += vb.sizeHint().width()
        if hb is not None and hb.isVisible():
            vh += hb.sizeHint().height()
        return min(vw / float(w), vh / float(h))

    def capture_view_state(self):
        """采集当前视图：归一化中心 + 相对 Fit 的缩放。"""
        w, h = self._image_size
        if not self._img_path or w <= 0 or h <= 0:
            return None
        if self._fit_mode:
            st = ViewState(0.5, 0.5, 1.0, True)
            self._resize_state = st
            return st
        cur = self._zoom
        fs = self.fit_scale()
        if fs <= 0:
            fs = 1.0
        center = self.mapToScene(self.viewport().rect().center())
        u = min(1.0, max(0.0, center.x() / float(w)))
        v = min(1.0, max(0.0, center.y() / float(h)))
        st = ViewState(u, v, cur / fs, False)
        self._resize_state = st
        return st

    def apply_view_state(self, state):
        """套用锁定视图。宽高比不同时保留相对中心与相对 Fit 缩放。"""
        w, h = self._image_size
        if w <= 0 or h <= 0:
            return
        if state is None:
            self.fit_to_window()
            return
        self._resize_state = state
        # 这是程序套用锁定视图，不是用户手动调整
        self._view_dirty = False
        if state.fit:
            self._fit_transform()
        else:
            self._fit_mode = False
            fs = self.fit_scale()
            target = fs * max(0.001, state.zoom)
            target = min(ZOOM_MAX, max(ZOOM_MIN, target))
            self._zoom = target
            self._apply_view_transform()
            self.centerOn(QPointF(state.u * w, state.v * h))
        self._apply_quality()
        self._notify_status()

    def _apply_state_or_fit(self, state):
        if state is None:
            self.fit_to_window()
        else:
            self.apply_view_state(state)

    # ── 缩放 ──
    def _fit_transform(self):
        """按当前旋转方向计算适应窗口的缩放并居中（不写锁定状态）。"""
        w, h = self._image_size
        if w <= 0 or h <= 0:
            return
        self._fit_mode = True
        fs = self.fit_scale()
        self._zoom = min(ZOOM_MAX, max(ZOOM_MIN, fs))
        self._apply_view_transform()
        self.centerOn(QPointF(w / 2.0, h / 2.0))

    def fit_to_window(self):
        if self._image_size[0] <= 0 or self._image_size[1] <= 0:
            return
        self._fit_transform()
        self._notify_status()
        self._remember_view()

    def set_100(self):
        if self.can_load():
            self._fit_mode = False
            self._zoom = 1.0
            self._apply_view_transform()
            self._notify_status()
            self._view_dirty = True
            self._remember_view()

    def zoom_in(self):
        self._apply_zoom(ZOOM_STEP_IN)

    def zoom_out(self):
        self._apply_zoom(ZOOM_STEP_OUT)

    def _apply_zoom(self, factor):
        if not self.can_load():
            return
        current = self._zoom
        target = current * factor
        if target < ZOOM_MIN or target > ZOOM_MAX:
            return
        self._fit_mode = False   # 用户手动缩放后进入手动模式
        self._zoom = target
        self._apply_view_transform()
        self._notify_status()
        self._view_dirty = True
        self._remember_view()

    def mark_user_fit(self):
        """工具栏/快捷键触发 Fit：记录为用户手动调整。"""
        self.fit_to_window()
        self._view_dirty = True
        self._remember_view()

    def _remember_view(self):
        """锁定/同步：把当前视图记到本面板，同步开启时再套用到另一侧。"""
        try:
            win = self._owner.window
            win.remember_view(self._owner)
            win.sync_zoom_from(self._owner)
        except Exception:
            pass

    # 自适应模式下，窗口尺寸变化（打开/最大化/调整大小/切换布局）时重新铺满
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._position_loading_label()
        if self._fit_mode and self.can_load():
            self.fit_to_window()
        elif self._owner.window._lock_view and self._resize_state is not None and self.can_load():
            # 分栏/窗口尺寸变化后，按新视口重新套用锁定视图，避免双图切换后偏移
            if self._resize_guard:
                return
            self._resize_guard = True
            try:
                self.apply_view_state(self._resize_state)
            finally:
                self._resize_guard = False

    def showEvent(self, event):
        super().showEvent(event)
        self._position_loading_label()
        if self._fit_mode and self.can_load():
            self.fit_to_window()

    # ── 事件：滚轮缩放 / 右键平移 / 框选 / 标注 ──
    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if delta > 0:
            self.zoom_in()
        elif delta < 0:
            self.zoom_out()
        event.accept()

    def mousePressEvent(self, event):
        # 点击任意一侧即激活该面板（操作路由到活动面板）
        self._owner.activate()
        if event.button() == Qt.RightButton:
            self._panning = True
            self._last_pos = event.pos()
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        if event.button() == Qt.LeftButton and self._mode in ("capture", "draw", "select"):
            self._on_left_press(event)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._panning:
            delta = event.pos() - self._last_pos
            self._last_pos = event.pos()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - delta.x()
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - delta.y()
            )
            event.accept()
            return
        if event.buttons() & Qt.LeftButton and self._mode in ("capture", "draw"):
            self._on_left_drag(event)
            event.accept()
            return
        if self._mode == "draw":
            # 悬停时更新画笔预览
            self._on_left_drag(event)
            event.accept()
            return
        if self._mode == "select":
            self._on_select_move(event)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.RightButton:
            self._panning = False
            self.setCursor(Qt.OpenHandCursor)
            self._view_dirty = True
            self._remember_view()
            event.accept()
            return
        if event.button() == Qt.LeftButton and self._mode in ("capture", "draw", "select"):
            self._on_left_release(event)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    # ── 模式分发 ──
    def _on_left_press(self, event):
        if self._mode == "capture":
            self._sel_start = self.mapToScene(event.pos())
            self._sel_rect = None
            self._capture_dragged = False
            self._sel_item.setVisible(True)
            self._update_sel_rect(event.pos())
            self.setCursor(Qt.CrossCursor)
            return
        if self._mode == "draw":
            tool = self._owner.current_tool()
            img_pt = self.mapToScene(event.pos())
            if tool == "pen":
                self._draw_preview = ("pen", [img_pt])
            else:
                # arrow/rect/ellipse/text 只需记录起点；text 在 release 输入
                self._draw_preview = (tool, [img_pt])
            self.viewport().update()
            return
        if self._mode == "select":
            self._owner.begin_select(self.mapToScene(event.pos()))
            return

    def _on_left_drag(self, event):
        if self._mode == "capture":
            # 拖动超过阈值即视为"框选区域"，否则视为"点击截全图"
            if self._sel_start is not None:
                cur = self.mapToScene(event.pos())
                if (cur - self._sel_start).manhattanLength() > 4:
                    self._capture_dragged = True
            self._update_sel_rect(event.pos())
            return
        if self._mode == "draw" and self._draw_preview is not None:
            tool, pts = self._draw_preview
            img_pt = self.mapToScene(event.pos())
            if tool == "pen":
                pts.append(img_pt)
            else:
                # 单点锚定：用第二个点作为终点
                if len(pts) >= 1:
                    pts = pts[:1]
                pts.append(img_pt)
                self._draw_preview = (tool, pts)
            self.viewport().update()
            return

    def _on_left_release(self, event):
        if self._mode == "capture":
            was_dragged = self._capture_dragged
            self._sel_start = None
            self._capture_dragged = False
            self.setCursor(Qt.CrossCursor)
            rect = None
            if was_dragged:
                rect = self._current_sel_image_rect()
            else:
                # 点击（未拖动）→ 截取整张图片
                if self._image_size[0] > 0 and self._image_size[1] > 0:
                    rect = QRect(0, 0, self._image_size[0], self._image_size[1])
                else:
                    self._owner.statusBar().showMessage("当前没有可截图的图片。", 5000)
                    return
            self._sel_item.setVisible(False)
            self._sel_item.setRect(QRectF())
            if rect is None or rect.isNull():
                self._owner.statusBar().showMessage("截图框选过小，已取消。", 5000)
                return
            self._owner.on_capture(rect)
            return
        if self._mode == "draw":
            self._finish_draw(event)
            return
        if self._mode == "select":
            self._owner.end_select()
            return

    def _finish_draw(self, event):
        import copy
        tool, pts = self._draw_preview or (None, [])
        self._draw_preview = None
        if not pts:
            return
        # 剔除过小形状（拖拽太短）
        if tool in ("arrow", "rect", "ellipse") and len(pts) >= 2:
            d = (pts[1] - pts[0])
            if abs(d.x()) < 3 and abs(d.y()) < 3:
                self.viewport().update()
                return
        pen_width = self._owner.current_pen_width()
        color = self._owner.current_color()
        font_size = self._owner.current_font_size()
        if tool == "text":
            # 弹出文字输入
            self._owner.add_text_at(pts[0], color, font_size)
            self.viewport().update()
            return
        a = Annotation(type_=tool, points=list(pts), color=color, width=pen_width, font_size=font_size)
        self._owner.add_annotation(a)
        self.viewport().update()

    def _on_select_move(self, event):
        self._owner.move_select_scene(self.mapToScene(event.pos()))

    # ── 截图框选辅助 ──
    def _update_sel_rect(self, view_pos):
        """在场景中绘制当前拖拽框（视图坐标 -> 场景坐标）。"""
        if self._sel_start is None:
            return
        cur = self.mapToScene(view_pos)
        rect = QRectF(self._sel_start, cur).normalized()
        self._sel_item.setRect(rect)

    def _current_sel_image_rect(self):
        """当前框选（场景坐标）换算成原图坐标系 QRect。"""
        if self._sel_item.rect().isNull():
            return None
        from . import capture
        # 直接以场景坐标矩形裁剪即可，场景坐标 == 原图坐标
        r = self._sel_item.rect().normalized()
        return capture.clamp_rect_to_image(r, self._image_size[0], self._image_size[1])

    # ── 模式开关 ──
    def set_mode(self, mode):
        self._mode = mode
        self._draw_preview = None
        self._sel_item.setVisible(False)
        self._sel_item.setRect(QRectF())
        if mode == "capture":
            self.setCursor(Qt.CrossCursor)
        elif mode == "draw":
            self.setCursor(Qt.CrossCursor)
        elif mode == "select":
            self.setCursor(Qt.PointingHandCursor)
        else:
            self.setCursor(Qt.OpenHandCursor)
        self.viewport().update()

    def is_capture_mode(self):
        return self._mode == "capture"

    # ── 标注渲染 ──
    def drawForeground(self, painter, rect):
        """在场景之上绘制标注与进行中的预览（不修改原图）。"""
        owner = self._owner
        # 已提交标注
        anns = owner.get_annotations()
        scale = self._zoom
        if anns:
            from .annotation import draw_annotations
            painter.setRenderHint(QPainter.Antialiasing)
            draw_annotations(painter, anns, scale=scale, in_image_space=True)
        # 进行中的标注预览
        if self._draw_preview:
            tool, pts = self._draw_preview
            if pts:
                from .annotation import Annotation, draw_annotations
                a = Annotation(type_=tool, points=list(pts), color=owner.current_color(),
                               width=owner.current_pen_width(), font_size=owner.current_font_size())
                draw_annotations(painter, [a], scale=scale, in_image_space=True)
        # 选择框高亮（醒目）
        if self._mode == "select":
            sel = owner.get_sel_rect()
            if sel is not None and not sel.isNull():
                # 半透明填充 + 亮绿加粗虚线
                fill = QColor("#22c55e"); fill.setAlpha(40)
                painter.setBrush(QBrush(fill))
                painter.setPen(QPen(QColor("#22c55e"), 3, Qt.DashLine))
                painter.drawRect(sel)
        super().drawForeground(painter, rect)

    def _notify_status(self):
        self._apply_quality()
        self._owner.update_status(self._image_size, self._zoom)

    # ── 键盘：处理撤销/重做/删除/关闭，确保焦点在画布时也能生效 ──
    def keyPressEvent(self, event):
        mods = event.modifiers()
        key = event.key()
        ctrl = bool(mods & Qt.ControlModifier)
        shift = bool(mods & Qt.ShiftModifier)
        if ctrl and key == Qt.Key_Z:
            if shift:
                self._owner.redo()
            else:
                self._owner.undo()
            event.accept()
            return
        if ctrl and key == Qt.Key_Y:
            self._owner.redo()
            event.accept()
            return
        if key == Qt.Key_Delete:
            self._owner.delete_selected()
            event.accept()
            return
        if key == Qt.Key_Escape:
            self._owner.close()
            event.accept()
            return
        super().keyPressEvent(event)


class ImagePanel:
    """单侧面板：拥有自己的画布、当前图片路径、标注/撤销重做/选择状态。
    标注按“图片路径”绑定，左右互换或切换图片都不会串图。"""

    def __init__(self, window, side):
        self.window = window
        self.side = side                      # 0=左, 1=右
        self.canvas = ImageCanvas(self)       # owner = 本 panel
        self.image_path = None
        self.index = 0
        self.annotations = []
        self.undo_stack = []
        self.redo_stack = []
        self.select_rect = None
        self._select_anchor_pt = None
        self.annotations_by_image = {}        # {path: [Annotation...]}
        self.undo_by_image = {}               # {path: [[...]]}
        self.redo_by_image = {}
        self.orientations_by_image = {}       # {path: (rotation, flip)} 显示方向按图保存

        # 头部标签 + 画布 容器（便于并排布局与活动高亮）
        self.header = QLabel("")
        self.header.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.container = QWidget()
        lay = QVBoxLayout(self.container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.header)
        lay.addWidget(self.canvas)
        self.set_active_style(False)

    # ── 与主窗口共享的工具/颜色状态 ──
    def current_tool(self):
        return self.window.current_tool()

    def current_color(self):
        return self.window.current_color()

    def current_pen_width(self):
        return self.window.current_pen_width()

    def current_font_size(self):
        return self.window.current_font_size()

    def activate(self):
        self.window.set_active_panel(self.side)

    def statusBar(self):
        return self.window.statusBar()

    def update_status(self, image_size, zoom):
        self.window.update_status(self, image_size, zoom)

    def close(self):
        self.window.close()

    # ── 标注状态（按图片路径隔离） ──
    def get_annotations(self):
        return self.annotations

    def get_sel_rect(self):
        return self.select_rect

    def add_annotation(self, ann):
        self.undo_stack.append(list(self.annotations))
        self.redo_stack.clear()
        self.annotations.append(ann)
        self.canvas.viewport().update()

    def add_text_at(self, pos, color, font_size):
        text, ok = QInputDialog.getText(self.window, "添加文字标注", "输入文字：")
        if ok and text.strip():
            ann = Annotation(type_=TOOL_TEXT, points=[pos], color=color,
                             width=self.current_pen_width(), font_size=font_size, text=text.strip())
            self.add_annotation(ann)

    def undo(self):
        if not self.undo_stack:
            return
        self.redo_stack.append(list(self.annotations))
        self.annotations = list(self.undo_stack.pop())
        self.canvas.viewport().update()

    def redo(self):
        if not self.redo_stack:
            return
        self.undo_stack.append(list(self.annotations))
        self.annotations = list(self.redo_stack.pop())
        self.canvas.viewport().update()

    def delete_selected(self):
        if self.select_rect is None or self.select_rect.isNull():
            self.window.statusBar().showMessage("请先用「⬚ 选择」框选要删除的标注区域。", 3000)
            return
        from .annotation import annotation_bbox
        keep = []
        removed = 0
        for a in self.annotations:
            bbox = annotation_bbox([a])
            if bbox.isNull() or not self.select_rect.intersects(bbox):
                keep.append(a)
            else:
                removed += 1
        if removed:
            self.undo_stack.append(list(self.annotations))
            self.redo_stack.clear()
            self.annotations = keep
            self.select_rect = None
            self.canvas.viewport().update()
            self.window.statusBar().showMessage(f"已删除 {removed} 条标注。", 3000)
        else:
            self.window.statusBar().showMessage("选中区域内没有标注（先用「⬚ 选择」框选）。", 3000)

    # ── 选择工具 ──
    def begin_select(self, scene_pos):
        if self.window.current_tool() != "select":
            return
        self._select_anchor_pt = QPointF(scene_pos)
        self.select_rect = QRectF(scene_pos, scene_pos).normalized()
        self.canvas.viewport().update()

    def move_select_scene(self, scene_pos):
        if self.window.current_tool() != "select" or self.select_rect is None:
            return
        if self._select_anchor_pt is not None:
            self.select_rect = QRectF(self._select_anchor_pt, QPointF(scene_pos)).normalized()
        else:
            self.select_rect = QRectF(scene_pos, scene_pos)
        self.canvas.viewport().update()

    def end_select(self):
        if self.select_rect is not None and self.select_rect.isNull():
            self.select_rect = None
        self.canvas.viewport().update()

    # ── 图片加载与状态存取 ──
    def store_state(self):
        path = self.image_path
        if not path:
            return
        self.annotations_by_image[path] = list(self.annotations)
        self.undo_by_image[path] = list(self.undo_stack)
        self.redo_by_image[path] = list(self.redo_stack)

    def remember_orientation(self, rotation, flip):
        """记录当前图片的旋转/镜像状态（仅内存，不影响原图文件）。"""
        if not self.image_path:
            return
        try:
            rot = int(rotation) % 360
        except Exception:
            rot = 0
        self.orientations_by_image[self.image_path] = (rot, bool(flip))

    def load_index(self, idx, view_state=_UNSET):
        imgs = self.window._images
        if not imgs:
            self.set_empty("")
            return
        try:
            idx = int(idx)
        except (TypeError, ValueError):
            idx = 0
        idx = max(0, min(idx, len(imgs) - 1))
        # 先保存上一张图的标注，再加载本张图自己的标注（标注不跨图显示）
        self.store_state()
        path = imgs[idx]
        self.index = idx
        self.image_path = path
        # 恢复该图自己的旋转/镜像状态（默认不旋转、不镜像）
        rot, flip = self.orientations_by_image.get(path, (0, False))
        self.canvas.set_orientation(rot, flip)
        self.annotations = list(self.annotations_by_image.get(path, []))
        self.undo_stack = list(self.undo_by_image.get(path, []))
        self.redo_stack = list(self.redo_by_image.get(path, []))
        self.select_rect = None
        self._select_anchor_pt = None
        # 锁定视图：从主窗口取得本次要套用的视图（关闭锁定时为 None → 恢复 Fit）
        if view_state is _UNSET:
            state = self.window.state_for_panel(self)
        else:
            state = view_state
        size = self.window._loader.image_info(path)
        full = self.window._loader.cached_pixmap(path)
        preview = None if full is not None else self.window._loader.cached_preview(path)
        if size is None and full is None:
            # 极端兜底：无法快速读取尺寸时退回同步加载，保证仍能看图
            ok, msg = self.canvas.load_image(path)
            if not ok:
                self.set_empty(msg)
                return
            if state is not None:
                self.canvas.apply_view_state(state)
        else:
            self.canvas.begin_load(path, size, preview, full, state)
            if full is None:
                self.window._loader.request(path, want_preview=(preview is None))
        self.window.update_loader_protection()
        self._update_header()
        self.canvas.viewport().update()
        self.window.refresh_status()

    def set_empty(self, msg=""):
        # 先清空路径再清画布，避免 clear_image 触发的状态刷新短暂显示“旧图名 + 空分辨率”
        self.image_path = None
        self.canvas.clear_image()
        self.annotations = []
        self.undo_stack = []
        self.redo_stack = []
        self.select_rect = None
        self._set_header_text(self._side_name() + "  无图")
        self.window.update_loader_protection()
        self.window.refresh_status()
        if msg:
            self.window.statusBar().showMessage(msg, 8000)

    def set_no_comparison(self):
        """双图模式下另一侧无比较图时的占位。"""
        self.image_path = None
        self.canvas.clear_image()
        self._set_header_text(self._side_name() + "  无比较图")
        self.window.update_loader_protection()
        self.window.refresh_status()

    def _side_name(self):
        return "左图" if self.side == 0 else "右图"

    def _update_header(self):
        imgs = self.window._images
        if self.image_path and self.image_path in imgs:
            idx = self.index + 1
            name = os.path.basename(self.image_path)
            self._set_header_text(f"{self._side_name()}  {idx}/{len(imgs)}  {name}")
        else:
            self._set_header_text(self._side_name())

    def _set_header_text(self, text):
        self.header.setText(text)

    def set_active_style(self, active):
        if active:
            self.header.setStyleSheet(
                "QLabel{color:#ffffff;font-weight:700;padding:4px 10px;background:#4f46e5;}")
            self.canvas.setStyleSheet("QGraphicsView{border:2px solid #6366f1;}")
        else:
            self.header.setStyleSheet(
                "QLabel{color:#9aa4f2;font-weight:600;padding:4px 10px;background:#23232a;}")
            self.canvas.setStyleSheet("QGraphicsView{border:2px solid #2b2b30;}")

    # ── 截图：由画布回调，路由到主窗口完成裁剪/预览/保存 ──
    def on_capture(self, image_rect):
        self.window.on_capture(self, image_rect)


class ImageViewerWindow(QMainWindow):
    """独立图片查看器主窗口（单图 / 双图并排）。"""

    def __init__(self, cmd=None):
        super().__init__()
        self._cmd = cmd or {}
        self._images = self._cmd.get("images", []) or []
        self._current = int(self._cmd.get("current_index", 0) or 0)
        self._on_top = bool(self._cmd.get("on_top", True))
        # 快捷键设置：优先取本次命令携带的，否则从配置文件读取
        self._shortcuts = self._cmd.get("shortcuts") or None
        if not self._shortcuts:
            self._shortcuts = viewer_config.get_viewer_settings()["shortcuts"]
        self._qkeys = viewer_config.qkeys_for(self._shortcuts)

        # 布局模式：single / dual（优先取命令携带的，否则读配置）
        self._layout_mode = self._cmd.get("layout_mode") or viewer_config.get_layout_mode()
        if self._layout_mode not in (viewer_config.LAYOUT_SINGLE, viewer_config.LAYOUT_DUAL):
            self._layout_mode = viewer_config.DEFAULT_LAYOUT_MODE

        # 锁定视图：切换图片/面板时保持缩放区域，直到用户再次点按；开关持久化
        lock_cfg = self._cmd.get("lock_view")
        if lock_cfg is None:
            lock_cfg = viewer_config.get_lock_view()
        self._lock_view = bool(lock_cfg)
        # 左右缩放同步：关闭时各看各的，开启后缩放/平移同时作用到两侧
        sync_cfg = self._cmd.get("sync_zoom")
        if sync_cfg is None:
            sync_cfg = viewer_config.get_sync_zoom()
        self._sync_zoom = bool(sync_cfg)
        # 每个面板各自记住自己的锁定视图，面板之间不再互相复制
        self._panel_states = [None, None]
        self._prefetch_targets = None

        # 全局（两侧共享）工具/颜色状态；None = 浏览模式（不绘制、不框选）
        self._tool = None
        self._color = "#ef4444"
        self._pen_width = 8.0           # 原图像素线宽（默认加粗，易于观察）
        self._font_size = 36.0          # 原图像素字号

        # 面板：0=左（主），1=右（比较）
        self.panels = [ImagePanel(self, 0), ImagePanel(self, 1)]
        self.active_side = 0

        # 大图异步解码 / 缓存 / 预取（GUI 线程只做显示，避免切换 8K 图时卡顿）
        self._loader = ImageLoader(self)
        self._loader.preview_ready.connect(self._on_preview_ready)
        self._loader.image_ready.connect(self._on_image_ready)
        self._loader.load_failed.connect(self._on_image_failed)

        # 应用图标 + 视觉样式
        self.setWindowIcon(branding.make_app_icon())
        self.setWindowTitle("Velkoz 独立图片查看器")
        self.setMinimumSize(680, 480)
        self.resize(1180, 800)
        self.setStyleSheet(branding.window_qss())

        # ── UI ──
        self._build_central()
        self._build_toolbar()
        self._build_statusbar()

        # 应用快捷键（覆盖硬编码默认值）
        self._apply_shortcuts()
        # 按初始 layout_mode 显示/隐藏右侧面板
        self._apply_layout_mode()

        # 置顶标志（不在此处 show，统一在下方最大化时显示）
        if self._on_top:
            flags = self.windowFlags() | Qt.WindowStaysOnTopHint
            self.setWindowFlags(flags)

        # 打开后加载
        self.set_active_panel(0, force=True)
        self._reload_panels(self._current)

        # 打开时默认最大化（铺满当前屏幕）
        self.showMaximized()

    # ── 面板与布局 ──
    def _build_central(self):
        central = QWidget()
        h = QHBoxLayout(central)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(2)
        # 左右等分（隐藏右侧时左侧自动占满），比 QSplitter.setSizes 更可预测
        h.addWidget(self.panels[0].container, 1)
        h.addWidget(self.panels[1].container, 1)
        self.setCentralWidget(central)

    def _apply_layout_mode(self):
        dual = (self._layout_mode == viewer_config.LAYOUT_DUAL)
        self.panels[1].container.setVisible(dual)
        # 立即应用布局，确保随后套用锁定视图时两侧画布已经拿到正确的视口尺寸
        try:
            cw = self.centralWidget()
            if cw is not None and cw.layout() is not None:
                cw.layout().activate()
        except Exception:
            pass
        if hasattr(self, "act_dual"):
            self.act_dual.blockSignals(True)
            self.act_dual.setChecked(dual)
            self.act_dual.blockSignals(False)

    def set_layout_mode(self, mode, persist=True):
        if mode not in (viewer_config.LAYOUT_SINGLE, viewer_config.LAYOUT_DUAL):
            mode = viewer_config.DEFAULT_LAYOUT_MODE
        changed = (mode != self._layout_mode)
        # 在改变分栏几何前先记住两侧各自的视图，否则视口变窄/变宽后再采集会偏移
        self._capture_all_views()
        self._layout_mode = mode
        self._apply_layout_mode()
        if persist:
            try:
                viewer_config.save_layout_mode(mode)
            except Exception:
                pass
        # 重新同步两侧内容（单图只显示左侧）；视图使用上面已采集的状态
        self._reload_panels(
            self.panels[0].index if self.panels[0].image_path else self._current,
            capture=False)
        if changed:
            self.window_status_hint()

    def _on_dual_toggled(self, checked):
        self.set_layout_mode(viewer_config.LAYOUT_DUAL if checked else viewer_config.LAYOUT_SINGLE)

    def active_panel(self):
        return self.panels[self.active_side]

    # ── 锁定视图状态（每个面板独立） ──
    def state_for_panel(self, panel):
        """返回该面板本次加载应套用的视图。

        锁定开启时只使用这个面板自己的状态：右侧放大不会因为点了左侧就跳回去，
        左侧也不会被右侧的缩放覆盖。
        """
        if not self._lock_view:
            return None
        side = panel.side
        st = self._panel_states[side]
        if st is None and panel.canvas.can_load():
            st = panel.canvas.capture_view_state()
            self._panel_states[side] = st
        return st

    def _capture_panel_view(self, panel):
        """把某面板当前视图记到它自己的锁定槽位。"""
        if not self._lock_view:
            return
        if not panel.canvas.can_load():
            return
        st = panel.canvas.capture_view_state()
        if st is not None and (getattr(panel.canvas, "_view_dirty", True)
                               or self._panel_states[panel.side] is None):
            self._panel_states[panel.side] = st
            panel.canvas._view_dirty = False

    def _capture_active_view(self):
        """把活动面板当前视图记为它自己的锁定状态。"""
        self._capture_panel_view(self.active_panel())

    def _capture_all_views(self):
        """布局/图片集变化前，两侧各自记住自己的视图。"""
        for p in self.panels:
            self._capture_panel_view(p)

    def remember_view(self, panel):
        """画布缩放/平移后回调：锁定开启时更新该面板自己的状态。"""
        self._capture_panel_view(panel)

    # ── 左右缩放同步 ──
    def sync_zoom_from(self, panel):
        """把 panel 的当前视图同步到另一侧（仅在“同步缩放”开启时）。"""
        if not self._sync_zoom:
            return
        if self._layout_mode != viewer_config.LAYOUT_DUAL:
            return
        other = self.panels[1 - panel.side]
        if not panel.canvas.can_load() or not other.canvas.can_load():
            return
        state = panel.canvas.capture_view_state()
        if state is None:
            return
        other.canvas.apply_view_state(state)
        self._panel_states[other.side] = state
        other.canvas._view_dirty = False

    def _on_sync_zoom_toggled(self, checked):
        self._sync_zoom = bool(checked)
        try:
            viewer_config.save_sync_zoom(self._sync_zoom)
        except Exception:
            pass
        if self._sync_zoom:
            self.sync_zoom_from(self.active_panel())
            self.statusBar().showMessage(
                "🔗 左右缩放已同步：放大/缩小/平移会同时作用于两侧。", 5000)
        else:
            self.statusBar().showMessage(
                "左右缩放已独立：点哪张就只缩放哪张，另一侧保持不变。", 5000)
        self._update_sync_status()

    def update_loader_protection(self):
        if not hasattr(self, "_loader"):
            return
        paths = [p.image_path for p in self.panels if p.image_path]
        self._loader.set_protected(*paths)
        self._loader.set_wanted(*paths)

    def _on_lock_toggled(self, checked):
        self._lock_view = bool(checked)
        try:
            viewer_config.save_lock_view(self._lock_view)
        except Exception:
            pass
        if self._lock_view:
            # 两侧各自记住当前视图，之后切换图片/面板互不影响
            for p in self.panels:
                p.canvas._view_dirty = True
            self._capture_all_views()
            self.statusBar().showMessage(
                "🔒 视图已锁定：左右各自保持自己的缩放区域；点另一侧不会再跳。", 6000)
        else:
            self._panel_states = [None, None]
            for p in self.panels:
                p.canvas._resize_state = None
            self.statusBar().showMessage(
                "视图锁定已关闭：切换图片将恢复为适应窗口。", 4000)
        self._update_lock_status()

    def _update_lock_status(self):
        if hasattr(self, "status_lock"):
            if self._lock_view:
                self.status_lock.setText("🔒 视图已锁定")
                self.status_lock.setStyleSheet(
                    "color:#fbbf24;font-weight:700;padding-right:12px;")
            else:
                self.status_lock.setText("视图未锁定")
                self.status_lock.setStyleSheet(
                    "color:#6b7280;padding-right:12px;")
        if hasattr(self, "act_lock"):
            self.act_lock.blockSignals(True)
            self.act_lock.setChecked(self._lock_view)
            self.act_lock.blockSignals(False)
        self._update_sync_status()

    def _update_sync_status(self):
        if not hasattr(self, "status_sync"):
            return
        if self._sync_zoom:
            self.status_sync.setText("🔗 同步缩放")
            self.status_sync.setStyleSheet(
                "color:#38bdf8;font-weight:700;padding-right:10px;")
        else:
            self.status_sync.setText("")
        if hasattr(self, "act_sync_zoom"):
            self.act_sync_zoom.blockSignals(True)
            self.act_sync_zoom.setChecked(self._sync_zoom)
            self.act_sync_zoom.blockSignals(False)

    def set_active_panel(self, side, force=False):
        if side not in (0, 1):
            return
        if not force and side == self.active_side:
            return
        if not force:
            # 切换前只记录原面板自己的视图；绝不把缩放复制到刚点的那一侧
            self._capture_panel_view(self.active_panel())
        self.active_side = side
        for p in self.panels:
            p.set_active_style(p.side == side)
        # 用户点击切换时，按当前全局工具恢复该画布模式（除非该面板正在截图）；
        # 未选择任何工具时保持浏览模式，拖动不会画出红框。
        p = self.panels[side]
        if not force and not p.canvas.is_capture_mode():
            if self._tool == "select":
                p.canvas.set_mode("select")
            elif self._tool:
                p.canvas.set_mode("draw")
            else:
                p.canvas.set_mode("view")
        self.update_loader_protection()
        self.refresh_status()
        self._schedule_prefetch()

    def window_status_hint(self):
        if self._layout_mode == viewer_config.LAYOUT_DUAL:
            self.statusBar().showMessage(
                "双图并排：点击任一侧激活；上一张/下一张、缩放、标注、截图均作用于活动面板。", 5000)
        else:
            self.statusBar().showMessage("单图模式。", 3000)

    # ── 重新加载两侧内容 ──
    def _reload_panels(self, base_index, capture=True):
        # 换图片集/换布局前，两侧各自记住自己的视图
        if capture:
            self._capture_all_views()
        imgs = self._images
        if not imgs:
            self.panels[0].set_empty("")
            self.panels[1].set_empty("")
            self._prefetch_targets = None
            self.update_title()
            self.refresh_status()
            return
        try:
            base = int(base_index)
        except (TypeError, ValueError):
            base = 0
        base = max(0, min(base, len(imgs) - 1))
        # 每侧只套用自己的状态，避免右侧跟着左侧一起缩放/跳动
        state0 = self._panel_states[0] if self._lock_view else None
        state1 = self._panel_states[1] if self._lock_view else None
        self.panels[0].load_index(base, view_state=state0)
        if self._layout_mode == viewer_config.LAYOUT_DUAL:
            if len(imgs) >= 2:
                nxt = base + 1 if base + 1 < len(imgs) else base - 1
                self.panels[1].load_index(max(0, nxt), view_state=state1)
            else:
                self.panels[1].set_no_comparison()
        else:
            self.panels[1].set_empty("")
        self._current = self.panels[0].index
        self.update_title()
        self.refresh_status()
        self._schedule_prefetch()

    # ── 大图异步加载回调 / 预取 ──
    def _on_preview_ready(self, path):
        pm = self._loader.cached_preview(path)
        if pm is None:
            return
        for p in self.panels:
            if p.image_path == path:
                p.canvas.set_preview_pixmap(path, pm)

    def _on_image_ready(self, path):
        pm = self._loader.cached_pixmap(path)
        if pm is None:
            return
        for p in self.panels:
            if p.image_path == path:
                p.canvas.set_full_pixmap(path, pm)
        self.update_loader_protection()

    def _on_image_failed(self, path, err):
        for p in self.panels:
            if p.image_path == path and not p.canvas.is_full_resolution():
                p.set_empty(err or "无法解码图片")
        if self.active_panel().image_path == path:
            self.statusBar().showMessage(err or "无法解码图片", 6000)

    def _revalidate_visible(self):
        """窗口重新获得焦点时，检查当前图片是否被外部工具更新。

        只丢弃文件签名变化的缓存并重新请求；未变化的图片不会重新解码。
        """
        try:
            changed = self._loader.invalidate_changed(self._images)
        except Exception:
            return
        if not changed:
            return
        for p in self.panels:
            if p.image_path in changed:
                self._loader.request(p.image_path)

    def event(self, e):
        if e.type() == QEvent.WindowActivate and hasattr(self, "_loader"):
            self._revalidate_visible()
        return super().event(e)

    def _schedule_prefetch(self):
        """预取活动面板的前后各一张，正常顺序翻图时直接命中缓存。"""
        targets = []
        if self._images:
            p = self.active_panel()
            if p.image_path:
                for d in (-1, 1):
                    j = p.index + d
                    if 0 <= j < len(self._images):
                        targets.append(self._images[j])
        if targets == self._prefetch_targets:
            return
        self._prefetch_targets = targets
        self._loader.prefetch(targets)

    # ── 快捷键 ──
    def _action_map(self):
        mapping = {
            "prev": self.act_prev,
            "next": self.act_next,
            "zoom_in": self.act_zoomin,
            "zoom_out": self.act_zoomout,
            "fit": self.act_fit,
            "hundred": self.act_100,
            "capture": self.act_capture,
            "undo": self.act_undo,
            "redo": self.act_redo,
            "close": self.act_quit,
        }
        for key, act in getattr(self, "_tool_actions", {}).items():
            mapping[f"tool_{key}"] = act
        return mapping

    def _apply_shortcuts(self):
        """把配置的快捷键覆盖式绑定到对应 action。
        每个 action 都通过 setShortcut 整体覆盖，不会残留旧的重复 QShortcut/QAction；
        非法或空值回退默认值，冲突时保留先到者、后者回退默认。"""
        qk = self._qkeys or {}
        defaults = viewer_config.qkeys_for(viewer_config.DEFAULT_SHORTCUTS)
        mapping = self._action_map()
        seen = {}
        for key, act in mapping.items():
            seq = qk.get(key) or defaults.get(key) or ""
            canon = seq.lower()
            if canon and canon in seen:
                seq = defaults.get(key) or ""
                canon = seq.lower()
                if canon and canon in seen:
                    seq = ""  # 仍与已绑定键冲突 → 清空该绑定，避免一键多触发
            if canon:
                seen[canon] = key
            try:
                if seq:
                    seqs = [QKeySequence(seq)]
                    # 放大默认同时接受 + 与 =（不同键盘布局下 Shift 状态不同）
                    if key == "zoom_in" and seq in ("+", "="):
                        seqs.append(QKeySequence("=" if seq == "+" else "+"))
                    act.setShortcuts(seqs)
                else:
                    act.setShortcut(QKeySequence())
            except Exception:
                pass
            try:
                # 优先保留按钮原有的说明文字（如「画矩形」），只追加/更新快捷键
                base = (act.toolTip() or "").split(" (")[0].strip()
                if not base:
                    base = act.text().split(" (")[0].strip()
                if base:
                    act.setToolTip(f"{base} ({seq})" if seq else base)
            except Exception:
                pass

    def set_shortcuts(self, shortcuts):
        """热更新快捷键：校验→归一化→覆盖式重绑。"""
        merged = viewer_config.normalize_shortcuts(shortcuts, log_issues=True)
        self._shortcuts = merged
        self._qkeys = viewer_config.qkeys_for(merged)
        self._apply_shortcuts()

    # ── UI 构建 ──
    def _build_toolbar(self):
        # 单行工具栏：左侧查看/缩放/方向/布局，右侧截图、标注、撤销重做。
        # 按钮统一「图标在上、文字在下」，扩大点击面积，又不会挤到第二排。
        tb = self._mk_toolbar("查看与标注")
        self._build_toolbar_nav(tb)
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        tb.addWidget(spacer)
        self._build_toolbar_annot(tb)
        self._style_toolbar_buttons(tb)

    def _style_toolbar_buttons(self, tb):
        """统一按钮尺寸：图标 22px、按钮高 46px；文字按钮按实际字宽定宽。

        这样「截图 / 箭头 / 矩形 / 画笔」等常用按钮明显变大、更好点，
        同时仍能在一行内全部显示（不会出现 » 折叠菜单）。
        """
        for act in tb.actions():
            if act.isSeparator():
                continue
            w = tb.widgetForAction(act)
            if not isinstance(w, QToolButton):
                continue
            w.ensurePolished()
            w.setMinimumHeight(46)
            if not act.text():
                w.setToolButtonStyle(Qt.ToolButtonIconOnly)
                w.setIconSize(QSize(22, 22))
                w.setFixedWidth(34)
                continue
            has_icon = not act.icon().isNull()
            if has_icon:
                w.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                w.setIconSize(QSize(22, 22))
            else:
                w.setToolButtonStyle(Qt.ToolButtonTextOnly)
            fm = QFontMetrics(w.font())
            width = max(36, fm.horizontalAdvance(act.text()) + 12)
            if act is self.act_capture:
                width = max(width, 52)
            w.setFixedWidth(width)

    def _mk_toolbar(self, name):
        tb = QToolBar(name)
        tb.setMovable(False)
        tb.setFloatable(False)
        tb.setIconSize(QSize(22, 22))
        tb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        tb.setStyleSheet(
            "QToolBar{background:#2b2b2d;border:none;padding:4px 4px;spacing:0px;"
            "border-bottom:1px solid #3a3a40;}"
            "QToolBar::separator{background:#4a4a50;width:1px;margin:8px 3px;}"
            "QToolButton{color:#e8e8e8;background:transparent;border:1px solid transparent;"
            "border-radius:6px;padding:2px 4px;font-size:12px;}"
            "QToolButton:hover{background:rgba(99,102,241,0.22);}"
            "QToolButton:pressed{background:rgba(99,102,241,0.42);}"
            "QToolButton:checked{background:#4f46e5;color:#ffffff;}"
        )
        self.addToolBar(tb)
        return tb

    def _build_toolbar_nav(self, tb):
        # ── 左侧：翻页 / 缩放 / 方向 / 视图开关 ──
        self.act_prev = QAction(_make_icon("prev"), "", self)
        self.act_prev.setToolTip("上一张 (Left)")
        self.act_prev.setShortcut("Left")
        self.act_prev.triggered.connect(self.goto_prev)
        tb.addAction(self.act_prev)

        self.act_next = QAction(_make_icon("next"), "", self)
        self.act_next.setToolTip("下一张 (Right)")
        self.act_next.setShortcut("Right")
        self.act_next.triggered.connect(self.goto_next)
        tb.addAction(self.act_next)

        tb.addSeparator()

        self.act_zoomout = QAction(_make_icon("zoom_out"), "", self)
        self.act_zoomout.setToolTip("缩小 (-)")
        self.act_zoomout.setShortcut("-")
        self.act_zoomout.triggered.connect(self.zoom_out)
        tb.addAction(self.act_zoomout)

        # 缩放百分比只在状态栏显示，顶部工具栏不再重复占位
        self._zoom_label = None

        self.act_zoomin = QAction(_make_icon("zoom_in"), "", self)
        self.act_zoomin.setToolTip("放大 (+ / =)")
        self.act_zoomin.setShortcut("=")
        self.act_zoomin.triggered.connect(self.zoom_in)
        tb.addAction(self.act_zoomin)

        self.act_fit = QAction(_make_icon("fit"), "适应", self)
        self.act_fit.setToolTip("适应窗口 (0)")
        self.act_fit.setShortcut("0")
        self.act_fit.triggered.connect(self.fit_active)
        tb.addAction(self.act_fit)

        self.act_100 = QAction(_make_icon("oneone"), "", self)
        self.act_100.setToolTip("实际大小 (1)")
        self.act_100.setShortcut("1")
        self.act_100.triggered.connect(self.set100_active)
        tb.addAction(self.act_100)

        tb.addSeparator()

        # 旋转 / 镜像：只改变查看方向，不写回原图
        self.act_rot_left = QAction(_make_icon("rot_left"), "左旋", self)
        self.act_rot_left.setToolTip("左旋转 90°（仅显示，不修改原图）")
        self.act_rot_left.triggered.connect(self.rotate_left_active)
        tb.addAction(self.act_rot_left)

        self.act_rot_right = QAction(_make_icon("rot_right"), "右旋", self)
        self.act_rot_right.setToolTip("右旋转 90°（仅显示，不修改原图）")
        self.act_rot_right.triggered.connect(self.rotate_right_active)
        tb.addAction(self.act_rot_right)

        self.act_mirror = QAction(_make_icon("mirror"), "镜像", self)
        self.act_mirror.setToolTip("水平镜像当前画面（再次点击恢复；仅显示，不修改原图）")
        self.act_mirror.triggered.connect(self.mirror_active)
        tb.addAction(self.act_mirror)

        tb.addSeparator()

        # 锁定视图：切换图片 / 面板时保持当前缩放区域（再次点按解锁）
        self.act_lock = QAction(_make_icon("lock"), "锁定", self)
        self.act_lock.setToolTip(
            "锁定视图：切换图片/面板时保持当前缩放区域与缩放倍数；再次点按解除")
        self.act_lock.setCheckable(True)
        self.act_lock.setChecked(self._lock_view)
        self.act_lock.toggled.connect(self._on_lock_toggled)
        tb.addAction(self.act_lock)

        # 左右缩放同步：开启后缩放/平移同时作用到两侧（默认关闭，各看各的）
        self.act_sync_zoom = QAction(_make_icon("sync"), "同步", self)
        self.act_sync_zoom.setToolTip(
            "同步缩放：开启后放大/缩小/平移同时作用于左右两图；关闭时两侧各自独立，互不跳动")
        self.act_sync_zoom.setCheckable(True)
        self.act_sync_zoom.setChecked(self._sync_zoom)
        self.act_sync_zoom.toggled.connect(self._on_sync_zoom_toggled)
        tb.addAction(self.act_sync_zoom)

        # 单图 / 双图并排切换
        self.act_dual = QAction(_make_icon("dual"), "双图", self)
        self.act_dual.setToolTip("单图 / 双图并排（左右独立缩放、标注、截图）")
        self.act_dual.setCheckable(True)
        self.act_dual.toggled.connect(self._on_dual_toggled)
        tb.addAction(self.act_dual)

    def _build_toolbar_annot(self, tb):
        # ── 右侧：截图 + 标注工具 + 样式 + 撤销/重做 ──
        self.act_capture = QAction(_make_icon("capture"), "截图", self)
        self.act_capture.setToolTip("截图：框选活动面板区域，从原图裁剪（不从屏幕截图）")
        self.act_capture.setCheckable(True)
        self.act_capture.toggled.connect(self._on_capture_toggle)
        tb.addAction(self.act_capture)

        tb.addSeparator()

        # ── 标注工具 ──
        self._tool_actions = {}
        tools = [
            ("select", "选择", "选择/删除标注"),
            ("arrow", "箭头", "画箭头"),
            ("rect", "矩形", "画矩形"),
            ("ellipse", "椭圆", "画椭圆"),
            ("pen", "画笔", "自由画笔"),
            ("text", "文字", "添加文字"),
        ]
        for key, label, tip in tools:
            act = QAction(_make_icon(key), label, self)
            act.setCheckable(True)
            act.setToolTip(tip)
            act.triggered.connect(lambda _=False, k=key: self.set_tool(k))
            tb.addAction(act)
            self._tool_actions[key] = act
        # 默认不选中任何绘制/框选工具：避免一拖动就冒出红色矩形框

        # 颜色
        tb.addSeparator()
        self._color_combo = self._build_color_selector()
        tb.addWidget(self._color_combo)

        # 线宽 / 字号（原图像素），用前缀替代独立文字标签，节省顶部空间
        self._pen_width_spin = self._spin(2, 40, int(self._pen_width), self._on_pen_width)
        self._pen_width_spin.setPrefix("线 ")
        self._pen_width_spin.setToolTip("标注线宽（原图像素）")
        tb.addWidget(self._pen_width_spin)

        self._font_size_spin = self._spin(8, 200, int(self._font_size), self._on_font_size)
        self._font_size_spin.setPrefix("字 ")
        self._font_size_spin.setToolTip("文字标注字号（原图像素）")
        tb.addWidget(self._font_size_spin)

        tb.addSeparator()

        # 撤销 / 前进（标准弧形箭头 + 文字，语义明确）
        self.act_undo = QAction(_make_icon("undo"), "撤销", self)
        self.act_undo.setToolTip("撤销 (Ctrl+Z)")
        self.act_undo.triggered.connect(lambda: self.active_panel().undo())
        tb.addAction(self.act_undo)

        self.act_redo = QAction(_make_icon("redo"), "前进", self)
        self.act_redo.setToolTip("前进：把撤销的恢复回来 (Ctrl+Y / Ctrl+Shift+Z)")
        self.act_redo.triggered.connect(lambda: self.active_panel().redo())
        tb.addAction(self.act_redo)

        self.act_del = QAction(_make_icon("delete"), "删除", self)
        self.act_del.setToolTip("删除所选标注 (Delete)")
        self.act_del.triggered.connect(lambda: self.active_panel().delete_selected())
        tb.addAction(self.act_del)

        tb.addSeparator()

        self.act_quit = QAction(_make_icon("close"), "", self)
        self.act_quit.setShortcut("Esc")
        self.act_quit.setToolTip("关闭 (Esc)")
        self.act_quit.triggered.connect(self.close)
        tb.addAction(self.act_quit)

    def _build_statusbar(self):
        status = QStatusBar()
        status.setStyleSheet(branding.window_qss())
        self.setStatusBar(status)
        self.status_index = QLabel("— / —")
        self.status_res = QLabel("—")
        self.status_zoom_lbl = QLabel("—")
        self.status_lock = QLabel("")
        self.status_sync = QLabel("")
        self.status_names = QLabel("")
        # 分辨率标签用淡色强调
        self.status_res.setStyleSheet("color:#9aa4f2;")
        self.status_zoom_lbl.setStyleSheet("color:#8b5cf6;font-weight:600;padding-right:14px;")
        # 左下角小标
        self._brand_lbl = QLabel("👁 Velkoz")
        self._brand_lbl.setStyleSheet("color:#6b7280;padding:0 8px;")
        status.addWidget(self._brand_lbl, 0)
        status.addWidget(self.status_names, 1)
        status.addPermanentWidget(self.status_sync)
        status.addPermanentWidget(self.status_lock)
        status.addPermanentWidget(self.status_index)
        status.addPermanentWidget(self.status_res)
        status.addPermanentWidget(self.status_zoom_lbl)
        self._update_lock_status()

    def _set_topmost(self, on):
        flags = self.windowFlags()
        if on:
            flags |= Qt.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.show()

    # ── 导航（作用于活动面板） ──
    def goto_prev(self):
        self._step_active(-1)

    def goto_next(self):
        self._step_active(1)

    def _step_active(self, delta):
        if not self._images:
            return
        p = self.active_panel()
        if not p.image_path:
            return
        new = p.index + delta
        if 0 <= new < len(self._images):
            p.load_index(new)
            self._schedule_prefetch()

    def zoom_in(self):
        self.active_panel().canvas.zoom_in()

    def zoom_out(self):
        self.active_panel().canvas.zoom_out()

    def fit_active(self):
        self.active_panel().canvas.mark_user_fit()

    def set100_active(self):
        self.active_panel().canvas.set_100()

    def rotate_left_active(self):
        self.active_panel().canvas.rotate_left()

    def rotate_right_active(self):
        self.active_panel().canvas.rotate_right()

    def mirror_active(self):
        self.active_panel().canvas.toggle_mirror()

    # ── 图片集更新（来自主程序） ──
    def set_images(self, images, current_index=0):
        new_images = list(images or [])
        new_set = set(new_images)
        # 文件可能被外部工具更新：先按 mtime/size 丢弃旧缓存
        try:
            self._loader.invalidate_changed(new_images)
        except Exception:
            pass
        # 锁定视图时，换图片集也各自保持当前缩放区域
        self._capture_all_views()
        # 先保存当前图的标注，再丢弃不在新图集中的旧标注（避免内存无限增长）
        for p in self.panels:
            p.store_state()
            for k in list(p.annotations_by_image.keys()):
                if k not in new_set:
                    p.annotations_by_image.pop(k, None)
                    p.undo_by_image.pop(k, None)
                    p.redo_by_image.pop(k, None)
            for k in list(p.orientations_by_image.keys()):
                if k not in new_set:
                    p.orientations_by_image.pop(k, None)
            if p.image_path and p.image_path not in new_set:
                p.image_path = None
        self._images = new_images
        self._reload_panels(int(current_index or 0), capture=False)

    def set_current_index(self, index):
        idx = int(index)
        if 0 <= idx < len(self._images):
            try:
                self._loader.invalidate_changed([self._images[idx]])
            except Exception:
                pass
        self._reload_panels(idx)

    # ── 状态栏 ──
    def refresh_status(self):
        if not hasattr(self, "status_index"):
            return
        p = self.active_panel()
        self.update_status(p, p.canvas.image_size(), p.canvas.zoom())

    def update_status(self, panel, image_size, zoom):
        if not hasattr(self, "status_index"):
            return
        imgs = self._images
        if imgs and panel.image_path:
            idx = panel.index + 1
            name = os.path.basename(panel.image_path)
            side = "左" if panel.side == 0 else "右"
            self.status_index.setText(f"[{side}] {idx} / {len(imgs)}")
            self.status_names.setText(name)
        else:
            self.status_index.setText("— / —")
            self.status_names.setText("")
        w, h = image_size
        if w and h:
            self.status_res.setText(f"{w}px × {h}px")
        else:
            self.status_res.setText("—")
        self.status_zoom_lbl.setText(f"{zoom * 100:.0f}%")
        if getattr(self, "_zoom_label", None) is not None:
            self._zoom_label.setText(f"{zoom * 100:.0f}%")

    def update_title(self):
        imgs = self._images
        if imgs:
            idx = self.panels[0].index + 1
            name = os.path.basename(imgs[self.panels[0].index]) if imgs else ""
            mode = "双图" if self._layout_mode == viewer_config.LAYOUT_DUAL else "单图"
            self.setWindowTitle(f"Velkoz 独立图片查看器 [{mode}] — {idx}/{len(imgs)}  {name}")
        else:
            self.setWindowTitle("Velkoz 独立图片查看器")

    # ── 截图：框选 -> 预览 -> 保存 ──
    def _on_capture_toggle(self, checked):
        # 截图按钮是 checkable，与工具互斥；进入截图模式（作用于活动面板）
        p = self.active_panel()
        if checked:
            if not p.canvas.can_load():
                self.act_capture.blockSignals(True)
                self.act_capture.setChecked(False)
                self.act_capture.blockSignals(False)
                self.statusBar().showMessage("当前没有可截图的图片。", 5000)
                return
            self._uncheck_tools()
            self._tool = None  # 截图期间不保留绘制工具，避免退出后误触红框
            self.act_capture.setChecked(True)
            p.canvas.set_mode("capture")
            self.setCursor(Qt.CrossCursor)
            side = "左图" if p.side == 0 else "右图"
            self.statusBar().showMessage(f"截图模式（{side}）：按住左键框选要截取的原图区域。", 6000)
        else:
            p.canvas.set_mode("view")
            self.setCursor(Qt.OpenHandCursor)

    def on_capture(self, panel, image_rect):
        """画布框选完成后回调：从该面板原图裁剪 -> 叠加标注 -> 预览 -> 保存。"""
        from . import capture
        from .annotation import bake_annotations_onto_crop
        # 退出截图模式（按钮取消选中）
        if self.act_capture.isChecked():
            self.act_capture.blockSignals(True)
            self.act_capture.setChecked(False)
            self.act_capture.blockSignals(False)
        panel.canvas.set_mode("view")
        self.setCursor(Qt.OpenHandCursor)

        if not panel.canvas.can_load():
            return
        # 始终从全分辨率原图裁剪；若大图仍在异步加载，这里同步补齐，保证截图清晰正确
        pm = panel.canvas.original_pixmap()
        if pm is None or pm.isNull():
            self.statusBar().showMessage("原图尚未加载完成，请稍后再试。", 6000)
            return
        cropped, err = capture.crop_from_pixmap(pm, image_rect)
        if cropped is None:
            self.statusBar().showMessage(err or "裁剪失败。", 6000)
            return
        # 关键：把当前标注烧录进截图（标注以原图坐标存储，平移到裁剪坐标系）
        annotations = list(panel.get_annotations())
        if annotations:
            cropped = bake_annotations_onto_crop(cropped, annotations, image_rect, clip=False)
        self._capture_preview(panel, cropped, image_rect)

    def _capture_preview(self, panel, cropped, image_rect):
        """截图预览对话框：显示裁剪结果 + 保存 / 重新截图 / 取消。"""
        dlg = QDialog(self)
        dlg.setWindowIcon(branding.make_app_icon())
        dlg.setWindowTitle("截图预览")
        dlg.adjustSize()
        lay = QVBoxLayout(dlg)

        src_name = os.path.basename(panel.image_path) if panel.image_path else "—"
        src_idx = (panel.index + 1) if self._images else 0
        side = "左图" if panel.side == 0 else "右图"
        info = QLabel(f"来源：{side}（{src_idx}/{len(self._images)}）{src_name}\n"
                      f"原图选区：x={image_rect.x()}  y={image_rect.y()}  "
                      f"w={image_rect.width()}  h={image_rect.height()}  "
                      f"({image_rect.width()}×{image_rect.height()}px)")
        info.setStyleSheet("color:#e8e8e8;padding:4px 0;")
        lay.addWidget(info)

        from PySide6.QtWidgets import QLabel as L
        # 预览图按 crop 宽高比自适应，避免小图四周出现大黑框
        max_w, max_h = 640, 480
        scaled = cropped
        if scaled.width() > max_w or scaled.height() > max_h:
            scaled = cropped.scaled(max_w, max_h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        img_lbl = L()
        img_lbl.setPixmap(scaled)
        img_lbl.setMinimumSize(120, 80)
        img_lbl.setStyleSheet("background:#121218;border-radius:6px;padding:6px;")
        lay.addWidget(img_lbl, 0, Qt.AlignCenter)
        note = QLabel("裁剪来源：直接从该面板原图数据裁剪，非屏幕截图。已叠加该图片的标注。")
        note.setStyleSheet("color:#9aa4f2;")
        lay.addWidget(note, 0)

        btns = QHBoxLayout()
        upload_btn = QPushButton("📤 上传到质检")
        upload_btn.setStyleSheet("background:#22c55e;color:white;font-weight:600;border-radius:5px;padding:6px 14px;")
        save_btn = QPushButton("💾 保存截图")
        save_btn.setStyleSheet("background:#6366f1;color:white;font-weight:600;border-radius:5px;padding:6px 14px;")
        recapture_btn = QPushButton("↺ 重新截图")
        recapture_btn.setStyleSheet("background:#2b2b2d;color:#e8e8e8;border-radius:5px;padding:6px 14px;")
        cancel_btn = QPushButton("✕ 取消")
        cancel_btn.setStyleSheet("background:#2b2b2d;color:#e8e8e8;border-radius:5px;padding:6px 14px;")
        btns.addWidget(upload_btn)
        btns.addWidget(save_btn)
        btns.addWidget(recapture_btn)
        btns.addStretch()
        btns.addWidget(cancel_btn)
        lay.addLayout(btns)

        saved_path = {"v": None, "action": None}   # action: "save" | "upload"
        _uploading = {"v": False}                   # 防止重复点击上传

        def _save_crop(cap_dir, sample_id):
            from . import capture as cap
            base = os.path.join(cap_dir, str(sample_id))
            path, err = cap.save_capture(cropped, base)
            return path, err

        def _evidence_dir():
            """确定截图最终保存目录：优先当前质检数据根目录/证据目录，否则回退用户捕获目录。"""
            data_root = self._cmd.get("data_root", "") or ""
            evidence_folder = self._cmd.get("evidence_folder", "") or ""
            if data_root and evidence_folder:
                return os.path.join(data_root, evidence_folder)
            from . import capture as cap
            return cap.default_capture_dir()

        def _source_image_rel():
            return _relative_source(panel.image_path or "")

        def do_upload():
            # 防止重复上传：上传期间按钮禁用，完成后恢复
            if _uploading["v"] or saved_path["action"]:
                return
            _uploading["v"] = True
            upload_btn.setEnabled(False)
            upload_btn.setText("上传中……")
            save_btn.setEnabled(False)
            recapture_btn.setEnabled(False)
            try:
                from . import capture as cap
                sample_id = str(self._cmd.get("sample_id", "") or "") or \
                    (os.path.basename(panel.image_path) if panel.image_path else "capture")
                cap_dir = _evidence_dir()
                # 先按旧规则保存截图到证据目录，校验写入完成再入队上传
                path, err = cap.save_evidence_capture(cropped, cap_dir, sample_id)
                if err:
                    QMessageBox.warning(dlg, "上传失败", err)
                    return
                # 记录来源关系并推送到主程序上传队列（保持旧协议字段）
                rel = _source_image_rel()
                from . import protocol as pr
                pr.push_upload({
                    "kind": "screenshot",
                    "path": path,                       # 截图文件绝对路径
                    "sample_id": str(sample_id),        # 当前样本/记录ID
                    "source_image": rel,                # 源图片（相对/绝对路径）
                    "crop_rect": [image_rect.x(), image_rect.y(), image_rect.width(), image_rect.height()],
                    "ts": int(time.time()),
                })
                saved_path["v"] = path
                saved_path["action"] = "upload"
                dlg.accept()
            except Exception as e:
                import traceback
                traceback.print_exc()
                QMessageBox.warning(dlg, "上传失败", f"上传截图时出错：{e}")
            finally:
                _uploading["v"] = False
                upload_btn.setEnabled(True)
                upload_btn.setText("📤 上传到质检")
                save_btn.setEnabled(True)
                recapture_btn.setEnabled(True)

        def do_save():
            from . import capture as cap
            # 保存到用户捕获目录
            cap_dir = cap.default_capture_dir()
            os.makedirs(cap_dir, exist_ok=True)
            sample_id = self._cmd.get("sample_id", "") or (os.path.basename(panel.image_path) if panel.image_path else "capture")
            path, err = _save_crop(cap_dir, sample_id)
            if err:
                QMessageBox.warning(dlg, "保存失败", err)
            else:
                saved_path["v"] = path
                saved_path["action"] = "save"
                dlg.accept()

        def do_again():
            dlg.accept()
            # 重新进入截图模式（作用于同一活动面板）
            self.act_capture.blockSignals(True)
            self.act_capture.setChecked(True)
            self.act_capture.blockSignals(False)
            self._on_capture_toggle(True)

        upload_btn.clicked.connect(do_upload)
        save_btn.clicked.connect(do_save)
        recapture_btn.clicked.connect(do_again)
        cancel_btn.clicked.connect(dlg.reject)

        exec_res = dlg.exec()
        if saved_path["v"]:
            action = saved_path.get("action")
            base = os.path.basename(saved_path["v"])
            if action == "upload":
                self.statusBar().showMessage(
                    f"🟢 已上传到质检：{base}（来源 {side} {src_name}）", 8000)
            else:
                self.statusBar().showMessage(
                    f"✅ 截图已保存：{base}（{image_rect.width()}×{image_rect.height()}px）", 8000)

    # ── 标注状态访问（供画布 / 工具调用；作用于活动面板） ──
    def current_tool(self):
        return self._tool

    def current_color(self):
        return self._color

    def current_pen_width(self):
        return self._pen_width

    def current_font_size(self):
        return self._font_size

    def set_tool(self, tool):
        if tool not in ALL_TOOLS:
            return
        self._tool = tool
        self._uncheck_tools()
        self.act_capture.setChecked(False)
        self._tool_actions[tool].setChecked(True)
        p = self.active_panel()
        if tool == "select":
            p.canvas.set_mode("select")
        else:
            p.canvas.set_mode("draw")
        self.statusBar().showMessage(f"当前工具：{TOOL_LABELS.get(tool, tool)}", 3000)

    def _uncheck_tools(self):
        for act in self._tool_actions.values():
            act.setChecked(False)

    def _build_color_selector(self):
        from PySide6.QtWidgets import QComboBox
        combo = QComboBox()
        combo.setStyleSheet(
            "QComboBox{background:#2b2b2d;color:#e8e8e8;border-radius:5px;padding:3px 8px;}"
            "QComboBox QAbstractItemView{background:#2b2b2d;color:#e8e8e8;}"
        )
        combo.addItems(["红色", "橙色", "黄色", "绿色", "蓝色", "紫色", "白色", "黑色"])
        combo.setCurrentIndex(0)
        combo.setFixedSize(60, 30)
        combo.currentIndexChanged.connect(self._on_color_changed)
        return combo

    def _on_color_changed(self, idx):
        from .annotation import COLOR_PRESETS
        self._color = COLOR_PRESETS[idx]
        self.statusBar().showMessage(f"颜色：{self._color}", 2000)

    def _spin(self, low, high, value, callback):
        sp = QSpinBox()
        sp.setRange(low, high)
        sp.setValue(value)
        sp.setStyleSheet(
            "QSpinBox{background:#2b2b2d;color:#e8e8e8;border-radius:5px;padding:2px 6px;}"
            "QSpinBox::up-button,QSpinBox::down-button{width:14px;background:#3a3a40;}"
        )
        sp.setMaximumWidth(58)
        sp.setFixedSize(58, 30)
        sp.valueChanged.connect(callback)
        return sp

    def _on_pen_width(self, val):
        self._pen_width = float(val)
        if self.active_panel().canvas._draw_preview:
            self.active_panel().canvas.viewport().update()

    def _on_font_size(self, val):
        self._font_size = float(val)

    def bring_to_front(self):
        self.show()
        self.raise_()
        self.activateWindow()

    # ── 关闭：释放锁并请求应用退出，确保进程真正结束（不只是删锁文件）──
    def closeEvent(self, event):
        try:
            self._loader.shutdown()
        except Exception:
            pass
        try:
            protocol.release_lock()
        except Exception:
            pass
        super().closeEvent(event)
        # 退出 Qt 事件循环，保证 runner 的轮询/心跳定时器停止、进程结束
        try:
            app = QApplication.instance()
            if app is not None:
                app.quit()
        except Exception:
            pass
