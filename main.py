

from PyQt6.QtCore import    (
                            QTimer, 
                            QSize, 
                            Qt,
                            )
from PyQt6.QtWidgets import (
                            QApplication, 
                            QMainWindow, 
                            QWidget, 
                            QHBoxLayout, 
                            QVBoxLayout, 
                            QStackedLayout, 
                            QLabel,
                            QSizePolicy,
                            )
from pyvidplayer2 import VideoPyQT

VIDEO = VideoPyQT("videos/testRHOA.mp4")

class VideoWidget(QWidget):
    def __init__(self, video, parent=None):
        super().__init__(parent)
        self.video = video

        # Size the widget to the video's native frame, once it's known
        self.setMinimumSize(QSize(1, 1))
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(16)

    def paintEvent(self, _):
        w, h = self.size().width(), self.size().height()
        self.video.resize((w, h))
        self.video.draw(self, (0, 0))

class VideoArea(QWidget):
    def __init__(self, video_widget, parent=None):
        super().__init__(parent)
        self.vw = video_widget
        self.vw.setParent(self)
        self._aspect = 16 / 9

    def set_aspect(self, w, h):
        if w > 0 and h > 0:
            self._aspect = w / h
            self._relayout()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout()

    def _relayout(self):
        avail_w, avail_h = self.width(), self.height()
        w = avail_w
        h = int(w / self._aspect)
        if h > avail_h:
            h = avail_h
            w = int(h * self._aspect)
        x = (avail_w - w) // 2
        y = (avail_h - h) // 2
        self.vw.setGeometry(x, y, w, h)

class Window(QMainWindow):
    def __init__(self):
        super().__init__()

        self.video = VIDEO
        self.videoWidget = VideoWidget(self.video)
        self.videoArea = VideoArea(self.videoWidget)

        bannerTop = QHBoxLayout()
        bannerTop.addWidget(QLabel("Top Banner"))
        bannerTop.addStretch()

        bannerBtm = QHBoxLayout()
        bannerBtm.addWidget(QLabel("Bottom Banner"))
        bannerBtm.addStretch()

        mainLayout = QVBoxLayout()
        mainLayout.addLayout(bannerTop)
        mainLayout.addWidget(self.videoArea, 1)
        mainLayout.addLayout(bannerBtm)

        self.canvas = QWidget(self)
        self.canvas.setLayout(mainLayout)
        self.setCentralWidget(self.canvas)

        self._aspect_set = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._check_size)
        self.timer.start(16)

    def closeEvent(self, event):
        self.video.close()
        super().closeEvent(event)

    def _check_size(self):
        if self._aspect_set:
            return
        w, h = self.video.current_size
        if w > 0 and h > 0:
            self.videoArea.set_aspect(w, h)
            self._aspect_set = True

app = QApplication([])
win = Window()
win.setWindowTitle("Accessible Media Player")
win.setMinimumSize(QSize(640,420))
win.show()
app.exec()

VIDEO.close()