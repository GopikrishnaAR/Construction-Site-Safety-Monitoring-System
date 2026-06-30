import os
import cv2
import time
import yaml
import threading
import datetime
import shutil
import numpy as np
from fastapi import FastAPI, Response, UploadFile, File
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List

# Import project modules
from inference.logger import SafetyDatabase
from inference.tracker import WorkerTrackerState
from inference.helmet_detector import HelmetDetector
from inference.vest_detector import VestDetector
from inference.zone_detector import ZoneDetector
from inference.behavior_detector import BehaviorDetector
from inference.alert import AlertEngine
from inference.report import SafetyReportGenerator

app = FastAPI(title="Construction Site Safety Monitoring API", version="1.0.0")

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables for multi-camera streams
global_frames = {}  # camera_id -> current annotated frame
global_raw_frames = {}  # camera_id -> current raw frame
camera_threads = {}  # camera_id -> Thread
active_workers_count = {}  # camera_id -> current worker count
system_running = True
config = {}
db = None
alert_engine = None

# Load configuration helper
def load_config():
    global config
    config_path = "config.yaml"
    if os.path.exists(config_path):
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)
    else:
        # Fallback dictionary if config.yaml is somehow missing
        config = {
            "system": {"db_path": "database/events.db", "screenshots_dir": "screenshots", "reports_dir": "reports"},
            "models": {"person_model": "yolo11n.pt", "pose_model": "yolo11n-pose.pt"},
            "thresholds": {"confidence": {"person": 0.5, "pose": 0.5, "helmet": 0.55, "vest": 0.55},
                           "behavior": {"running_speed": 15.0, "running_window": 5, "fall_aspect_ratio": 1.3, "fall_angle_threshold": 30.0}},
            "alerts": {"enable_sound": True, "enable_email": False, "enable_slack": False}
        }

# Initializing global modules
load_config()
db = SafetyDatabase(db_path=config["system"]["db_path"])
alert_engine = AlertEngine(config["alerts"])

# Check and download models on start
try:
    from ultralytics import YOLO
    print("[INFO] Pre-loading YOLOv11 weights...")
    # These will download models if they do not exist locally
    _ = YOLO(config["models"]["person_model"])
    _ = YOLO(config["models"]["pose_model"])
except Exception as e:
    print(f"[WARNING] Could not pre-load YOLO models: {e}. Camera feeds will use Synthetic Mode.")

