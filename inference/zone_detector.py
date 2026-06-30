import cv2
import numpy as np

class ZoneDetector:
    def __init__(self, polygon_coords):
        """
        polygon_coords: List of [x, y] coordinates defining the restricted zone.
        """
        self.polygon = np.array(polygon_coords, dtype=np.int32)

    def is_inside_zone(self, bbox):
        """
        Checks if the worker's feet (bottom center of bbox) are inside the polygon zone.
        bbox format: [x1, y1, x2, y2]
        """
        x1, y1, x2, y2 = bbox
        # Feet coordinates (bottom center)
        px = int((x1 + x2) / 2)
        py = int(y2)
        
        # pointPolygonTest returns >= 0 for inside/on boundary, and < 0 for outside
        result = cv2.pointPolygonTest(self.polygon, (px, py), False)
        return result >= 0

    def draw_zone(self, frame, active_violation=False):
        """
        Draws the restricted zone polygon on the frame.
        Uses red if there is an active violation (intrusion), otherwise orange/yellow.
        """
        overlay = frame.copy()
        color = (0, 0, 255) if active_violation else (0, 165, 255) # Red if violated, Orange otherwise
        
        # Fill polygon with transparent overlay
        cv2.fillPoly(overlay, [self.polygon], color)
        alpha = 0.25  # Transparency factor
        cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
        
        # Draw border line
        cv2.polylines(frame, [self.polygon], isClosed=True, color=color, thickness=2)
        
        # Draw text label above the polygon
        # Find highest point of polygon to draw label
        min_y_idx = np.argmin(self.polygon[:, 1])
        lbl_x = self.polygon[min_y_idx][0]
        lbl_y = max(15, self.polygon[min_y_idx][1] - 10)
        
        status_text = "DANGER ZONE - RESTRICTED" if active_violation else "RESTRICTED ZONE"
        cv2.putText(frame, status_text, (lbl_x, lbl_y), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2, cv2.LINE_AA)
        
        return frame
