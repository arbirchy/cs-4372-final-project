# AI DISCLOSURE:
# EcoGPT was used to assist me in crafting the GUI, not for media components.

# TODO:
# - complete 2 more test cases
# - measure statistics in log.csv and report statistics
# - write report (diagrams, information flow, etc)

import csv
from PyQt6.QtCore import    (
                            QTimer, 
                            QSize, 
                            Qt,
                            pyqtSignal,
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
                            QCheckBox,
                            QSpinBox,
                            QDoubleSpinBox,
                            QLineEdit,
                            QComboBox,
                            QScrollArea,
                            )
from pyvidplayer2 import VideoPyQT
import pyttsx3
from pydub import AudioSegment
import pydub.playback as audio
import os
import subprocess
import configparser

ttsEngine = pyttsx3.init()
ttsEngine.setProperty('rate', 150)

# global helper functions
def initialize(f, ident):
    video = VideoPyQT(f)
    captions = []

    config = readConfig()
    ttsEngine.setProperty('rate', config["ttsRate"])

    with open(f"captions/{ident}.csv", "r") as fh:
        reader = csv.reader(fh)
        next(reader, None)
        for row in reader:
            row[0], row[1], row[2], row[4] = int(row[0]), int(row[1]), int(row[2]), int(row[4])
            captions.append(row)

    os.makedirs(f"tts/{ident}", exist_ok=True)

    initTTS(captions, ident)

    return video, captions, config

def initTTS(captions, ident):
    for i, cue in enumerate(captions):
        path = f"tts/{ident}/{i}.wav"
        if(os.path.exists(path)):
            os.remove(path)
        if( cue[4] != 0 ):
            ttsEngine.save_to_file(cue[3], path)
            ttsEngine.runAndWait()
    return

def styleSheet(option):
    #guard
    if(option is None):
        return "color: black; background: rgba(255,255,255,255); font-size: 14px;"

    #options
    if(option == "White on Solid Black"):
        return "color: white; background: rgba(0,0,0,255); font-size: 14px;"
    elif(option == "White on Transparent Black"):
        return "color: white; background: rgba(0,0,0,160); font-size: 14px;"
    elif(option == "Black on Solid White"):
        return "color: black; background: rgba(255,255,255,255); font-size: 14px;"

    #fallback case    
    return "color: white; background: rgba(0,0,0,160); font-size: 14px;"

BLANK = "color: white; background: rgba(0,0,0,0); font-size: 14px;" # blank stylesheet global

def writeConfig (
                isTTS,
                ttsRate,
                isCaptions,
                playbackRate,
                captionsStyle,
                ):
    config = configparser.ConfigParser()
    config["General"] = {
        "ttsOn": str(isTTS),
        "ttsRate": str(ttsRate),
        "capsOn": str(isCaptions),
        "videoPlaybackRate": str(playbackRate),
        "captionsStyle": str(captionsStyle),
    }
    with open("preferences.ini", 'w') as configfile:
        config.write(configfile)

def readConfig():
    config = configparser.ConfigParser()
    
    config.read("preferences.ini")

    isTTS = config.getboolean("General", "ttsOn")
    ttsRate = config.getint("General", "ttsRate")
    isCaps = config.getboolean("General", "capsOn")
    vpr = config.getfloat("General", "videoPlaybackRate")
    style = config.get("General", "captionsStyle")

    configDict = {
        "ttsOn": isTTS,
        "ttsRate": ttsRate,
        "capsOn": isCaps,
        "vpr": vpr,
        "style": style,
    }

    return configDict