class SyntheticFrameGenerator:
    """Generates synthetic CCTV frames simulating a construction site for demo & fallback."""
    def __init__(self, camera_name, zone_polygon, barrier_line):
        self.camera_name = camera_name
        self.zone_polygon = np.array(zone_polygon, dtype=np.int32)
        self.barrier_line = barrier_line
        self.width = 640
        self.height = 480
        self.frame_idx = 0
        
        # Define simulation entities (workers)
        # Each worker has a path, speed, ppe status, and behavior
        self.workers = [
            {
                "id": 1,
                "color": (255, 100, 100),
                "has_helmet": True,
                "has_vest": True,
                "path_type": "safe",
                "x": 100, "y": 200
            },
            {
                "id": 3, # Violates: No Helmet, enters Restricted Zone
                "color": (100, 255, 100),
                "has_helmet": False,
                "has_vest": True,
                "path_type": "restricted",
                "x": 300, "y": 180
            },
            {
                "id": 4, # Violates: No Vest, runs across site
                "color": (100, 100, 255),
                "has_helmet": True,
                "has_vest": False,
                "path_type": "running",
                "x": 50, "y": 380
            },
            {
                "id": 7, # Violates: Falls down
                "color": (255, 255, 100),
                "has_helmet": False,
                "has_vest": False,
                "path_type": "falling",
                "x": 500, "y": 350
            }
        ]

    def read(self):
        # Create grid background simulating a concrete floor
        frame = np.ones((self.height, self.width, 3), dtype=np.uint8) * 45  # Dark gray site
        for y in range(0, self.height, 40):
            cv2.line(frame, (0, y), (self.width, y), (55, 55, 55), 1)
        for x in range(0, self.width, 40):
            cv2.line(frame, (x, 0), (x, self.height), (55, 55, 55), 1)

        # Draw structural scaffolding (simple brown lines)
        cv2.rectangle(frame, (450, 50), (620, 250), (42, 63, 85), 3)
        cv2.putText(frame, "SCAFFOLDING ZONE", (460, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (120, 150, 180), 1)
        
        # Update simulation frame index
        self.frame_idx += 1
        t = self.frame_idx * 0.05  # simulated time variable
        
        bboxes = []
        keypoints_list = []
        ids = []
        helmet_statuses = []
        vest_statuses = []
        
        for w in self.workers:
            # Simple motion logic based on path_type
            if w["path_type"] == "safe":
                # Circle around scaffold
                w["x"] = int(250 + 100 * np.cos(t * 0.5))
                w["y"] = int(180 + 40 * np.sin(t * 0.5))
            elif w["path_type"] == "restricted":
                # Slowly walks straight into the danger zone and back out
                # The zone is around y: 300 to 470
                w["x"] = int(300 + 120 * np.sin(t * 0.3))
                w["y"] = int(280 + 130 * np.cos(t * 0.3))
            elif w["path_type"] == "running":
                # Rapidly dashes back and forth horizontally
                w["x"] = int(320 + 260 * np.sin(t * 2.0))
                w["y"] = 390
            elif w["path_type"] == "falling":
                # Worker walks near scaffolding, then suddenly falls horizontal
                w["x"] = int(500 + 40 * np.cos(t * 0.2))
                cycle = int(t / 2.0) % 2
                if cycle == 0:
                    # Standing
                    w["y"] = 350
                else:
                    # Falling down
                    w["y"] = 380

            # Form bounding boxes
            w_w, w_h = 45, 90
            
            # Adjust box for falling
            if w["path_type"] == "falling" and int(t / 2.0) % 2 == 1:
                # Falling: box becomes wider than tall
                w_w, w_h = 95, 35
                
            x1 = int(w["x"] - w_w/2)
            y1 = int(w["y"] - w_h/2)
            x2 = int(w["x"] + w_w/2)
            y2 = int(w["y"] + w_h/2)
            
            # Clip bounds
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(self.width, x2), min(self.height, y2)
            
            # Save bboxes and tracks
            bboxes.append([x1, y1, x2, y2, 0.95]) # format [x1,y1,x2,y2,conf]
            ids.append(w["id"])
            helmet_statuses.append(w["has_helmet"])
            vest_statuses.append(w["has_vest"])
            
            # Generate mock pose keypoints (17 points: nose, joints)
            # Center of hips is w["x"], w["y"]
            # Generate static or falling layout
            kp = np.zeros((17, 3))
            is_fallen = (w["path_type"] == "falling" and int(t / 2.0) % 2 == 1)
            
            if is_fallen:
                # Horizontal pose layout
                kp[0] = [w["x"] - 40, w["y"], 0.9] # nose
                kp[5] = [w["x"] - 20, w["y"] - 10, 0.9] # L Shoulder
                kp[6] = [w["x"] - 20, w["y"] + 10, 0.9] # R Shoulder
                kp[11] = [w["x"] + 20, w["y"] - 5, 0.9] # L Hip
                kp[12] = [w["x"] + 20, w["y"] + 5, 0.9] # R Hip
                kp[15] = [w["x"] + 45, w["y"] - 5, 0.9] # L Ankle
                kp[16] = [w["x"] + 45, w["y"] + 5, 0.9] # R Ankle
            else:
                # Vertical pose layout
                kp[0] = [w["x"], w["y"] - 40, 0.9] # nose
                kp[5] = [w["x"] - 15, w["y"] - 25, 0.9] # L Shoulder
                kp[6] = [w["x"] + 15, w["y"] - 25, 0.9] # R Shoulder
                kp[11] = [w["x"] - 10, w["y"] + 10, 0.9] # L Hip
                kp[12] = [w["x"] + 10, w["y"] + 10, 0.9] # R Hip
                kp[15] = [w["x"] - 12, w["y"] + 40, 0.9] # L Ankle
                kp[16] = [w["x"] + 12, w["y"] + 40, 0.9] # R Ankle
                
            keypoints_list.append(kp)

        # Draw scene labels
        cv2.putText(frame, f"SYNTHETIC CCTV FEED: {self.camera_name.upper()}", (15, 25), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 2, cv2.LINE_AA)
        
        cv2.putText(frame, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), (460, 25), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1, cv2.LINE_AA)

        return True, frame, bboxes, ids, keypoints_list, helmet_statuses, vest_statuses

