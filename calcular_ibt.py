import pandas as pd
import geopandas as gpd
import numpy as np
import sys
import os

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
RAW_DIR  = os.path.join(BASE_DIR, "data", "raw")


def minmax(serie):
    """Normaliza al rango [0,1]. Más alto = más vulnerable."""
    mn, mx = serie.min(), serie.max()
    if mx == mn:
        return pd.Series(0.0, index=serie.index)
    return (serie - mn) / (mx - mn)


# ─────────────────────────────────────────────
# 1. CARGAR TABLA MAESTRA
# ─────────────────────────────────────────────
print("1. Cargando tabla maestra...")
df = pd.read_excel(os.path.join(PROC_DIR, "tabla_maestra_distritos.xlsx"))
print(f"   {len(df)} distritos cargados")


# ─────────────────────────────────────────────
# 2. PREPARAR VARIABLES BASE
# ─────────────────────────────────────────────
print("2. Preparando variables...")

# P — Pobreza: usa pobreza monetaria, rellena nulos con NBI
df['pobreza_pct'] = df['pobreza_pct'].fillna(df['pct_nbi'])

# I — Internet: % hogares SIN internet (más alto = más vulnerable)
df['pct_sin_internet'] = 100 - df['pct_hogares_internet']

# C — Conectividad vial: km de vía por cada 1000 habitantes
#     Distritos sin población o sin vías → 0 km/1000hab (máxima desconexión)
df['pob_total'] = df['pob_total'].replace(0, np.nan)
df['km_vial_per_capita'] = (df['km_vial_total'] / df['pob_total'] * 1000).fillna(0)

# S — Servicios: promedio de 3 déficits + establecimientos de salud y colegios per cápita (invertidos)
df['salud_per_mil']   = (df['establec_salud'] / df['pob_total'] * 1000).fillna(0)
df['colegios_per_mil'] = (df['colegios']       / df['pob_total'] * 1000).fillna(0)


# ─────────────────────────────────────────────
# 3. NORMALIZAR CADA COMPONENTE [0,1]
#    donde 1 = máxima vulnerabilidad
# ─────────────────────────────────────────────
print("3. Normalizando componentes...")

# P: mayor pobreza = más vulnerable (directo)
df['P'] = minmax(df['pobreza_pct'])

# I: mayor % sin internet = más vulnerable (directo)
df['I'] = minmax(df['pct_sin_internet'])

# C: menos km de vía = más vulnerable (inverso)
# Log-transform para reducir el efecto de outliers con muchos km
df['km_vial_log'] = np.log1p(df['km_vial_per_capita'])
df['C'] = 1 - minmax(df['km_vial_log'])

# S: combina 5 sub-variables normalizadas
s1 = minmax(df['pct_viv_sin_agua'])
s2 = minmax(df['pct_viv_sin_sshh'])
s3 = minmax(df['pct_viv_sin_electricidad'])
s4 = 1 - minmax(df['salud_per_mil'])    # menos establecimientos = más vulnerable
s5 = 1 - minmax(df['colegios_per_mil']) # menos colegios = más vulnerable
df['S'] = (s1 + s2 + s3 + s4 + s5) / 5


# ─────────────────────────────────────────────
# 4. CALCULAR IBT
#    IBT = 0.30P + 0.25I + 0.20C + 0.25S
# ─────────────────────────────────────────────
print("4. Calculando IBT...")
df['IBT'] = (0.30 * df['P'] +
             0.25 * df['I'] +
             0.20 * df['C'] +
             0.25 * df['S']).round(4)

# Ranking (1 = más vulnerable)
df['ranking_ibt'] = df['IBT'].rank(ascending=False, method='min').astype(int)


# ─────────────────────────────────────────────
# 5. NIVEL DE VULNERABILIDAD (5 categorías)
# ─────────────────────────────────────────────
print("5. Clasificando niveles de vulnerabilidad...")

q80 = df['IBT'].quantile(0.80)
q60 = df['IBT'].quantile(0.60)
q40 = df['IBT'].quantile(0.40)
q20 = df['IBT'].quantile(0.20)

