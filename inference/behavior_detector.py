import numpy as np
import cv2

class BehaviorDetector:
    def __init__(self, running_speed_threshold=15.0, fall_ratio_threshold=1.3, fall_angle_threshold=30.0):
        self.running_speed_threshold = running_speed_threshold
        self.fall_ratio_threshold = fall_ratio_threshold
        self.fall_angle_threshold = fall_angle_threshold

    def calculate_angle(self, p1, p2, p3):
        """Calculates angle (in degrees) at vertex p2 given three points p1, p2, p3."""
        if p1 is None or p2 is None or p3 is None:
            return None
        v1 = np.array(p1) - np.array(p2)
        v2 = np.array(p3) - np.array(p2)
        
        norm_v1 = np.linalg.norm(v1)
        norm_v2 = np.linalg.norm(v2)
        
        if norm_v1 == 0 or norm_v2 == 0:
            return None
            
        cosine_angle = np.dot(v1, v2) / (norm_v1 * norm_v2)
        angle = np.arccos(np.clip(cosine_angle, -1.0, 1.0))
        return np.degrees(angle)

    def analyze_pose(self, bbox, keypoints, speed, barrier_line=None):
        """
        Analyzes pose keypoints and tracking speed to detect unsafe behaviors.
        bbox format: [x1, y1, x2, y2]
        keypoints: numpy array of shape (17, 3) where each keypoint is [x, y, conf]
        speed: speed in pixels/second calculated from tracker history
        barrier_line: dict with 'start': [x, y] and 'end': [x, y] coordinates
        
        Returns: (violation_type, confidence, details) or (None, 0.0, "")
        """
        x1, y1, x2, y2 = bbox
        width = x2 - x1
        height = y2 - y1
        aspect_ratio = width / max(1.0, height)
        
        # 1. FALLING DETECTION
        # A. Bounding Box Heuristic: wider than tall
        if aspect_ratio >= self.fall_ratio_threshold:
            return "Falling", 0.90, f"Horizontal posture (aspect ratio {aspect_ratio:.2f})"
            
        # B. Keypoint analysis (if available)
        if keypoints is not None and len(keypoints) >= 17:
            # Keypoint indices: 0: Nose, 5: L_Shoulder, 6: R_Shoulder, 11: L_Hip, 12: R_Hip, 15: L_Ankle, 16: R_Ankle
            # Get keypoints with confidence > 0.4
            nose = keypoints[0][:2] if keypoints[0][2] > 0.4 else None
            l_shoulder = keypoints[5][:2] if keypoints[5][2] > 0.4 else None
            r_shoulder = keypoints[6][:2] if keypoints[6][2] > 0.4 else None
            l_hip = keypoints[11][:2] if keypoints[11][2] > 0.4 else None
            r_hip = keypoints[12][:2] if keypoints[12][2] > 0.4 else None
            l_ankle = keypoints[15][:2] if keypoints[15][2] > 0.4 else None
            r_ankle = keypoints[16][:2] if keypoints[16][2] > 0.4 else None
            
            # Mid-shoulders and mid-hips
            shoulder_mid = None
            if l_shoulder is not None and r_shoulder is not None:
                shoulder_mid = (l_shoulder + r_shoulder) / 2.0
            elif l_shoulder is not None:
                shoulder_mid = l_shoulder
            elif r_shoulder is not None:
                shoulder_mid = r_shoulder
                
            hip_mid = None
            if l_hip is not None and r_hip is not None:
                hip_mid = (l_hip + r_hip) / 2.0
            elif l_hip is not None:
                hip_mid = l_hip
            elif r_hip is not None:
                hip_mid = r_hip
                
            # If we have spine endpoints, check angle with horizontal
            if shoulder_mid is not None and hip_mid is not None:
                dy = hip_mid[1] - shoulder_mid[1]
                dx = hip_mid[0] - shoulder_mid[0]
                
                # Spine angle relative to horizontal plane
                spine_angle = np.degrees(np.abs(np.arctan2(dy, dx)))
                
                # If spine is horizontal (e.g., angle < 35 degrees) and we're low
                if spine_angle < self.fall_angle_threshold:
                    return "Falling", 0.95, f"Horizontal spine angle ({spine_angle:.1f} deg)"

            # 2. CLIMBING BARRIER DETECTION
            # Check if feet are higher than the barrier line
            if barrier_line is not None:
                # Get y coordinate of barrier line at person's x position
                line_start = barrier_line['start']
                line_end = barrier_line['end']
                
                px = int((x1 + x2) / 2)
                # Linear interpolation to find y of barrier line at px
                if line_end[0] != line_start[0]:
                    slope = (line_end[1] - line_start[1]) / (line_end[0] - line_start[0])
                    barrier_y = line_start[1] + slope * (px - line_start[0])
                else:
                    barrier_y = line_start[1]
                
                # Check if ankles are above the barrier line (lower Y coordinate means higher in image)
                left_ankle_y = l_ankle[1] if l_ankle is not None else None
                right_ankle_y = r_ankle[1] if r_ankle is not None else None
                
                feet_above = False
                if left_ankle_y is not None and left_ankle_y < barrier_y:
                    feet_above = True
                if right_ankle_y is not None and right_ankle_y < barrier_y:
                    feet_above = True
                    
                if feet_above:
                    return "Climbing Barrier", 0.88, "Feet positioned above designated barrier line"

            # 3. SITTING ON SCAFFOLD EDGE DETECTION
            # Check sitting posture: Knee angle close to 90-120 degrees and stable near edge
            l_knee = keypoints[13][:2] if keypoints[13][2] > 0.4 else None
            r_knee = keypoints[14][:2] if keypoints[14][2] > 0.4 else None
            
            l_knee_angle = self.calculate_angle(l_hip, l_knee, l_ankle) if (l_hip is not None and l_knee is not None and l_ankle is not None) else None
            r_knee_angle = self.calculate_angle(r_hip, r_knee, r_ankle) if (r_hip is not None and r_knee is not None and r_ankle is not None) else None
            
            # If angle is between 75 and 130 degrees, the leg is bent in a sitting stance
            is_sitting_posture = False
            if l_knee_angle is not None and 75 < l_knee_angle < 130:
                is_sitting_posture = True
            if r_knee_angle is not None and 75 < r_knee_angle < 130:
                is_sitting_posture = True
                
            # If sitting posture and near the barrier line/scaffold level
            if is_sitting_posture and barrier_line is not None:
                line_start = barrier_line['start']
                px = int((x1 + x2) / 2)
                # Simple distance to line height
                barrier_y = line_start[1]
                # If hips are near the barrier height
                hips_y = hip_mid[1] if hip_mid is not None else y2 - height * 0.4
                if abs(hips_y - barrier_y) < 40:  # within 40 pixels of barrier/scaffold level
                    return "Sitting on Edge", 0.85, "Worker detected in sitting posture near hazard line"

        # 4. RUNNING DETECTION
        # Checked last so pose/falling/climbing violations take priority
        # 120 pixels/second corresponds to roughly 15 pixels/frame at 30 fps
        if speed > self.running_speed_threshold:
            return "Running", 0.85, f"High velocity motion ({speed:.1f} px/sec)"

        return None, 0.0, ""

    def draw_skeleton(self, frame, keypoints, bbox=None):
        """Draws keypoints and connecting bones for worker pose display."""
        if keypoints is None or len(keypoints) < 17:
            return frame
            
        # Standard skeleton connection map for COCO (17 keypoints)
        connections = [
            (5, 6), (5, 7), (7, 9), (6, 8), (8, 10), # Upper body/Arms
            (5, 11), (6, 12), (11, 12),              # Torso
            (11, 13), (13, 15), (12, 14), (14, 16)   # Legs
        ]
        
        # Color mapping (green for high confidence keypoints, blue for bones)
        bone_color = (255, 120, 0)
        joint_color = (0, 255, 0)
        
        # Draw bones
        for start_idx, end_idx in connections:
            pt1 = keypoints[start_idx]
            pt2 = keypoints[end_idx]
            # Ensure confidence is high enough
            if pt1[2] > 0.4 and pt2[2] > 0.4:
                p1 = (int(pt1[0]), int(pt1[1]))
                p2 = (int(pt2[0]), int(pt2[1]))
                cv2.line(frame, p1, p2, bone_color, 2, cv2.LINE_AA)
                
        # Draw joints
        for i, pt in enumerate(keypoints):
            # Skip facial keypoints (0-4) except nose (0) for cleaner construction look
            if 0 < i < 5:
                continue
            if pt[2] > 0.4:
                center = (int(pt[0]), int(pt[1]))
                cv2.circle(frame, center, 4, joint_color, -1, cv2.LINE_AA)
                
        return frame
