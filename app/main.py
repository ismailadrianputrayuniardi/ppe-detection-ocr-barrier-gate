import cv2
import numpy as np
from ultralytics import YOLO
import easyocr
import time
import re
import sqlite3
import threading
import hid
import serial
import os
from database_helper import simpan_log

# --- KONFIGURASI ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
model_path = os.getenv("YOLO_MODEL_PATH", os.path.join(BASE_DIR, "models", "best.pt"))
db_path = os.getenv("WORKER_DB_PATH", os.path.join(BASE_DIR, "database_pltmg.db"))
serial_port = os.getenv("ARDUINO_SERIAL_PORT", "/dev/cu.usbserial-A5069RR4")
source = int(os.getenv("CAMERA_INDEX", "0"))
conf_threshold = 0.5

# ==========================================
# INISIALISASI HARDWARE
# ==========================================
try:
    relay = hid.device()
    relay.open(0x16C0, 0x05DF)
    relay.write([0, 0xFC, 0, 0, 0, 0, 0, 0, 0])
except Exception:
    relay = None

try:
    ser = serial.Serial(serial_port, 9600, timeout=0.1)
except Exception:
    ser = None

# ==========================================
# INISIALISASI DATABASE & MODEL
# ==========================================
conn = sqlite3.connect(db_path, check_same_thread=False)
cursor = conn.cursor()
cursor.execute(
    """
    CREATE TABLE IF NOT EXISTS pekerja (
        id_pekerja TEXT PRIMARY KEY,
        nama TEXT NOT NULL
    )
    """
)
conn.commit()

cursor.execute("SELECT id_pekerja, nama FROM pekerja")
daftar_pekerja = cursor.fetchall()
print(f"Berhasil memuat {len(daftar_pekerja)} pekerja dari database untuk verifikasi.")

model = YOLO(model_path)
print(f"Model yang digunakan: {model.ckpt['model'].yaml.get('model_name', 'YOLOv11n')}")
class_names = model.names
reader = easyocr.Reader(["en"], gpu=False)

cap = cv2.VideoCapture(source)
cap.set(3, 640)
cap.set(4, 480)

# --- VARIABEL STATE & TIMING ---
status_sistem = "CEK_APD"
last_ocr_time = 0
ocr_delay = 0.5
hardware_reset_time = 0
hardware_is_active = False
waktu_hold_apd = 0
last_log_apd_time = 0
waktu_mulai_scan_id = 0

nama_pekerja_aktif = ""
id_pekerja_aktif = ""
ocr_is_running = False
status_verifikasi_sementara = "Menunggu"
percobaan_gagal = 0
prev_frame_time = 0


# ==========================================
# FUNGSI UI & OCR ASINKRON
# ==========================================
def draw_apple_glass(img, x, y, w, h, color=(255, 255, 255), alpha=0.4):
    max_h, max_w = img.shape[:2]
    if y + h > max_h or x + w > max_w:
        return
    sub_img = img[y : y + h, x : x + w]
    blur = cv2.GaussianBlur(sub_img, (45, 45), 0)
    rect = np.zeros(blur.shape, dtype=np.uint8)
    rect[:] = color
    res = cv2.addWeighted(blur, 1 - alpha, rect, alpha, 0)
    img[y : y + h, x : x + w] = res
    cv2.rectangle(img, (x, y), (x + w, y + h), (255, 255, 255), 1, cv2.LINE_AA)


