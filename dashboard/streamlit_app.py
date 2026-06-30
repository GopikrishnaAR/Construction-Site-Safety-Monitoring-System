import os
import streamlit as st
import pandas as pd
import datetime
import requests
import matplotlib.pyplot as plt
import numpy as np

# Set page config with premium theme settings
st.set_page_config(
    page_title="Construction Site Safety Dashboard",
    page_icon="🚧",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium styling via CSS
st.markdown("""
    <style>
        /* General background and fonts */
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&display=swap');
        
        html, body, [class*="css"] {
            font-family: 'Outfit', sans-serif;
        }
        
        /* Metric Card styling */
        .metric-card {
            background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
            border: 1px solid #334155;
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1);
            transition: all 0.3s ease;
        }
        .metric-card:hover {
            transform: translateY(-2px);
            border-color: #475569;
            box-shadow: 0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1);
        }
        .metric-label {
            font-size: 0.85rem;
            color: #94a3b8;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            margin-bottom: 8px;
        }
        .metric-value {
            font-size: 2.2rem;
            font-weight: 800;
            color: #f8fafc;
            line-height: 1;
        }
        .metric-sub {
            font-size: 0.75rem;
            color: #64748b;
            margin-top: 6px;
        }
        
        /* Danger Alerts Panel */
        .alert-box {
            background-color: #7f1d1d;
            border-left: 5px solid #ef4444;
            color: #fecaca;
            padding: 15px;
            border-radius: 6px;
            margin-bottom: 12px;
        }
        
        .success-box {
            background-color: #064e3b;
            border-left: 5px solid #10b981;
            color: #d1fae5;
            padding: 15px;
            border-radius: 6px;
            margin-bottom: 12px;
        }
        
        /* App branding headers */
        .app-header {
            background: linear-gradient(90deg, #1e3a8a 0%, #0d9488 100%);
            color: white;
            padding: 16px 24px;
            border-radius: 12px;
            margin-bottom: 24px;
            box-shadow: 0 4px 10px rgba(0, 0, 0, 0.15);
        }
    </style>
""", unsafe_allow_html=True)

# Define API URL (FastAPI backend)
API_URL = "http://localhost:8000"

# Fetch systems status helper
def get_system_status():
    try:
        response = requests.get(f"{API_URL}/api/status", timeout=2)
        if response.status_code == 200:
            return response.json()
    except Exception:
        pass
    
    # Return offline status if FastAPI server is not active/running
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    return {
        "status": "offline",
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cameras": [],
        "daily_stats": {
            "date": today,
            "total_workers": 0,
            "total_violations": 0,
            "compliance_rate": 100.0
        }
    }

# Fetch logged events helper
def get_events(camera_id=None, violation_type=None, severity=None, limit=100):
    try:
        params = {}
        if camera_id and camera_id != "All":
            params["camera_id"] = camera_id
        if violation_type and violation_type != "All":
            params["violation_type"] = violation_type
        if severity and severity != "All":
            params["severity"] = severity
        if limit:
            params["limit"] = limit
            
        response = requests.get(f"{API_URL}/api/events", params=params, timeout=2)
        if response.status_code == 200:
            return pd.DataFrame(response.json())
    except Exception:
        pass
    
    # Direct database import fallback to read without FastAPI
    try:
        from inference.logger import SafetyDatabase
        db_fallback = SafetyDatabase()
        cam_filter = None if camera_id == "All" else camera_id
        viol_filter = None if violation_type == "All" else violation_type
        sev_filter = None if severity == "All" else severity
        return db_fallback.get_events(cam_filter, viol_filter, sev_filter, limit=limit)
    except Exception:
        # Final dummy dataframe
        return pd.DataFrame(columns=["id", "timestamp", "worker_id", "violation_type", "confidence", "camera_id", "severity", "screenshot_path"])

# Header Branding
st.markdown("""
    <div class="app-header">
        <h1 style="margin:0; font-size:2rem; font-weight:800; letter-spacing:-0.5px;">🚧 AI Construction Safety Monitoring</h1>
        <p style="margin:4px 0 0 0; font-size:0.95rem; opacity:0.85; font-weight:300;">Real-time PPE Detection, Geofencing Intrusion & Worker Behavior Analysis</p>
    </div>
""", unsafe_allow_html=True)

# Get status
status_data = get_system_status()
stats = status_data["daily_stats"]

# Dashboard Top Stats Row
col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">👷 Active Workers</div>
            <div class="metric-value">{sum(c['active_workers'] for c in status_data['cameras'])}</div>
            <div class="metric-sub">Across all camera feeds</div>
        </div>
    """, unsafe_allow_html=True)

with col2:
    compliance_color = "#10b981" if stats['compliance_rate'] >= 90 else ("#f59e0b" if stats['compliance_rate'] >= 75 else "#ef4444")
    st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">🛡️ Compliance Rating</div>
            <div class="metric-value" style="color: {compliance_color};">{stats['compliance_rate']}%</div>
            <div class="metric-sub">Today's aggregate safety rating</div>
        </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">🚨 Total Violations</div>
            <div class="metric-value" style="color: #ef4444;">{stats['total_violations']}</div>
            <div class="metric-sub">Safety infractions today</div>
        </div>
    """, unsafe_allow_html=True)