def camera_stream_loop(cam_config):
    """Orchestrates OpenCV capture loop with safety detection pipeline."""
    global global_frames, global_raw_frames, active_workers_count, system_running
    
    camera_id = cam_config["id"]
    camera_name = cam_config["name"]
    source = cam_config["source"]
    zone_polygon = cam_config["zone_polygon"]
    barrier_line = cam_config["barrier_line"]
    
    # Initialize detector instances
    tracker_state = WorkerTrackerState(cooldown_seconds=30)
    helmet_det = HelmetDetector(model_path=config["models"]["helmet_model"])
    vest_det = VestDetector(model_path=config["models"]["vest_model"])
    zone_det = ZoneDetector(polygon_coords=zone_polygon)
    behavior_det = BehaviorDetector(
        running_speed_threshold=config["thresholds"]["behavior"]["running_speed"],
        fall_ratio_threshold=config["thresholds"]["behavior"]["fall_aspect_ratio"],
        fall_angle_threshold=config["thresholds"]["behavior"]["fall_angle_threshold"]
    )
    
    # Try to open actual video/webcam
    real_stream = False
    cap = None
    yolo_model = None
    yolo_pose = None
    
    # Check if source is a digit string (e.g. "0") and cast it to int for webcam support
    actual_source = source
    if isinstance(source, str) and source.strip().isdigit():
        actual_source = int(source.strip())
        
    # Check if we can run real YOLO inference
    try:
        from ultralytics import YOLO
        yolo_model = YOLO(config["models"]["person_model"])
        yolo_pose = YOLO(config["models"]["pose_model"])
        # Attempt to open video
        if isinstance(actual_source, str) and not os.path.exists(actual_source) and not actual_source.startswith("rtsp://"):
            print(f"[WARNING] Source file {actual_source} not found. Running {camera_name} in OFFLINE mode (No Device Connected).")
        else:
            cap = cv2.VideoCapture(actual_source)
            if cap.isOpened():
                real_stream = True
                print(f"[INFO] Successfully connected to live video feed for {camera_name}")
            else:
                print(f"[WARNING] OpenCV failed to open source {actual_source}. Running {camera_name} in OFFLINE mode.")
    except Exception as e:
        print(f"[WARNING] Error connecting to camera {camera_name}: {e}. Running in OFFLINE mode.")

    frame_count = 0
    
    while system_running:
        # Check if camera still exists in config (dynamic camera removal)
        current_cam_cfg = next((c for c in config.get("cameras", []) if c["id"] == camera_id), None)
        if current_cam_cfg is None:
            print(f"[INFO] Camera {camera_name} (ID: {camera_id}) was removed. Terminating stream thread.")
            break
            
        # Hot-reload geofence polygon if updated in config
        new_polygon = current_cam_cfg.get("zone_polygon", [])
        if len(new_polygon) > 0:
            new_poly_arr = np.array(new_polygon, dtype=np.int32)
            if not np.array_equal(zone_det.polygon, new_poly_arr):
                zone_det.polygon = new_poly_arr
                print(f"[INFO] Hot-reloaded restricted zone polygon for camera: {camera_name}")
                
        # Hot-reload barrier line if updated in config
        barrier_line = current_cam_cfg.get("barrier_line", barrier_line)

        bboxes = []
        track_ids = []
        keypoints = []
        mock_helmets = []
        mock_vests = []
        
        if real_stream and cap is not None:
            ret, raw_frame = cap.read()
            if not ret:
                # Video ended, loop it
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue
                
            frame_count += 1
            # Resize frame to standard processing size
            raw_frame = cv2.resize(raw_frame, (640, 480))
            frame_to_process = raw_frame.copy()
            
            # Run YOLO Person Track (using built-in ByteTrack)
            try:
                # Track people (class 0 in COCO is person)
                # We skip frames to optimize processing speed: process every 2nd frame
                track_results = yolo_model.track(frame_to_process, persist=True, classes=[0], verbose=False, conf=config["thresholds"]["confidence"]["person"])
                
                if track_results and len(track_results) > 0 and track_results[0].boxes.id is not None:
                    boxes = track_results[0].boxes.xyxy.cpu().numpy()
                    confs = track_results[0].boxes.conf.cpu().numpy()
                    track_ids = track_results[0].boxes.id.cpu().numpy().astype(int)
                    
                    for i, box in enumerate(boxes):
                        bboxes.append([box[0], box[1], box[2], box[3], confs[i]])
                
                # Run Pose estimation to get skeleton details
                pose_results = yolo_pose(frame_to_process, verbose=False, conf=config["thresholds"]["confidence"]["pose"])
                if pose_results and len(pose_results) > 0:
                    # Get pose keypoints: shape (N, 17, 3)
                    keypoints = pose_results[0].keypoints.data.cpu().numpy()
            except Exception as e:
                # If YOLO tracking/inference errors, fallback to dummy lists
                pass
        else:
            # Offline / No Device Connected Mode
            # Generate static "NO DEVICE CONNECTED" frame
            frame_to_process = np.ones((480, 640, 3), dtype=np.uint8) * 35  # Dark background
            
            # Draw grid lines for site blueprint effect
            for y in range(0, 480, 40):
                cv2.line(frame_to_process, (0, y), (640, y), (50, 50, 50), 1)
            for x in range(0, 640, 40):
                cv2.line(frame_to_process, (x, 0), (x, 480), (50, 50, 50), 1)
                
            # Draw offline screen details
            cv2.putText(frame_to_process, "⚠️ NO DEVICE CONNECTED", (150, 220), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 0, 255), 2, cv2.LINE_AA)
            cv2.putText(frame_to_process, f"Camera Name: {camera_name}", (180, 260), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (180, 180, 180), 1, cv2.LINE_AA)
            cv2.putText(frame_to_process, "Status: Disconnected / Stream Offline", (140, 290), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (120, 120, 120), 1, cv2.LINE_AA)
            cv2.putText(frame_to_process, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), (460, 25), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (120, 120, 120), 1, cv2.LINE_AA)
            
            raw_frame = frame_to_process.copy()
            time.sleep(0.1) # Prevent CPU spinning
            
        annotated_frame = frame_to_process.copy()
        
        # 1. Draw Static Zones
        zone_violation = any(zone_det.is_inside_zone(box[:4]) for box in bboxes)
        annotated_frame = zone_det.draw_zone(annotated_frame, active_violation=zone_violation)
        # Draw barrier line
        cv2.line(annotated_frame, tuple(barrier_line["start"]), tuple(barrier_line["end"]), (255, 0, 255), 2)
        cv2.putText(annotated_frame, "BARRIER HAZARD LINE", (barrier_line["start"][0], barrier_line["start"][1] - 8), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 0, 255), 1)

        active_violations_in_frame = False
        workers_in_frame = len(track_ids)
        active_workers_count[camera_id] = workers_in_frame
        
        # Update database with daily worker count peak
        db.update_worker_count(workers_in_frame)

        # 2. Process each tracked worker
        for i, worker_id in enumerate(track_ids):
            bbox = bboxes[i][:4] # [x1, y1, x2, y2]
            conf = bboxes[i][4]
            
            # A. Calculate movement speed
            centroid = (int((bbox[0] + bbox[2])/2), int((bbox[1] + bbox[3])/2))
            speed = tracker_state.update_position(worker_id, centroid)
            
            # B. Get keypoints for this worker (match box centers)
            worker_kp = None
            if len(keypoints) > 0:
                # Find the keypoint skeleton that has a centroid closest to our bbox centroid
                distances = []
                for kp_set in keypoints:
                    kp_visible = kp_set[kp_set[:, 2] > 0.3]
                    if len(kp_visible) > 0:
                        kp_center = np.mean(kp_visible[:, :2], axis=0)
                        dist = np.linalg.norm(np.array(centroid) - kp_center)
                        distances.append(dist)
                    else:
                        distances.append(9999.0)
                if len(distances) > 0 and min(distances) < 100.0:
                    worker_kp = keypoints[np.argmin(distances)]

            # C. Check PPE Violations (Helmet & Vest)
            if not real_stream:
                # Read mocked statuses from synthetic generator
                has_helmet = mock_helmets[i]
                has_vest = mock_vests[i]
                helmet_conf = 0.94
                vest_conf = 0.91
            else:
                # Run actual detectors
                has_helmet, helmet_conf = helmet_det.detect(raw_frame, bbox, worker_id)
                has_vest, vest_conf = vest_det.detect(raw_frame, bbox, worker_id)
            
            # D. Check Zone Intrusion
            in_zone = zone_det.is_inside_zone(bbox)
            
            # E. Check Unsafe Behaviors
            behavior_type, behavior_conf, behavior_detail = behavior_det.analyze_pose(bbox, worker_kp, speed, barrier_line)
            
            # F. Annotate visual feedback on frame
            # Colors: Green for fully compliant worker, Red for violation
            is_compliant = has_helmet and has_vest and not in_zone and (behavior_type is None)
            box_color = (0, 255, 0) if is_compliant else (0, 0, 255)
            
            # Draw person box and ID
            cv2.rectangle(annotated_frame, (int(bbox[0]), int(bbox[1])), (int(bbox[2]), int(bbox[3])), box_color, 2)
            cv2.putText(annotated_frame, f"Worker {worker_id}", (int(bbox[0]), int(bbox[1]) - 8), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, box_color, 2)
            
            # Draw Skeleton
            if worker_kp is not None:
                annotated_frame = behavior_det.draw_skeleton(annotated_frame, worker_kp)

            # G. Log & Trigger Alerts
            # Check helmet missing
            if not has_helmet:
                active_violations_in_frame = True
                if tracker_state.should_alert(worker_id, "Helmet Missing"):
                    shot_path = alert_engine.save_violation_screenshot(annotated_frame, worker_id, "Helmet Missing", camera_id)
                    db.log_event(worker_id, "Helmet Missing", helmet_conf, camera_id, "Medium", shot_path)
                    alert_engine.trigger_beep()
                    alert_engine.send_external_notifications(worker_id, "Helmet Missing", helmet_conf, camera_name, "Medium")
                    
            # Check vest missing
            if not has_vest:
                active_violations_in_frame = True
                if tracker_state.should_alert(worker_id, "Vest Missing"):
                    shot_path = alert_engine.save_violation_screenshot(annotated_frame, worker_id, "Vest Missing", camera_id)
                    db.log_event(worker_id, "Vest Missing", vest_conf, camera_id, "Medium", shot_path)
                    alert_engine.trigger_beep()
                    alert_engine.send_external_notifications(worker_id, "Vest Missing", vest_conf, camera_name, "Medium")

            # Check Zone Intrusion
            if in_zone:
                active_violations_in_frame = True
                if tracker_state.should_alert(worker_id, "Restricted Zone Entry"):
                    shot_path = alert_engine.save_violation_screenshot(annotated_frame, worker_id, "Restricted Zone Entry", camera_id)
                    db.log_event(worker_id, "Restricted Zone Entry", 0.98, camera_id, "High", shot_path)
                    alert_engine.trigger_beep()
                    alert_engine.send_external_notifications(worker_id, "Restricted Zone Entry", 0.98, camera_name, "High")

            # Check Unsafe Behavior
            if behavior_type is not None:
                active_violations_in_frame = True
                severity = "High" if behavior_type in ["Falling", "Climbing Barrier"] else ("Medium" if behavior_type == "Sitting on Edge" else "Low")
                
                # Draw text warning above the worker's bounding box
                cv2.putText(annotated_frame, f"WARNING: {behavior_type.upper()}!", 
                            (int(bbox[0]), int(bbox[3]) + 15), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 2)
                
                if tracker_state.should_alert(worker_id, behavior_type):
                    shot_path = alert_engine.save_violation_screenshot(annotated_frame, worker_id, behavior_type, camera_id)
                    db.log_event(worker_id, behavior_type, behavior_conf, camera_id, severity, shot_path)
                    alert_engine.trigger_beep()
                    alert_engine.send_external_notifications(worker_id, behavior_type, behavior_conf, camera_name, severity)

        # Cleanup disappeared tracks
        tracker_state.clean_old_tracks(track_ids)
        
        # Update global frame buffers
        global_frames[camera_id] = annotated_frame
        global_raw_frames[camera_id] = raw_frame

    # Cleanup camera capture
    if cap is not None:
        cap.release()

