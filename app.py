import streamlit as st
import pandas as pd
import geopandas as gpd
import plotly.express as px
import plotly.graph_objects as go
import json
import os
import numpy as np

# ─────────────────────────────────────────────
# CONFIGURACIÓN
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="Mapa Inteligente de Brechas Territoriales del Perú",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")

COLORES_NIVEL = {
    "Muy Alta": "#d7191c",
    "Alta":     "#fdae61",
    "Media":    "#ffffbf",
    "Baja":     "#a6d96a",
    "Muy Baja": "#1a9641",
}

REGION_NATURAL = {
    "AMAZONAS":    "Selva",
    "ANCASH":      "Sierra",
    "APURIMAC":    "Sierra",
    "AREQUIPA":    "Costa",
    "AYACUCHO":    "Sierra",
    "CAJAMARCA":   "Sierra",
    "CALLAO":      "Costa",
    "CUSCO":       "Sierra",
    "HUANCAVELICA":"Sierra",
    "HUANUCO":     "Selva",
    "ICA":         "Costa",
    "JUNIN":       "Sierra",
    "LA LIBERTAD": "Costa",
    "LAMBAYEQUE":  "Costa",
    "LIMA":        "Costa",
    "LORETO":      "Selva",
    "MADRE DE DIOS":"Selva",
    "MOQUEGUA":    "Costa",
    "PASCO":       "Sierra",
    "PIURA":       "Costa",
    "PUNO":        "Sierra",
    "SAN MARTIN":  "Selva",
    "TACNA":       "Costa",
    "TUMBES":      "Costa",
    "UCAYALI":     "Selva",
}

