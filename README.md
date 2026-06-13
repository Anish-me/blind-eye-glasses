# Blind Eye Glasses

Prototype assistive glasses using an ESP32-CAM video stream, YOLO object detection, speech guidance, and optional Gemini scene description.

## Project Files

- `src/blind_glass.py` - laptop-side navigator app.
- `firmware/ESP32_CAM_Stream/ESP32_CAM_Stream.ino` - ESP32-CAM MJPEG stream server.
- `.env.example` - local environment variables.
- `requirements.txt` - Python dependencies.

## Hardware Flow

1. ESP32-CAM connects to Wi-Fi.
2. ESP32-CAM serves MJPEG video at `http://<ESP32-IP>:81/stream`.
3. Laptop Python app reads the stream.
4. YOLO detects objects and speaks navigation hints.
5. Press Space to ask Gemini for a short scene description.

## Setup

### 1. Flash ESP32-CAM

Open `firmware/ESP32_CAM_Stream/ESP32_CAM_Stream.ino` in Arduino IDE.

Set:

```cpp
const char* WIFI_SSID = "your-wifi-name";
const char* WIFI_PASSWORD = "your-wifi-password";
```

Board settings:

- Board: AI Thinker ESP32-CAM
- PSRAM: Enabled
- Upload speed: 115200

After upload, open Serial Monitor at 115200 baud. Copy the printed stream URL.

### 2. Install Python Dependencies

```powershell
cd outputs\blind-eye-glasses
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Optional Gemini Key

Copy `.env.example` to `.env` and set:

```text
GOOGLE_API_KEY=your_key_here
```

If no key is set, object navigation still works. Spacebar scene description is disabled.

### 4. Run

```powershell
python src\blind_glass.py --camera-url http://<ESP32-IP>:81/stream
```

Controls:

- `Space` - describe current scene with Gemini.
- `q` - quit.

## Immediate Fixes Made

- Removed hardcoded Google API key from code.
- Added CLI config for camera URL.
- Added environment-variable based Gemini setup.
- Made YOLO device selection automatic, so it works on CPU-only laptops.
- Serialized speech output to avoid overlapping `pyttsx3` calls.
- Fixed ESP32 Arduino compile errors: `Serial.begin(115200);` and `delay(1000);`.

## Next Tests

- Compile ESP32 sketch in Arduino IDE.
- Confirm Serial Monitor prints `MJPEG Stream: http://<IP>:81/stream`.
- Open the stream URL in a browser.
- Run `python src\blind_glass.py --camera-url http://<IP>:81/stream`.
- Walk test with objects at left, center, and right positions.