def draw_pill_fps(img, fps):
    x, y, w, h = 530, 20, 90, 32
    draw_apple_glass(img, x, y, w, h, color=(10, 10, 10), alpha=0.7)
    cv2.putText(img, f"{int(fps)} FPS", (x + 18, y + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1, cv2.LINE_AA)


def draw_styled_box(img, box, label, color):
    x1, y1, x2, y2 = box
    cv2.rectangle(img, (x1, y1), (x2, y2), color, 1, cv2.LINE_AA)
    text_label = label.upper()
    if text_label == "ID_CARD":
        text_label = "ID CARD"
    cv2.putText(img, text_label, (x1, y1 - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)


def proses_ocr_background(img_crop):
    global status_sistem, nama_pekerja_aktif, id_pekerja_aktif, ocr_is_running
    global status_verifikasi_sementara, percobaan_gagal

    try:
        folder_bukti = "bukti_visual_ocr"
        os.makedirs(folder_bukti, exist_ok=True)
        waktu_sekarang = time.strftime("%Y%m%d_%H%M%S")

        cv2.imwrite(os.path.join(folder_bukti, f"bukti_1_crop_{waktu_sekarang}.jpg"), img_crop)
        gray = cv2.cvtColor(img_crop, cv2.COLOR_BGR2GRAY)
        cv2.imwrite(os.path.join(folder_bukti, f"bukti_2_greyscale_{waktu_sekarang}.jpg"), gray)
        gray_resized = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        cv2.imwrite(os.path.join(folder_bukti, f"bukti_3_siap_ocr_{waktu_sekarang}.jpg"), gray_resized)

        hasil_baca = reader.readtext(gray_resized, detail=0, allowlist="0123456789")
        print(f"[DEBUG OCR] Hasil Mentah: {hasil_baca}")

        id_ditemukan = False
        for teks in hasil_baca:
            angka_terbaca = re.sub(r"\D", "", teks)
            if len(angka_terbaca) >= 6:
                for id_db, nama_db in daftar_pekerja:
                    if str(id_db) in angka_terbaca:
                        print(f"[DEBUG OCR] MATCH FOUND! ID {id_db}")
                        nama_pekerja_aktif = nama_db
                        id_pekerja_aktif = str(id_db)
                        status_verifikasi_sementara = "COCOK"
                        status_sistem = "SELESAI_BERHASIL"
                        percobaan_gagal = 0
                        id_ditemukan = True
                        break
            if id_ditemukan:
                break

        if not id_ditemukan:
            if len(hasil_baca) > 0:
                percobaan_gagal += 1
                status_verifikasi_sementara = f"TIDAK COCOK ({percobaan_gagal})"
                if percobaan_gagal >= 5:
                    status_sistem = "SELESAI_GAGAL"
            else:
                status_verifikasi_sementara = "MEMINDAI..."

    except Exception as e:
        print(f"[DEBUG OCR] Error: {e}")

    ocr_is_running = False


# ==========================================
# LOOP UTAMA (NON-BLOCKING)
# ==========================================
print("SISTEM RUNNING! Tekan 'Q' untuk keluar.")

while True:
    success, frame = cap.read()
    if not success:
        break

    current_time = time.time()
    fps = 1.0 / (current_time - prev_frame_time) if prev_frame_time > 0 else 0
    prev_frame_time = current_time

    results = model(frame, stream=True, conf=conf_threshold, verbose=False, imgsz=320)
    deteksi_saat_ini = []
    box_id_card = None

    for r in results:
        for box in r.boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            label = class_names[int(box.cls[0])]
            deteksi_saat_ini.append(label)
            b_color = (0, 255, 0) if label in ["Helm", "Rompi"] else (0, 180, 255)
            draw_styled_box(frame, (x1, y1, x2, y2), label, b_color)
            if label in ["ID Card", "id_card"]:
                box_id_card = (x1, y1, x2, y2)

    glass_color = (30, 30, 30)
    text_main, text_sub, text_col = "", "", (255, 255, 255)
    alpha_val = 0.4

    if status_sistem == "CEK_APD":
        if "Helm" in deteksi_saat_ini and "Rompi" in deteksi_saat_ini:
            status_sistem, waktu_hold_apd = "APD_OK", current_time
        else:
            text_main, text_sub = "AKSES DITOLAK", "MOHON GUNAKAN HELM & ROMPI"
            glass_color = (0, 0, 120)

            if not hardware_is_active:
                if ser:
                    ser.write(b"2")
                hardware_reset_time, hardware_is_active = current_time + 2.0, True

                if current_time - last_log_apd_time > 10.0:
                    simpan_log("GAGAL APD", "Pekerja tidak menggunakan Helm atau Rompi lengkap", frame)
                    last_log_apd_time = current_time

    elif status_sistem == "APD_OK":
        text_main, text_sub = "APD LENGKAP", "MENYIAPKAN PEMINDAI ID..."
        glass_color, text_col, alpha_val = (200, 200, 0), (0, 0, 0), 0.5

        if current_time - waktu_hold_apd > 2.0:
            status_sistem = "SCAN_ID"
            waktu_mulai_scan_id = current_time

    elif status_sistem == "SCAN_ID":
        glass_color, text_col, alpha_val = (200, 200, 0), (0, 0, 0), 0.5

        if not box_id_card:
            text_main, text_sub = "PEMINDAI AKTIF", "LETAKKAN ID CARD DI DALAM FRAME"
            if current_time - waktu_mulai_scan_id > 10.0:
                status_sistem = "CEK_APD"
        else:
            text_main, text_sub = "MENGIDENTIFIKASI...", f"STATUS DB: {status_verifikasi_sementara}"
            waktu_mulai_scan_id = current_time

            if not ocr_is_running and (current_time - last_ocr_time > ocr_delay):
                last_ocr_time = current_time
                ocr_is_running = True

                pad = 15
                tinggi_kamera, lebar_kamera = frame.shape[:2]
                y1_pad = max(0, box_id_card[1] - pad)
                y2_pad = min(tinggi_kamera, box_id_card[3] + pad)
                x1_pad = max(0, box_id_card[0] - pad)
                x2_pad = min(lebar_kamera, box_id_card[2] + pad)

                img_crop_padded = frame[y1_pad:y2_pad, x1_pad:x2_pad].copy()
                threading.Thread(target=proses_ocr_background, args=(img_crop_padded,), daemon=True).start()

    elif status_sistem == "SELESAI_BERHASIL":
        text_main, text_sub = "AKSES DIBERIKAN", f"SELAMAT DATANG, {nama_pekerja_aktif.upper()}"
        glass_color, text_col, alpha_val = (30, 200, 30), (0, 0, 0), 0.5

        if not hardware_is_active:
            if relay:
                relay.write([0, 0xFF, 0x01, 0, 0, 0, 0, 0, 0])
                relay.write([0, 0xFD, 0x02, 0, 0, 0, 0, 0, 0])
            if ser:
                ser.write(b"1")
            hardware_reset_time, hardware_is_active = current_time + 5.0, True
            simpan_log("BERHASIL", f"Akses dibuka untuk {nama_pekerja_aktif} ({id_pekerja_aktif})", frame)

    elif status_sistem == "SELESAI_GAGAL":
        text_main, text_sub = "AKSES DITOLAK", "ID CARD TIDAK TERDAFTAR"
        glass_color, text_col, alpha_val = (0, 0, 200), (255, 255, 255), 0.6

        if not hardware_is_active:
            if relay:
                relay.write([0, 0xFD, 0x01, 0, 0, 0, 0, 0, 0])
                relay.write([0, 0xFF, 0x02, 0, 0, 0, 0, 0, 0])
            if ser:
                ser.write(b"3")
            hardware_reset_time, hardware_is_active = current_time + 5.0, True
            simpan_log("GAGAL ID", "ID Card tidak valid atau tidak terdaftar di sistem", frame)

    tinggi_frame = frame.shape[0]
    posisi_y_ui = tinggi_frame - 85

    draw_apple_glass(frame, 25, posisi_y_ui, 590, 70, color=glass_color, alpha=alpha_val)
    cv2.putText(frame, text_main, (45, posisi_y_ui + 30), cv2.FONT_HERSHEY_DUPLEX, 0.7, text_col, 1, cv2.LINE_AA)
    cv2.putText(frame, text_sub, (45, posisi_y_ui + 55), cv2.FONT_HERSHEY_SIMPLEX, 0.45, text_col, 1, cv2.LINE_AA)
    draw_pill_fps(frame, fps)

    if hardware_is_active and current_time > hardware_reset_time:
        if relay:
            relay.write([0, 0xFC, 0, 0, 0, 0, 0, 0, 0])
        status_sistem, hardware_is_active = "CEK_APD", False
        status_verifikasi_sementara = "Menunggu"

    cv2.imshow("PLTMG SAFETY AI - PPE & ID GATE", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()
