import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import folium
from streamlit_folium import st_folium
from datetime import datetime
import pytz
import math
import time

# ==============================================================================
# KONFIGURASI HALAMAN & GAYA DARK-MODE SCADA MARINE PV
# ==============================================================================
st.set_page_config(
    page_title="MARINE PV REAL-TIME SCADA - PLTGU GRATI",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .stApp {
        background-color: #070b14;
        color: #e2e8f0;
    }
    .scada-banner {
        background: linear-gradient(90deg, #0b1324 0%, #162238 60%, #0d2838 100%);
        border-left: 6px solid #00f5d4;
        border-bottom: 1px solid #1e293b;
        padding: 16px 24px;
        border-radius: 8px;
        margin-bottom: 18px;
        box-shadow: 0 6px 20px rgba(0, 245, 212, 0.12);
    }
    .scada-title {
        font-size: 25px;
        font-weight: 800;
        color: #00f5d4;
        letter-spacing: 0.7px;
        margin: 0;
    }
    .scada-sub {
        font-size: 13px;
        color: #94a3b8;
        margin-top: 4px;
    }
    .kpi-box {
        background-color: #0f172a;
        border: 1px solid #1e293b;
        border-top: 3px solid #38bdf8;
        border-radius: 8px;
        padding: 14px 16px;
        text-align: center;
    }
    .kpi-title {
        font-size: 12px;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 0.7px;
    }
    .kpi-num {
        font-size: 25px;
        font-weight: 800;
        color: #f8fafc;
        margin: 4px 0;
    }
    .kpi-note {
        font-size: 11.5px;
        color: #00f5d4;
    }
    .status-ok {
        background: rgba(16, 185, 129, 0.14);
        border: 1px solid #10b981;
        color: #34d399;
        padding: 11px 16px;
        border-radius: 6px;
        font-weight: 600;
    }
    .status-warn {
        background: rgba(245, 158, 11, 0.14);
        border: 1px solid #f59e0b;
        color: #fbbf24;
        padding: 11px 16px;
        border-radius: 6px;
        font-weight: 600;
    }
    .status-crit {
        background: rgba(239, 68, 68, 0.18);
        border: 1px solid #ef4444;
        color: #f87171;
        padding: 11px 16px;
        border-radius: 6px;
        font-weight: 700;
    }
</style>
""", unsafe_allow_html=True)

# ==============================================================================
# KONVERSI KOORDINAT UTM ZONA 49S (WGS84) -> LATITUDE / LONGITUDE
# ==============================================================================
def utm49s_to_latlon(easting: float, northing: float):
    a = 6378137.0
    f = 1 / 298.257223563
    e = math.sqrt(f * (2 - f))
    k0 = 0.9996
    lon0 = math.radians(111.0)  # Meridian tengah Zona 49 (108E - 114E)

    x = easting - 500000.0
    y = northing - 10000000.0  # Belahan bumi selatan

    m = y / k0
    mu = m / (a * (1 - e**2 / 4 - 3 * e**4 / 64 - 5 * e**6 / 256))

    e1 = (1 - math.sqrt(1 - e**2)) / (1 + math.sqrt(1 - e**2))
    phi1 = (
        mu
        + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu)
        + (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
        + (151 * e1**3 / 96) * math.sin(6 * mu)
        + (1097 * e1**4 / 512) * math.sin(8 * mu)
    )

    n1 = a / math.sqrt(1 - (e * math.sin(phi1)) ** 2)
    t1 = math.tan(phi1) ** 2
    c1 = (e**2 / (1 - e**2)) * (math.cos(phi1) ** 2)
    r1 = a * (1 - e**2) / ((1 - (e * math.sin(phi1)) ** 2) ** 1.5)
    d = x / (n1 * k0)

    lat = phi1 - (n1 * math.tan(phi1) / r1) * (
        d**2 / 2
        - (5 + 3 * t1 + 10 * c1 - 4 * c1**2 - 9 * (e**2 / (1 - e**2))) * d**4 / 24
        + (61 + 90 * t1 + 298 * c1 + 45 * t1**2 - 252 * (e**2 / (1 - e**2)) - 3 * c1**2) * d**6 / 720
    )
    lon = lon0 + (
        d
        - (1 + 2 * t1 + c1) * d**3 / 6
        + (5 - 2 * c1 + 28 * t1 - 3 * c1**2 + 8 * (e**2 / (1 - e**2)) + 24 * t1**2) * d**5 / 120
    ) / math.cos(phi1)

    return math.degrees(lat), math.degrees(lon)

# ==============================================================================
# DATA TITIK LOKASI & BATIMETRI DARI 3 PDF + TAUTAN GOOGLE MAPS
# ==============================================================================
ZONA_DATA = {
    "AoI 1 - Dekat Outfall": {
        "pdf_file": "Area of Interest 1.pdf",
        "maps_url": "https://maps.app.goo.gl/cT5L7a3bbDbiRcKA9",
        "luas_m2": 169576.72,
        "warna": "#ef4444",
        "utm_center": (722900.0, 9154600.0),
        "utm_bbox": (722720.0, 723080.0, 9154350.0, 9154850.0),
        "kedalaman_min_m": -1.15,
        "kedalaman_max_m": -2.27,
        "kedalaman_avg_m": -1.62,
        "titik_sampel": [
            ("AOI1-P1 (Barat Laut)", 722760.0, 9154820.0, -2.18),
            ("AOI1-P2 (Tengah)", 722900.0, 9154600.0, -1.60),
            ("AOI1-P3 (Timur - Dekat Outfall)", 723050.0, 9154420.0, -1.20),
        ],
    },
    "AoI 2 - Sisi Barat Jetty": {
        "pdf_file": "Area of Interest 2.pdf",
        "maps_url": "https://maps.app.goo.gl/Y3YMrPEDerSvccDSA",
        "luas_m2": 62818.74,
        "warna": "#10b981",
        "utm_center": (723460.0, 9154800.0),
        "utm_bbox": (723360.0, 723560.0, 9154520.0, 9155080.0),
        "kedalaman_min_m": 0.03,
        "kedalaman_max_m": -2.15,
        "kedalaman_avg_m": -1.24,
        "titik_sampel": [
            ("AOI2-P1 (Utara Kanal Barat)", 723460.0, 9155050.0, -2.10),
            ("AOI2-P2 (Tengah Jetty Barat)", 723460.0, 9154800.0, -1.24),
            ("AOI2-P3 (Selatan / Intake)", 723460.0, 9154550.0, -0.25),
        ],
    },
    "AoI 3 - Sisi Timur Jetty": {
        "pdf_file": "Area of Interest 3.pdf",
        "maps_url": "https://maps.app.goo.gl/CV7NQBargzxHdvrJ6",
        "luas_m2": 119846.99,
        "warna": "#facc15",
        "utm_center": (723800.0, 9154800.0),
        "utm_bbox": (723720.0, 723920.0, 9154500.0, 9155100.0),
        "kedalaman_min_m": -1.22,
        "kedalaman_max_m": -2.87,
        "kedalaman_avg_m": -2.14,
        "titik_sampel": [
            ("AOI3-P1 (Utara Laut Terbuka)", 723780.0, 9155050.0, -2.82),
            ("AOI3-P2 (Tengah Jetty Timur)", 723800.0, 9154800.0, -2.22),
            ("AOI3-P3 (Selatan Timur Jetty)", 723780.0, 9154520.0, -1.31),
        ],
    },
}

# Konversi koordinat semua zona & titik batimetri ke WGS84
for z_name, z_info in ZONA_DATA.items():
    c_lat, c_lon = utm49s_to_latlon(*z_info["utm_center"])
    z_info["lat"] = c_lat
    z_info["lon"] = c_lon

    x1, x2, y1, y2 = z_info["utm_bbox"]
    z_info["poly_latlon"] = [
        list(utm49s_to_latlon(x1, y2)),
        list(utm49s_to_latlon(x2, y2)),
        list(utm49s_to_latlon(x2, y1)),
        list(utm49s_to_latlon(x1, y1)),
    ]

    titik_ll = []
    for label, ux, uy, ked in z_info["titik_sampel"]:
        t_lat, t_lon = utm49s_to_latlon(ux, uy)
        titik_ll.append({
            "titik": label,
            "utm_x": ux,
            "utm_y": uy,
            "lat": round(t_lat, 6),
            "lon": round(t_lon, 6),
            "kedalaman_m": ked,
        })
    z_info["titik_detail"] = titik_ll

# ==============================================================================
# WAKTU REAL-TIME WIB & HEADER
# ==============================================================================
tz_wib = pytz.timezone("Asia/Jakarta")
now_wib = datetime.now(tz_wib)
waktu_str = now_wib.strftime("%d %B %Y | %H:%M:%S WIB")

st.markdown(f"""
<div class="scada-banner">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <div>
            <p class="scada-title">🌊 MARINE PV REAL-TIME PRODUCTION SCADA — PLTGU GRATI</p>
            <p class="scada-sub">
                Pemetaan Titik Lokasi & Batimetri (AoI 1, AoI 2, AoI 3 • UTM 49S) • PT PLN Indonesia Power UBP Grati
            </p>
        </div>
        <div>
            <span style="background:#070b14; border:1px solid #00f5d4; color:#00f5d4; padding:7px 14px; border-radius:6px; font-weight:700; font-size:13.5px;">
                🕒 {waktu_str}
            </span>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# SIDEBAR: KONTROL ZONA, PARAMETER PV & SKENARIO REAL-TIME
# ==============================================================================
with st.sidebar:
    st.markdown("### 📍 Seleksi Titik Lokasi (AoI)")
    zona_aktif = st.multiselect(
        "Pilih Zona Marine PV Aktif:",
        options=list(ZONA_DATA.keys()),
        default=list(ZONA_DATA.keys())
    )
    if not zona_aktif:
        zona_aktif = list(ZONA_DATA.keys())

    st.markdown("### ⚡ Konfigurasi Array Marine PV")
    gcr_pct = st.slider("Ground Coverage Ratio (GCR %)", 45, 70, 56)
    wp_modul = st.selectbox("Kapasitas Modul Marine-Grade (Wp)", [550, 580, 600, 620], index=1)
    luas_per_modul = 2.58  # m2

    st.markdown("### 🌡️ Kondisi Lingkungan Real-Time")
    skenario = st.radio(
        "Mode Simulasi Telemetri:",
        ["Normal (Siang Cerah / Pendinginan Laut)", "Gelombang & Arus Tinggi", "Soiling Garam / Biofouling"],
        index=0
    )
    auto_refresh = st.checkbox("Auto-Refresh Real-Time (10 detik)", value=False)

    st.markdown("### 🔗 Tautan Peta Referensi")
    for z_name, z_info in ZONA_DATA.items():
        st.markdown(f"- [{z_name}]({z_info['maps_url']}) (`{z_info['luas_m2']:,.2f} m²`)")

# ==============================================================================
# SIMULASI TELEMETRI PRODUKSI REAL-TIME PER ZONA
# ==============================================================================
np.random.seed(int(now_wib.timestamp()) % 10000)

if skenario == "Normal (Siang Cerah / Pendinginan Laut)":
    irradiance_wm2 = np.random.uniform(850, 940)
    angin_ms = np.random.uniform(3.0, 5.5)
    gelombang_m = np.random.uniform(0.18, 0.35)
    pr_base = np.random.uniform(86.5, 90.0)
elif skenario == "Gelombang & Arus Tinggi":
    irradiance_wm2 = np.random.uniform(650, 770)
    angin_ms = np.random.uniform(10.5, 14.5)
    gelombang_m = np.random.uniform(0.75, 1.15)
    pr_base = np.random.uniform(80.0, 83.8)
else:
    irradiance_wm2 = np.random.uniform(855, 925)
    angin_ms = np.random.uniform(3.5, 6.0)
    gelombang_m = np.random.uniform(0.20, 0.38)
    pr_base = np.random.uniform(72.0, 76.5)

# Faktor jam real-time WIB untuk kurva produksi siang/sore/malam
jam_desimal = now_wib.hour + now_wib.minute / 60.0
faktor_siang = max(0.0, math.exp(-0.5 * ((jam_desimal - 12.0) / 2.5) ** 2)) if 5.5 <= jam_desimal <= 18.0 else 0.0
# Tampilkan potensi siang bila simulasi dijalankan di luar jam matahari terik agar nilai produksi tetap terlihat informatif
irradiance_efektif = irradiance_wm2 * (faktor_siang if faktor_siang > 0.12 else 0.78)

ringkasan_zona = []
total_luas_aktif = 0.0
total_mwp_aktif = 0.0
total_daya_mw_realtime = 0.0
total_energi_mwh_hari = 0.0

for z_name, z_info in ZONA_DATA.items():
    luas_mod = z_info["luas_m2"] * (gcr_pct / 100.0)
    jml_modul = int(luas_mod / luas_per_modul)
    kap_mwp = (jml_modul * wp_modul) / 1e6

    # Penyesuaian termal & hidrodinamika per zona batimetri
    if "AoI 1" in z_name:
        suhu_air = np.random.uniform(31.8, 33.4)  # Dekat outfall (lebih hangat)
        pr_zona = pr_base - 1.0
        gel_zona = gelombang_m * 0.90
    elif "AoI 2" in z_name:
        suhu_air = np.random.uniform(28.4, 29.6)  # Sisi barat jetty (terlindung)
        pr_zona = pr_base + 0.6
        gel_zona = gelombang_m * 0.75
    else:
        suhu_air = np.random.uniform(28.8, 30.1)  # Sisi timur jetty (perairan lebih dalam)
        pr_zona = pr_base + 0.2
        gel_zona = gelombang_m * 1.15

    suhu_modul = suhu_air + (irradiance_efektif * 0.015)
    daya_mw = kap_mwp * (irradiance_efektif / 1000.0) * (pr_zona / 100.0)
    energi_mwh = kap_mwp * 4.65 * (pr_zona / 100.0)

    is_aktif = z_name in zona_aktif
    if is_aktif:
        total_luas_aktif += z_info["luas_m2"]
        total_mwp_aktif += kap_mwp
        total_daya_mw_realtime += daya_mw
        total_energi_mwh_hari += energi_mwh

    ringkasan_zona.append({
        "Zona": z_name,
        "Status": "AKTIF" if is_aktif else "NON-AKTIF",
        "Luas (m²)": f"{z_info['luas_m2']:,.2f}",
        "Kedalaman Avg (m)": f"{z_info['kedalaman_avg_m']:.2f}",
        "Kapasitas (MWp)": round(kap_mwp, 2),
        "Produksi Real-Time (MW)": round(daya_mw, 2),
        "Est. Harian (MWh)": round(energi_mwh, 2),
        "Suhu Air (°C)": round(suhu_air, 1),
        "PR (%)": round(pr_zona, 1),
        "Koordinat": f"{z_info['lat']:.5f}, {z_info['lon']:.5f}",
    })

# ==============================================================================
# KPI BARIS ATAS
# ==============================================================================
k1, k2, k3, k4, k5 = st.columns(5)
with k1:
    st.markdown(f"""
    <div class="kpi-box" style="border-top-color:#00f5d4;">
        <div class="kpi-title">Luas Area Aktif</div>
        <div class="kpi-num">{total_luas_aktif:,.0f} m²</div>
        <div class="kpi-note">{len(zona_aktif)} dari 3 Zona AoI</div>
    </div>
    """, unsafe_allow_html=True)

with k2:
    st.markdown(f"""
    <div class="kpi-box" style="border-top-color:#38bdf8;">
        <div class="kpi-title">Kapasitas Terpasang</div>
        <div class="kpi-num">{total_mwp_aktif:.2f} MWp</div>
        <div class="kpi-note">GCR {gcr_pct}% • Modul {wp_modul} Wp</div>
    </div>
    """, unsafe_allow_html=True)

with k3:
    st.markdown(f"""
    <div class="kpi-box" style="border-top-color:#10b981;">
        <div class="kpi-title">Produksi Real-Time</div>
        <div class="kpi-num">{total_daya_mw_realtime:.2f} MW</div>
        <div class="kpi-note">Irradiance: {irradiance_efektif:.0f} W/m²</div>
    </div>
    """, unsafe_allow_html=True)

with k4:
    st.markdown(f"""
    <div class="kpi-box" style="border-top-color:#a855f7;">
        <div class="kpi-title">Estimasi Energi Harian</div>
        <div class="kpi-num">{total_energi_mwh_hari:.1f} MWh</div>
        <div class="kpi-note">Reduksi CO₂: ~{total_energi_mwh_hari*0.85:.1f} Ton/hari</div>
    </div>
    """, unsafe_allow_html=True)

with k5:
    st.markdown(f"""
    <div class="kpi-box" style="border-top-color:#f59e0b;">
        <div class="kpi-title">Gelombang & Angin</div>
        <div class="kpi-num">{gelombang_m:.2f} m</div>
        <div class="kpi-note">Angin: {angin_ms:.1f} m/s</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ==============================================================================
# STATUS TELEMETRI OPERASIONAL
# ==============================================================================
if skenario == "Normal (Siang Cerah / Pendinginan Laut)":
    st.markdown("""
    <div class="status-ok">
        🟢 TELEMETRI REAL-TIME NORMAL — Produksi Marine PV berjalan optimal di titik lokasi AoI 1, AoI 2, dan AoI 3. Pendinginan permukaan laut menjaga efisiensi modul.
    </div>
    """, unsafe_allow_html=True)
elif skenario == "Gelombang & Arus Tinggi":
    st.markdown(f"""
    <div class="status-crit">
        🔴 PERINGATAN DINAMIKA LAUT ({gelombang_m:.2f} m | Angin {angin_ms:.1f} m/s) — Pantau sistem mooring dan peredam suspensi terutama di AoI 3 (Sisi Timur Jetty) yang lebih dalam (-2,87 m).
    </div>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <div class="status-warn">
        🟡 PERINGATAN PERFORMA (PR MENURUN) — Terdeteksi potensi soiling garam/biofouling. Jadwalkan pembersihan permukaan modul dan inspeksi ponton.
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ==============================================================================
# PETA TITIK LOKASI BATIMETRI & GRAFIK PRODUKSI REAL-TIME
# ==============================================================================
col_map, col_grafik = st.columns([1.15, 1.15])

with col_map:
    st.markdown("#### 🗺️ Peta Titik Lokasi & Poligon Batimetri (AoI 1–3)")

    lat_tengah = np.mean([ZONA_DATA[z]["lat"] for z in zona_aktif])
    lon_tengah = np.mean([ZONA_DATA[z]["lon"] for z in zona_aktif])

    peta = folium.Map(
        location=[lat_tengah, lon_tengah],
        zoom_start=15,
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery"
    )

    for z_name, z_info in ZONA_DATA.items():
        aktif = z_name in zona_aktif
        folium.Polygon(
            locations=z_info["poly_latlon"],
            color=z_info["warna"],
            weight=3 if aktif else 1,
            fill=True,
            fill_color=z_info["warna"],
            fill_opacity=0.35 if aktif else 0.10,
            tooltip=(
                f"<b>{z_name}</b><br>"
                f"Luas: {z_info['luas_m2']:,.2f} m²<br>"
                f"Kedalaman Avg: {z_info['kedalaman_avg_m']:.2f} m"
            )
        ).add_to(peta)

        # Marker titik pusat zona
        folium.Marker(
            [z_info["lat"], z_info["lon"]],
            popup=(
                f"<b>{z_name}</b><br>"
                f"Lat/Lon: {z_info['lat']:.6f}, {z_info['lon']:.6f}<br>"
                f"Luas: {z_info['luas_m2']:,.2f} m²<br>"
                f"<a href='{z_info['maps_url']}' target='_blank'>Buka Google Maps</a>"
            ),
            icon=folium.Icon(color="blue" if aktif else "gray", icon="bolt", prefix="fa")
        ).add_to(peta)

        # Titik-titik sampel kedalaman batimetri dari PDF
        for t in z_info["titik_detail"]:
            folium.CircleMarker(
                location=[t["lat"], t["lon"]],
                radius=5,
                color=z_info["warna"],
                fill=True,
                fill_opacity=0.9,
                popup=f"{t['titik']} | Kedalaman: {t['kedalaman_m']:.2f} m | UTM ({t['utm_x']:.0f}, {t['utm_y']:.0f})"
            ).add_to(peta)

    st_folium(peta, width=None, height=420, use_container_width=True)

with col_grafik:
    st.markdown("#### 📊 Profil Produksi Real-Time per Titik Lokasi (MW)")

    jam_grid = np.arange(5, 19)
    irrad_profil = 930 * np.exp(-0.5 * ((jam_grid - 12.0) / 2.4) ** 2)
    irrad_profil[0] = 30
    irrad_profil[-1] = 35

    fig_prod = go.Figure()
    for z_name in zona_aktif:
        z_info = ZONA_DATA[z_name]
        luas_mod = z_info["luas_m2"] * (gcr_pct / 100.0)
        kap_mwp = (int(luas_mod / luas_per_modul) * wp_modul) / 1e6
        koreksi_pr = (pr_base - 1.0 if "AoI 1" in z_name else pr_base + 0.6 if "AoI 2" in z_name else pr_base + 0.2) / 100.0
        kurva_mw = kap_mwp * (irrad_profil / 1000.0) * koreksi_pr

        fig_prod.add_trace(go.Scatter(
            x=[f"{j:02d}:00" for j in jam_grid],
            y=kurva_mw,
            mode="lines+markers",
            name=f"{z_name} ({kap_mwp:.2f} MWp)",
            line=dict(color=z_info["warna"], width=3)
        ))

    fig_prod.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0f172a",
        plot_bgcolor="#070b14",
        height=420,
        margin=dict(l=20, r=20, t=30, b=20),
        xaxis_title="Waktu (WIB)",
        yaxis_title="Daya Produksi (MW)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    st.plotly_chart(fig_prod, use_container_width=True)

# ==============================================================================
# TABEL REKAPITULASI ZONA & TITIK KOORDINAT BATIMETRI
# ==============================================================================
st.markdown("#### 📋 Rekapitulasi Zona Marine PV & Titik Kedalaman Batimetri")
st.dataframe(pd.DataFrame(ringkasan_zona), use_container_width=True, hide_index=True)

titik_semua = []
for z_name, z_info in ZONA_DATA.items():
    for t in z_info["titik_detail"]:
        titik_semua.append({
            "Zona": z_name,
            "ID Titik": t["titik"],
            "UTM X (m)": f"{t['utm_x']:,.0f}",
            "UTM Y (m)": f"{t['utm_y']:,.0f}",
            "Latitude": t["lat"],
            "Longitude": t["lon"],
            "Kedalaman Batimetri (m)": t["kedalaman_m"],
        })
st.dataframe(pd.DataFrame(titik_semua), use_container_width=True, hide_index=True)

if auto_refresh:
    time.sleep(10)
    st.rerun()