@app.on_event("startup")
def startup_event():
    """Initializes and runs the threads for each camera stream."""
    global camera_threads, system_running
    system_running = True
    for cam in config.get("cameras", []):
        t = threading.Thread(target=camera_stream_loop, args=(cam,), daemon=True)
        t.start()
        camera_threads[cam["id"]] = t
        print(f"[INFO] Started monitoring thread for camera: {cam['name']} (ID: {cam['id']})")

@app.on_event("shutdown")
def shutdown_event():
    """Stops the monitoring pipeline threads."""
    global system_running
    system_running = False
    for cam_id, t in camera_threads.items():
        t.join(timeout=1.0)
    print("[INFO] Safety Monitoring API shut down completed.")

# API ENDPOINTS

@app.get("/api/status")
def get_system_status():
    """Gets aggregate daily and current system statuses."""
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    stats = db.get_daily_stats(today)
    
    # Form camera summaries
    cams = []
    for c in config.get("cameras", []):
        c_id = c["id"]
        cams.append({
            "id": c_id,
            "name": c["name"],
            "active_workers": active_workers_count.get(c_id, 0),
            "status": "online" if c_id in global_frames else "offline"
        })
        
    return {
        "status": "operational",
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cameras": cams,
        "daily_stats": stats
    }

@app.get("/api/events")
def get_events_list(camera_id: str = None, violation_type: str = None, severity: str = None, limit: int = 100):
    """Retrieves list of logged safety violation events."""
    events_df = db.get_events(camera_id, violation_type, severity, limit)
    return events_df.to_dict(orient="records")