def nivel_vulnerabilidad(ibt):
    if ibt >= q80: return "Muy Alta"
    if ibt >= q60: return "Alta"
    if ibt >= q40: return "Media"
    if ibt >= q20: return "Baja"
    return "Muy Baja"

df['nivel_vulnerabilidad'] = df['IBT'].apply(nivel_vulnerabilidad)

conteo = df['nivel_vulnerabilidad'].value_counts()
print("   Distribución:")
for nivel in ["Muy Alta", "Alta", "Media", "Baja", "Muy Baja"]:
    n = conteo.get(nivel, 0)
    print(f"   {nivel:<12}: {n:>4} distritos ({n/len(df)*100:.1f}%)")


# ─────────────────────────────────────────────
# 6. DIMENSIÓN CRÍTICA POR DISTRITO
#    Qué dimensión está más alejada de su media
#    nacional para cada distrito (z-score)
# ─────────────────────────────────────────────
print("6. Identificando dimensión crítica por distrito...")

comp_df = pd.DataFrame({
    'Pobreza':             df['P'],
    'Brecha Digital':      df['I'],
    'Desconexion Vial':    df['C'],
    'Deficit de Servicios': df['S'],
})
# Z-score por columna: qué dimensión es más anómala para cada distrito
z_scores = (comp_df - comp_df.mean()) / comp_df.std()
df['dimension_critica'] = z_scores.idxmax(axis=1)

print("   Dimensión crítica más frecuente:")
for dim, cnt in df['dimension_critica'].value_counts().items():
    print(f"   {dim:<25}: {cnt} distritos")


# ─────────────────────────────────────────────
# 7. GUARDAR EXCEL FINAL
# ─────────────────────────────────────────────
print("7. Guardando resultados...")

columnas_finales = [
    'ranking_ibt', 'ubigeo', 'cod_dpto', 'nom_dpto', 'cod_prov', 'nom_prov',
    'cod_dist', 'nom_dist', 'pob_total', 'num_hog',
    'IBT', 'nivel_vulnerabilidad', 'dimension_critica',
    'P', 'I', 'C', 'S',
    'pobreza_pct', 'pct_sin_internet', 'pct_hogares_internet',
    'pct_viv_sin_agua', 'pct_viv_sin_sshh', 'pct_viv_sin_electricidad',
    'establec_salud', 'colegios', 'salud_per_mil', 'colegios_per_mil',
    'km_vial_total', 'km_vial_pavimentado', 'km_vial_per_capita',
    'grupo_pobreza', 'pct_nbi',
]

df_out = df[columnas_finales].sort_values('ranking_ibt')
excel_path = os.path.join(PROC_DIR, "ibt_distritos.xlsx")
df_out.to_excel(excel_path, index=False, engine='openpyxl')
print(f"   Excel: {excel_path} ({round(os.path.getsize(excel_path)/1024,1)} KB)")


# ─────────────────────────────────────────────
# 8. GENERAR GEOJSON (tabla + geometría distrital)
# ─────────────────────────────────────────────
print("8. Generando GeoJSON con geometría distrital...")

shp_path = os.path.join(RAW_DIR, "shapefile_distritos", "DISTRITOS.shp")
gdf = gpd.read_file(shp_path)

# Normalizar ubigeos
gdf['ubigeo']   = gdf['UBIGEO'].astype(str).str.strip().str.zfill(6)
gdf['cod_prov'] = gdf['ubigeo'].str[:4]
df_out['ubigeo']   = df_out['ubigeo'].astype(str).str.strip().str.zfill(6)
df_out['cod_prov'] = df_out['ubigeo'].str[:4]

# Simplificar geometría
gdf = gdf[['ubigeo', 'cod_prov', 'DISTRITO', 'PROVINCIA', 'DEPARTAMEN', 'geometry']].copy()
gdf['geometry'] = gdf['geometry'].simplify(tolerance=0.001, preserve_topology=True)

