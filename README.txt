
╔══════════════════════════════════════════════════════════╗
║         GRASSBOT — SOFTWARE ONLY COMPLETE SYSTEM        ║
║         No hardware required — runs on laptop           ║
╚══════════════════════════════════════════════════════════╝

YOUR FILES
──────────────────────────────────────────────
grassbot_software/
  ├── detection_server.py    ← MAIN server (run this)
  ├── control_app.html       ← Control app (open in browser)
  ├── requirements.txt       ← Python libraries
  ├── START_WINDOWS.bat      ← Double-click to run on Windows
  ├── START_LINUX.sh         ← Run on Linux/Mac
  └── README.txt             ← This file

STEP 1 — COPY YOUR MODEL
──────────────────────────────────────────────
Copy your trained  best.pt  into this folder.

  grassbot_software/
    best.pt    ← paste here

If best.pt is NOT here, the server uses the default
COCO model (detects people, cars etc.) as a demo.

STEP 2 — INSTALL PYTHON LIBRARIES
──────────────────────────────────────────────
Open terminal/cmd in this folder and run:

  pip install -r requirements.txt

OR on Windows just double-click:  START_WINDOWS.bat

STEP 3 — RUN THE SERVER
──────────────────────────────────────────────
  python detection_server.py

You will see output like:
  [MODEL] Loading: best.pt ...
  [MODEL] Loaded!
  [SERVER] Running!
    Laptop browser : http://localhost:5000
    Phone/tablet   : http://192.168.1.xxx:5000
    Video stream   : http://192.168.1.xxx:5000/video_feed

Note the IP address shown — you need this for your phone.

STEP 4 — OPEN CONTROL APP
──────────────────────────────────────────────
Option A (laptop):
  Open control_app.html in Chrome/Firefox
  In "Server connection" box type: localhost
  Click CONNECT

Option B (phone on same Wi-Fi):
  Open control_app.html in phone browser
  In "Server connection" box type: 192.168.1.xxx
  (use IP shown when server started)
  Click CONNECT

You should see:
  - Live video from your webcam
  - Green overlay on detected grass
  - Detection labels on screen
  - Stats updating (FPS, Grass%, etc.)

STEP 5 — USE YOUR PHONE AS CAMERA (IP Camera)
──────────────────────────────────────────────
Android:
  1. Install "IP Webcam" app (free, Play Store)
  2. Open app → scroll to bottom → tap "Start server"
  3. Note the URL shown e.g. http://192.168.1.50:8080
  4. In control_app: paste http://192.168.1.50:8080/video
  5. Click "IP Cam"

iPhone:
  1. Install "iVCam" or "EpocCam" app
  2. Same steps as above

HOW EVERYTHING WORKS
──────────────────────────────────────────────
AUTO mode:
  Camera detects GRASS → blade indicator turns ON (green)
  Camera detects person/dog/cat → robot STOPS + alert fires
  No grass → blade OFF, robot continues moving
  Phone vibrates when obstacle detected

MANUAL mode:
  Use D-pad to control direction
  Hold button to keep moving
  Blade toggle works manually

STOP mode:
  All motors stop (simulated), blade off

WHAT THE APP SHOWS
──────────────────────────────────────────────
Live video feed with:
  - Colored boxes around all detected objects
  - Grass mask overlay
  - HUD showing mode, blade status, direction
  - Danger overlay when obstacle found

Stats:
  - Grass % (how much green in camera view)
  - Blade ON/OFF
  - FPS
  - Current direction

Live detections:
  - All objects detected in current frame
  - Green tag = grass
  - Red tag = danger (person, dog, cat etc.)

Alert log:
  - Every obstacle detection logged with timestamp
  - Phone vibrates on new alert
  - Red banner at top of screen

DEMO WITHOUT best.pt
──────────────────────────────────────────────
If you run without best.pt, it uses the COCO model
which detects: person, dog, cat, car, chair, bottle etc.
Point your webcam at yourself to test obstacle alerts.
Point at green plants/outdoor to test grass detection.

COMMON ERRORS
──────────────────────────────────────────────
"ModuleNotFoundError: flask"
  → Run:  pip install flask flask-cors

"No module named ultralytics"
  → Run:  pip install ultralytics

"Address already in use"
  → Change FLASK_PORT = 5001 in detection_server.py

"Camera not found"
  → Change CAMERA_INDEX = 1 in detection_server.py

"best.pt not found"
  → Server runs in demo mode with COCO model
  → Copy your trained model to this folder

AFTER HARDWARE IS READY
──────────────────────────────────────────────
When you have ESP32 + motors later, only change
these 3 lines in detection_server.py:

  SERIAL_PORT  = "COM3"         # your port
  # Then uncomment the serial import and send_cmd() calls
  # That's it — everything else stays the same!