@app.get("/api/report")
def generate_report_pdf():
    """Generates the daily safety report PDF and downloads it."""
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    generator = SafetyReportGenerator(db_path=config["system"]["db_path"], reports_dir=config["system"]["reports_dir"])
    report_path = generator.generate_pdf_report(today, db)
    
    # Return file stream
    with open(report_path, "rb") as f:
        pdf_bytes = f.read()
        
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=Safety_Report_{today}.pdf"}
    )

@app.get("/api/config")
def get_system_config():
    """Returns current config settings."""
    return config

class PolygonCoord(BaseModel):
    x: int
    y: int

class UpdateZoneRequest(BaseModel):
    camera_id: str
    polygon: List[PolygonCoord]

@app.post("/api/set-zone")
def update_restricted_zone(req: UpdateZoneRequest):
    """Updates restricted polygon coordinates for a given camera stream in real time."""
    global config
    for c in config.get("cameras", []):
        if c["id"] == req.camera_id:
            coords = [[pt.x, pt.y] for pt in req.polygon]
            c["zone_polygon"] = coords
            
            # Save configuration back to config.yaml
            with open("config.yaml", "w") as f:
                yaml.safe_dump(config, f)
                
            return {"status": "success", "message": f"Updated restricted zone polygon for {req.camera_id} in real time."}
            
    return {"status": "error", "message": f"Camera {req.camera_id} not found."}

