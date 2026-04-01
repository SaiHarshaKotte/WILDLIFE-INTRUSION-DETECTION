# detection.py
import firebase_admin
from firebase_admin import credentials, storage, db
from datetime import datetime
import os
import time
import threading
import imghdr
from email.message import EmailMessage
import smtplib
import cv2
import numpy as np
from pydub import AudioSegment
from pydub.playback import play

# Ultralytics YOLO import
from ultralytics import YOLO

import argparse
cred = credentials.Certificate("firebase_key.json")

if not firebase_admin._apps:
    firebase_admin.initialize_app(cred, {
    "databaseURL": "https://animal-intrusion-detecti-409cf-default-rtdb.firebaseio.com/",
    "storageBucket": "animal-intrusion-detecti-409cf.firebasestorage.app"
})


print("Firebase test data written")
ap = argparse.ArgumentParser()
ap.add_argument("--camera", type=int, default=0, help="Camera index (0,1,2...)")
args = ap.parse_args()

# --- User alert / email helpers (keeps your original behavior) ---

def alert():
    """Play alarm sound asynchronously."""
    try:
        sound = AudioSegment.from_file("alarm.wav", format="wav")
        threading.Thread(target=play, args=(sound,)).start()
    except Exception as e:
        print("[WARN] Could not play alarm sound:", e)


def send_email(label, image_path=None):
    Sender_Email = "customerproject404nf@gmail.com"
    Reciever_Email = "saiharsha.kotte@gmail.com"
    # Password = input('Enter your email account password: ')
    Password = 'nowdlnospvmgsoth'   # <--- MOVE THIS OUT OF SOURCE for production

    newMessage = EmailMessage()
    newMessage['Subject'] = "Animal Detected"
    newMessage['From'] = Sender_Email
    newMessage['To'] = Reciever_Email
    newMessage.set_content(f'An animal ({label}) has been detected')

    if image_path and os.path.exists(image_path):
        with open(image_path, 'rb') as f:
            image_data = f.read()
            image_type = imghdr.what(f.name)
            image_name = os.path.basename(f.name)
        newMessage.add_attachment(image_data, maintype='image', subtype=image_type, filename=image_name)

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(Sender_Email, Password)
            smtp.send_message(newMessage)
            print(f"[INFO] Email sent for {label}")
    except Exception as e:
        print("[ERROR] Failed to send email:", e)

def upload_to_firebase(label, confidence, image_path):
    print("[DEBUG] upload_to_firebase() called")
    try:
        bucket = storage.bucket()

        blob = bucket.blob(f"detections/{os.path.basename(image_path)}")
        blob.upload_from_filename(image_path)
        blob.make_public()

        image_url = blob.public_url

        ref = db.reference("detections")
        ref.push({
            "animal": label,
            "confidence": round(float(confidence), 2),
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "image_url": image_url
        })

        print("[INFO] Uploaded detection to Firebase")

    except Exception as e:
        print("[ERROR] Firebase upload failed:", e)

def async_email(label, image_path=None):
    threading.Thread(target=send_email, args=(label, image_path)).start()


# --- Configuration ---
CONFIDENCE = 0.5
FINAL_CLASSES = ['bird', 'cat', 'dog', 'sheep', 'horse', 'cow', 'elephant', 'zebra', 'bear', 'giraffe']
MODEL_WEIGHTS = "yolov8n.pt"  # change to yolov8s.pt/yolov8m.pt for better accuracy if you have GPU

# --- Load labels (coco.names) if you want to map class indices to names ---
labelsPath = os.path.join("yolo-coco", "coco.names")
if os.path.exists(labelsPath):
    with open(labelsPath) as f:
        LABELS = [l.strip() for l in f.readlines() if l.strip()]
else:
    # fallback: use COCO ordering expected by Ultralytics
    LABELS = None

# --- Load YOLOv8 model ---
print(f"[INFO] Loading YOLO model from {MODEL_WEIGHTS} ...")
model = YOLO(MODEL_WEIGHTS)

# You can run on CPU or GPU depending on how you installed ultralytics/torch

# --- Video loop ---
# Try AVFoundation backend for macOS first
vs = cv2.VideoCapture(args.camera, cv2.CAP_AVFOUNDATION)
if not vs.isOpened():
    # Fallback to default backend
    vs = cv2.VideoCapture(args.camera)

if not vs.isOpened():
    raise RuntimeError("Could not open video capture device")

(W, H) = (None, None)
flag = True  # to avoid repeated alerts until object leaves
image_save_dir = "images"
os.makedirs(image_save_dir, exist_ok=True)

print("[INFO] Starting detection (press 'q' to quit)")

while True:
    grabbed, frame = vs.read()
    if not grabbed:
        break

    if W is None or H is None:
        (H, W) = frame.shape[:2]

    # Run inference: model returns a Results object list; use the first result
    # set conf to CONFIDENCE to filter weak detections
    results = model(frame, conf=CONFIDENCE)[0]

    # results.boxes contains detected boxes (xyxy), confs, cls
    boxes = results.boxes.xyxy.cpu().numpy() if len(results.boxes) else np.array([])
    confidences = results.boxes.conf.cpu().numpy() if len(results.boxes) else np.array([])
    classes = results.boxes.cls.cpu().numpy().astype(int) if len(results.boxes) else np.array([])

    animal_detected = False

    if boxes.size:
        for box, conf, cls in zip(boxes, confidences, classes):
            x1, y1, x2, y2 = box.astype(int)

            label_name = model.names[int(cls)]  # ✅ correct place

            if label_name in FINAL_CLASSES:
                animal_detected = True

                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(
                    frame,
                    f"{label_name}: {conf:.2f}",
                    (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2
                )

                if flag:
                    timestamp = int(time.time())
                    image_path = os.path.join(
                        image_save_dir, f"{label_name}_{timestamp}.png"
                    )
                    cv2.imwrite(image_path, frame)

                    upload_to_firebase(label_name, conf, image_path)
                    alert()
                    async_email(label_name, image_path)

                    flag = False
    
    # 🔑 RESET FLAG WHEN NO ANIMAL PRESENT
    if not animal_detected:
        flag = True
    cv2.imshow("Output", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

vs.release()
cv2.destroyAllWindows()