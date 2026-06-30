import os
from ultralytics import YOLO

def train_helmet_detector():
    # 1. Initialize YOLOv11 model (pretrained nano model for edge deployment)
    model = YOLO("yolo11n.pt")  # Loads standard pretrained YOLOv11 model

    # 2. Define dataset configuration path
    # Make sure datasets/helmet/dataset.yaml exists and points to your Roboflow PPE dataset
    dataset_yaml = os.path.abspath("datasets/helmet/data.yaml")
    
    if not os.path.exists(dataset_yaml):
        print(f"[WARNING] Dataset configuration not found at {dataset_yaml}")
        print("Please place your Roboflow PPE dataset YAML file in the specified location before running training.")
        return

    print(f"[INFO] Starting training YOLOv11 Helmet detector using dataset: {dataset_yaml}")

    # 3. Train the model
    # Hyperparameters match the requested stack: epochs=100, batch=16, imgsz=640, optimizer=AdamW, lr=0.001
    results = model.train(
        data=dataset_yaml,
        epochs=100,
        imgsz=640,
        batch=16,
        optimizer="AdamW",
        lr0=0.001,
        device="0",  # Use GPU 0. Set device="cpu" if no GPU is available
        workers=4,
        project="training/runs",
        name="helmet_yolo11"
    )

    print("[INFO] Training finished. Evaluating validation performance...")

    # 4. Run validation and print metrics (Precision, Recall, mAP50, mAP50-95)
    val_results = model.val()
    print("mAP50:", val_results.results_dict["metrics/mAP50(B)"])
    print("mAP50-95:", val_results.results_dict["metrics/mAP50-95(B)"])
    print("Precision:", val_results.results_dict["metrics/precision(B)"])
    print("Recall:", val_results.results_dict["metrics/recall(B)"])

    # 5. Export model to ONNX for optimized edge execution
    print("[INFO] Exporting model weights to ONNX format...")
    onnx_path = model.export(format="onnx")
    print(f"[SUCCESS] ONNX model exported successfully to: {onnx_path}")

    # 6. Copy final best weights to weights folder
    best_weights = os.path.join("training/runs/helmet_yolo11/weights/best.pt")
    if os.path.exists(best_weights):
        os.makedirs("weights", exist_ok=True)
        import shutil
        shutil.copy(best_weights, "weights/helmet.pt")
        print("[SUCCESS] Best weights copied to weights/helmet.pt")

if __name__ == "__main__":
    train_helmet_detector()
