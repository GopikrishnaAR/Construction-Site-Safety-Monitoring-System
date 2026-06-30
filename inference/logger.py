import os
import sqlite3
import datetime
import pandas as pd
import threading

class SafetyDatabase:
    def __init__(self, db_path="database/events.db"):
        self.db_path = db_path
        self.lock = threading.RLock()
        # Ensure directories exist
        db_dir = os.path.dirname(self.db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)
        self.init_db()

    def init_db(self):
        """Initializes database tables if they do not exist."""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Table for safety violation events
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    worker_id INTEGER,
                    violation_type TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    camera_id TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    screenshot_path TEXT
                )
            """)
            
            # Table for camera configurations and status
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS cameras (
                    camera_id TEXT PRIMARY KEY,
                    camera_name TEXT NOT NULL,
                    status TEXT DEFAULT 'active',
                    last_active TEXT
                )
            """)
    
            # Table for worker tracking count logs (to calculate compliance rates)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS daily_stats (
                    date TEXT PRIMARY KEY,
                    total_workers_detected INTEGER DEFAULT 0,
                    total_violations INTEGER DEFAULT 0,
                    compliance_rate REAL DEFAULT 100.0
                )
            """)
            
            conn.commit()
            conn.close()

    def log_event(self, worker_id, violation_type, confidence, camera_id, severity, screenshot_path):
        """Logs a new violation event to the database."""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            cursor.execute("""
                INSERT INTO events (timestamp, worker_id, violation_type, confidence, camera_id, severity, screenshot_path)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (timestamp, worker_id, violation_type, confidence, camera_id, severity, screenshot_path))
            
            # Update daily summary count of violations
            today = datetime.datetime.now().strftime("%Y-%m-%d")
            cursor.execute("INSERT OR IGNORE INTO daily_stats (date, total_workers_detected, total_violations) VALUES (?, 0, 0)", (today,))
            cursor.execute("UPDATE daily_stats SET total_violations = total_violations + 1 WHERE date = ?", (today,))
            
            # Recalculate compliance rate
            self._update_compliance_rate(cursor, today)
            
            conn.commit()
            last_id = cursor.lastrowid
            conn.close()
            return last_id

    def update_worker_count(self, count):
        """Updates the total unique workers detected today."""
        if count <= 0:
            return
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            today = datetime.datetime.now().strftime("%Y-%m-%d")
            
            cursor.execute("INSERT OR IGNORE INTO daily_stats (date, total_workers_detected, total_violations) VALUES (?, 0, 0)", (today,))
            # Set to maximum of current stored worker count and new unique count for the day
            cursor.execute("UPDATE daily_stats SET total_workers_detected = MAX(total_workers_detected, ?) WHERE date = ?", (count, today))
            
            self._update_compliance_rate(cursor, today)
            conn.commit()
            conn.close()

    def _update_compliance_rate(self, cursor, date):
        """Internal helper to calculate and update safety compliance rate."""
        cursor.execute("SELECT total_workers_detected, total_violations FROM daily_stats WHERE date = ?", (date,))
        row = cursor.fetchone()
        if row:
            workers, violations = row
            # Calculation: compliance rates are higher when violations are lower.
            # Weighted formula: if we have workers, compliance starts at 100 and drops for each violation
            # Let's say: each worker violation reduces compliance score. To prevent negative:
            if workers > 0:
                # Approximate compliance calculation
                rate = max(0.0, min(100.0, (1 - (violations / max(1, workers * 3.0))) * 100.0))
            else:
                rate = 100.0
            cursor.execute("UPDATE daily_stats SET compliance_rate = ? WHERE date = ?", (round(rate, 2), date))

    def get_events(self, camera_id=None, violation_type=None, severity=None, limit=100):
        """Retrieves safety violation records from database with optional filters."""
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            query = "SELECT * FROM events WHERE 1=1"
            params = []
            
            if camera_id:
                query += " AND camera_id = ?"
                params.append(camera_id)
            if violation_type:
                query += " AND violation_type = ?"
                params.append(violation_type)
            if severity:
                query += " AND severity = ?"
                params.append(severity)
                
            query += " ORDER BY id DESC LIMIT ?"
            params.append(limit)
            
            df = pd.read_sql_query(query, conn, params=params)
            conn.close()
            return df

    def get_daily_stats(self, date=None):
        """Retrieves daily stats summary."""
        if not date:
            date = datetime.datetime.now().strftime("%Y-%m-%d")
        
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT total_workers_detected, total_violations, compliance_rate FROM daily_stats WHERE date = ?", (date,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    "date": date,
                    "total_workers": row[0],
                    "total_violations": row[1],
                    "compliance_rate": row[2]
                }
            else:
                return {
                    "date": date,
                    "total_workers": 0,
                    "total_violations": 0,
                    "compliance_rate": 100.0
                }

    def get_violation_counts_by_type(self, date=None):
        """Retrieves count of violations by category for a specific date."""
        if not date:
            date = datetime.datetime.now().strftime("%Y-%m-%d")
            
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            query = """
                SELECT violation_type, COUNT(*) as count 
                FROM events 
                WHERE date(timestamp) = date(?) 
                GROUP BY violation_type
            """
            df = pd.read_sql_query(query, conn, params=(date,))
            conn.close()
            return df

    def get_hourly_violations(self, date=None):
        """Retrieves distribution of violations over 24-hour periods."""
        if not date:
            date = datetime.datetime.now().strftime("%Y-%m-%d")
            
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            query = """
                SELECT strftime('%H', timestamp) as hour, COUNT(*) as count 
                FROM events 
                WHERE date(timestamp) = date(?) 
                GROUP BY hour
                ORDER BY hour ASC
            """
            df = pd.read_sql_query(query, conn, params=(date,))
            conn.close()
            return df