# create an instance of local ffmpeg to play tts files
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
        global BLANK

        super().__init__()

        self.CAPTIONS = []

        self.audioPlayer = AudioPlayer()

        self.cue_idx = 1
        self.ident = ""
        self.playing_cue = -1
        self.playing_overruns = False
        self.config = None

        self.p = None
        self.s = None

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
        self.captionLabel.setStyleSheet(BLANK)
        self.captionLabel.adjustSize()
        capLayout = QVBoxLayout(self.caption)
        capLayout.addStretch()
        capLayout.addWidget(self.captionLabel)
        capLayout.setContentsMargins(24, 0, 24, 24)
        self.setFocus()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        bannerTop = QHBoxLayout()
        fileInput = QPushButton("File (F)")
        fileInput.clicked.connect(self.fileInputWindow)
        fileInput.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        preferences = QPushButton("Preferences (P)")
        preferences.clicked.connect(self.preferencesWindow)
        preferences.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        search = QPushButton("Search (T)")
        search.clicked.connect(self.searchWindow)
        search.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        bannerTop.addWidget(fileInput)
        bannerTop.addWidget(preferences)
        bannerTop.addWidget(search)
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

    def loadVideo(self, path, ident):
        try:
            video, captions, self.config = initialize(path, ident)
        except FileNotFoundError:
            QMessageBox.warning(self, self.tr("Missing captions"),
                                self.tr(f"No captions/{ident}.csv found."))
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
        self.ident = ident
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
        elif key == Qt.Key.Key_P:
            self.preferencesWindow() 
        elif key == Qt.Key.Key_T:
            self.searchWindow()   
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
        self.video.seek(self.progress.sliderPosition(), relative=False)
        self._resync()

    def seekToCue(self, i):
        cue = self.CAPTIONS[i]
        self.video.seek(self.cue_time(cue), relative=False)
        self._resync()

    def cue_time(self, row):
        return ((row[0] * 60) + row[1] + (row[2] / 100))

    def fileInputWindow(self):
        fileName, _ = QFileDialog.getOpenFileName(self, self.tr("Open Video"), "./", self.tr("Video Files (*.mp4)"))
        
        if not fileName:
            return

        ident = os.path.splitext(os.path.basename(fileName))[0]
        
        print(fileName)
        print(ident)

        self.loadVideo(fileName, ident)

    def preferencesWindow(self):
        if(self.p == None):
            self.p = PreferencesPane()
            self.p.changed.connect(self.updateConfig)
        self.p.setWindowTitle("Preferences")
        self.p.show()

    def searchWindow(self):
        if self.s is None:
            self.s = SearchPane(self.CAPTIONS)
            self.s.selected.connect(self.seekToCue)
        else:
            self.s.setCaptions(self.CAPTIONS)
        self.s.setMinimumWidth(480)
        self.s.resize(420, 640)
        self.s.setMinimumSize(QSize(420, 640))
        self.s.setWindowTitle("Transcript Search")
        self.s.show()

    def updateConfig(self):
        global BLANK

        old = self.config
        self.config = readConfig()

        if not self.config["capsOn"]:
            self.captionLabel.setText("")
            self.captionLabel.setStyleSheet(BLANK)
        elif self.CAPTIONS and self.video is not None:
            self._show_caption(self.cue_idx)

        if not self.config["ttsOn"]:
            self.audioPlayer.stop()
            self.playing_cue = -1
            self.playing_overruns = False
        else:
            self.playing_cue = -1
            self.playing_overruns = False

        if((self.config["vpr"] != old["vpr"]) and (self.config["vpr"] != self.video.speed)):
            self.video.set_speed(self.config["vpr"])

    def tick(self):
        if ((self.video is None) or (self.video.paused)):
            return
        pos = self.video.get_pos()
        if(not (self.progress.isSliderDown())):
            self.progress.setValue(int(pos))
        self._sync_caption(pos)

    def _show_caption(self, i):
        global BLANK
        cue = self.CAPTIONS[i]

        if cue[4] == 0:
            text = cue[3].replace("\\n", "\n").replace(";", ",").strip()
            if(text == "x" or text == "" or self.config["capsOn"] == False):
                text = ""
                self.captionLabel.setStyleSheet(BLANK)
            else:
                self.captionLabel.setStyleSheet(styleSheet(self.config["style"]))
            if text != self.captionLabel.text():
                self.captionLabel.setText(text)

    def _sync_caption(self, pos):
        if((not self.CAPTIONS) or (self.config["capsOn"] == False and self.config["ttsOn"] == False)):
            return

        i = 0
        while i < len(self.CAPTIONS) - 1 and pos >= self.cue_time(self.CAPTIONS[i + 1]):
            i += 1

        self._show_caption(i)

        if i == self.cue_idx:
            return
        self.cue_idx = i

        if(self.config["ttsOn"] == True):
            self._start_tts(i)

    def _start_tts(self, i):
        print(f"START cue {i} at pos={self.video.get_pos():.2f} playing_cue={self.playing_cue}", flush=True)

        if self.playing_overruns and self.audioPlayer.is_playing():
            return

        cue = self.CAPTIONS[i]

        if cue[4] == 0:
            self.audioPlayer.stop()
            self.playing_cue = -1
            return

        if self.playing_cue == i:
            return

        path = f"tts/{self.ident}/{i}.wav"
        if not os.path.exists(path):
            return

        ttsLength = AudioSegment.from_file(path).duration_seconds
        start = self.cue_time(cue)
        end = self.cue_time(self.CAPTIONS[i + 1]) if i + 1 < len(self.CAPTIONS) else start + ttsLength
        vidLength = end - start
        if vidLength <= 0 or ttsLength <= 0:
            return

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

