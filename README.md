# FaceMo V2

**Real-Time Facial Motion Capture for Blender (Auto-Rig Pro)**

FaceMo is a lightweight, high-performance facial mocap solution that uses a standard webcam to drive a 3D character in Blender. It uses MediaPipe FaceMesh for tracking and streams animation data over TCP to a custom Blender Addon.

---

## 🚀 Features
*   **Geometric Head Tracking**: Rock-solid stability using nose-relative geometry (no jitter).
*   **Iris Tracking**: Real-time eye gaze with blink correction (eyes center when closed).
*   **Expression Tracking**:
    *   **Mouth**: Accurate jaw open/closed and left/right movement.
    *   **Smile**: High-sensitivity detection (works even with subtle movements).
    *   **Brows**: Bidirectional tracking (Raise and Frown).
*   **Auto-Calibration**: Instantly learns your "Neutral Face" to ignore resting features.
*   **Recalibrate Button**: Fix offsets anytime with a single click.

---

## 📦 Installation

### 1. Requirements
*   Python 3.10 or newer
*   Blender 3.0+ (Tested on 3.6/4.0)
*   A Webcam

### 2. Desktop App Setup
```bash
# Install dependencies
pip install -r requirements.txt

# Run the App
python run_app.py
```

### 3. Blender Addon Setup
1.  Open Blender.
2.  Go to **Edit -> Preferences -> Add-ons**.
3.  Click **Install...** and select `FaceMoConnect.py` (located in `../FaceMoConnect/FaceMoBlenderAddon/`).
4.  Enable the Add-on ("Animation: FaceMo Connect").

---

## 🎮 How to Use

### Step 1: Prepare Blender
1.  Open your character file (Must use **Auto-Rig Pro** face rig).
2.  Open the **Sidebar (N-Panel)** -> **FaceMo** tab.
3.  Select your Rig in the "Rig" field.
4.  **(Optional)** Click **"Auto Detect ARP Bones"** to fill in the bone names automatically. *(Note: The addon defaults to standard names, so you can often skip this).*
5.  Click **"Start Live"**. The status will show "Disconnected" (waiting for app).

### Step 2: Start Desktop App
1.  Run `python run_app.py`.
2.  Select your Camera from the dropdown.
3.  Click **Start**.

### Step 3: Calibration (Critical!)
*   **The First 2 Seconds**: When you click Start, the app spends 2 seconds measuring your face.
*   **SIT STILL**: Do not smile, do not talk. Look straight ahead with a neutral expression.
*   After 2 seconds, the tracking activates.

### Step 4: Refine
*   **Recalibrate**: If your avatar looks angry or smiling when you aren't, click the **"Recalibrate (Neutral)"** button in the app while keeping a neutral face.
*   **Debug Overlay**: Check the yellow text on the video preview.
    *   `Smile: 0.00` = Neutral.
    *   `Smile: 0.80` = Smiling.
    *   If numbers move but rig doesn't -> Check Blender Bone Names.
    *   If numbers stay 0.00 -> Click Recalibrate.

---

## 🔧 Troubleshooting

### "My character isn't moving!"
1.  Ensure you clicked **"Start Live"** in Blender.
2.  Check the **IP/Port** in both apps (Default: `127.0.0.1` : `9000`).
3.  Check the **Bone Names** in the Blender Addon panel. Do they match your rig?

### "The smile/brows are stuck!"
1.  You likely calibrated while smiling.
2.  Relax your face.
3.  Click **"Recalibrate (Neutral)"** in the Desktop App.

### "The head is jittery"
1.  Increase **"Smoothing"** in the Blender Addon panel (Try `0.5` or `0.7`).

---

## 📂 Project Structure
*   `ext/`: External libraries.
*   `facemo/core/tracker/`: MediaPipe and Feature Extraction logic.
*   `facemo/core/channels/`: Logic to convert features to 0..1 channels.
*   `facemo/ui/`: PySide6 User Interface.
*   `FaceMoConnect/`: The Blender Addon script.


## 📬 Contact

**Developer:** Ashinshana Kawshal  
🌐 Portfolio: https://kawshal.vercel.app/  
📧 Email: kawshals258@gmail.com  
📱 Phone / WhatsApp: +94 74 053 2502  

Feel free to contact me for:
- Feature requests  
- Bug reports  
- Collaboration  
- Custom software solutions  


Open an issue or contact me directly for support, features, or collaboration.

