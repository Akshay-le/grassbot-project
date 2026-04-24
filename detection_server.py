import cv2
import numpy as np
import threading
import time
import json
from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS
from ultralytics import YOLO
from datetime import datetime
import os

MODEL_PATH       = "best.pt"      
FLASK_PORT       = 5000
CONFIDENCE       = 0.45          
GRASS_RATIO_MIN  = 0.10           
CAMERA_INDEX     = 1        
DANGER_CLASSES = {
    "person", "dog", "cat", "bird",
    "horse", "sheep", "cow", "elephant",
    "bear", "zebra", "giraffe"
}

state = {
    "mode":           "AUTO",   
    "blade_on":       False,
    "moving":         False,
    "grass_ratio":    0.0,
    "grass_detected": False,
    "obstacle":       None,        
    "obstacle_conf":  0.0,
    "last_alert":     None,
    "alert_time":     None,
    "alerts":         [],          
    "fps":            0,
    "frame_count":    0,
    "detections":     [],          
    "camera_source":  CAMERA_INDEX,
    "connected":      False,
    "sim_direction":  "STOPPED",   
}

latest_frame_jpg = None
frame_lock       = threading.Lock()
stop_detection   = threading.Event()

app = Flask(__name__, static_folder=".")
CORS(app)

print("\n" + "="*50)
print("  GrassBot Detection Server — Software Mode")
print("="*50)

if not os.path.exists(MODEL_PATH):
    print(f"\n[WARNING] '{MODEL_PATH}' not found!")
    print("  Running in DEMO mode with COCO model.")
    print("  To use your grass model, copy best.pt here.\n")
    MODEL_PATH = "yolov8n.pt"   # fallback to pretrained COCO

print(f"[MODEL] Loading: {MODEL_PATH} ...")
try:
    model = YOLO(MODEL_PATH)
    print(f"[MODEL] Loaded! Classes: {list(model.names.values())[:5]}...")
except Exception as e:
    print(f"[MODEL] ERROR: {e}")
    exit(1)

