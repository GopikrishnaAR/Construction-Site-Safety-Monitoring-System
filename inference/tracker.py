import time
import numpy as np

class WorkerTrackerState:
    def __init__(self, cooldown_seconds=30):
        # Dictionary mapping worker_id -> list of (x, y, timestamp)
        self.history = {}
        # Dictionary mapping worker_id -> dict of {violation_type -> last_alert_time}
        self.last_alerts = {}
        self.cooldown_seconds = cooldown_seconds

    def update_position(self, worker_id, centroid):
        """Updates centroid position history of a worker and returns speed."""
        current_time = time.time()
        if worker_id not in self.history:
            self.history[worker_id] = []
        
        self.history[worker_id].append((centroid[0], centroid[1], current_time))
        
        # Keep only last 30 frames of history
        if len(self.history[worker_id]) > 30:
            self.history[worker_id].pop(0)
            
        return self.calculate_speed(worker_id)

    def calculate_speed(self, worker_id):
        """Calculates displacement speed of a worker in pixels per second."""
        pts = self.history.get(worker_id, [])
        if len(pts) < 2:
            return 0.0
            
        # Get start and end points in our window
        x1, y1, t1 = pts[0]
        x2, y2, t2 = pts[-1]
        
        time_diff = t2 - t1
        if time_diff <= 0:
            return 0.0
            
        dist = np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
        # Speed in pixels per second
        speed = dist / time_diff
        return speed

    def should_alert(self, worker_id, violation_type):
        """Checks if alert cooldown has passed to prevent event spamming."""
        current_time = time.time()
        if worker_id not in self.last_alerts:
            self.last_alerts[worker_id] = {}
            
        last_time = self.last_alerts[worker_id].get(violation_type, 0)
        if current_time - last_time > self.cooldown_seconds:
            self.last_alerts[worker_id][violation_type] = current_time
            return True
            
        return False

    def clean_old_tracks(self, active_ids):
        """Cleans up memory for tracks no longer visible."""
        current_active = set(active_ids)
        for worker_id in list(self.history.keys()):
            if worker_id not in current_active:
                # Keep active alerts for cooldown purposes, but clear motion histories
                self.history.pop(worker_id, None)
