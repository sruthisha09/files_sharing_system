import cv2
import torch
import torch.nn as nn
import numpy as np
from mtcnn import MTCNN
from torchvision import transforms, models
from tqdm import tqdm

# -------------------------------
# 1. Deepfake Detector Model (PyTorch)
# -------------------------------
class DeepfakeDetector(nn.Module):
    def _init_(self):
        super(DeepfakeDetector, self)._init_()
        self.base_model = models.efficientnet_b0(weights='IMAGENET1K_V1')  # Pretrained Model
        self.base_model.classifier = nn.Sequential(
            nn.Linear(1280, 256),
            nn.ReLU(),
            nn.Dropout(0.4),
            nn.Linear(256, 1),
            nn.Sigmoid()
        )

    def forward(self, x):
        return self.base_model(x)

# -------------------------------
# 2. Load Model
# -------------------------------
device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = DeepfakeDetector().to(device)

try:
    model.load_state_dict(torch.load("deepfake_model.pth", map_location=device))
    print("✅ Loaded trained model successfully.")
except:
    print("⚠ No trained model found! Please train or download 'deepfake_model.pth'.")

model.eval()

# -------------------------------
# 3. Helpers for Detection
# -------------------------------
detector = MTCNN()  # Face detector

transform = transforms.Compose([
    transforms.ToTensor(),
    transforms.Resize((224, 224)),
    transforms.Normalize([0.485, 0.456, 0.406],
                         [0.229, 0.224, 0.225])
])

def detect_in_image(image_path):
    img = cv2.imread(image_path)
    if img is None:
        return "Image not found!"

    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    faces = detector.detect_faces(rgb)

    if not faces:
        return "No face detected"

    scores = []
    for face in faces:
        x, y, w, h = face['box']
        face_img = rgb[y:y+h, x:x+w]
        face_img = cv2.resize(face_img, (224, 224))

        tensor = transform(face_img).unsqueeze(0).to(device)

        with torch.no_grad():
            score = model(tensor).item()

        scores.append(score)

    avg_score = sum(scores) / len(scores)
    return f"Result: {'FAKE' if avg_score > 0.5 else 'REAL'} (Score: {avg_score:.2f})"

def detect_in_video(video_path, frame_skip=10):
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return "Video not found!"

    frame_scores = []
    frame_idx = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % frame_skip == 0:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            faces = detector.detect_faces(rgb)

            if faces:
                x, y, w, h = faces[0]['box']
                face_img = rgb[y:y+h, x:x+w]
                face_img = cv2.resize(face_img, (224, 224))

                tensor = transform(face_img).unsqueeze(0).to(device)

                with torch.no_grad():
                    score = model(tensor).item()

                frame_scores.append(score)

        frame_idx += 1

    cap.release()
    if not frame_scores:
        return "No faces were detected in the video."

    avg_score = sum(frame_scores) / len(frame_scores)
    return f"Result: {'FAKE' if avg_score > 0.5 else 'REAL'} (Score: {avg_score:.2f})"

# -------------------------------
# 4. MAIN SECTION
# -------------------------------
if _name_ == "_main_":
    print("1. Check Image")
    print("2. Check Video")
    choice = input("Enter choice (1/2): ")

    if choice == "1":
        path = input("Enter image path: ")
        print(detect_in_image(path))

    elif choice == "2":
        path = input("Enter video path: ")
        print(detect_in_video(path, frame_skip=10))

    else:
        print("Invalid option!")