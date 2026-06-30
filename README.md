# Construction Site Safety Monitoring System

A production-style computer vision system designed for construction safety inspection. The system uses **YOLOv11** (for object detection & pose keypoints estimation), **ByteTrack** (multi-object tracking), and geometry rule engines to track workers and monitor for PPE and safety behavior violations.

---

## 🏗️ Architecture Pipeline

```
                    CCTV Video / Webcam / Demo
                               │
                      OpenCV Video Capture
                               │
                       Frame Preprocessing
                               │
                     YOLO Person Detection
                               │
            ┌──────────────────┴──────────────────┐
            │                                     │
     Helmet Detector                       Vest Detector
 (Custom YOLO11/Color ROI)             (Custom YOLO11/Color ROI)
            │                                     │
            └──────────────────┬──────────────────┘
                               │
                           ByteTrack
                               │
                   Worker Unique ID Tracking
                               │
        ┌──────────────────────┼──────────────────────┐
        │                      │                      │
 Restricted Zone          Unsafe Behavior          PPE Check
  (Polygon ROI)         (Pose Rule Engine)     (Helmet & Vest)
        │                      │                      │
        └──────────────────────┼──────────────────────┘
                               │
                    Violation Classification
                               │
            ┌──────────────────┼──────────────────┐
            │                  │                  │
       Screenshot          SQLite DB         Alert Engine
     (Annotated JPG)     (events.db log)     (winsound Beep)
            │                  │                  │
            └──────────────────┴──────────────────┘
                               │
                      Dashboard + Daily Report
                   (Streamlit Webapp & ReportLab)
```

---

## 📁 Folder Structure

```
construction-safety-ai/
├── datasets/                 # Placeholders for custom training images
├── models/                   # ONNX exported models
├── weights/                  # YOLO weight files (.pt)
├── training/                 # Model training scripts
│   ├── helmet_train.py
│   ├── vest_train.py
│   └── behavior_train.py
├── inference/                # Vision and core logic scripts
│   ├── main.py               # FastAPI App & Streamlit camera runner
│   ├── tracker.py            # Tracker state helper & velocity tracker
│   ├── helmet_detector.py    # YOLO Helmet detector & color-crop fallback
│   ├── vest_detector.py      # YOLO Vest detector & color-crop fallback
│   ├── zone_detector.py      # Point-in-polygon Restricted Geofencing
│   ├── behavior_detector.py  # Pose estimation behavior evaluator
│   ├── alert.py              # Visual annotator, screenshot exporter, sound beep
│   ├── logger.py             # SQLite events.db connector & metrics recorder
│   ├── report.py             # ReportLab PDF generator with Matplotlib plots
│   └── test_pipeline.py      # Integration testing file
├── dashboard/                # Frontend UI
│   └── streamlit_app.py      # Streamlit high-fidelity dashboard
├── database/                 # SQLite database storage directory
├── reports/                  # Generated PDF reports storage
├── screenshots/              # Annotated violation screenshots saved here
├── config.yaml               # System parameters & camera geofence settings
├── requirements.txt          # Python dependencies list
├── Dockerfile                # Image definition
└── docker-compose.yml        # Docker compose services orchestrator
```

---

## 🛠️ Quick Start & Installation

### Prerequisites
- Python 3.9+ or Python 3.10
- GPU (CUDA) recommended for real-time inference (system automatically falls back to CPU)

### Local Setup
1. **Clone & Open Workspace**:
   Navigate into the project workspace root directory.

2. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run Validation Tests**:
   Ensure all database logging, PDF generation, and behavior engine metrics calculate correctly:
   ```bash
   python inference/test_pipeline.py
   ```

4. **Launch Backend API Engine**:
   Start FastAPI which loads the YOLO models and captures video streams:
   ```bash
   uvicorn inference.main:app --reload --port 8000
   ```
   *Note: If no physical camera/video is found, the system runs in Synthetic Demo Mode, simulating moving workers and violations automatically.*

5. **Launch Streamlit Frontend Dashboard**:
   In a separate terminal, start the dashboard app:
   ```bash
   streamlit run dashboard/streamlit_app.py
   ```
   The dashboard will open automatically in your browser at `http://localhost:8501`.

---

## ⚙️ Configuration (`config.yaml`)

You can fully customize the system behavior:
* **`cameras`**: Add RTSP links, video paths, or local webcam IDs (`0`, `1`). Define restricted geofencing polygons and climbing barrier check lines.
* **`thresholds`**: Adjust the speed limit for detecting running, aspect ratios for detecting falling, and detection confidence limits.
* **`alerts`**: Enable or disable audible beep warnings, email recipient stubs, and Slack webhook parameters.

---

## 🐳 Docker Deployment

To launch the entire stack in containers (FastAPI + Streamlit + SQLite volume binding):

1. **Build & Run Services**:
   ```bash
   docker-compose up --build
   ```
2. **Access Interfaces**:
   - Streamlit UI Dashboard: `http://localhost:8501`
   - FastAPI REST Documentation: `http://localhost:8000/docs`

---

## 🧠 Training Custom Detectors

To train custom YOLOv11 helmet and vest models on Roboflow datasets:
1. Download custom dataset in YOLO format and place under `datasets/helmet` and `datasets/vest`.
2. Update dataset paths in the training scripts.
3. Run training:
   ```bash
   python training/helmet_train.py
   python training/vest_train.py
   ```
The scripts will train, validate, and automatically export optimized models to ONNX format.
