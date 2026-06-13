import argparse
import os
import queue
import threading
import time

import cv2
import cvzone
import google.generativeai as genai
import pyttsx3
from dotenv import load_dotenv
from PIL import Image
from ultralytics import YOLO


DEFAULT_CAMERA_URL = "http://192.168.43.204:81/stream"
SPEECH_COOLDOWN_SECONDS = 2.0
DETECTION_CONFIDENCE = 0.4


class Speaker:
    def __init__(self):
        self._queue = queue.Queue()
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def say(self, text):
        if text:
            self._queue.put(str(text).strip())

    def _worker(self):
        engine = pyttsx3.init()
        while True:
            text = self._queue.get()
            try:
                engine.say(text)
                engine.runAndWait()
            except Exception as exc:
                print(f"Speech error: {exc}")
            finally:
                self._queue.task_done()


def create_gemini_model():
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        return None

    genai.configure(api_key=api_key)
    return genai.GenerativeModel("gemini-2.0-flash")


def open_camera(camera_url):
    cap = cv2.VideoCapture(camera_url)
    if not cap.isOpened():
        print(f"Could not connect to camera stream: {camera_url}")
    return cap


def describe_scene(img_cv2, gemini_model, speaker, analyzing_state):
    try:
        if gemini_model is None:
            print("Gemini is disabled. Set GOOGLE_API_KEY in .env to enable scene descriptions.")
            speaker.say("Scene description is not configured.")
            return

        print("Snapshot taken. Sending to Gemini...")
        speaker.say("Analyzing.")

        img_rgb = cv2.cvtColor(img_cv2, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(img_rgb)
        prompt = "Describe this scene for a blind person. Keep it under 20 words and mention immediate hazards first."
        response = gemini_model.generate_content([prompt, pil_image])

        text = getattr(response, "text", "").strip()
        if not text:
            text = "I could not describe the scene."

        print(f"Gemini says: {text}")
        speaker.say(text)
    except Exception as exc:
        print(f"Gemini error: {exc}")
        speaker.say("I am having trouble connecting.")
    finally:
        time.sleep(1)
        analyzing_state["value"] = False
        print("System ready again.")


def classify_position(center_x, image_width):
    left_boundary = image_width // 3
    right_boundary = left_boundary * 2

    if center_x < left_boundary:
        return "Left", "Move Right", (0, 255, 0)
    if center_x > right_boundary:
        return "Right", "Move Left", (0, 255, 0)
    return "Center", "Stop", (0, 0, 255)


def main():
    parser = argparse.ArgumentParser(description="Blind Eye Glasses navigator")
    parser.add_argument("--camera-url", default=DEFAULT_CAMERA_URL, help="ESP32-CAM stream URL")
    parser.add_argument("--model", default="yolov8n.pt", help="YOLO model path or name")
    parser.add_argument("--width", type=int, default=640, help="Frame width")
    parser.add_argument("--height", type=int, default=480, help="Frame height")
    args = parser.parse_args()

    load_dotenv()
    speaker = Speaker()
    gemini_model = create_gemini_model()

    print("Loading YOLO model...")
    model = YOLO(args.model)
    class_names = model.names

    cap = open_camera(args.camera_url)
    last_speech_time = 0
    analyzing_state = {"value": False}

    while True:
        try:
            success, img = cap.read()
            if not success:
                print("Video lost. Reconnecting...")
                cap.release()
                time.sleep(2)
                cap = open_camera(args.camera_url)
                continue

            img = cv2.resize(img, (args.width, args.height))
            img_height, img_width, _ = img.shape

            results = model(img, stream=True, verbose=False)
            detected_objects = []

            for result in results:
                for box in result.boxes:
                    x1, y1, x2, y2 = [int(value) for value in box.xyxy[0]]
                    width = x2 - x1
                    height = y2 - y1
                    confidence = float(box.conf[0])
                    class_id = int(box.cls[0])

                    if confidence < DETECTION_CONFIDENCE:
                        continue

                    current_class = class_names.get(class_id, f"object {class_id}")
                    center_x = x1 + (width // 2)
                    location, command, color = classify_position(center_x, img_width)
                    sentence = f"{current_class} {location}. {command}."

                    cvzone.cornerRect(img, (x1, y1, width, height), colorR=color)
                    cvzone.putTextRect(img, sentence, (max(0, x1), max(35, y1)), scale=1, thickness=1)
                    detected_objects.append(sentence)

            current_time = time.time()
            if detected_objects and (current_time - last_speech_time) > SPEECH_COOLDOWN_SECONDS:
                speaker.say(detected_objects[0])
                last_speech_time = current_time

            if analyzing_state["value"]:
                cvzone.putTextRect(img, "ANALYZING SCENE...", (50, 50), scale=2, thickness=2, colorR=(0, 0, 255))
            else:
                status = "READY (Press Space)" if gemini_model else "READY (Gemini off)"
                cvzone.putTextRect(img, status, (50, 50), scale=1, thickness=1, colorR=(0, 255, 0))

            cv2.imshow("Blind Eye Glasses Navigator", img)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == 32 and not analyzing_state["value"]:
                analyzing_state["value"] = True
                threading.Thread(
                    target=describe_scene,
                    args=(img.copy(), gemini_model, speaker, analyzing_state),
                    daemon=True,
                ).start()
        except KeyboardInterrupt:
            break
        except Exception as exc:
            print(f"Error: {exc}")
            time.sleep(1)

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