# Merge left: incluye los 17 distritos post-2017 sin datos
gdf_ibt = gdf.merge(df_out, on='ubigeo', how='left')
sin_datos = gdf_ibt['IBT'].isna()
print(f"   Distritos sin datos (nuevos post-2017): {sin_datos.sum()}")

if sin_datos.sum() > 0:
    # Imputar con promedio provincial
    prom_prov = (df_out.groupby('cod_prov')[['IBT','P','I','C','S']]
                       .mean().round(4)
                       .rename(columns={'IBT':'IBT_i','P':'P_i','I':'I_i','C':'C_i','S':'S_i'})
                       .reset_index())
    # cod_prov queda como cod_prov_x tras el merge anterior
    col_prov = 'cod_prov_x' if 'cod_prov_x' in gdf_ibt.columns else 'cod_prov'
    gdf_ibt = gdf_ibt.merge(prom_prov, left_on=col_prov, right_on='cod_prov', how='left')

    for col, imp in [('IBT','IBT_i'),('P','P_i'),('I','I_i'),('C','C_i'),('S','S_i')]:
        gdf_ibt.loc[sin_datos, col] = gdf_ibt.loc[sin_datos, imp]
        gdf_ibt[col] = gdf_ibt[col].fillna(df_out[col].mean())

    q20 = df_out['IBT'].quantile(0.20)
    q40 = df_out['IBT'].quantile(0.40)
    q60 = df_out['IBT'].quantile(0.60)
    q80 = df_out['IBT'].quantile(0.80)

    def nivel_imp(x):
        if x >= q80: return "Muy Alta"
        if x >= q60: return "Alta"
        if x >= q40: return "Media"
        if x >= q20: return "Baja"
        return "Muy Baja"

    gdf_ibt.loc[sin_datos, 'nom_dist']             = gdf_ibt.loc[sin_datos, 'DISTRITO']
    gdf_ibt.loc[sin_datos, 'nom_dpto']             = gdf_ibt.loc[sin_datos, 'DEPARTAMEN']
    gdf_ibt.loc[sin_datos, 'nom_prov']             = gdf_ibt.loc[sin_datos, 'PROVINCIA']
    gdf_ibt.loc[sin_datos, 'nivel_vulnerabilidad'] = gdf_ibt.loc[sin_datos, 'IBT'].apply(nivel_imp)
    gdf_ibt.loc[sin_datos, 'dimension_critica']    = "Imputado (promedio provincial)"
    gdf_ibt.loc[sin_datos, 'ranking_ibt']          = 9999
    gdf_ibt.drop(columns=['IBT_i','P_i','I_i','C_i','S_i','DISTRITO','PROVINCIA','DEPARTAMEN'],
                 inplace=True)
    print(f"   Imputados con promedio provincial: {sin_datos.sum()}")

gdf_ibt = gdf_ibt.set_crs(epsg=4326, allow_override=True)
geojson_path = os.path.join(PROC_DIR, "ibt_distritos.geojson")
gdf_ibt.to_file(geojson_path, driver='GeoJSON')
size_mb = round(os.path.getsize(geojson_path) / 1024 / 1024, 1)
print(f"   GeoJSON: {geojson_path} ({size_mb} MB)")


# ─────────────────────────────────────────────
# 9. RESUMEN FINAL
# ─────────────────────────────────────────────
print("\n" + "="*55)
print("RESUMEN IBT — GEOTÓN PERÚ 2026")
print("="*55)
print(f"Total distritos analizados : {len(df_out)}")
print(f"IBT promedio nacional      : {df_out['IBT'].mean():.3f}")
print(f"IBT máximo                 : {df_out['IBT'].max():.3f}")
print(f"IBT mínimo                 : {df_out['IBT'].min():.3f}")
print()
print("TOP 10 DISTRITOS MÁS VULNERABLES:")
top10 = df_out.head(10)[['ranking_ibt','nom_dist','nom_dpto','IBT','nivel_vulnerabilidad','dimension_critica']]
print(top10.to_string(index=False))
print()
print("ARCHIVOS GENERADOS:")
print(f"  data/processed/ibt_distritos.xlsx")
print(f"  data/processed/ibt_distritos.geojson")
