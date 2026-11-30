
import csv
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
                            QProgressBar,
                            QPushButton,
                            QSlider,
                            )
from pyvidplayer2 import VideoPyQT
import pyttsx3
from pydub import AudioSegment
import pydub.playback as audio
import os
import subprocess

ttsEngine = pyttsx3.init()
ttsEngine.setProperty('rate', 100)

FILENAME = "testRHOA"

VIDEO = VideoPyQT("videos/" + FILENAME + ".mp4")
CAPTIONS = []
with open("captions/" + FILENAME + ".csv", 'r') as captions:
    captionsFile = csv.reader(captions)
    next(captionsFile, None)
    for caption in captionsFile:
        caption[0] = int(caption[0])
        caption[1] = int(caption[1])
        caption[3] = int(caption[3])
        CAPTIONS.append(caption)

if not os.path.exists("tts/" + FILENAME):
    os.mkdir("tts/" + FILENAME)
for i in range(len(CAPTIONS)):
    if CAPTIONS[i][3] != 0:
        ttsEngine.save_to_file(CAPTIONS[i][2], "tts/" + FILENAME + "/" + str(i) + ".mp3")
        ttsEngine.runAndWait()


CURRIDX = 0

class Player:
    def __init__(self):
        self.proc = None

    def play(self, path):
        self.stop()
        self.proc = subprocess.Popen(
            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def is_playing(self):
        return self.proc is not None and self.proc.poll() is None

    def stop(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None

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

        self.player = Player()

        self.cue_idx = 1

        self.video = VIDEO
        self.videoWidget = VideoWidget(self.video)
        self.videoArea = VideoArea(self.videoWidget)
        self.videoContainer = QStackedLayout()
        self.videoContainer.setStackingMode(QStackedLayout.StackingMode.StackAll)
        self.videoContainer.addWidget(self.videoArea)
        self.caption = QWidget(self)
        self.videoContainer.addWidget(self.caption)

        self.captionLabel = QLabel("", self.caption)
        self.captionLabel.setWordWrap(True)
        self.captionLabel.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom)
        self.captionLabel.setStyleSheet(
            "color: white; background: rgba(0,0,0,160);"
            "font-size: 14px; padding: 6px;"
        )
        self.captionLabel.adjustSize()
        capLayout = QVBoxLayout(self.caption)
        capLayout.addStretch()
        capLayout.addWidget(self.captionLabel)
        capLayout.setContentsMargins(24, 0, 24, 24)
        self.setFocus()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        bannerTop = QHBoxLayout()
        bannerTop.addWidget(QLabel("Top Banner"))
        bannerTop.addStretch()

        bannerBtm = QHBoxLayout()

        seekBackwards = QPushButton("«")
        seekBackwards.clicked.connect(self.seekBackward)
        seekBackwards.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self.progress = QSlider(Qt.Orientation.Horizontal)
        self.progress.setMinimum(0)
        self.progress.setMaximum(int(self.video.duration))
        self.progress.sliderReleased.connect(self.seekSlider)
        self.progress.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        seekForwards = QPushButton("»")
        seekForwards.clicked.connect(self.seekForward)
        seekForwards.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        bannerBtm.addWidget(seekBackwards)
        bannerBtm.addWidget(self.progress, 1)      # stretch so the bar fills the gap
        bannerBtm.addWidget(seekForwards)

        mainLayout = QVBoxLayout()
        mainLayout.addLayout(bannerTop)
        mainLayout.addLayout(self.videoContainer, 1)
        mainLayout.addLayout(bannerBtm)

        self.canvas = QWidget(self)
        self.canvas.setLayout(mainLayout)
        self.setCentralWidget(self.canvas)

        self._aspect_set = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._check_size)
        self.timer.timeout.connect(self.tick)
        self.timer.start(16)

    def keyPressEvent(self, event):
        key = event.key()

        if key == Qt.Key.Key_Space:
            VIDEO.toggle_pause()
        elif key == Qt.Key.Key_Left:
            self.seekBackward()
        elif key == Qt.Key.Key_Right:
            self.seekForward()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.video.close()
        super().closeEvent(event)

    def _check_size(self):
        if self._aspect_set:
            return
        w, h = self.video.current_size
        if w > 0 and h > 0:
            self.videoArea.set_aspect(w, h)
            self.progress.setMinimum(0)
            self.progress.setMaximum(int(self.video.duration))
            self._aspect_set = True

    def seekForward(self):
        self.video.seek(5, relative=True)
    
    def seekBackward(self):
        self.video.seek(-5, relative=True)

    def seekSlider(self):
        self.video.seek(self.progress.sliderPosition())

    def tick(self):
        if self.video.paused:
            return
        pos = self.video.get_pos()
        self.progress.setValue(int(pos))
        self._sync_caption(pos)

    def _sync_caption(self, pos):
        if not CAPTIONS:
            return

        i = self.cue_idx
        while i < len(CAPTIONS) - 1 and pos >= (CAPTIONS[i + 1][0] * 60 + CAPTIONS[i + 1][1]):
            i += 1
        while i > 0 and pos < (CAPTIONS[i][0] * 60 + CAPTIONS[i][1]):
            i -= 1

        changed = (self.cue_idx != i)
        self.cue_idx = i

        if not changed:
            return
        else:
            if ((self.video.speed != 1.0) or (self.video.volume != 1.0)):
                self.video.set_speed(1.0)
                self.video.set_volume(1.0)

        if CAPTIONS[i][3] == 0:
            text = CAPTIONS[i][2].replace("\\n", "\n").replace(";", ",")
            if text == "x":
                text = ""
            if text != self.captionLabel.text():
                self.captionLabel.setText(text)
            return

        tts = AudioSegment.from_file("tts/" + FILENAME + "/" + str(i) + ".mp3")
        ttsLength = tts.duration_seconds
        start = CAPTIONS[i][0] * 60 + CAPTIONS[i][1]
        end = (CAPTIONS[i + 1][0] * 60 + CAPTIONS[i + 1][1]) if i + 1 < len(CAPTIONS) else self.video.duration
        vidLength = end - start
        if vidLength <= 0:
            return

        factor = vidLength / ttsLength
        print(f"cue {i}: tts={ttsLength:.2f}s vid={vidLength:.2f}s factor={factor:.2f}", flush=True)

        self.player.stop()
        if 0.25 < factor < 10.0:
            self.video.set_speed(max(0.25, min(10.0, factor)))
            self.video.set_volume(.5)
        else:
            self.video.set_speed(1.0)
            self.video.set_volume(1.0)

        self.player.play(f"tts/{FILENAME}/{i}.mp3")


app = QApplication([])
win = Window()
win.setWindowTitle("Accessible Media Player")
win.setMinimumSize(QSize(640,420))
win.show()
app.exec()

VIDEO.close()