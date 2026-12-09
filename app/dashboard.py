import streamlit as st
import sqlite3
import pandas as pd
import os
from datetime import datetime
from streamlit_autorefresh import st_autorefresh

# --- KONFIGURASI HALAMAN ---
st.set_page_config(page_title="Logbook Visual Keamanan", layout="wide")

# Refresh otomatis setiap 4 detik (4000 ms) biar lebih ringan
st_autorefresh(interval=4000, limit=None, key="logbook_refresh")

def load_data():
    try:
        conn = sqlite3.connect('logbook_security.db')
        df = pd.read_sql_query("SELECT * FROM logs ORDER BY id DESC", conn)
        conn.close()
        return df
    except Exception as e:
        return pd.DataFrame(columns=['id', 'waktu', 'status', 'keterangan', 'bukti_path'])

df_raw = load_data()

# --- SIDEBAR (FILTER & EXPORT) ---
st.sidebar.header("🔍 Filter Data")
search_query = st.sidebar.text_input("Cari Nama atau ID Pekerja", "")
status_options = ["Semua", "BERHASIL", "GAGAL APD", "GAGAL ID"]
selected_status = st.sidebar.selectbox("Pilih Status", status_options)

st.sidebar.markdown("---")
st.sidebar.subheader("📁 Ekspor Laporan")

df_filtered = df_raw.copy()
if search_query and not df_filtered.empty:
    df_filtered = df_filtered[df_filtered['keterangan'].str.contains(search_query, case=False, na=False)]
if selected_status != "Semua" and not df_filtered.empty:
    df_filtered = df_filtered[df_filtered['status'] == selected_status]

if not df_filtered.empty:
    csv = df_filtered.to_csv(index=False).encode('utf-8')
    st.sidebar.download_button(
        label="📥 Download Data (CSV)",
        data=csv,
        file_name=f'log_keamanan_{datetime.now().strftime("%Y%m%d")}.csv',
        mime='text/csv'
    )
else:
    st.sidebar.button("📥 Download Data (CSV)", disabled=True)

# --- TAMPILAN UTAMA ---
st.title("📸 Logbook Visual & Bukti Deteksi")

col1, col2, col3 = st.columns(3)
if not df_raw.empty:
    col1.metric("Akses Berhasil", len(df_raw[df_raw['status'] == 'BERHASIL']))
    col2.metric("Pelanggaran APD", len(df_raw[df_raw['status'] == 'GAGAL APD']))
    col3.metric("Kartu Ditolak", len(df_raw[df_raw['status'] == 'GAGAL ID']))
else:
    col1.metric("Akses Berhasil", 0)
    col2.metric("Pelanggaran APD", 0)
    col3.metric("Kartu Ditolak", 0)

st.markdown("---")
st.subheader(f"🕵️‍♂️ {len(df_filtered.head(10))} Aktivitas Terakhir (Terfilter)")

if df_filtered.empty:
    st.info("Belum ada data masuk atau tidak ada data yang cocok dengan filter.")
else:
    for index, row in df_filtered.head(10).iterrows():
        with st.container():
            c_text, c_img = st.columns([2, 1])
            with c_text:
                if row['status'] == "BERHASIL":
                    icon = "✅"
                elif row['status'] == "GAGAL APD":
                    icon = "🦺"
                else:
                    icon = "⚠️"
                st.subheader(f"{icon} {row['status']}")
                st.write(f"**Waktu:** {row['waktu']}")
                st.write(f"**Detail:** {row['keterangan']}")
            with c_img:
                file_path = row['bukti_path']
                if pd.notna(file_path) and os.path.exists(file_path):
                    st.image(file_path, caption="Bukti CCTV", width=250)
                else:
                    st.warning("Tidak ada foto")
            st.divider()