with col4:
    server_status = status_data["status"]
    status_style = "color:#10b981" if "operational" in server_status else "color:#f59e0b"
    st.markdown(f"""
        <div class="metric-card">
            <div class="metric-label">💻 Core System Engine</div>
            <div class="metric-value" style="font-size: 1.5rem; margin-top: 10px; {status_style}">{server_status.upper()}</div>
            <div class="metric-sub">API Endpoint status</div>
        </div>
    """, unsafe_allow_html=True)

st.write("")

# Main Columns
main_col, alert_col = st.columns([3, 2])

with main_col:
    st.subheader("🎥 Live Feed Monitor")
    
    # Camera Selector
    cam_options = {c["name"]: c["id"] for c in status_data["cameras"]}
    
    # Handle dynamic redirection from other tabs (like video upload)
    if "temp_camera_select" in st.session_state and st.session_state["temp_camera_select"] in cam_options:
        st.session_state["selected_camera_source"] = st.session_state["temp_camera_select"]
        del st.session_state["temp_camera_select"]
        
    # Initialize session state for camera source if not present
    if "selected_camera_source" not in st.session_state or st.session_state["selected_camera_source"] not in cam_options:
        st.session_state["selected_camera_source"] = list(cam_options.keys())[0] if cam_options else None
        
    selected_cam_name = st.selectbox("Select Camera Source", list(cam_options.keys()), key="selected_camera_source")
    selected_cam_id = cam_options[selected_cam_name]
    
    # Video streaming box
    # If FastAPI server is active, we can stream directly via HTML MJPEG response
    if "operational" in server_status:
        stream_url = f"{API_URL}/api/live-frame/{selected_cam_id}"
        st.image(stream_url, use_container_width=True, caption=f"Live feed: {selected_cam_name}")
    else:
        st.warning("FastAPI backend is offline. Launch FastAPI (uvicorn inference.main:app) to connect to live stream.")
        # Render a mock canvas
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.set_facecolor('#202020')
        ax.text(0.5, 0.5, 'CCTV Stream Offline\n(Waiting for Backend Connection)', 
                horizontalalignment='center', verticalalignment='center',
                fontsize=14, color='#888888')
        ax.axis('off')
        st.pyplot(fig)
        plt.close()

with alert_col:
    st.subheader("⚠️ Real-Time Alerts")
    
    # Fetch events
    df_alerts = get_events(limit=5)
    
    if not df_alerts.empty:
        # Display the latest alert prominently
        latest = df_alerts.iloc[0]
        st.markdown(f"""
            <div class="alert-box">
                <h4 style="margin:0 0 5px 0;">🔴 Safety Breach Detected</h4>
                <strong>Violation:</strong> {latest['violation_type']}<br/>
                <strong>Worker ID:</strong> Worker {latest['worker_id']}<br/>
                <strong>Severity:</strong> {latest['severity']}<br/>
                <strong>Time:</strong> {latest['timestamp']}<br/>
                <strong>Confidence:</strong> {latest['confidence']:.1%}
            </div>
        """, unsafe_allow_html=True)
        
        # Display list of last 5 violations
        st.write("Recent events list:")
        for idx, row in df_alerts.iterrows():
            badge = "🔴" if row['severity'] == "High" else "🟡"
            st.write(f"{badge} **{row['timestamp']}**: Worker {row['worker_id']} - *{row['violation_type']}* (Severity: {row['severity']})")
    else:
        st.markdown("""
            <div class="success-box">
                <h4 style="margin:0 0 5px 0;">🟢 Site Status Clear</h4>
                All active workers are currently compliant.
            </div>
        """, unsafe_allow_html=True)

