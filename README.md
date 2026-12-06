# Multimedia Player with Accessible Featureset
## Project Summary
This is a multimedia player with an accessible featureset, integrating video and audio with captions, text-to-speech (TTS) audio description, a transcript navigator, and accessible controls. This player aims to ensure equity between able-bodied, hard-of-hearing, and low-sight media consumers. I accomplish this through creating and processing a new file format, a CSV database of an audio/video (AV) stream’s transcript, captions, and audio descriptions. I used synchronization error to evaluate this system, and overall, irrespective of accessible features enabled, the system remained low-latency and equitable.
## Core Objectives
Most core objectives from the progress update, plus further quality-of-life and accessibility improvements, were implemented:
### Captioning

️* ✅ Inclusion, differentiation in CSV database
️* ✅ Toggle on/off through Preferences
️* ✅ Captions appear as intended on seek
️* ✅ Captions appear as intended on AV video playback rate change
️* ✅ Caption style editor from preset
* ❌ Adjust caption location where appropriate
* 
### Audio Description

️* ✅ Inclusion, differentiation in CSV database
️* ✅ Toggle on/off through Preferences
️* ✅ TTS enunciator reads out audio descriptions at timestamps
* ❌ Dynamic AV video playback rate change based on length of TTS clip

### Transcript Navigator

* ✅ View and scroll through transcript, organized by timestamp and text data (whether caption or audio description)
* ✅ Transcript search filters results to only entries containing search query data
* ✅ Clicking on a timestamp results in the video seeking to that timestamp

### Accessible Controls

* ✅ System dialogs, such as file input, were used as much as possible to take advantage of native accessible controls
* ✅ Keyboard focus remains on keyboard input when main window is focused, allowing for keyboard seek, pause/play, and dialog access
* ✅ Static AV video playback rate settable and universally accessible (via mouse and keyboard) by user

## Pipeline Design

<img width="3444" height="1320" alt="image" src="https://github.com/user-attachments/assets/38aac3b7-59b8-4f42-bb91-ed9495cdb549" />

## Frameworks & Libraries
* **PyQt6**: Handles graphical user interface (GUI), provides timer function that allows for a tick() loop to handle a constant stream of inputs and outputs, as well as captions through a QStackLayout overlay over the video surface
* **PyVidPlayer2**: Handles AV playback, and provides information about and modifiers to video status (i.e. playing and pausing, speed controls, video file changing)
* **PyTTSX3**: Uses native libraries (on Linux, espeak) to generate TTS .wav files for dynamic audio description; also handles attributes like speech rate
* **PyDub**: Provides audio length information to program, so close-by ADs do not cut each other off, but cannot play audio
* **OS** (Python native): Provides important cross-platform mechanisms for file and path manipulation
* **CSV** (Python native): Reads caption files, saves log files for statistic calculation
* **Subprocess**/**FFMPEG**: Handles playing of audio files, cross-platform and updated frequently by nature, unlike PyDub
* **ConfigParser** (Python native): Handles preferences.ini to save user preference state across program sessions
## Engineering Data
In contrast to an approach that modifies the AV stream directly, I decided to go with an additive approach, that overlays captions/ADs over the AV stream. Particularly when trying to implement slowing down or speeding up the AV stream dynamically based on the AD TTS clip length, I found that directly manipulating the AV stream produced incredible janky, jarring, and sluggish results. Because of this, I decided to leave the AV stream alone for the most part (outside of static AV video playback rate change, or simple AV methods like pause, play, and seek). I found that implementing a lightweight overlay, by playing TTS ADs over the audio stream and laying a GUI-based caption over the video stream, worked faster and provided a better user experience.
## System Performance
I created five test cases, with a varied mix of TTS clips, captions, and lengths. The main statistic I used to qualitatively assess the system was the synchronization error between all five clips. Here, synchronization error is defined by the difference between the promised and reported times of three elements: a cue change from one index to the next, the placement of a new caption, and the playing of an AD .wav file. 
I ran all five test cases and recorded outputs in a log.csv file, calculating the difference and creating a histogram and box-and-whisker plot. Although there are slight differences—median activation time when just captions were enabled was slightly lower than when just ADs were enabled, or when both captions and ADs were enabled, for example—largely, latency was generally low (more frequent around 0, maximum 0.03) and the difference between modes was minute.

<img width="600" height="371" alt="Distribution of Promised   Reported Cue Times" src="https://github.com/user-attachments/assets/9ffccae0-29ad-4460-a63d-58db5274454e" />

<img width="600" height="371" alt="Differences between Promised   Reported Cue Times" src="https://github.com/user-attachments/assets/feb738f4-a40b-4bfc-acab-269e59cd073b" />

## Challenges & Edge Cases
I originally intended to, as a suggestion during the initial presentation round, on an AD cue, change the AV playback rate to speed up or slow down, and lowering the volume, before the next cue to let the TTS play out completely and clearly. This was hard to implement, and I ultimately ended up scrapping the idea—when AV playback rate and volume changed, the video would skip, which was undesirable for an end user’s viewing experience. This was my primary motivation for relegating AV playback rate to a more static control, settable in the Preferences pane—when an end user changes a setting by themselves, they expect a little delay, so this was passable.
I also noticed a quirk in my AD logic—sometimes, for shorter TTS clips, the program would loop the same AD TTS .wav file and glitch the video, sometimes forever. I noticed this especially with the two Real Housewives intros I uploaded, where the TTS clips were saying a single Housewife name at a time. I relegated this by introducing a wider margin for TTS cue change, costing playback accuracy by allowing it to skip forward a beat for smoother overall playback.
Because the captions were PyQt6 GUI based, I was not able to figure out how to get a background to fit around a QLabel text (rather than spanning the whole video, with margins). I was also not able to figure out relational positioning (i.e. X and Y out of 1) as planned, as QLayouts, hugging, and stretching were very finicky when experimented with.
I noticed a lot of quirks overall with the PyVideoPlayer system, especially in conjunction with PyQt6. PyVideoPlayer seems to, sometimes laggily, “paint” a video onto a surface, rather than a smooth video stream, especially on PyQt6, which is not PyVideoPlayer’s preferred graphical environment. PyVideoPlayer also reported durations in minutes-seconds-centiseconds, and —something that was unusual to me, and may have lowered accuracy in the data (versus a more precise figure, like ms or ns). Overall, if I were to repeat this project, I would not use PyVideoPlayer again, and look for another solution; on the flipside, PyQt6 was pretty user-friendly after getting used to it, and I learned through the documentation that, in Qt, there exists a native media solution.
## Team Contribution Split
I completed all parts of this project, including planning, frontend, and backend work, as well as creation of the CSV examples, myself. I occasionally used a large language model, EcoGPT, for help with organizing my GUI.
