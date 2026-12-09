import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import folium
from streamlit_folium import st_folium
from datetime import datetime
import pytz
import time

# ==============================================================================
# KONFIGURASI HALAMAN & GAYA DARK-MODE INDUSTRIAL SCADA
# ==============================================================================
st.set_page_config(
    page_title="FLOATING PV SCADA (3 AOI) - UBP GRATI",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .stApp {
        background-color: #0b0f19;
        color: #e2e8f0;
    }
    .scada-header {
        background: linear-gradient(90deg, #0f172a 0%, #1e293b 100%);
        border-left: 6px solid #00f5d4;
        padding: 16px 24px;
        border-radius: 8px;
        margin-bottom: 20px;
        box-shadow: 0 4px 15px rgba(0, 245, 212, 0.15);
    }
    .scada-title {
        font-size: 25px;
        font-weight: 800;
        color: #00f5d4;
        letter-spacing: 0.8px;
        margin: 0;
    }
    .scada-subtitle {
        font-size: 13.5px;
        color: #94a3b8;
        margin-top: 4px;
    }
    .kpi-card {
        background-color: #111827;
        border: 1px solid #1f2937;
        border-top: 3px solid #38bdf8;
        border-radius: 8px;
        padding: 16px;
        text-align: center;
        box-shadow: 0 4px 10px rgba(0,0,0,0.4);
    }
    .kpi-label {
        font-size: 12.5px;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 0.8px;
    }
    .kpi-value {
        font-size: 26px;
        font-weight: 800;
        color: #f8fafc;
        margin: 6px 0;
    }
    .kpi-sub {
        font-size: 12px;
        color: #00f5d4;
    }
    .alarm-normal {
        background-color: rgba(16, 185, 129, 0.15);
        border: 1px solid #10b981;
        color: #34d399;
        padding: 12px 16px;
        border-radius: 6px;
        font-weight: 600;
    }
    .alarm-warning {
        background-color: rgba(245, 158, 11, 0.15);
        border: 1px solid #f59e0b;
        color: #fbbf24;
        padding: 12px 16px;
        border-radius: 6px;
        font-weight: 600;
    }
    .alarm-critical {
        background-color: rgba(239, 68, 68, 0.2);
        border: 1px solid #ef4444;
        color: #f87171;
        padding: 12px 16px;
        border-radius: 6px;
        font-weight: 700;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# WAKTU REAL-TIME WIB & HEADER
# ==============================================================================
tz_wib = pytz.timezone('Asia/Jakarta')
now_wib = datetime.now(tz_wib)
waktu_str = now_wib.strftime("%d %B %Y | %H:%M:%S WIB")

st.markdown(f"""
<div class="scada-header">
    <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap;">
        <div>
            <p class="scada-title">⚡ FLOATING PV SCADA & BATHYMETRY TELEMETRY — PLTGU GRATI</p>
            <p class="scada-subtitle">
                Referensi: Peta Batimetri ITS – DKPU – PT PLN Indonesia Power UBP Grati • 3 Zona Area of Interest (Total 352.242,45 m²)
            </p>
        </div>
        <div style="text-align: right;">
            <span style="background:#0f172a; border:1px solid #00f5d4; color:#00f5d4; padding:6px 12px; border-radius:6px; font-weight:700; font-size:14px;">
                🕒 {waktu_str}
            </span>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# DATA MASTER 3 AREA OF INTEREST (SESUAI TABEL PETA BATIMETRI)
# ==============================================================================
AOI_MASTER = {
    "Area of Interest 1": {
        "lokasi": "Dekat Outfall",
        "luas_m2": 169576.72,
        "warna_label": "Merah",
        "hex": "#ef4444",
        "center": [-7.64350, 113.01680],
        "polygon": [
            [-7.64160, 113.01560],
            [-7.64160, 113.01800],
            [-7.64540, 113.01800],
            [-7.64540, 113.01560],
        ],
        "kedalaman_avg": "2.8 - 4.2 m"
    },
    "Area of Interest 2": {
        "lokasi": "Sisi Barat Jetty",
        "luas_m2": 62818.74,
        "warna_label": "Hijau",
        "hex": "#10b981",
        "center": [-7.64180, 113.02050],
        "polygon": [
            [-7.63980, 113.01980],
            [-7.63980, 113.02115],
            [-7.64380, 113.02115],
            [-7.64380, 113.01980],
        ],
        "kedalaman_avg": "3.5 - 5.0 m"
    },
    "Area of Interest 3": {
        "lokasi": "Sisi Timur Jetty",
        "luas_m2": 119846.99,
        "warna_label": "Kuning",
        "hex": "#facc15",
        "center": [-7.64195, 113.02235],
        "polygon": [
            [-7.63995, 113.02180],
            [-7.63995, 113.02290],
            [-7.64395, 113.02290],
            [-7.64395, 113.02180],
        ],
        "kedalaman_avg": "3.0 - 4.6 m"
    }
}

# ==============================================================================
# SIDEBAR: SELEKSI AREA, PARAMETER DESAIN & SIMULASI OPERASI
# ==============================================================================
with st.sidebar:
    st.markdown("### 🗺️ Seleksi Area of Interest (AoI)")
    pilihan_aoi = st.multiselect(
        "Pilih Zona Aktif untuk Kalkulasi:",
        options=list(AOI_MASTER.keys()),
        default=list(AOI_MASTER.keys())
    )
    if not pilihan_aoi:
        pilihan_aoi = list(AOI_MASTER.keys())
        st.warning("Minimal 1 area dipilih. Menampilkan seluruh zona.")

    st.markdown("### ⚙️ Parameter Teknis Floating PV")
    gcr = st.slider("Ground Coverage Ratio (GCR %)", 45, 70, 56, help="Rasio area modul PV terhadap luas permukaan perairan AoI")
    modul_wp = st.selectbox("Kapasitas Modul Marine-Grade (Wp)", [550, 580, 600, 620], index=1)
    tilt_deg = st.slider("Sudut Kemiringan Modul (°)", 5, 15, 10)

    # Perhitungan Total Luas & Kapasitas berdasarkan AoI yang dipilih
    luas_per_modul = 2.58  # m2 per modul
    total_luas_m2 = sum(AOI_MASTER[k]["luas_m2"] for k in pilihan_aoi)
    total_luas_modul_m2 = total_luas_m2 * (gcr / 100.0)
    total_modul = int(total_luas_modul_m2 / luas_per_modul)
    total_kapasitas_mwp = (total_modul * modul_wp) / 1e6

    st.info(f"""
    **Ringkasan Zona Terpilih ({len(pilihan_aoi)} AoI):**
    - **Total Luas Perairan:** `{total_luas_m2:,.2f} m²`
    - **Luas Efektif Modul:** `{total_luas_modul_m2:,.2f} m²`
    - **Total Modul PV:** `{total_modul:,} unit`
    - **Total Kapasitas:** `{total_kapasitas_mwp:.2f} MWp`
    """)

    st.markdown("---")
    st.markdown("### 🌊 Simulasi Kondisi Perairan")
    mode_simulasi = st.radio(
        "Skenario Telemetri:",
        [
            "Normal (Operasi Optimal)",
            "Gelombang Tinggi & Arus Outfall Kuat",
            "Soiling Garam / Biofouling Tinggi"
        ],
        index=0
    )
    auto_refresh = st.checkbox("Auto-Refresh Real-Time (10 dtk)", value=False)

# ==============================================================================
# GENERATOR TELEMETRI REAL-TIME
# ==============================================================================
np.random.seed(int(now_wib.timestamp()) % 1000)

if mode_simulasi == "Normal (Operasi Optimal)":
    irradiance = np.random.uniform(850, 935)
    suhu_air_intake = np.random.uniform(28.5, 29.8)
    suhu_air_outfall = suhu_air_intake + np.random.uniform(3.5, 5.0)  # Efek thermal plume outfall
    tinggi_gelombang = np.random.uniform(0.18, 0.38)
    beban_mooring_kn = np.random.uniform(45.0, 62.0)
    pr_persen = np.random.uniform(86.2, 89.8)
elif mode_simulasi == "Gelombang Tinggi & Arus Outfall Kuat":
    irradiance = np.random.uniform(640, 760)
    suhu_air_intake = np.random.uniform(28.0, 29.2)
    suhu_air_outfall = suhu_air_intake + np.random.uniform(4.0, 5.5)
    tinggi_gelombang = np.random.uniform(0.85, 1.30)
    beban_mooring_kn = np.random.uniform(118.0, 148.0)
    pr_persen = np.random.uniform(79.5, 83.2)
else:
    irradiance = np.random.uniform(860, 925)
    suhu_air_intake = np.random.uniform(29.2, 30.5)
    suhu_air_outfall = suhu_air_intake + np.random.uniform(4.2, 5.8)
    tinggi_gelombang = np.random.uniform(0.22, 0.42)
    beban_mooring_kn = np.random.uniform(52.0, 68.0)
    pr_persen = np.random.uniform(72.0, 76.5)

daya_aktif_mw = total_kapasitas_mwp * (irradiance / 1000.0) * (pr_persen / 100.0)
energi_harian_mwh = total_kapasitas_mwp * 4.65 * (pr_persen / 100.0)
co2_reduksi_ton = energi_harian_mwh * 0.85

# ==============================================================================
# BARIS 1: 5 KARTU METRIK KPI UTAMA
# ==============================================================================
c1, c2, c3, c4, c5 = st.columns(5)

with c1:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color: #00f5d4;">
        <div class="kpi-label">Total Luas Area Aktif</div>
        <div class="kpi-value">{total_luas_m2:,.2f} m²</div>
        <div class="kpi-sub">{total_luas_m2/10000:.2f} Hektar ({len(pilihan_aoi)} Zona AoI)</div>
    </div>
    """, unsafe_allow_html=True)

with c2:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color: #38bdf8;">
        <div class="kpi-label">Kapasitas Desain Terpasang</div>
        <div class="kpi-value">{total_kapasitas_mwp:.2f} MWp</div>
        <div class="kpi-sub">{total_modul:,} Modul ({modul_wp} Wp | GCR {gcr}%)</div>
    </div>
    """, unsafe_allow_html=True)

with c3:
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color: #60a5fa;">
        <div class="kpi-label">Daya Aktif Real-Time (Pac)</div>
        <div class="kpi-value">{daya_aktif_mw:.2f} MW</div>
        <div class="kpi-sub">Irradiance: {irradiance:.0f} W/m²</div>
    </div>
    """, unsafe_allow_html=True)

with c4:
    warna_pr = "#10b981" if pr_persen >= 85 else ("#f59e0b" if pr_persen >= 78 else "#ef4444")
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color: {warna_pr};">
        <div class="kpi-label">Performance Ratio (PR)</div>
        <div class="kpi-value" style="color:{warna_pr};">{pr_persen:.1f}%</div>
        <div class="kpi-sub">Estimasi: {energi_harian_mwh:.1f} MWh/hari</div>
    </div>
    """, unsafe_allow_html=True)

with c5:
    warna_wave = "#10b981" if tinggi_gelombang < 0.6 else "#ef4444"
    st.markdown(f"""
    <div class="kpi-card" style="border-top-color: {warna_wave};">
        <div class="kpi-label">Gelombang & Mooring</div>
        <div class="kpi-value" style="color:{warna_wave};">{tinggi_gelombang:.2f} m</div>
        <div class="kpi-sub">Max Load: {beban_mooring_kn:.1f} kN | CO₂ -{co2_reduksi_ton:.1f}t</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ==============================================================================
# BARIS 2: EARLY WARNING ALARM SYSTEM
# ==============================================================================
if mode_simulasi == "Normal (Operasi Optimal)":
    st.markdown(f"""
    <div class="alarm-normal">
        🟢 STATUS SISTEM NORMAL — Seluruh array ponton pada AoI 1 (Outfall), AoI 2 (Barat Jetty), dan AoI 3 (Timur Jetty) stabil. Suhu air intake: {suhu_air_intake:.1f}°C | Suhu air outfall: {suhu_air_outfall:.1f}°C.
    </div>
    """, unsafe_allow_html=True)
elif mode_simulasi == "Gelombang Tinggi & Arus Outfall Kuat":
    st.markdown(f"""
    <div class="alarm-critical">
        🔴 PERINGATAN HIDRODINAMIKA — Gelombang {tinggi_gelombang:.2f} m & beban mooring {beban_mooring_kn:.1f} kN! 
        Tindakan: Pantau tegangan anchor line pada AoI 1 (Dekat Outfall) dan AoI 3 (Sisi Timur Jetty yang terbuka terhadap gelombang laut lepas).
    </div>
    """, unsafe_allow_html=True)
else:
    st.markdown(f"""
    <div class="alarm-warning">
        🟡 PERINGATAN SOILING / KRISTAL GARAM — PR turun ke {pr_persen:.1f}%. 
        Tindakan: Aktifkan siklus pembilasan air tawar otomatis & periksa potensi penumpukan biofouling/ubur-ubur di sekitar perimeter AoI 2 (Sisi Barat Jetty).
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ==============================================================================
# BARIS 3: PETA GEOSPASIAL 3 AOI & GRAFIK PERBANDINGAN KAPASITAS / PRODUKSI
# ==============================================================================
col_map, col_chart = st.columns([1.15, 1.15])

with col_map:
    st.markdown("#### 🛰️ Peta Tata Letak 3 Area of Interest (Sesuai Peta Batimetri)")
    
    m = folium.Map(
        location=[-7.6422, 113.0198],
        zoom_start=15,
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery"
    )
    
    for nama_aoi, info in AOI_MASTER.items():
        aktif = nama_aoi in pilihan_aoi
        kap_aoi = (int((info["luas_m2"] * (gcr / 100.0)) / luas_per_modul) * modul_wp) / 1e6
        
        folium.Polygon(
            locations=info["polygon"],
            color=info["hex"],
            weight=3 if aktif else 1,
            fill=True,
            fill_color=info["hex"],
            fill_opacity=0.42 if aktif else 0.12,
            tooltip=(
                f"<b>{nama_aoi} ({info['warna_label']})</b><br>"
                f"Lokasi: {info['lokasi']}<br>"
                f"Luas: {info['luas_m2']:,.2f} m²<br>"
                f"Kapasitas Desain: {kap_aoi:.2f} MWp"
            )
        ).add_to(m)

    # Marker Referensi Infrastruktur PLTGU Grati
    folium.Marker(
        [-7.6435, 113.0168],
        popup="AoI 1: Dekat Outfall (169.576,72 m²)",
        icon=folium.Icon(color="red", icon="bolt", prefix="fa")
    ).add_to(m)
    folium.Marker(
        [-7.6418, 113.0205],
        popup="AoI 2: Sisi Barat Jetty (62.818,74 m²)",
        icon=folium.Icon(color="green", icon="bolt", prefix="fa")
    ).add_to(m)
    folium.Marker(
        [-7.64195, 113.02235],
        popup="AoI 3: Sisi Timur Jetty (119.846,99 m²)",
        icon=folium.Icon(color="orange", icon="bolt", prefix="fa")
    ).add_to(m)

    st_folium(m, width=None, height=430, use_container_width=True)

with col_chart:
    st.markdown("#### 📈 Kurva Profil Daya Harian per Zona AoI (MW)")
    
    jam = np.arange(5, 19)
    irrad_kurva = 920 * np.exp(-0.5 * ((jam - 12.0) / 2.4) ** 2)
    irrad_kurva[0] = 35
    irrad_kurva[-1] = 40
    
    fig = go.Figure()
    for nama_aoi in pilihan_aoi:
        info = AOI_MASTER[nama_aoi]
        kap_aoi = (int((info["luas_m2"] * (gcr / 100.0)) / luas_per_modul) * modul_wp) / 1e6
        # Koreksi suhu outfall pada AoI 1 sedikit menurunkan PR sebesar ~1.2% dibanding sisi intake
        faktor_suhu = 0.988 if nama_aoi == "Area of Interest 1" else 1.0
        daya_kurva = kap_aoi * (irrad_kurva / 1000.0) * (pr_persen / 100.0) * faktor_suhu
        
        fig.add_trace(go.Scatter(
            x=[f"{j:02d}:00" for j in jam],
            y=daya_kurva,
            mode="lines+markers",
            name=f"{nama_aoi} ({info['lokasi']} - {kap_aoi:.2f} MWp)",
            line=dict(color=info["hex"], width=3),
            stackgroup="one"
        ))
        
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#111827",
        plot_bgcolor="#0b0f19",
        height=430,
        margin=dict(l=20, r=20, t=30, b=20),
        yaxis_title="Akumulasi Daya Output (MW)",
        xaxis_title="Waktu Operasi (WIB)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig, use_container_width=True)

# ==============================================================================
# BARIS 4: RINCIAN KARTU & TABEL REKAPITULASI 3 AREA OF INTEREST
# ==============================================================================
st.markdown("#### 📊 Rincian Teknis & Telemetri per Area of Interest (Peta Batimetri)")

cols_aoi = st.columns(3)
rekap_rows = []

for idx, (nama_aoi, info) in enumerate(AOI_MASTER.items()):
    luas_mod = info["luas_m2"] * (gcr / 100.0)
    jml_mod = int(luas_mod / luas_per_modul)
    kap_mwp = (jml_mod * modul_wp) / 1e6
    
    # Karakteristik termal & hidrodinamika spesifik per zona
    if nama_aoi == "Area of Interest 1":
        suhu_sel = suhu_air_outfall + (irradiance * 0.015)
        moor_zone = beban_mooring_kn * 1.05
        catatan_teknis = "Perhatikan plume air hangat outfall (+3-5°C)"
    elif nama_aoi == "Area of Interest 2":
        suhu_sel = suhu_air_intake + (irradiance * 0.015)
        moor_zone = beban_mooring_kn * 0.85
        catatan_teknis = "Terlindung breakwater, suhu air paling dingin"
    else:
        suhu_sel = suhu_air_intake + (irradiance * 0.0155)
        moor_zone = beban_mooring_kn * 1.12
        catatan_teknis = "Terbuka ke laut timur, butuh damper gelombang"

    prod_mwh = kap_mwp * 4.65 * (pr_persen / 100.0)
    status_aktif = "AKTIF" if nama_aoi in pilihan_aoi else "NON-AKTIF"

    rekap_rows.append({
        "Nama Zona": nama_aoi,
        "Lokasi": info["lokasi"],
        "Warna Peta": info["warna_label"],
        "Luas Area (m²)": f"{info['luas_m2']:,.2f}",
        "Jumlah Modul": f"{jml_mod:,}",
        "Kapasitas (MWp)": round(kap_mwp, 2),
        "Estimasi Energi (MWh/hari)": round(prod_mwh, 2),
        "Kedalaman Batimetri": info["kedalaman_avg"],
        "Status": status_aktif
    })

    with cols_aoi[idx]:
        st.markdown(f"""
        <div style="background:#111827; border:1px solid #1f2937; border-left:5px solid {info['hex']}; border-radius:8px; padding:16px;">
            <div style="font-weight:800; color:{info['hex']}; font-size:16px;">{nama_aoi} ({info['warna_label']})</div>
            <div style="font-size:13px; color:#94a3b8; margin-bottom:10px;">📍 Lokasi: <b>{info['lokasi']}</b></div>
            <div style="font-size:13.5px; color:#e2e8f0; line-height:1.7;">
                • Luas Area: <b>{info['luas_m2']:,.2f} m²</b><br>
                • Kapasitas Desain: <b>{kap_mwp:.2f} MWp</b> ({jml_mod:,} modul)<br>
                • Estimasi Produksi: <b>{prod_mwh:.2f} MWh/hari</b><br>
                • Suhu Sel PV: <b>{suhu_sel:.1f} °C</b> | Mooring: <b>{moor_zone:.1f} kN</b><br>
                • Catatan Desain: <i>{catatan_teknis}</i>
            </div>
        </div>
        """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)
st.dataframe(pd.DataFrame(rekap_rows), use_container_width=True, hide_index=True)

if auto_refresh:
    time.sleep(10)
    st.rerun()