class PreferencesPane(QWidget):
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout()

        self.config = readConfig()
        self.ttsOnControl = QCheckBox()
        self.ttsOnControl.setChecked(self.config["ttsOn"])
        self.ttsOnControl.toggled.connect(self.ttsOnUpdate)

        ttsOnControlWrap = QHBoxLayout()
        ttsOnControlWrap.addWidget(QLabel("TTS On?"))
        ttsOnControlWrap.addWidget(self.ttsOnControl)

        self.ttsRateControl = QSpinBox()
        self.ttsRateControl.setRange(25, 300)
        self.ttsRateControl.setValue(self.config["ttsRate"])
        self.ttsRateControl.editingFinished.connect(self.ttsRateUpdate)

        ttsRateControlWrap = QHBoxLayout()
        ttsRateControlWrap.addWidget(QLabel("TTS Rate"))
        ttsRateControlWrap.addWidget(self.ttsRateControl)     

        self.capsOnControl = QCheckBox()
        self.capsOnControl.setChecked(self.config["capsOn"])
        self.capsOnControl.toggled.connect(self.capsOnUpdate)

        capsOnControlWrap = QHBoxLayout()               
        capsOnControlWrap.addWidget(QLabel("Captions On?")) 
        capsOnControlWrap.addWidget(self.capsOnControl)       

        self.vprControl = QDoubleSpinBox()
        self.vprControl.setRange(.25, 4.0)
        self.vprControl.setValue(self.config["vpr"])
        self.vprControl.valueChanged.connect(self.vprUpdate)

        vprControlWrap = QHBoxLayout()                    
        vprControlWrap.addWidget(QLabel("Video Playback Rate"))  
        vprControlWrap.addWidget(self.vprControl)      

        self.styleControl = QComboBox()
        self.styleControl.addItems(["White on Solid Black",
                                   "White on Transparent Black",
                                   "Black on Solid White"])
        self.styleControl.setCurrentText(self.config["style"])
        self.styleControl.currentTextChanged.connect(self.styleUpdate)

        styleControlWrap = QHBoxLayout()                         
        styleControlWrap.addWidget(QLabel("Captions Style"))
        styleControlWrap.addWidget(self.styleControl)              

        layout.addLayout(vprControlWrap)
        layout.addLayout(ttsOnControlWrap)
        layout.addLayout(ttsRateControlWrap)
        layout.addLayout(capsOnControlWrap)
        layout.addLayout(styleControlWrap)
        self.setLayout(layout)

    def apply(self):
        if(not self.config == None):
            writeConfig(self.config["ttsOn"], 
                        self.config["ttsRate"], 
                        self.config["capsOn"], 
                        self.config["vpr"],
                        self.config["style"])
            self.changed.emit()

    def ttsOnUpdate(self):
        self.config["ttsOn"] = self.ttsOnControl.isChecked()
        self.apply()

    def ttsRateUpdate(self):
        self.config["ttsRate"] = self.ttsRateControl.value()
        self.apply()

    def capsOnUpdate(self):
        self.config["capsOn"] = self.capsOnControl.isChecked()
        self.apply()

    def vprUpdate(self):
        self.config["vpr"] = self.vprControl.value()
        self.apply()

    def styleUpdate(self):
        self.config["style"] = self.styleControl.currentText()
        self.apply()

class SearchPane(QWidget):
    selected = pyqtSignal(int)
    
    def __init__(self, captions, parent=None):
        super().__init__(parent)

        self.CAPTIONS = list(captions)

        self.searchBox = QLineEdit()
        self.searchBox.setClearButtonEnabled(True)
        self.searchBox.textChanged.connect(self.runSearch)

        self.resultsHost = QWidget()
        self.resultsLayout = QVBoxLayout(self.resultsHost)
        self.resultsLayout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.resultsScroll = QScrollArea()
        self.resultsScroll.setWidgetResizable(True)
        self.resultsScroll.setWidget(self.resultsHost)
        self.resultsScroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        layout = QVBoxLayout()
        layout.addWidget(self.searchBox)
        layout.addWidget(self.resultsScroll)

        self.setLayout(layout)

        QTimer.singleShot(0, self.runSearch)

    def str_cue_time(self, row):
        minutes = str(row[0])
        seconds = row[1]
        centiseconds = row[2]

        if(0 <= seconds <= 10):
            seconds = "0" + str(seconds)
        else:
            seconds = str(seconds)

        if(0 <= centiseconds <= 10):
            centiseconds = "0" + str(centiseconds)
        else:
            centiseconds = str(centiseconds)

        return (minutes + ":" + seconds + "." + centiseconds)

    def setCaptions(self, captions):
        self.CAPTIONS = captions

    def clearResults(self):
        while self.resultsLayout.count():
            item = self.resultsLayout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def runSearch(self, text=""):
        if(not self.CAPTIONS):
            return

        self.clearResults()

        query = text.strip().lower()
        for i, cue in enumerate(self.CAPTIONS):
            if(query and (query not in cue[3].lower())):
                continue
            row = QWidget()
            rowLayout = QHBoxLayout(row)
            rowLayout.setContentsMargins(0, 0, 0, 0)

            btn = QPushButton(self.str_cue_time(cue))
            btn.setFixedWidth(64)
            btn.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            btn.clicked.connect(lambda _=False, i=i: self.selected.emit(i))

            data = cue[3].replace("\\n", "\n").strip().replace(";", ",")
            if data[len(data) - 1] == ",":
                data = data[:len(data)-1]
            if(data == 'x' or data == ''):
                data = "[Break]"
            if(cue[4] != 0):
                data = "[" + data + "]"
            label = QLabel(data)
            label.setWordWrap(True)

            rowLayout.addWidget(btn)
            rowLayout.addWidget(label, 1)
            self.resultsLayout.addWidget(row)

def main():
    app = QApplication([])
    win = Window()
    win.setWindowTitle("Accessible Media Player")
    win.setMinimumSize(QSize(640,420))
    win.show()
    app.exec()

if(__name__ == "__main__"):
    main()