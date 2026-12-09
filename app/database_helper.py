import sqlite3
from datetime import datetime
import os
import cv2

DB_NAME = "logbook_security.db"


def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        '''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            waktu TIMESTAMP,
            status TEXT,
            keterangan TEXT,
            bukti_path TEXT
        )
        '''
    )
    conn.commit()
    conn.close()


def simpan_log(status, keterangan, gambar_frame=None):
    try:
        bukti_path = ""
        if gambar_frame is not None:
            folder = "bukti_foto"
            if not os.path.exists(folder):
                os.makedirs(folder)
            nama_file = f"bukti_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
            bukti_path = os.path.join(folder, nama_file)
            cv2.imwrite(bukti_path, gambar_frame)

        conn = sqlite3.connect(DB_NAME)
        c = conn.cursor()
        waktu_skrg = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        c.execute(
            'INSERT INTO logs (waktu, status, keterangan, bukti_path) VALUES (?, ?, ?, ?)',
            (waktu_skrg, status, keterangan, bukti_path),
        )
        conn.commit()
        conn.close()
        print(f"[LOG] Foto tersimpan di: {bukti_path}")
    except Exception as e:
        print(f"Error Database: {e}")


init_db()
