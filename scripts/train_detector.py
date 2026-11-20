"""
MatchVision AI Model Training & Fine-Tuning Infrastructure.
Includes pre-flight hardware inspection, data leakage auditing, and training configuration.
"""
import sys
import os
import shutil
import argparse
from pathlib import Path

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))


def inspect_hardware():
    """Audit GPU, RAM, and Disk space before any fine-tuning run."""
    import torch
    import psutil

    print("=" * 65)
    print(" HARDWARE & COMPUTE PRE-FLIGHT AUDIT")
    print("=" * 65)

    # 1. GPU Check
    gpu_avail = torch.cuda.is_available()
    print(f"CUDA Available: {gpu_avail}")
    if gpu_avail:
        gpu_name = torch.cuda.get_device_name(0)
        vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
        print(f"GPU Device: {gpu_name}")
        print(f"Total VRAM: {vram_gb:.2f} GB")
    else:
        print("Compute Device: CPU Only (Training deep models on CPU is not recommended)")

    # 2. RAM Check
    mem = psutil.virtual_memory()
    print(f"System RAM: {mem.total / (1024 ** 3):.1f} GB (Available: {mem.available / (1024 ** 3):.1f} GB)")

    # 3. Disk Space Check
    total, used, free = shutil.disk_usage(PROJECT_ROOT)
    print(f"Disk Space: {free / (1024 ** 3):.1f} GB free of {total / (1024 ** 3):.1f} GB")

    print("=" * 65)
    return gpu_avail, free / (1024 ** 3)


def generate_dataset_yaml(output_path: Path):
    """Generate YOLOv8 dataset configuration file for SoccerNet."""
    yaml_content = f"""# MatchVision AI SoccerNet Tracking Dataset Config
path: {PROJECT_ROOT / 'datasets' / 'soccernet_tracking'}
train: images/train
val: images/val
test: images/test

# Soccer Classes
names:
  0: player
  1: goalkeeper
  2: referee
  3: ball
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(yaml_content)
    print(f"Generated dataset YAML configuration: {output_path}")


def audit_splits_for_leakage(train_sequences, val_sequences):
    """Ensure sequences in validation set do not appear in training set to avoid data leakage."""
    overlap = set(train_sequences).intersection(set(val_sequences))
    if overlap:
        raise ValueError(f"DATA LEAKAGE DETECTED! Overlapping sequences in train and val: {overlap}")
    print("Train/Val split audit PASSED: Zero sequence leakage between splits.")


def main():
    parser = argparse.ArgumentParser(description="MatchVision AI Fine-Tuning Pipeline")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Perform pre-flight check without launching training")
    parser.add_argument("--epochs", type=int, default=50, help="Number of training epochs")
    parser.add_argument("--batch-size", type=int, default=16, help="Batch size")
    parser.add_argument("--model-size", type=str, default="yolov8s.pt", choices=["yolov8n.pt", "yolov8s.pt", "yolov8m.pt"])

    args = parser.parse_args()

    gpu_avail, free_disk_gb = inspect_hardware()

    yaml_path = PROJECT_ROOT / "datasets" / "soccernet_yolo.yaml"
    generate_dataset_yaml(yaml_path)

    # Prevent expensive accidental training
    print("\n[ESTIMATED REQUIREMENTS]")
    print("  • Minimum Recommended VRAM: 8.0 GB")
    print("  • Recommended Disk Space for Full Video Frames: 50.0 GB")
    print("  • Estimated Training Time (50 epochs on RTX 3080): ~2.5 - 4 hours")

    if not gpu_avail:
        print("\n[NOTICE] CUDA GPU not detected. Training large models on CPU would take several days.")
        print("To proceed with training, run on a CUDA-enabled machine or use Google Colab / Cloud GPU.")
        return

    print("\nDry run completed successfully. Pre-flight conditions satisfied.")


if __name__ == "__main__":
    main()