st.write("---")

# Bottom section: Logs, Reports, Config
tab_logs, tab_reports, tab_config, tab_upload = st.tabs(["📝 Incident Logs & Screenshots", "📊 Analytics & Report Center", "🔧 Geofencing & Settings", "🎥 Upload CCTV Visuals"])

with tab_logs:
    st.subheader("Site Safety Violation Ledger")
    
    # Filters
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        cameras_list = ["All"] + [c["id"] for c in status_data["cameras"]]
        filter_cam = st.selectbox("Filter Camera", cameras_list)
    with col_f2:
        violations_list = ["All", "Helmet Missing", "Vest Missing", "Restricted Zone Entry", "Running", "Falling", "Climbing Barrier", "Sitting on Edge"]
        filter_viol = st.selectbox("Filter Violation", violations_list)
    with col_f3:
        severity_list = ["All", "High", "Medium", "Low"]
        filter_sev = st.selectbox("Filter Severity", severity_list)
        
    df_logs = get_events(filter_cam, filter_viol, filter_sev)
    
    if not df_logs.empty:
        col_table, col_viewer = st.columns([3, 2])
        
        with col_table:
            # Clean dataframe for rendering
            df_display = df_logs.copy()
            df_display = df_display[["timestamp", "worker_id", "violation_type", "camera_id", "severity", "confidence"]]
            st.dataframe(df_display, use_container_width=True, height=350)
            
        with col_viewer:
            st.write("🖼️ Screenshot Visual Viewer")
            selected_row = st.selectbox("Select incident record to view screenshot:", 
                                        options=df_logs.index,
                                        format_func=lambda idx: f"ID {df_logs.loc[idx, 'id']} | Worker {df_logs.loc[idx, 'worker_id']} | {df_logs.loc[idx, 'violation_type']}")
            
            img_path = df_logs.loc[selected_row, 'screenshot_path']
            if img_path and os.path.exists(img_path):
                st.image(img_path, caption=f"Annotated screenshot of incident", use_container_width=True)
            else:
                st.info("No screenshot image file available for this record (possibly deleted or using mock DB).")
    else:
        st.info("No safety violations matching filters recorded.")

with tab_reports:
    st.subheader("Daily Safety Performance Analytics")
    
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    
    col_rep_l, col_rep_r = st.columns(2)
    
    with col_rep_l:
        st.write("📊 Today's Charts Preview")
        
        # Draw charts on-the-fly for dashboard representation
        df_all_today = get_events()
        if not df_all_today.empty:
            # Pie Chart
            fig, ax = plt.subplots(figsize=(6, 4))
            df_types = df_all_today.groupby("violation_type").size().reset_index(name="count")
            ax.pie(df_types["count"], labels=df_types["violation_type"], autopct='%1.1f%%',
                   colors=['#EF4444', '#F97316', '#EAB308', '#3B82F6', '#8B5CF6'],
                   wedgeprops=dict(width=0.4, edgecolor='w'))
            ax.set_title("Violations Distribution by Category", fontsize=12, fontweight='bold')
            st.pyplot(fig)
            plt.close()
        else:
            st.info("No data recorded today to plot charts.")
            
    with col_rep_r:
        st.write("📋 Generate Official PDF Report")
        st.write("""
            Daily compliance reports are compiled using ReportLab. The document includes:
            - Executive safety summary & compliance metrics.
            - Bar chart logs of hourly safety breaches.
            - Pie charts of violations categories.
            - List of the latest critical violations.
            - Machine-learning driven recommendation list for safety coordinators.
        """)
        
        if "operational" in server_status:
            # Download directly from FastAPI API
            try:
                # Trigger PDF bytes download
                pdf_download_url = f"{API_URL}/api/report"
                st.markdown(f'<a href="{pdf_download_url}" target="_blank"><button style="background-color:#1e3a8a;color:white;padding:10px 20px;border:none;border-radius:6px;cursor:pointer;font-weight:600;">📥 Generate & Download Daily PDF Report</button></a>', unsafe_allow_html=True)
            except Exception as e:
                st.error(f"Download link generation failed: {e}")
        else:
            # Local fallback PDF report generator button
            if st.button("📥 Generate & Save Report locally"):
                try:
                    from inference.logger import SafetyDatabase
                    from inference.report import SafetyReportGenerator
                    
                    db_instance = SafetyDatabase()
                    generator = SafetyReportGenerator()
                    report_path = generator.generate_pdf_report(today, db_instance)
                    
                    st.success(f"PDF safety report compiled and saved at: {report_path}")
                    with open(report_path, "rb") as f:
                        st.download_button("Download Generated PDF File", data=f, file_name=f"Safety_Report_{today}.pdf", mime="application/pdf")
                except Exception as e:
                    st.error(f"Failed to generate report locally: {e}")