def get_green_ratio(frame) -> float:
    h, w   = frame.shape[:2]
    roi    = frame[h//2:, w//4 : 3*w//4]   # center-bottom region
    hsv    = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    # Grass green range in HSV
    lower  = np.array([30,  40,  40])
    upper  = np.array([90, 255, 255])
    mask   = cv2.inRange(hsv, lower, upper)
    ratio  = cv2.countNonZero(mask) / max(mask.shape[0] * mask.shape[1], 1)
    return round(float(ratio), 3)


def draw_hud(frame):
    h, w = frame.shape[:2]

    
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 56), (10, 20, 10), -1)
    cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

   
    mode    = state["mode"]
    m_color = (50, 220, 80) if mode == "AUTO" else \
              (80, 160, 255) if mode == "MANUAL" else (100, 100, 120)
    cv2.putText(frame, f"MODE: {mode}", (10, 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, m_color, 2)

    # ── Blade status ─────────────────────────────────────────
    b_color = (50, 220, 80) if state["blade_on"] else (80, 80, 100)
    b_text  = "BLADE: ON  [CUTTING]" if state["blade_on"] else "BLADE: OFF"
    cv2.putText(frame, b_text, (10, 46),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, b_color, 1)

    # ── Direction indicator ──────────────────────────────────
    dir_map = {
        "FORWARD":"▲ FWD","REVERSE":"▼ REV",
        "LEFT":"◀ LEFT","RIGHT":"▶ RIGHT","STOPPED":"■ STOP"
    }
    dir_text = dir_map.get(state["sim_direction"], "■ STOP")
    cv2.putText(frame, dir_text, (w//2 - 40, 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 220, 200), 1)

    # ── Grass ratio bar (top-right) ───────────────────────────
    bx, by, bw, bh = w - 150, 8, 130, 12
    cv2.rectangle(frame, (bx, by), (bx+bw, by+bh), (30,50,30), -1)
    fill  = int(bw * min(state["grass_ratio"], 1.0))
    gcol  = (50, 200, 60) if state["grass_detected"] else (30, 120, 30)
    cv2.rectangle(frame, (bx, by), (bx+fill, by+bh), gcol, -1)
    cv2.rectangle(frame, (bx, by), (bx+bw, by+bh), (60, 100, 60), 1)
    cv2.putText(frame, f"Grass {int(state['grass_ratio']*100)}%",
                (bx, by+28), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (160, 240, 160), 1)

    # ── FPS ───────────────────────────────────────────────────
    cv2.putText(frame, f"{state['fps']}fps", (w-52, 48),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (90,110,90), 1)

    # ── Obstacle DANGER overlay ───────────────────────────────
    if state["obstacle"]:
        ov2 = frame.copy()
        cv2.rectangle(ov2, (0, h//2-40), (w, h//2+40), (0, 0, 180), -1)
        cv2.addWeighted(ov2, 0.65, frame, 0.35, 0, frame)
        label = f"!  {state['obstacle'].upper()} DETECTED — ROBOT STOPPED  !"
        cv2.putText(frame, label, (12, h//2+8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255,255,255), 2)
        cv2.putText(frame, f"Confidence: {state['obstacle_conf']*100:.0f}%",
                    (12, h//2+30), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220,180,180), 1)

    # ── Blade ON pulse ring (bottom-center) ───────────────────
    if state["blade_on"]:
        pulse = int(time.time() * 4) % 3
        for i in range(3):
            r = 18 + i * 8
            alpha = 1.0 - (i * 0.3) - (pulse * 0.1)
            alpha = max(0, alpha)
            col = (0, int(200 * alpha), 0)
            cv2.circle(frame, (w//2, h - 30), r, col, 2)
        cv2.putText(frame, "●", (w//2 - 5, h - 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 60), 1)

    return frame

# ══════════════════════════════════════════════════════════════
#  MAIN DETECTION LOOP  (runs in background thread)
# ══════════════════════════════════════════════════════════════
def detection_loop():
    global latest_frame_jpg

    src = state["camera_source"]
    print(f"[CAMERA] Opening source: {src}")
    cap = cv2.VideoCapture(int(src), cv2.CAP_DSHOW)
    time.sleep(2)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_BUFFERSIZE,   1)

    if not cap.isOpened():
        print("[CAMERA] Failed to open. Using blank frames.")

    fps_t = time.time()
    fps_c = 0
    state["connected"] = True

    while not stop_detection.is_set():
        ret, frame = cap.read()

        # ── Blank frame if camera not available ───────────────
        if not ret or frame is None:
            frame = np.zeros((480, 640, 3), np.uint8)
            cv2.putText(frame, "NO CAMERA SIGNAL", (140, 240),
                        cv2.FONT_HERSHEY_SIMPLEX, 1, (60, 60, 80), 2)
            time.sleep(0.1)
            # Try reconnect for IP camera
            if isinstance(src, str):
                cap.release()
                cap = cv2.VideoCapture(src)
            _encode_frame(frame)
            continue

        fps_c += 1
        if time.time() - fps_t >= 1.0:
            state["fps"] = fps_c
            fps_c = 0
            fps_t = time.time()

        # ── Greenery (HSV) ────────────────────────────────────
        grass_ratio = get_green_ratio(frame)
        state["grass_ratio"] = grass_ratio

        # ── YOLOv8 detection ──────────────────────────────────
        results     = model.predict(frame, conf=CONFIDENCE, verbose=False)
        annotated   = results[0].plot(line_width=2)

        detections        = []
        obstacle_found    = None
        obstacle_conf_val = 0.0
        grass_from_model  = False

        if results[0].boxes is not None:
            for box in results[0].boxes:
                cls_id   = int(box.cls[0])
                cls_name = model.names[cls_id].lower().replace(" ", "_")
                conf_val = float(box.conf[0])
                x1,y1,x2,y2 = [int(v) for v in box.xyxy[0]]

                detections.append({
                    "class": cls_name,
                    "conf":  round(conf_val, 2),
                    "box":   [x1, y1, x2, y2]
                })

                if "grass" in cls_name:
                    grass_from_model = True

                if cls_name in DANGER_CLASSES and conf_val > obstacle_conf_val:
                    obstacle_found    = cls_name
                    obstacle_conf_val = conf_val

        state["detections"]     = detections
        state["grass_detected"] = grass_from_model or (grass_ratio >= GRASS_RATIO_MIN)
        state["obstacle"]       = obstacle_found
        state["obstacle_conf"]  = obstacle_conf_val

        # ── Logic: blade + movement ───────────────────────────
        if state["mode"] == "AUTO":
            if obstacle_found:
                state["blade_on"]      = False
                state["moving"]        = False
                state["sim_direction"] = "STOPPED"
                _fire_alert(obstacle_found, obstacle_conf_val)
            elif state["grass_detected"]:
                state["blade_on"]      = True
                state["moving"]        = True
                state["sim_direction"] = "FORWARD"
            else:
                state["blade_on"]      = False
                state["moving"]        = True
                state["sim_direction"] = "FORWARD"

        # ── Draw HUD ──────────────────────────────────────────
        annotated = draw_hud(annotated)

        _encode_frame(annotated)
        state["frame_count"] += 1

    cap.release()
    print("[CAMERA] Released.")


def _encode_frame(frame):
    global latest_frame_jpg
    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 78])
    with frame_lock:
        latest_frame_jpg = buf.tobytes()


def _fire_alert(name: str, conf: float):
    """Add alert to log if it's a new obstacle."""
    existing = state["last_alert"]
    msg = f"{name.upper()} detected! ({conf*100:.0f}% confidence) — Robot stopped."
    if existing and name in existing:
        return   # don't spam same alert
    alert = {
        "type":    "danger",
        "message": msg,
        "time":    datetime.now().strftime("%H:%M:%S"),
        "class":   name,
    }
    state["alerts"].insert(0, alert)
    state["alerts"] = state["alerts"][:30]
    state["last_alert"] = msg
    state["alert_time"] = alert["time"]
    print(f"[ALERT] {msg}")

# ══════════════════════════════════════════════════════════════
#  FLASK ROUTES
# ══════════════════════════════════════════════════════════════

def gen_frames():
    while True:
        with frame_lock:
            jpg = latest_frame_jpg
        if jpg is None:
            time.sleep(0.05)
            continue
        yield (b"--frame\r\n"
               b"Content-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n")
        time.sleep(0.04)


@app.route("/")
def index():
    """Serve control app directly."""
    if os.path.exists("control_app.html"):
        return send_from_directory(".", "control_app.html")
    return "<h2>GrassBot Server Running — open control_app.html</h2>"


@app.route("/video_feed")
def video_feed():
    return Response(gen_frames(),
                    mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/status")
def get_status():
    return jsonify({
        "mode":           state["mode"],
        "blade_on":       state["blade_on"],
        "moving":         state["moving"],
        "grass_ratio":    state["grass_ratio"],
        "grass_detected": state["grass_detected"],
        "obstacle":       state["obstacle"],
        "obstacle_conf":  round(state["obstacle_conf"], 2),
        "last_alert":     state["last_alert"],
        "alert_time":     state["alert_time"],
        "fps":            state["fps"],
        "frame_count":    state["frame_count"],
        "direction":      state["sim_direction"],
        "detections":     state["detections"][:10],
        "alerts":         state["alerts"][:10],
    })


@app.route("/command", methods=["POST"])
def command():
    data = request.get_json(silent=True) or {}
    cmd  = str(data.get("cmd", "")).upper()

    if cmd == "START":
        state["mode"]          = "AUTO"
        state["sim_direction"] = "FORWARD"
        state["moving"]        = True
        print("[CMD] AUTO mode started")

    elif cmd == "STOP":
        state["mode"]          = "STOPPED"
        state["blade_on"]      = False
        state["moving"]        = False
        state["sim_direction"] = "STOPPED"
        state["obstacle"]      = None
        print("[CMD] STOPPED")

    elif cmd == "MANUAL":
        state["mode"]          = "MANUAL"
        state["sim_direction"] = "STOPPED"
        print("[CMD] MANUAL mode")

    elif cmd in ("FORWARD","REVERSE","LEFT","RIGHT"):
        if state["mode"] == "MANUAL":
            state["sim_direction"] = cmd
            state["moving"]        = True
            print(f"[CMD] Move → {cmd}")

    elif cmd == "MOVE_STOP":
        state["sim_direction"] = "STOPPED"
        state["moving"]        = False

    elif cmd == "BLADE_ON":
        state["blade_on"] = True
        print("[CMD] Blade ON")

    elif cmd == "BLADE_OFF":
        state["blade_on"] = False
        print("[CMD] Blade OFF")

    elif cmd == "SET_CAMERA":
        src = data.get("source", 0)
        state["camera_source"] = src
        print(f"[CMD] Camera → {src}")
        # Restart detection thread with new source
        stop_detection.set()
        time.sleep(0.5)
        stop_detection.clear()
        t = threading.Thread(target=detection_loop, daemon=True)
        t.start()

    elif cmd == "CLEAR_ALERTS":
        state["alerts"]     = []
        state["last_alert"] = None
        state["obstacle"]   = None
        print("[CMD] Alerts cleared")

    return jsonify({"ok": True, "mode": state["mode"]})


@app.route("/snapshot")
def snapshot():
    """Return current frame as single JPEG."""
    with frame_lock:
        jpg = latest_frame_jpg
    if jpg is None:
        return "No frame", 503
    from flask import make_response
    resp = make_response(jpg)
    resp.headers["Content-Type"] = "image/jpeg"
    return resp


# ══════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    # Start detection thread
    t = threading.Thread(target=detection_loop, daemon=True)
    t.start()

    # Get local IP for display
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except:
        local_ip = "localhost"

    print(f"\n[SERVER] Running!")
    print(f"  Laptop browser : http://localhost:{FLASK_PORT}")
    print(f"  Phone/tablet   : http://{local_ip}:{FLASK_PORT}")
    print(f"  Video stream   : http://{local_ip}:{FLASK_PORT}/video_feed")
    print(f"\n  Press Ctrl+C to stop\n")

    app.run(host="0.0.0.0", port=FLASK_PORT, threaded=True, debug=False)
