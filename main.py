# TODO:
# - transcript searcher
# - complete 3 more test cases
# - measure statistics in log.csv and report statistics
# - write report (diagrams, information flow, etc)

import csv
from PyQt6.QtCore import    (
                            QTimer, 
                            QSize, 
                            Qt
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
                            QFileDialog,
                            QMessageBox,
                            )
from pyvidplayer2 import VideoPyQT
import pyttsx3
from pydub import AudioSegment
import pydub.playback as audio
import os
import subprocess
import configparser

ttsEngine = pyttsx3.init()
ttsEngine.setProperty('rate', 100)

def initialize(f, id):
    video = VideoPyQT(f)
    captions = []

    with open(f"captions/{id}.csv", "r") as fh:
        reader = csv.reader(fh)
        next(reader, None)
        for row in reader:
            row[0], row[1], row[2], row[4] = int(row[0]), int(row[1]), int(row[2]), int(row[4])
            captions.append(row)

    os.makedirs(f"tts/{id}", exist_ok=True)

    for i, cue in enumerate(captions):
        path = f"tts/{id}/{i}.mp3"
        if( (cue[4] != 0) and ( not (os.path.exists(path) ) ) ):
            ttsEngine.save_to_file(cue[3], path)
            ttsEngine.runAndWait()

    return video, captions