with tab_config:
    st.subheader("🔧 System Settings & Configurations")
    
    col_gf, col_cm = st.columns(2)
    
    with col_gf:
        st.write("### 🔴 Geofencing Restricted Zone")
        st.write("Modify the geofence safety boundary coordinates for any running stream in real-time.")
        
        selected_edit_name = st.selectbox("Select Camera for Geofence", list(cam_options.keys()), key="geofence_cam_select")
        selected_edit_id = cam_options[selected_edit_name]
        
        # Try fetching config from api
        zone_coords_str = "[[50, 300], [590, 300], [630, 470], [10, 470]]"
        try:
            response = requests.get(f"{API_URL}/api/config", timeout=1)
            if response.status_code == 200:
                srv_config = response.json()
                for c in srv_config.get("cameras", []):
                    if c["id"] == selected_edit_id:
                        zone_coords_str = str(c["zone_polygon"])
        except Exception:
            pass
            
        st.write(f"Current Restricted Polygon points for **{selected_edit_name}**:")
        st.code(zone_coords_str)
        
        # Input field to simulate polygon editing
        new_coords_input = st.text_input("Edit Coordinates Array (e.g. [[x1, y1], [x2, y2], ...]):", zone_coords_str, key="coords_input")
        
        if st.button("Save Restricted Zone Geofence", key="save_geofence"):
            try:
                import ast
                coords = ast.literal_eval(new_coords_input)
                if isinstance(coords, list) and all(isinstance(pt, list) and len(pt) == 2 for pt in coords):
                    # Update config API
                    payload = {
                        "camera_id": selected_edit_id,
                        "polygon": [{"x": pt[0], "y": pt[1]} for pt in coords]
                    }
                    
                    # If API is online, send post request
                    if "operational" in server_status:
                        res = requests.post(f"{API_URL}/api/set-zone", json=payload, timeout=2)
                        if res.status_code == 200:
                            st.success(res.json()["message"])
                            st.rerun()
                        else:
                            st.error(f"API returned error: {res.text}")
                    else:
                        # Modify config.yaml directly
                        import yaml
                        with open("config.yaml", "r") as f:
                            current_yaml = yaml.safe_load(f)
                        
                        for c in current_yaml.get("cameras", []):
                            if c["id"] == selected_edit_id:
                                c["zone_polygon"] = coords
                                
                        with open("config.yaml", "w") as f:
                            yaml.safe_dump(current_yaml, f)
                            
                        st.success(f"Config saved directly to config.yaml. Start server to apply.")
                else:
                    st.error("Invalid format. Must be a list of lists of 2 elements, e.g., [[10, 20], [30, 40], [50, 60]]")
            except Exception as e:
                st.error(f"Error parsing coordinates: {e}")
                
        st.write("")
        st.write("💡 *Tip: Draw your polygon points clock-wise starting from top-left to define clean safety boundaries.*")

    with col_cm:
        st.write("### 📹 Camera Stream Management")
        st.write("Dynamically register new camera sources or terminate existing camera monitoring feeds.")
        
        # 1. DELETE CAMERA SECTION
        st.markdown("#### Remove a Stream")
        cam_to_del_name = st.selectbox("Select Camera to Delete", list(cam_options.keys()), key="del_cam_select")
        cam_to_del_id = cam_options[cam_to_del_name]
        
        if st.button("🗑️ Delete Selected Camera", key="delete_camera_btn"):
            if len(cam_options) <= 1:
                st.error("Cannot delete the only remaining camera. At least one camera stream must be active.")
            else:
                if "operational" in server_status:
                    try:
                        res = requests.delete(f"{API_URL}/api/cameras/{cam_to_del_id}", timeout=2)
                        if res.status_code == 200:
                            st.success(f"Camera '{cam_to_del_name}' deleted successfully!")
                            st.rerun()
                        else:
                            st.error(f"Failed to delete camera: {res.text}")
                    except Exception as e:
                        st.error(f"API Connection error: {e}")
                else:
                    try:
                        import yaml
                        with open("config.yaml", "r") as f:
                            current_yaml = yaml.safe_load(f)
                        cameras = current_yaml.get("cameras", [])
                        new_cameras = [c for c in cameras if c["id"] != cam_to_del_id]
                        current_yaml["cameras"] = new_cameras
                        with open("config.yaml", "w") as f:
                            yaml.safe_dump(current_yaml, f)
                        st.success(f"Camera removed directly from config.yaml. Start server to apply.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error updating config: {e}")
                        
        st.write("---")
        
        # 2. ADD CAMERA SECTION
        st.markdown("#### Register a New Stream")
        with st.form("add_camera_form"):
            new_cam_id = st.text_input("Camera ID (Unique name, no spaces):", placeholder="cam_03")
            new_cam_name = st.text_input("Friendly Camera Name:", placeholder="Main Scaffolding Gate")
            new_cam_source = st.text_input("Source (file path, webcam index e.g. 0, or RTSP URL):", placeholder="videos/sample.mp4")
            new_cam_type = st.selectbox("Source Type:", ["video", "webcam", "rtsp"])
            
            st.write("Default Geofence Polygon coordinates:")
            new_cam_polygon = st.text_input("Polygon (x, y coords list):", "[[100, 200], [540, 200], [600, 450], [50, 450]]")
            
            st.write("Barrier Hazard Line coordinates:")
            col_b1, col_b2 = st.columns(2)
            with col_b1:
                b_start = st.text_input("Start point [x, y]:", "[150, 180]")
            with col_b2:
                b_end = st.text_input("End point [x, y]:", "[480, 180]")
                
            submitted = st.form_submit_button("➕ Add Camera Stream")
            if submitted:
                if not new_cam_id or not new_cam_name or not new_cam_source:
                    st.error("Please fill in all required camera fields.")
                else:
                    try:
                        import ast
                        polygon_list = ast.literal_eval(new_cam_polygon)
                        start_pt = ast.literal_eval(b_start)
                        end_pt = ast.literal_eval(b_end)
                        
                        payload = {
                            "id": new_cam_id,
                            "name": new_cam_name,
                            "source": new_cam_source,
                            "type": new_cam_type,
                            "zone_polygon": polygon_list,
                            "barrier_line": {
                                "start": start_pt,
                                "end": end_pt
                            }
                        }
                        
                        if "operational" in server_status:
                            res = requests.post(f"{API_URL}/api/cameras", json=payload, timeout=2)
                            if res.status_code == 200:
                                st.success(f"Camera '{new_cam_name}' added and stream initialized!")
                                st.rerun()
                            else:
                                st.error(f"Failed to add camera: {res.text}")
                        else:
                            import yaml
                            with open("config.yaml", "r") as f:
                                current_yaml = yaml.safe_load(f)
                            current_yaml.setdefault("cameras", []).append(payload)
                            with open("config.yaml", "w") as f:
                                yaml.safe_dump(current_yaml, f)
                            st.success(f"Camera '{new_cam_name}' added to config.yaml. Start server to apply.")
                            st.rerun()
                    except Exception as e:
                        st.error(f"Error parsing coordinates / inputs: {e}")

    # 3. ALERTS CONFIGURATION SECTION
    st.markdown("---")
    st.write("### 🚨 Alert & Notification Settings")
    st.write("Configure warning channels when safety rules or PPE requirements are violated.")
    
    # Load current alert settings
    alert_settings = {
        "enable_sound": True,
        "enable_email": False,
        "enable_slack": False,
        "email_recipient": "safety_officer@construction.com",
        "slack_webhook_url": "https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
    }
    
    try:
        response = requests.get(f"{API_URL}/api/config", timeout=1)
        if response.status_code == 200:
            alert_settings = response.json().get("alerts", alert_settings)
    except Exception:
        try:
            import yaml
            with open("config.yaml", "r") as f:
                current_yaml = yaml.safe_load(f)
            alert_settings = current_yaml.get("alerts", alert_settings)
        except Exception:
            pass
            
    col_a1, col_a2 = st.columns(2)
    
    with col_a1:
        st.write("**Toggle Notification Methods**")
        sound_on = st.checkbox("Enable Local Audio Alarm (Beep Sound)", value=alert_settings.get("enable_sound", True))
        email_on = st.checkbox("Enable Email Alerts via SMTP", value=alert_settings.get("enable_email", False))
        slack_on = st.checkbox("Enable Slack Webhook Alerts", value=alert_settings.get("enable_slack", False))
        
    with col_a2:
        st.write("**Target Outboxes / Webhooks**")
        target_email = st.text_input("Safety Officer Email Address:", value=alert_settings.get("email_recipient", ""))
        target_webhook = st.text_input("Slack Webhook URL String:", value=alert_settings.get("slack_webhook_url", ""))
        
    if st.button("💾 Save Notification & Alert Settings", key="save_alerts_btn"):
        payload = {
            "enable_sound": sound_on,
            "enable_email": email_on,
            "enable_slack": slack_on,
            "email_recipient": target_email,
            "slack_webhook_url": target_webhook
        }
        
        if "operational" in server_status:
            try:
                res = requests.post(f"{API_URL}/api/set-alerts", json=payload, timeout=2)
                if res.status_code == 200:
                    st.success("Alert notification configuration updated and applied successfully in real time!")
                else:
                    st.error(f"Failed to update alert config: {res.text}")
            except Exception as e:
                st.error(f"API Connection error: {e}")
        else:
            try:
                import yaml
                with open("config.yaml", "r") as f:
                    current_yaml = yaml.safe_load(f)
                current_yaml["alerts"] = payload
                with open("config.yaml", "w") as f:
                    yaml.safe_dump(current_yaml, f)
                st.success("Alert configurations saved directly to config.yaml.")
            except Exception as e:
                st.error(f"Error saving alerts config: {e}")