class BarrierLineModel(BaseModel):
    start: List[int]
    end: List[int]

class CameraConfigModel(BaseModel):
    id: str
    name: str
    source: str
    type: str
    zone_polygon: List[List[int]]
    barrier_line: BarrierLineModel

@app.post("/api/cameras")
def add_camera(cam: CameraConfigModel):
    """Dynamically adds a camera and starts its monitoring thread."""
    global config, camera_threads
    
    # Check if ID already exists
    for existing_cam in config.get("cameras", []):
        if existing_cam["id"] == cam.id:
            return {"status": "error", "message": f"Camera with ID '{cam.id}' already exists."}
            
    # Parse Pydantic model to dictionary
    new_cam_dict = {
        "id": cam.id,
        "name": cam.name,
        "source": cam.source,
        "type": cam.type,
        "zone_polygon": cam.zone_polygon,
        "barrier_line": {
            "start": cam.barrier_line.start,
            "end": cam.barrier_line.end
        }
    }
    
    # Add to config
    config.setdefault("cameras", []).append(new_cam_dict)
    
    # Save to config.yaml
    with open("config.yaml", "w") as f:
        yaml.safe_dump(config, f)
        
    # Start stream thread
    t = threading.Thread(target=camera_stream_loop, args=(new_cam_dict,), daemon=True)
    t.start()
    camera_threads[cam.id] = t
    
    print(f"[INFO] Dynamically started monitoring thread for new camera: {cam.name} (ID: {cam.id})")
    return {"status": "success", "message": f"Camera '{cam.name}' added. Monitoring stream initialized."}

