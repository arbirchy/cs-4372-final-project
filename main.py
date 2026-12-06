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

#
# --- GLOBAL HELPER FUNCTIONS
#

# given a file and ident (filename without extension or path),
# turns min, sec, cs, and cap/tts switcher to ints, 
# puts all data into captions file, calls tts initialization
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

# generates TTS WAVs for tts==1 given a captions file,
# stores them under /tts/captions/cue
def initTTS(captions, ident):
    for i, cue in enumerate(captions):
        path = f"tts/{ident}/{i}.wav"
        if(os.path.exists(path)):
            os.remove(path)
        if( cue[4] != 0 ):
            ttsEngine.save_to_file(cue[3], path)
            ttsEngine.runAndWait()
    return

# given label string, give stylesheet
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
LOGS = [["label", "reported", "deadline", "video", "captions?", "tts?"]] # blank global logs

# write preferences.ini from params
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

# read preferences.ini to dictionary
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

# where PyQtPlayer is painted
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

# container for VideoWidget so that it can be resizeable
# (+ a bunch of other QoL stuff for the window)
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

# main window class
class Window(QMainWindow):
    def __init__(self):
        # pulls in blank stylesheet template from glob
        global BLANK

        # pulls in log file for tracking
        global LOGS

        super().__init__()

        # instance variable initialization
        self.CAPTIONS = []

        self.audioPlayer = AudioPlayer()

        self.cue_idx = 1
        self.ident = ""
        self.playing_cue = -1
        self.playing_overruns = False
        self.config = None

        self.p = None
        self.s = None

        #                            caption
        #                                   \
        # video -> videoWidget -> videoArea -> videoContainer
        self.video = None
        self.videoWidget = VideoWidget(None)
        self.videoArea = VideoArea(self.videoWidget)
        self.videoContainer = QStackedLayout()
        self.videoContainer.setStackingMode(QStackedLayout.StackingMode.StackAll)
        self.videoContainer.addWidget(self.videoArea)
        self.caption = QWidget(self)
        self.videoContainer.addWidget(self.caption)

        # sets captionLabel format, etc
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

        # builds top bar format, removes focus ability for keyboard from top bar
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

        # builds bottom bar format (seek buttons and slider) in the same way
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
        bannerBtm.addWidget(self.progress, 1)
        bannerBtm.addWidget(self.finishTime)
        bannerBtm.addWidget(seekForwards)

        # builds mainWindow and gives videoContainer stretching powers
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

        # triggers fileInputWindow() on program start
        QTimer.singleShot(0, self.fileInputWindow)

    # loads video and changes all relevant instance (self.---) variables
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
        if(int(video.duration) % 60 < 10):
            self.finishTime.setText(str(int(video.duration) // 60) + ":0" + str(int(video.duration) % 60))
        else:
            self.finishTime.setText(str(int(video.duration) // 60) + ":" + str(int(video.duration) % 60))
        self.CAPTIONS = captions
        self.cue_idx = 0
        self._aspect_set = False
        self.ident = ident
        self.playing_cue = -1
        self.playing_overruns = False
        self.progress.setMaximum(int(video.duration))

    # runs on key signal, is focus for keyboard accessible controls and pause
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

    # video deconstructor for memory management
    def closeEvent(self, event):
        if(self.video != None):
            self.video.close()
        super().closeEvent(event)

    # runs on tick() when window resized, messes with
    # VideoArea() and VideoWidget() to ensure video
    # remains at aspect ratio
    def _check_size(self):
        if ((self.video is None) or (self._aspect_set)):
            return
        w, h = self.video.current_size
        if w > 0 and h > 0:
            self.videoArea.set_aspect(w, h)
            self.progress.setMinimum(0)
            self.progress.setMaximum(int(self.video.duration))
            self._aspect_set = True

    # forward 5 secs, triggered by right key or forwards seek QPushButton()
    def seekForward(self):
        self.video.seek(5, relative=True)
        self._resync()
    
    # back 5 secs, triggered by left key or backwards seek QPushButton()
    def seekBackward(self):
        self.video.seek(-5, relative=True)
        self._resync()

    # sets video position to second provided by slider
    def seekSlider(self):
        self.video.seek(self.progress.sliderPosition(), relative=False)
        self._resync()

    # miscellaneous seek function to go to a cue timestamp in self.CAPTIONS[]
    def seekToCue(self, i):
        cue = self.CAPTIONS[i]
        self.video.seek(self.cue_time(cue), relative=False)
        self._resync()

    # helper function, returns decimal timestamp i.e. 1:21.56 returns 81.56
    def cue_time(self, row):
        return ((row[0] * 60) + row[1] + (row[2] / 100))

    # creates window, native or Qt, to pick .mp4 file
    def fileInputWindow(self):
        fileName, _ = QFileDialog.getOpenFileName(self, self.tr("Open Video"), "./", self.tr("Video Files (*.mp4)"))
        
        if not fileName:
            return

        ident = os.path.splitext(os.path.basename(fileName))[0]
        
        print(fileName)
        print(ident)

        self.loadVideo(fileName, ident)

    # creates instance of PreferencesPane() and updates self.config when config changed
    def preferencesWindow(self):
        if(self.p == None):
            self.p = PreferencesPane()
            self.p.changed.connect(self.updateConfig)
        self.p.setWindowTitle("Preferences")
        self.p.show()

    # creates instance of SearchPane() and updates video timestamp if button clicked on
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

    # blanket config update, triggered by changed signal in preferencesWindow()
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

    # runs every 16 ms, controls caption/tts sync
    def tick(self):
        if ((self.video is None) or (self.video.paused)):
            return
        pos = self.video.get_pos()
        if(not (self.progress.isSliderDown())):
            self.progress.setValue(int(pos))
        self._sync_caption(pos)

    # shows captions on screen by changing self.captionLabel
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
                LOGS.append(["captionChange", self.cue_time(cue), self.video.get_pos(), self.ident, self.config["capsOn"], self.config["ttsOn"]])

    # triggered every tick(). controls captions and triggers tts() if relevant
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
        LOGS.append(["cueChange", self.cue_time(self.CAPTIONS[i]), self.video.get_pos(), self.ident, self.config["capsOn"], self.config["ttsOn"]])

        if(self.config["ttsOn"] == True):
            self._start_tts(i)

    # tts if needed, plays .wav in /tts/ident/ with ffmpeg AudioPlayer help
    def _start_tts(self, i):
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
        LOGS.append(["ttsPlay", self.cue_time(cue), self.video.get_pos(), self.ident, self.config["capsOn"], self.config["ttsOn"]])
        self.audioPlayer.play(path)
        self.playing_cue = i
        self.playing_overruns = ttsLength > vidLength
        
    # resync after seek
    def _resync(self):
        pos = self.video.get_pos()
        self.cue_idx = 0
        self.playing_cue = -1
        self.playing_overruns = False
        self.audioPlayer.stop()
        self._sync_caption(pos)

# settings/preferences pane, loads preferences.ini, displays and changes .ini on every change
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

# transcript search pane
class SearchPane(QWidget):
    selected = pyqtSignal(int)
    
    # creates structure where QPushButton is labeled with timestamp, with text next to it. triggers
    # empty runSearch() on window open to show all transcript entries.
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

    # given row from captions[], return value like 1:50.26 in string format
    def str_cue_time(self, row):
        minutes = str(row[0])
        seconds = row[1]
        centiseconds = row[2]

        if(0 <= seconds < 10):
            seconds = "0" + str(seconds)
        else:
            seconds = str(seconds)

        if(0 <= centiseconds < 10):
            centiseconds = "0" + str(centiseconds)
        else:
            centiseconds = str(centiseconds)

        return (minutes + ":" + seconds + "." + centiseconds)

    # captions setter for any mid-video changes
    def setCaptions(self, captions):
        self.CAPTIONS = captions

    # clears results and layout on every search change
    def clearResults(self):
        while self.resultsLayout.count():
            item = self.resultsLayout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    # search and layouting algorithm for transcript searcher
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

# initializes QApplication() and sets Window()
def main():
    global LOGS

    os.remove("latestLog.csv")
    with open("latestLog.csv", "w") as logFile:
        writer = csv.writer(logFile)

        app = QApplication([])
        win = Window()
        win.setWindowTitle("Accessible Media Player")
        win.setMinimumSize(QSize(640,420))
        win.show()
        app.exec()

        for row in LOGS:
            writer.writerow(row)

if(__name__ == "__main__"):
    main()