with tab_upload:
    st.subheader("🎥 Upload CCTV Video Footage")
    st.write("Upload recorded CCTV video files (MP4, AVI, MOV) to dynamically register them and run safety analysis in real-time.")
    
    uploaded_file = st.file_uploader("Choose a video file...", type=["mp4", "avi", "mov"], key="cctv_file_uploader")
    
    if uploaded_file is not None:
        # Create videos directory if not exists
        os.makedirs("videos", exist_ok=True)
        
        file_name = uploaded_file.name
        safe_file_name = file_name.replace(" ", "_").lower()
        save_path = os.path.join("videos", f"uploaded_{safe_file_name}")
        
        # Save file to disk
        with open(save_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
            
        st.success(f"Successfully uploaded and saved video to: `{save_path}`")
        
        # Formulate new camera config
        cam_id = f"upload_{os.path.splitext(safe_file_name)[0]}"
        cam_name = f"Uploaded: {file_name}"
        
        # Default geofence and barrier lines (standard middle ranges)
        default_polygon = [[100, 200], [540, 200], [600, 450], [50, 450]]
        default_barrier = {"start": [150, 180], "end": [480, 180]}
        
        # Register new camera config
        payload = {
            "id": cam_id,
            "name": cam_name,
            "source": save_path,
            "type": "video",
            "zone_polygon": default_polygon,
            "barrier_line": default_barrier
        }
        
        # Check if already registered
        already_registered = any(c["id"] == cam_id for c in status_data["cameras"])
        
        if not already_registered:
            if "operational" in server_status:
                try:
                    res = requests.post(f"{API_URL}/api/cameras", json=payload, timeout=5)
                    if res.status_code == 200:
                        st.success(f"Dynamic safety analysis thread started for '{cam_name}'!")
                        st.session_state["temp_camera_select"] = cam_name
                        st.rerun()
                    else:
                        st.error(f"Failed to start stream: {res.text}")
                except Exception as e:
                    st.error(f"Error starting backend stream: {e}")
            else:
                try:
                    import yaml
                    with open("config.yaml", "r") as f:
                        current_yaml = yaml.safe_load(f)
                    current_yaml.setdefault("cameras", []).append(payload)
                    with open("config.yaml", "w") as f:
                        yaml.safe_dump(current_yaml, f)
                    st.success(f"Camera added directly to config.yaml. Start server to apply.")
                    st.session_state["temp_camera_select"] = cam_name
                    st.rerun()
                except Exception as e:
                    st.error(f"Error updating configuration: {e}")
        else:
            st.info(f"Stream '{cam_name}' is already registered. You can select it in the Live Feed dropdown above.")
            if st.button("Switch to this stream now"):
                st.session_state["temp_camera_select"] = cam_name
                st.rerun()