# ─────────────────────────────────────────────
# CSS
# ─────────────────────────────────────────────
st.markdown("""
<style>
    .main-title {
        font-size: 2rem; font-weight: 800; color: #c0392b;
        text-align: center; margin-bottom: 0;
    }
    .sub-title {
        font-size: 1rem; color: #555; text-align: center; margin-bottom: 1.5rem;
    }
    .kpi-box {
        background: #f8f9fa; border-left: 5px solid #c0392b;
        border-radius: 8px; padding: 1rem 1.2rem; margin-bottom: 0.5rem;
    }
    .kpi-number { font-size: 2rem; font-weight: 800; color: #c0392b; }
    .kpi-label  { font-size: 0.85rem; color: #666; }
    .hallazgo {
        background: #fff8e1; border-left: 4px solid #f39c12;
        border-radius: 6px; padding: 0.8rem 1rem; margin: 0.4rem 0;
        font-size: 0.92rem;
    }
    .metodo-box {
        background: #f0f4ff; border-left: 4px solid #3498db;
        border-radius: 6px; padding: 0.8rem 1rem; margin: 0.4rem 0;
        font-size: 0.92rem;
    }
    .footer {
        text-align: center; color: #aaa; font-size: 0.75rem;
        margin-top: 2rem; border-top: 1px solid #eee; padding-top: 1rem;
    }
    .maplibregl-ctrl-attrib {
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
        padding-top: 4px !important;
    }
    .maplibregl-ctrl-bottom-right {
        margin-bottom: 6px !important;
    }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# CARGA DE DATOS
# ─────────────────────────────────────────────
@st.cache_data
def cargar_datos():
    df = pd.read_excel(os.path.join(PROC_DIR, "ibt_distritos.xlsx"))
    df["ubigeo"] = df["ubigeo"].astype(str).str.zfill(6)
    df["region_natural"] = df["nom_dpto"].str.upper().map(REGION_NATURAL).fillna("Sin clasificar")
    with open(os.path.join(PROC_DIR, "ibt_distritos.geojson"), encoding="utf-8") as f:
        geojson = json.load(f)
    return df, geojson

df_full, geojson = cargar_datos()


# ─────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────
with st.sidebar:
    st.markdown("## Filtros")

    departamentos = ["Todos"] + sorted(df_full["nom_dpto"].dropna().unique().tolist())
    dep_sel = st.selectbox("Departamento", departamentos)

    niveles_disp = ["Todos"] + ["Muy Alta", "Alta", "Media", "Baja", "Muy Baja"]
    nivel_sel = st.selectbox("Nivel de vulnerabilidad", niveles_disp)

    dim_opciones = {
        "IBT (indice general)":  ("IBT", "Indice IBT"),
        "Pobreza (P)":           ("P",   "Pobreza"),
        "Brecha Digital (I)":    ("I",   "Brecha Digital"),
        "Desconexion Vial (C)":  ("C",   "Desconexion Vial"),
        "Deficit Servicios (S)": ("S",   "Deficit Servicios"),
    }
    dim_sel = st.selectbox("Ver en el mapa", list(dim_opciones.keys()))

    st.markdown("---")
    st.markdown("**Formula IBT**")
    st.latex(r"IBT = 0.30P + 0.25I + 0.20C + 0.25S")
    st.markdown("""
    - **P** Pobreza monetaria
    - **I** Brecha digital
    - **C** Conectividad vial
    - **S** Deficit de servicios
    """)
    st.markdown("---")
    st.markdown("**Fuentes de datos**")
    st.markdown("""
    - GEO Peru (PCM)
    - INEI - Mapa de Pobreza 2018
    - MTC - Red Vial Nacional
    - MINSA - IPRESS
    - MINEDU - Servicios Educativos
    """)

# Aplicar filtros
df = df_full.copy()
if dep_sel   != "Todos": df = df[df["nom_dpto"]            == dep_sel]
if nivel_sel != "Todos": df = df[df["nivel_vulnerabilidad"] == nivel_sel]

col_mapa_var, col_mapa_label = dim_opciones[dim_sel]


# ─────────────────────────────────────────────
# ENCABEZADO
# ─────────────────────────────────────────────
st.markdown('<p class="main-title">Mapa Inteligente de Brechas Territoriales del Peru</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-title">Indice de Brecha Territorial (IBT) · Analisis a nivel distrital · GEOTON PERU 2026</p>', unsafe_allow_html=True)


# ─────────────────────────────────────────────
# KPIs
# ─────────────────────────────────────────────
k1, k2, k3, k4, k5 = st.columns(5)

def kpi(col, numero, etiqueta, color="#c0392b"):
    col.markdown(f"""
    <div class="kpi-box" style="border-color:{color}">
        <div class="kpi-number" style="color:{color}">{numero}</div>
        <div class="kpi-label">{etiqueta}</div>
    </div>""", unsafe_allow_html=True)

kpi(k1, len(df), "Distritos analizados")
kpi(k2, f"{df['IBT'].mean():.3f}", "IBT promedio", "#e67e22")
kpi(k3, len(df[df["nivel_vulnerabilidad"].isin(["Muy Alta", "Alta"])]),
    "Distritos con alta vulnerabilidad", "#d7191c")
kpi(k4, df["dimension_critica"].value_counts().idxmax() if len(df) > 0 else "-",
    "Dimension critica mas frecuente", "#8e44ad")
kpi(k5, df.loc[df["IBT"].idxmax(), "nom_dist"] if len(df) > 0 else "-",
    "Distrito mas vulnerable", "#c0392b")

st.markdown("---")


# ─────────────────────────────────────────────
# TABS
# ─────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Mapa Interactivo",
    "Ranking de Distritos",
    "Analisis por Dimension",
    "Hallazgos Clave",
    "Metodologia",
])


# ══════════════════════════════════════════════
# TAB 1 — MAPA
# ══════════════════════════════════════════════
with tab1:
    col_mapa, col_info = st.columns([3, 1])

    with col_mapa:
        ubigeos_filtro = set(df["ubigeo"].astype(str))
        hay_filtro = dep_sel != "Todos" or nivel_sel != "Todos"
        geojson_filtro = {
            "type": "FeatureCollection",
            "features": [
                f for f in geojson["features"]
                if str(f["properties"].get("ubigeo", "")).zfill(6) in ubigeos_filtro
            ]
        } if hay_filtro else geojson

        fig_mapa = px.choropleth_map(
            df,
            geojson=geojson_filtro,
            locations="ubigeo",
            featureidkey="properties.ubigeo",
            color=col_mapa_var,
            color_continuous_scale=[
                [0.0,  "#1a9641"],
                [0.25, "#a6d96a"],
                [0.50, "#ffffbf"],
                [0.75, "#fdae61"],
                [1.0,  "#d7191c"],
            ],
            range_color=[df_full[col_mapa_var].min(), df_full[col_mapa_var].max()],
            map_style="carto-positron",
            zoom=4.2,
            center={"lat": -9.19, "lon": -75.0},
            opacity=0.8,
            hover_name="nom_dist",
            hover_data={
                "nom_dpto": True,
                "region_natural": True,
                "IBT": True,
                "nivel_vulnerabilidad": True,
                "dimension_critica": True,
                "ranking_ibt": True,
                "ubigeo": False,
            },
            labels={
                col_mapa_var: col_mapa_label,
                "IBT": "Indice IBT",
                "nom_dpto": "Departamento",
                "region_natural": "Region natural",
                "nivel_vulnerabilidad": "Nivel",
                "dimension_critica": "Dimension critica",
                "ranking_ibt": "Ranking nacional",
            },
            title=f"{col_mapa_label} por distrito",
        )
        fig_mapa.update_layout(
            height=580,
            margin={"r": 0, "t": 40, "l": 0, "b": 25},
            coloraxis_colorbar=dict(title=col_mapa_label, thickness=15),
        )
        st.plotly_chart(fig_mapa, use_container_width=True)

    with col_info:
        st.markdown("#### Niveles de vulnerabilidad")
        for nivel, color in COLORES_NIVEL.items():
            n = len(df[df["nivel_vulnerabilidad"] == nivel])
            st.markdown(
                f'<div style="background:{color};padding:6px 10px;border-radius:5px;'
                f'margin:3px 0;font-size:0.85rem;color:#333;">'
                f'<b>{nivel}</b>: {n} distritos</div>',
                unsafe_allow_html=True
            )

        st.markdown("#### Top 5 del filtro actual")
        if len(df) > 0:
            top5 = df.nsmallest(5, "ranking_ibt")[["ranking_ibt", "nom_dist", "nom_dpto", "IBT"]]
            for _, row in top5.iterrows():
                st.markdown(
                    f'<div style="background:#fff0f0;border-radius:5px;padding:5px 8px;'
                    f'margin:3px 0;font-size:0.82rem;">'
                    f'#{int(row.ranking_ibt)} <b>{row.nom_dist}</b><br>'
                    f'<span style="color:#888">{row.nom_dpto}</span> · IBT {row.IBT:.3f}</div>',
                    unsafe_allow_html=True
                )


# ══════════════════════════════════════════════
# TAB 2 — RANKING
# ══════════════════════════════════════════════
with tab2:
    c_izq, c_der = st.columns([2, 1])

    with c_izq:
        st.markdown(f"#### Ranking de distritos ({len(df)} resultados)")
        top_n = st.slider("Mostrar top N distritos", 10, min(500, len(df)), 50)

        df_rank = df.nsmallest(top_n, "ranking_ibt")[[
            "ranking_ibt", "nom_dist", "nom_dpto", "nom_prov",
            "IBT", "nivel_vulnerabilidad", "dimension_critica",
            "P", "I", "C", "S", "pob_total"
        ]].copy()
        df_rank.columns = [
            "Rank", "Distrito", "Departamento", "Provincia",
            "IBT", "Nivel", "Dim. Critica",
            "P-Pobreza", "I-Internet", "C-Vial", "S-Servicios", "Poblacion"
        ]

        def color_nivel(val):
            colores = {
                "Muy Alta": "#ffcccc", "Alta": "#ffe8cc",
                "Media": "#ffffcc", "Baja": "#e8ffcc", "Muy Baja": "#ccffcc"
            }
            return f"background-color: {colores.get(val, 'white')}"

        fmt = {
            "IBT": "{:.3f}", "P-Pobreza": "{:.3f}", "I-Internet": "{:.3f}",
            "C-Vial": "{:.3f}", "S-Servicios": "{:.3f}", "Poblacion": "{:,.0f}"
        }
        st.dataframe(
            df_rank.style
                .format(fmt)
                .map(color_nivel, subset=["Nivel"]),
            use_container_width=True,
            height=480,
        )

    with c_der:
        st.markdown("#### Distribucion IBT")
        fig_hist = px.histogram(
            df, x="IBT", nbins=40,
            color="nivel_vulnerabilidad",
            color_discrete_map=COLORES_NIVEL,
            labels={"IBT": "Indice de Brecha Territorial", "count": "Distritos"},
            title="Distribucion del IBT",
        )
        fig_hist.update_layout(height=280, margin=dict(t=40, b=20, l=20, r=20),
                                showlegend=False, bargap=0.05)
        st.plotly_chart(fig_hist, use_container_width=True)

        st.markdown("#### Nivel de vulnerabilidad")
        conteo_nivel = df["nivel_vulnerabilidad"].value_counts().reindex(
            ["Muy Alta", "Alta", "Media", "Baja", "Muy Baja"]).dropna()
        fig_pie = px.pie(
            values=conteo_nivel.values,
            names=conteo_nivel.index,
            color=conteo_nivel.index,
            color_discrete_map=COLORES_NIVEL,
            hole=0.4,
        )
        fig_pie.update_layout(height=260, margin=dict(t=20, b=10, l=10, r=10))
        st.plotly_chart(fig_pie, use_container_width=True)


# ══════════════════════════════════════════════
# TAB 3 — ANALISIS POR DIMENSION
# ══════════════════════════════════════════════
with tab3:
    col_a, col_b = st.columns(2)

    with col_a:
        st.markdown("#### Dimension critica predominante por distrito")
        dim_conteo = df["dimension_critica"].value_counts().reset_index()
        dim_conteo.columns = ["Dimension", "Distritos"]
        fig_dim = px.bar(
            dim_conteo, x="Distritos", y="Dimension", orientation="h",
            color="Dimension",
            color_discrete_sequence=["#c0392b", "#e67e22", "#3498db", "#27ae60"],
            title="Que dimension genera mayor vulnerabilidad?",
        )
        fig_dim.update_layout(height=300, showlegend=False,
                               margin=dict(t=40, b=20, l=10, r=20))
        st.plotly_chart(fig_dim, use_container_width=True)

        st.markdown("#### Componentes IBT promedio por departamento")
        dep_avg = (df.groupby("nom_dpto")[["P", "I", "C", "S", "IBT"]]
                     .mean().round(3).reset_index()
                     .sort_values("IBT", ascending=False))
        fig_dep = px.bar(
            dep_avg.head(15), x="nom_dpto",
            y=["P", "I", "C", "S"],
            barmode="stack",
            color_discrete_map={"P": "#c0392b", "I": "#3498db", "C": "#27ae60", "S": "#f39c12"},
            labels={"value": "Componente IBT", "nom_dpto": "Departamento", "variable": "Componente"},
            title="Top 15 departamentos con mayor IBT promedio",
        )
        fig_dep.update_layout(height=340, margin=dict(t=40, b=80, l=10, r=10),
                               xaxis_tickangle=-45)
        st.plotly_chart(fig_dep, use_container_width=True)

    with col_b:
        st.markdown("#### Relacion Pobreza vs Brecha Digital")
        fig_scatter = px.scatter(
            df, x="pobreza_pct", y="pct_sin_internet",
            color="nivel_vulnerabilidad",
            color_discrete_map=COLORES_NIVEL,
            size="pob_total",
            size_max=20,
            hover_name="nom_dist",
            hover_data={"nom_dpto": True, "IBT": True},
            labels={
                "pobreza_pct": "Pobreza monetaria (%)",
                "pct_sin_internet": "Hogares sin internet (%)",
                "nivel_vulnerabilidad": "Nivel",
            },
            title="Pobreza vs Brecha Digital (tamano = poblacion)",
            opacity=0.7,
        )
        fig_scatter.update_layout(height=320, margin=dict(t=40, b=30, l=10, r=10))
        st.plotly_chart(fig_scatter, use_container_width=True)

        st.markdown("#### Perfil IBT — Top 5 distritos mas vulnerables")
        top10 = df.nsmallest(10, "ranking_ibt")
        fig_radar_data = []
        categorias = ["Pobreza (P)", "Internet (I)", "Vial (C)", "Servicios (S)"]
        for _, row in top10.head(5).iterrows():
            fig_radar_data.append(go.Scatterpolar(
                r=[row["P"], row["I"], row["C"], row["S"]],
                theta=categorias,
                fill="toself",
                name=row["nom_dist"][:15],
                opacity=0.6,
            ))
        fig_radar = go.Figure(fig_radar_data)
        fig_radar.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 1])),
            height=320, margin=dict(t=30, b=30, l=30, r=30),
            title="Perfil IBT - Top 5 mas vulnerables",
            showlegend=True,
        )
        st.plotly_chart(fig_radar, use_container_width=True)

    # Heatmap departamento x dimension (ancho completo)
    st.markdown("---")
    st.markdown("#### Brechas por departamento y dimension (heatmap)")
    heatmap_data = (df.groupby("nom_dpto")[["P", "I", "C", "S"]]
                      .mean().round(3)
                      .rename(columns={"P": "Pobreza", "I": "Brecha Digital",
                                       "C": "Desconexion Vial", "S": "Deficit Servicios"}))
    heatmap_data = heatmap_data.loc[
        df.groupby("nom_dpto")["IBT"].mean().sort_values(ascending=False).index
    ]
    fig_heat = px.imshow(
        heatmap_data,
        color_continuous_scale=[
            [0.0, "#1a9641"],
            [0.25, "#a6d96a"],
            [0.50, "#ffffbf"],
            [0.75, "#fdae61"],
            [1.0,  "#d7191c"],
        ],
        zmin=0, zmax=1,
        aspect="auto",
        labels={"x": "Dimension", "y": "Departamento", "color": "Valor [0-1]"},
        title="Intensidad de cada dimension por departamento (ordenado por IBT promedio)",
        text_auto=".2f",
    )
    fig_heat.update_layout(
        height=600,
        margin=dict(t=50, b=20, l=160, r=20),
        coloraxis_colorbar=dict(title="Brecha", thickness=12),
        xaxis=dict(side="top"),
    )
    fig_heat.update_traces(textfont_size=10)
    st.plotly_chart(fig_heat, use_container_width=True)

    # Comparacion por region natural
    st.markdown("---")
    st.markdown("#### IBT promedio por region natural")
    region_avg = (df.groupby("region_natural")[["P", "I", "C", "S", "IBT"]]
                    .mean().round(3).reset_index())
    fig_region = px.bar(
        region_avg, x="region_natural",
        y=["P", "I", "C", "S"],
        barmode="group",
        color_discrete_map={"P": "#c0392b", "I": "#3498db", "C": "#27ae60", "S": "#f39c12"},
        labels={"value": "Valor promedio [0-1]", "region_natural": "Region Natural", "variable": "Componente"},
        title="Comparacion de brechas entre Costa, Sierra y Selva",
    )
    fig_region.update_layout(height=340, margin=dict(t=40, b=40, l=10, r=10))
    st.plotly_chart(fig_region, use_container_width=True)


# ══════════════════════════════════════════════
# TAB 4 — HALLAZGOS CLAVE
# ══════════════════════════════════════════════
with tab4:
    col_h1, col_h2 = st.columns(2)

    n_alta     = len(df_full[df_full["nivel_vulnerabilidad"].isin(["Muy Alta", "Alta"])])
    pct_alta   = n_alta / len(df_full) * 100
    dist_max   = df_full.loc[df_full["IBT"].idxmax()]
    dep_peor   = df_full.groupby("nom_dpto")["IBT"].mean().idxmax()
    ibt_dep    = df_full.groupby("nom_dpto")["IBT"].mean().max()
    pct_sinnet = df_full["pct_sin_internet"].mean()
    n_sinvias  = len(df_full[df_full["km_vial_total"] == 0])
    dim_dom    = df_full["dimension_critica"].value_counts().idxmax()
    n_dim_dom  = df_full["dimension_critica"].value_counts().max()
    ibt_selva  = df_full[df_full["region_natural"] == "Selva"]["IBT"].mean()
    ibt_costa  = df_full[df_full["region_natural"] == "Costa"]["IBT"].mean()

    with col_h1:
        st.markdown("### Hallazgos principales")
        hallazgos = [
            f"<b>{n_alta} distritos ({pct_alta:.0f}% del pais)</b> presentan Alta o Muy Alta vulnerabilidad territorial segun el IBT.",
            f"El distrito mas vulnerable es <b>{dist_max['nom_dist']} ({dist_max['nom_dpto']})</b> con un IBT de <b>{dist_max['IBT']:.3f}</b>.",
            f"<b>{dep_peor}</b> es el departamento con mayor IBT promedio ({ibt_dep:.3f}), concentrando las brechas mas criticas.",
            f"En promedio, el <b>{pct_sinnet:.1f}% de los hogares peruanos</b> no tiene acceso a internet, afectando mayoritariamente al territorio rural.",
            f"<b>{n_sinvias} distritos ({n_sinvias/len(df_full)*100:.0f}%)</b> no tienen ninguna carretera nacional registrada, quedando aislados del sistema vial del Estado.",
            f"La dimension <b>'{dim_dom}'</b> es la mas critica en <b>{n_dim_dom} distritos</b>, siendo el principal factor que eleva el IBT a nivel nacional.",
            f"La <b>Selva</b> tiene un IBT promedio de <b>{ibt_selva:.3f}</b> vs <b>{ibt_costa:.3f}</b> en la Costa, una brecha de <b>{ibt_selva - ibt_costa:.3f} puntos</b>.",
        ]
        for h in hallazgos:
            st.markdown(f'<div class="hallazgo">{h}</div>', unsafe_allow_html=True)

    with col_h2:
        st.markdown("### Propuesta de intervencion")
        st.markdown("""
        El **Indice de Brecha Territorial (IBT)** permite priorizar la inversion publica
        de manera objetiva, basada en evidencia georreferenciada.

        #### Acciones recomendadas por nivel:

        **Muy Alta vulnerabilidad (375 distritos)**
        - Intervencion inmediata con programas de conectividad digital
        - Expansion de infraestructura vial (trochas carrozables)
        - Ampliacion de establecimientos de salud de primer nivel

        **Alta vulnerabilidad (376 distritos)**
        - Programas de inclusion digital (telecentros, internet satelital)
        - Fortalecimiento de servicios basicos (agua y saneamiento)
        - Mejora de vias departamentales y vecinales

        #### Valor publico del IBT
        - Permite focalizar recursos donde el impacto es mayor
        - Replicable con datos abiertos del Estado
        - Actualizable anualmente con nuevas fuentes de GEO Peru
        """)

        st.markdown("### Descargar datos")
        df_download = df_full[[
            "ranking_ibt", "nom_dist", "nom_dpto", "nom_prov", "region_natural",
            "IBT", "nivel_vulnerabilidad", "dimension_critica",
            "P", "I", "C", "S", "pob_total", "pobreza_pct",
            "pct_hogares_internet", "km_vial_total", "establec_salud", "colegios"
        ]].copy()
        csv = df_download.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Descargar tabla IBT completa (CSV)",
            data=csv,
            file_name="ibt_brechas_territoriales_peru.csv",
            mime="text/csv",
        )


# ══════════════════════════════════════════════
# TAB 5 — METODOLOGIA
# ══════════════════════════════════════════════
with tab5:
    col_m1, col_m2 = st.columns(2)

    with col_m1:
        st.markdown("### Indice de Brecha Territorial (IBT)")
        st.markdown("""
        El IBT es un indice compuesto que mide la vulnerabilidad territorial de cada
        distrito del Peru combinando cuatro dimensiones estructurales de brecha.
        Fue disenado para el concurso **GEOTON PERU 2026** organizado por PCM/SGTD.
        """)

        st.markdown("#### Formula")
        st.latex(r"IBT = 0.30 \cdot P + 0.25 \cdot I + 0.20 \cdot C + 0.25 \cdot S")
        st.markdown("""
        Cada componente se normaliza al rango **[0, 1]** donde **1 = maxima vulnerabilidad**
        usando normalizacion min-max a nivel nacional.
        """)

        st.markdown("#### Pesos y justificacion")
        pesos = pd.DataFrame({
            "Componente": ["P — Pobreza", "I — Brecha Digital", "C — Conectividad Vial", "S — Deficit de Servicios"],
            "Peso": ["30%", "25%", "20%", "25%"],
            "Justificacion": [
                "La pobreza monetaria es el determinante mas estructural de la vulnerabilidad",
                "El acceso a internet es clave para inclusion economica y acceso a servicios del Estado",
                "Sin vias de acceso, las otras brechas no pueden cerrarse desde el territorio",
                "Agua, saneamiento, electricidad, salud y educacion son derechos basicos universales",
            ]
        })
        st.dataframe(pesos, use_container_width=True, hide_index=True)

        st.markdown("#### Clasificacion de niveles")
        niveles = pd.DataFrame({
            "Nivel": ["Muy Alta", "Alta", "Media", "Baja", "Muy Baja"],
            "Umbral IBT": ["Quintil 5 (>= 80%)", "Quintil 4 (60-80%)", "Quintil 3 (40-60%)",
                           "Quintil 2 (20-40%)", "Quintil 1 (< 20%)"],
            "Distritos": [375, 376, 373, 375, 375],
        })
        st.dataframe(niveles, use_container_width=True, hide_index=True)

    with col_m2:
        st.markdown("### Fuentes de datos")
        fuentes = [
            ("<b>GEO Peru — Distritos (PCM)</b>",
             "Base censal 2017 con datos de internet, agua, saneamiento, electricidad y NBI por distrito. "
             "Fuente obligatoria del concurso GEOTON (admisibilidad + 20% puntaje)."),
            ("<b>INEI — Mapa de Pobreza Monetaria 2018</b>",
             "Estimaciones distritales de pobreza monetaria con intervalos de confianza. "
             "Se usa el punto medio del intervalo como estimador puntual."),
            ("<b>MTC — Red Vial Nacional (diciembre 2016)</b>",
             "Shapefile con todos los segmentos de carretera del Peru. "
             "Se calcula km totales por distrito mediante spatial join (UTM zona 18S)."),
            ("<b>MINSA — IPRESS (establecimientos de salud)</b>",
             "Registro de instituciones prestadoras de servicios de salud. "
             "Se cuenta el numero de establecimientos por distrito."),
            ("<b>MINEDU — Servicios Educativos</b>",
             "Padron de instituciones educativas activas. "
             "Se cuenta el numero de colegios por distrito."),
        ]
        for titulo, desc in fuentes:
            st.markdown(
                f'<div class="metodo-box"><b>{titulo}</b><br>{desc}</div>',
                unsafe_allow_html=True
            )

        st.markdown("### Dimension critica")
        st.markdown("""
        Para cada distrito se identifica la dimension donde la brecha es
        **mas anomala respecto al promedio nacional**, usando z-score:

        - Se calcula el z-score de P, I, C y S para cada distrito
        - La dimension con el z-score mas alto es la **dimension critica**
        - Esto evita que dimensiones con valores altos globales (como zonas sin carreteras)
          dominen el analisis de todos los distritos
        """)

        st.markdown("### Limitaciones")
        st.markdown("""
        - Los datos del Censo son de **2017** — algunas brechas pueden haber cambiado
        - La red vial del MTC es de **2016** — no incluye obras recientes
        - Los **17 distritos** creados despues del 2017 no tienen datos censales
          y se imputan con el promedio provincial
        - El IBT es un indice relativo: mide vulnerabilidad comparada entre distritos,
          no niveles absolutos de carencia
        """)


# ─────────────────────────────────────────────
# FOOTER
# ─────────────────────────────────────────────
st.markdown("""
<div class="footer">
    Mapa Inteligente de Brechas Territoriales del Peru · GEOTON PERU 2026<br>
    Datos: GEO Peru (PCM) · INEI · MTC · MINSA · MINEDU · IGN<br>
    IBT = 0.30P + 0.25I + 0.20C + 0.25S · Mapa: &copy; Carto &copy; OpenStreetMap contributors
</div>
""", unsafe_allow_html=True)