class AudioPlayer:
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
        if self.video is None:
            return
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

        self.CAPTIONS = []

        self.audioPlayer = AudioPlayer()

        self.cue_idx = 1
        self.id = ""
        self.playing_cue = -1
        self.playing_overruns = False

        self.video = None
        self.videoWidget = VideoWidget(None)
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
        fileInput = QPushButton("File")
        fileInput.clicked.connect(self.fileInputWindow)
        fileInput.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        preferences = QPushButton("Preferences")
        # preferences.clicked.connect()
        preferences.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        bannerTop.addWidget(fileInput)
        bannerTop.addWidget(preferences)
        bannerTop.addStretch()

        bannerBtm = QHBoxLayout()

        seekBackwards = QPushButton("«")
        seekBackwards.clicked.connect(self.seekBackward)
        seekBackwards.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        startTime = QLabel("0:00")

        self.progress = QSlider(Qt.Orientation.Horizontal)
        self.progress.setMinimum(0)
        self.progress.setMaximum(0)
        self.progress.sliderReleased.connect(self.seekSlider)
        self.progress.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self.finishTime = QLabel("0:00")

        seekForwards = QPushButton("»")
        seekForwards.clicked.connect(self.seekForward)
        seekForwards.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        bannerBtm.addWidget(seekBackwards)
        bannerBtm.addWidget(startTime)
        bannerBtm.addWidget(self.progress, 1)      # stretch so the bar fills the gap
        bannerBtm.addWidget(self.finishTime)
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

        QTimer.singleShot(0, self.fileInputWindow)

    def loadVideo(self, path, id):
        try:
            video, captions = initialize(path, id)
        except FileNotFoundError:
            QMessageBox.warning(self, self.tr("Missing captions"),
                                self.tr(f"No captions/{id}.csv found."))
            return

        if(not(self.video is None)):
            self.audioPlayer.stop()
            self.video.close()
        self.video = video
        self.videoWidget.video = video
        self.finishTime.setText(str(int(video.duration) // 60) + ":" + str(int(video.duration) % 60))
        self.CAPTIONS = captions
        self.cue_idx = 0
        self._aspect_set = False
        self.id = id
        self.playing_cue = -1
        self.playing_overruns = False
        self.progress.setMaximum(int(video.duration))

    def keyPressEvent(self, event):
        key = event.key()

        if ((key == Qt.Key.Key_Space) and (self.video != None)):
            self.video.toggle_pause()
        elif key == Qt.Key.Key_Left:
            self.seekBackward()
        elif key == Qt.Key.Key_Right:
            self.seekForward()
        elif key == Qt.Key.Key_F:
            self.fileInputWindow()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if(self.video != None):
            self.video.close()
        super().closeEvent(event)

    def _check_size(self):
        if ((self.video is None) or (self._aspect_set)):
            return
        w, h = self.video.current_size
        if w > 0 and h > 0:
            self.videoArea.set_aspect(w, h)
            self.progress.setMinimum(0)
            self.progress.setMaximum(int(self.video.duration))
            self._aspect_set = True

    def seekForward(self):
        self.video.seek(5, relative=True)
        self._resync()
    
    def seekBackward(self):
        self.video.seek(-5, relative=True)
        self._resync()

    def seekSlider(self):
        self.video.seek(self.progress.sliderPosition())
        self._resync()

    def cue_time(self, row):
        return ((row[0] * 60) + row[1] + (row[2] / 100))

    def fileInputWindow(self):
        fileName, _ = QFileDialog.getOpenFileName(self, self.tr("Open Video"), "./", self.tr("Video Files (*.mp4)"))
        
        if not fileName:
            return

        id = os.path.splitext(os.path.basename(fileName))[0]
        
        print(fileName)
        print(id)

        self.loadVideo(fileName, id)

    # def preferencesWindow(self):

    def tick(self):
        if ((self.video is None) or (self.video.paused)):
            return
        pos = self.video.get_pos()
        if(not (self.progress.isSliderDown())):
            self.progress.setValue(int(pos))
        self._sync_caption(pos)

    def _show_caption(self, i):
        cue = self.CAPTIONS[i]

        if cue[4] == 0:
            text = cue[3].replace("\\n", "\n").replace(";", ",").strip()
            if text == "x" or text == "":
                text = ""
                self.captionLabel.setStyleSheet(
                    "color: white; background: rgba(0,0,0,0);"
                    "font-size: 14px;"
                )
            else:
                self.captionLabel.setStyleSheet(
                    "color: white; background: rgba(0,0,0,160);"
                    "font-size: 14px;"
                )
            if text != self.captionLabel.text():
                self.captionLabel.setText(text)

    def _sync_caption(self, pos):
        if not self.CAPTIONS:
            return

        i = 0
        while i < len(self.CAPTIONS) - 1 and pos >= self.cue_time(self.CAPTIONS[i + 1]):
            i += 1

        self._show_caption(i)

        if i == self.cue_idx:
            return
        self.cue_idx = i
        self._start_tts(i)

    def _start_tts(self, i):
        print(f"START cue {i} at pos={self.video.get_pos():.2f} playing_cue={self.playing_cue}", flush=True)

        if self.playing_overruns and self.audioPlayer.is_playing():
            return

        cue = self.CAPTIONS[i]

        # Reset speed/volume from the previous cue, always.
        if self.video.speed != 1.0 or self.video.volume != 1.0:
            self.video.set_speed(1.0)
            self.video.set_volume(1.0)

        if cue[4] == 0:
            self.audioPlayer.stop()
            self.playing_cue = -1
            return

        if self.playing_cue == i:
            return

        path = f"tts/{self.id}/{i}.mp3"
        if not os.path.exists(path):
            return

        ttsLength = AudioSegment.from_file(path).duration_seconds
        start = self.cue_time(cue)
        end = self.cue_time(self.CAPTIONS[i + 1]) if i + 1 < len(self.CAPTIONS) else start + ttsLength
        vidLength = end - start
        if vidLength <= 0 or ttsLength <= 0:
            return

        factor = vidLength / ttsLength
        if 0.9 < factor < 1.1:
            self.video.set_speed(1.0)
            self.video.set_volume(1.0)
        elif 0.25 < factor < 10.0:
            self.video.set_speed(factor)
            self.video.set_volume(.5)

        self.audioPlayer.stop()
        self.audioPlayer.play(path)
        self.playing_cue = i
        self.playing_overruns = ttsLength > vidLength
        
    def _resync(self):
        pos = self.video.get_pos()
        self.cue_idx = 0
        self.playing_cue = -1
        self.playing_overruns = False
        self.audioPlayer.stop()
        self._sync_caption(pos)

app = QApplication([])
win = Window()
win.setWindowTitle("Accessible Media Player")
win.setMinimumSize(QSize(640,420))
win.show()
app.exec()