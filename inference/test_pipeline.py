import os
import sys
import numpy as np

# Adjust path to import from parent directory
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from inference.logger import SafetyDatabase
from inference.report import SafetyReportGenerator
from inference.behavior_detector import BehaviorDetector

def test_database_and_compliance():
    print("[TEST] Initializing test database...")
    db_path = "database/test_events.db"
    if os.path.exists(db_path):
        os.remove(db_path)
        
    db = SafetyDatabase(db_path=db_path)
    
    # Check that tables are created
    import sqlite3
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [t[0] for t in cursor.fetchall()]
    assert "events" in tables, "Table 'events' not found"
    assert "daily_stats" in tables, "Table 'daily_stats' not found"
    print("[SUCCESS] Database tables verified.")

    # Log events and check compliance rate
    print("[TEST] Testing event logging and compliance rates...")
    db.update_worker_count(10) # 10 workers today
    db.log_event(worker_id=3, violation_type="Helmet Missing", confidence=0.92, camera_id="cam_01", severity="Medium", screenshot_path="")
    db.log_event(worker_id=4, violation_type="Vest Missing", confidence=0.88, camera_id="cam_01", severity="Medium", screenshot_path="")
    
    stats = db.get_daily_stats()
    print(f"Daily Stats: Workers={stats['total_workers']}, Violations={stats['total_violations']}, Compliance={stats['compliance_rate']}%")
    assert stats["total_workers"] == 10, "Workers count mismatch"
    assert stats["total_violations"] == 2, "Violations count mismatch"
    assert stats["compliance_rate"] > 0, "Compliance rate should be positive"
    
    conn.close()
    print("[SUCCESS] Logging and compliance checks passed.")
    return db, db_path

def test_report_generation(db, db_path):
    print("[TEST] Compiling PDF test report...")
    import datetime
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    
    generator = SafetyReportGenerator(db_path=db_path, reports_dir="reports")
    pdf_path = generator.generate_pdf_report(today, db)
    
    print(f"Report generated at: {pdf_path}")
    assert os.path.exists(pdf_path), "PDF Report was not created"
    assert os.path.getsize(pdf_path) > 1000, "PDF file is empty or corrupted"
    
    # Cleanup test files
    os.remove(pdf_path)
    os.remove(db_path)
    print("[SUCCESS] PDF compilation verified and cleaned up.")

def test_behavior_rules():
    print("[TEST] Testing behavior detection mathematical rules...")
    detector = BehaviorDetector()
    
    # 1. Test Angle Calculations
    # 90 degree angle test (right angle)
    p1 = [0, 10]
    p2 = [0, 0] # vertex
    p3 = [10, 0]
    angle = detector.calculate_angle(p1, p2, p3)
    print(f"Calculated Angle (expected 90.0): {angle}")
    assert abs(angle - 90.0) < 0.01, "Angle calculation error"

    # 180 degree angle test (straight line)
    p1 = [-5, 0]
    p2 = [0, 0]
    p3 = [5, 0]
    angle = detector.calculate_angle(p1, p2, p3)
    print(f"Calculated Angle (expected 180.0): {angle}")
    assert abs(angle - 180.0) < 0.01, "Angle calculation error"

    # 2. Test Bounding Box Aspect Ratio (Falling)
    # Standing box (w=40, h=100) -> aspect ratio 0.4
    bbox_standing = [10, 10, 50, 110]
    # Horizontal falling box (w=120, h=40) -> aspect ratio 3.0
    bbox_falling = [10, 10, 130, 50]
    
    # Stand test
    v_type, conf, details = detector.analyze_pose(bbox_standing, keypoints=None, speed=5.0)
    assert v_type is None, "Standing person flagged as violating behavior"
    
    # Fall test
    v_type, conf, details = detector.analyze_pose(bbox_falling, keypoints=None, speed=5.0)
    print(f"Postural Fall check: {v_type} (conf: {conf})")
    assert v_type == "Falling", "Horizontal bounding box not detected as falling"
    
    # 3. Test Running Threshold
    # Speed (10 px/s) should be safe, Speed (25 px/s) should trigger running
    v_type_slow, _, _ = detector.analyze_pose(bbox_standing, keypoints=None, speed=10.0)
    v_type_fast, _, _ = detector.analyze_pose(bbox_standing, keypoints=None, speed=25.0)
    assert v_type_slow is None, "Slow worker flagged as running"
    assert v_type_fast == "Running", "Fast worker not flagged as running"

    print("[SUCCESS] Behavior rule checks passed.")

if __name__ == "__main__":
    print("="*50)
    print("RUNNING PIPELINE INTEGRATION TESTS")
    print("="*50)
    
    db, db_path = test_database_and_compliance()
    test_report_generation(db, db_path)
    test_behavior_rules()
    
    print("="*50)
    print("ALL TESTS COMPLETED SUCCESSFULLY!")
    print("="*50)