@app.delete("/api/cameras/{camera_id}")
def delete_camera(camera_id: str):
    """Dynamically deletes a camera and schedules its thread for shutdown."""
    global config, camera_threads
    
    camera_found = False
    for i, existing_cam in enumerate(config.get("cameras", [])):
        if existing_cam["id"] == camera_id:
            config["cameras"].pop(i)
            camera_found = True
            break
            
    if not camera_found:
        return {"status": "error", "message": f"Camera with ID '{camera_id}' not found."}
        
    # Save config.yaml
    with open("config.yaml", "w") as f:
        yaml.safe_dump(config, f)
        
    # Clean up global caches so front-end does not request offline buffers
    global_frames.pop(camera_id, None)
    global_raw_frames.pop(camera_id, None)
    active_workers_count.pop(camera_id, None)
        
    # Remove thread handle (loop exits on next iteration when config camera list check fails)
    camera_threads.pop(camera_id, None)
        
    print(f"[INFO] Camera ID '{camera_id}' removed from configuration. Stream thread scheduled for stop.")
    return {"status": "success", "message": f"Camera '{camera_id}' deleted. Stream thread shutting down."}

class UpdateAlertsRequest(BaseModel):
    enable_sound: bool
    enable_email: bool
    enable_slack: bool
    email_recipient: str
    slack_webhook_url: str

@app.post("/api/set-alerts")
def update_alerts_config(req: UpdateAlertsRequest):
    """Updates alerts configuration dynamically in real time."""
    global config, alert_engine
    config["alerts"] = {
        "enable_sound": req.enable_sound,
        "enable_email": req.enable_email,
        "enable_slack": req.enable_slack,
        "email_recipient": req.email_recipient,
        "slack_webhook_url": req.slack_webhook_url
    }
    # Save to config.yaml
    with open("config.yaml", "w") as f:
        yaml.safe_dump(config, f)
        
    # Hot-swap alert engine settings
    alert_engine.enable_sound = req.enable_sound
    alert_engine.enable_email = req.enable_email
    alert_engine.enable_slack = req.enable_slack
    alert_engine.email_recipient = req.email_recipient
    alert_engine.slack_webhook_url = req.slack_webhook_url
    
    print("[INFO] Hot-swapped Alerts Configuration in real-time.")
    return {"status": "success", "message": "Alert configuration updated and applied successfully in real time."}

@app.get("/api/live-frame/{camera_id}")
def stream_live_frame(camera_id: str):
    """Streams live annotated frames as MJPEG multipart response."""
    def generate_frames():
        while True:
            frame = global_frames.get(camera_id)
            if frame is None:
                # Draw black image if stream is starting
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(frame, "Stream Loading...", (180, 240), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
            
            ret, buffer = cv2.imencode('.jpg', frame)
            if not ret:
                time.sleep(0.05)
                continue
                
            frame_bytes = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            time.sleep(0.04) # Cap stream frame rate at ~25 FPS
            
    return StreamingResponse(generate_frames(), media_type="multipart/x-mixed-replace; boundary=frame")

@app.post("/api/upload-video")
def upload_video(file: UploadFile = File(...)):
    """Saves an uploaded video file to the local videos/ directory."""
    try:
        os.makedirs("videos", exist_ok=True)
        safe_name = file.filename.replace(" ", "_").lower()
        save_path = os.path.join("videos", f"uploaded_{safe_name}")
        
        with open(save_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        return {
            "status": "success",
            "file_path": save_path,
            "filename": file.filename
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}
