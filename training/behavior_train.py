import os
import numpy as np
from ultralytics import YOLO

def train_pose_estimator():
    """
    Shows how to fine-tune YOLOv11-Pose on custom keypoint datasets.
    """
    # 1. Initialize YOLOv11-Pose model
    model = YOLO("yolo11n-pose.pt")

    # 2. Dataset configuration path
    # Should point to a dataset containing worker pose/keypoint annotations
    dataset_yaml = os.path.abspath("datasets/behavior/pose_data.yaml")
    
    if not os.path.exists(dataset_yaml):
        print(f"[WARNING] Dataset configuration not found at {dataset_yaml}")
        print("For keypoint fine-tuning, please provide a pose dataset YAML file.")
        print("Below is an alternative code template showing how to train an MLP/Random Forest classifier")
        print("on keypoint coordinates extracted from YOLOv11-Pose outputs.")
        return

    print(f"[INFO] Fine-tuning YOLOv11-Pose model on {dataset_yaml}...")

    # 3. Train model
    model.train(
        data=dataset_yaml,
        epochs=100,
        imgsz=640,
        batch=16,
        optimizer="AdamW",
        lr0=0.001,
        device="0",
        project="training/runs",
        name="behavior_pose_yolo11"
    )
    
    # 4. Copy best weights
    best_weights = os.path.join("training/runs/behavior_pose_yolo11/weights/best.pt")
    if os.path.exists(best_weights):
        os.makedirs("weights", exist_ok=True)
        import shutil
        shutil.copy(best_weights, "weights/behavior_pose.pt")
        print("[SUCCESS] Fine-tuned pose weights saved to weights/behavior_pose.pt")

def train_keypoint_classifier_demo():
    """
    Demonstrates how to train a secondary machine learning classifier (e.g. Random Forest)
    on top of YOLO keypoint outputs to classify static postures (Falling, Climbing, Sitting).
    """
    print("[INFO] DEMO: Training a machine learning classifier on pose keypoints...")
    
    # Generate mock training data (17 keypoints * 2 coordinates = 34 features)
    num_samples = 100
    num_features = 17 * 2
    
    # Mock Features: X coordinates and Y coordinates for different behaviors
    # Class 0: Walking, Class 1: Falling (flat/horizontal), Class 2: Sitting
    np.random.seed(42)
    X = np.random.normal(loc=0.5, scale=0.1, size=(num_samples, num_features))
    y = np.random.randint(0, 3, size=num_samples)
    
    # Add characteristics to Falling class (e.g., lower head-to-ankle vertical distance)
    # y=1 represents Falling. We can adjust mock features for y=1 to simulate falling posture
    for idx in range(num_samples):
        if y[idx] == 1:
            # Flatten vertical (y) coordinates to make joints look horizontal
            # Keypoint indices are nose (0), shoulders (5,6), hips (11,12), ankles (15,16)
            # Make Y coordinates close to each other
            X[idx, 1::2] = X[idx, 1::2] * 0.2 + 0.5  # Squash Y values

    # Train Random Forest classifier
    try:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import classification_report
        import joblib

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_split=0.2, random_state=42)
        
        clf = RandomForestClassifier(n_estimators=50, random_state=42)
        clf.fit(X_train, y_train)
        
        preds = clf.predict(X_test)
        print("Classifier Evaluation Results:")
        print(classification_report(y_test, preds, target_names=["Normal", "Falling", "Sitting"]))
        
        # Save trained classifier
        os.makedirs("weights", exist_ok=True)
        classifier_path = "weights/behavior_classifier.pkl"
        joblib.dump(clf, classifier_path)
        print(f"[SUCCESS] Trained keypoint behavior classifier saved to: {classifier_path}")
        
    except ImportError:
        print("[INFO] scikit-learn or joblib not installed. Skipping ML classifier training demo.")

if __name__ == "__main__":
    train_pose_estimator()
    train_keypoint_classifier_demo()
