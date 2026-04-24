
grassbot_software/
  ├── detection_server.py    ← MAIN server (run this)
  ├── control_app.html       ← Control app (open in browser)
  ├── requirements.txt       ← Python libraries
  ├── START_WINDOWS.bat      ← Double-click to run on Windows
  ├── START_LINUX.sh         ← Run on Linux/Mac
  └── README.txt             ← This file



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


