# Automated PPE Detection & Worker ID Verification Barrier Gate

**Real-Time Personal Protective Equipment (PPE) Compliance Detection and Worker Identity Recognition System Using YOLOv11n, EasyOCR, Arduino Uno R3, and Streamlit**

> Final Project — Department of Electrical Automation Engineering, Institut Teknologi Sepuluh Nopember (ITS)  
> Industry Partner: **PLTMG PT Lamong Energi Indonesia (PELINDO Group)**  
> Author: **Ismail Adrian Putra Yuniardi** ([LinkedIn](https://linkedin.com/in/ismailadrian) · [Portfolio](https://ismailadrianputrayuniardi.github.io))

---

## Overview

High-risk industrial environments such as Gas-Engine Power Plants (**PLTMG**) require strict Occupational Safety and Health (**K3 / HSE**) enforcement. Manual security inspection is prone to human fatigue and inconsistent logging across 24-hour operations.

This system automates physical access verification at plant entry points through a **defense-in-depth** workflow:
1. **Real-Time PPE Detection (`YOLOv11n`)** verifies that personnel wear both a **safety helmet** and a **safety vest**.
2. **Asynchronous ID Card Verification (`OpenCV + EasyOCR + Regex + SQLite`)** crops the detected ID card, extracts the numeric employee ID in a background thread, and validates it using strict **Exact Match** lookup against an SQLite access database.
3. **Electromechanical Actuation (`Arduino Uno R3 + 2-Channel USB Relay`)** opens the servo-driven barrier gate (5-second non-blocking hold) with a green LED for compliant personnel, or keeps the gate locked while triggering a 12V red LED + buzzer alarm for violations.
4. **HSE Audit Dashboard (`Streamlit + SQLite`)** logs every access event with timestamped bounding-box image evidence, status/employee filters, and CSV export.

---

## System Architecture

```mermaid
flowchart LR
    CAM["4K Webcam (Emeet C60E)"] --> YOLO["YOLOv11n (imgsz=320)<br/>Helmet, Vest, ID Card"]
    YOLO -->|Missing PPE| DENY["Lock Gate + 12V Red LED & Buzzer"]
    YOLO -->|PPE Complete| OCR["Async Background Thread<br/>OpenCV Grayscale + ROI -> EasyOCR -> Regex"]
    OCR --> DB[("SQLite Local DB<br/>Exact Match ID Check")]
    DB -->|Valid ID| GRANT["Arduino Uno R3 + USB Relay Ch-1<br/>Open MG996R Servo Gate (5s Timer) + Green LED"]
    DB -->|Invalid ID| DENY
    DB --> LOG["Event Log + .jpg Evidence Archive"]
    LOG --> UI["Streamlit Web Dashboard<br/>Live Stats, Visual Logbook, CSV Export"]
```

---

## Hardware & Electrical Integration

| Subsystem | Component | Role |
| :--- | :--- | :--- |
| Visual Input | Emeet C60E 4K Webcam | Real-time video stream (~30 FPS) |
| Processing Unit | PC / Laptop + Arduino Uno R3 | Runs YOLOv11/OCR/UI; Arduino handles PWM servo actuation over USB serial (`9600 baud`) |
| Power Supply | 12V DC Adapter + LM2596 Buck Converter | Powers 12V warning circuit directly and steps down to stable 5V DC for actuator |
| Switching / Isolation | 2-Channel USB Relay Module (HID) | Ch-1 smart-switch cuts 5V servo power during standby (prevents servo jitter); Ch-2 drives 12V alarm circuit |
| Actuators & Indicators | MG996R Metal-Gear Servo, 12V Red/Green LEDs, 12V Active Buzzer | Physical 500 mm barrier arm actuation & audio-visual status feedback |
| Operator HMI | HDMI LCD Display | Real-time on-site verification status display |

---

## Evaluation & Experimental Results

### 1. Object Detection Performance (YOLOv11n vs. YOLOv8)
Trained via transfer learning (`yolo11n.pt`, 150 epochs, batch size 16, AdamW, `lr=0.001`, `imgsz=320`) on 167 curated PLTMG primary + secondary images annotated in Roboflow.

| Metric | YOLOv11n (Selected) | YOLOv8 (Baseline) |
| :--- | :---: | :---: |
| **mAP@0.5** | **95.7%** | 96.9% |
| **mAP@0.5:0.95 (Strict IoU)** | **76.5%** | 73.3% |
| **Safety Vest Detection Accuracy** | **100%** | 100% |
| **ID Card Detection Accuracy** | **100%** | 100% |
| **Safety Helmet Detection Accuracy** | **91.0%** | 86.0% |
| **Helmet Error Rate** | **9.09%** | 13.6% |
| **Background False Positives** | **3** | 6 |

### 2. OCR ID Verification (Exact Match Rate across 463 Test Samples)
- **Optimal Operating Range:** `10–20 cm` perpendicular to camera lens.
- **Peak Exact Match Rate:** **87.10%** at `10 cm` (low-light) and **84.00%** at `10 cm` (ideal light).
- **Strict Security Policy:** Any single-digit mismatch triggers `0%` exact match and denies gate entry.

### 3. System Response, FPS Stability & End-to-End Integration
- **Live Camera Stability:** **~30 FPS** maintained via multithreaded OCR + non-blocking hardware timers.
- **Average Verification Computation Time:** **1.74 s** (1.80 s granted / 1.65 s denied across 20 timed runs).
- **Dashboard Render Latency:** **0.17 s** executed in parallel with hardware actuation.
- **Full Integration Testing:** **30 / 30 passed (100%)** across 3 scenarios (10 valid PPE + valid ID, 10 missing PPE bypassing OCR, 10 valid PPE + unregistered ID).

---

## Repository Structure

```text
ppe-detection-ocr-barrier-gate/
├── app/
│   ├── main.py                # Real-time YOLOv11n + multithreaded EasyOCR + USB Relay/Arduino controller
│   ├── dashboard.py           # Streamlit HSE audit dashboard with visual logbook & CSV export
│   ├── database_helper.py     # SQLite logging & evidence image archiving helper
│   └── init_sample_db.py      # Initializes sample worker DB with demo entries (no private data)
├── firmware/
│   ├── platformio.ini         # PlatformIO configuration for Arduino Uno R3
│   └── src/servo_gerbang.ino  # MG996R servo barrier gate firmware (9600 baud serial)
├── requirements.txt
└── README.md
```

---

## Quick Start

```bash
# 1. Create virtual environment & install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Initialize sample demo worker database
python app/init_sample_db.py

# 3. Run real-time PPE + OCR verification engine (place trained weights at models/best.pt)
python app/main.py

# 4. In a second terminal, launch the Streamlit HSE audit dashboard
streamlit run app/dashboard.py
```

> **Note on Privacy:** Real worker identities, access logs, and plant photos from testing are intentionally excluded via `.gitignore`. Use `app/init_sample_db.py` to test with sample demo records.
