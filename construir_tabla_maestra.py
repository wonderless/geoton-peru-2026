import pandas as pd
import geopandas as gpd
import numpy as np
import sys
import os

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RAW_DIR  = os.path.join(BASE_DIR, "data", "raw")
GEO_DIR  = os.path.join(BASE_DIR, "geo_peru")
OUT_DIR  = os.path.join(BASE_DIR, "data", "processed")
os.makedirs(OUT_DIR, exist_ok=True)

def ubigeo6(val):
    """Convierte cualquier valor de ubigeo a string de 6 dígitos con ceros."""
    try:
        return str(int(float(val))).zfill(6)
    except:
        return None


# ─────────────────────────────────────────────
# 1. BASE: GeoPeru distritos (1,874 filas)
# ─────────────────────────────────────────────
print("1. Cargando GeoPeru-peru_distritos.xlsx...")
base = pd.read_excel(os.path.join(GEO_DIR, "GeoPeru-peru_distritos.xlsx"))

# Normalizar ubigeo a 6 dígitos
base['ubigeo'] = base['cod_dist'].apply(ubigeo6)

# Seleccionar columnas relevantes
base = base[[
    'ubigeo', 'cod_dpto', 'nom_dpto', 'cod_prov', 'nom_prov', 'cod_dist', 'nom_dist',
    'total_pers', 'pob_total', 'num_hog',
    # Internet
    'hs_inter', 'phs_inter',
    # Agua
    'vs_agua_rp', 'pvs_agua_r',
    # Servicios higiénicos
    'vs_sh', 'pvs_sh',
    # Electricidad
    'vs_aelec', 'pvs_aelec',
    # NBI
    'almenosuna', 'almenosu_1',
    # Computadora y celular
    'hs_pclptb', 'phs_pclptb', 'hs_tcelu', 'phs_tcelu',
]].copy()

base.rename(columns={
    'phs_inter'  : 'pct_hogares_internet',
    'pvs_agua_r' : 'pct_viv_sin_agua',
    'pvs_sh'     : 'pct_viv_sin_sshh',
    'pvs_aelec'  : 'pct_viv_sin_electricidad',
    'almenosu_1' : 'pct_nbi',
    'phs_pclptb' : 'pct_hogares_computadora',
    'phs_tcelu'  : 'pct_hogares_celular',
}, inplace=True)

print(f"   Base: {len(base)} distritos")


# ─────────────────────────────────────────────
# 2. POBREZA MONETARIA (INEI 2018)
# ─────────────────────────────────────────────
print("2. Cargando pobreza_inei_2018.xlsx...")
pob_raw = pd.read_excel(
    os.path.join(RAW_DIR, "pobreza_inei_2018.xlsx"),
    sheet_name='Anexo1',
    header=None
)
# Datos empiezan en fila 7, columnas: ubigeo(0), dpto(1), prov(2), dist(3),
# pob(4), IC_inferior(5), IC_superior(6), grupo(7), ranking(8)
pob = pob_raw.iloc[7:].copy()
pob.columns = range(len(pob.columns))
pob = pob[[0, 5, 6, 7]].copy()
pob.columns = ['ubigeo_raw', 'pobreza_ic_inf', 'pobreza_ic_sup', 'grupo_pobreza']
pob = pob.dropna(subset=['ubigeo_raw'])
pob['ubigeo']        = pob['ubigeo_raw'].apply(ubigeo6)
pob['pobreza_pct']   = (pd.to_numeric(pob['pobreza_ic_inf'], errors='coerce') +
                        pd.to_numeric(pob['pobreza_ic_sup'], errors='coerce')) / 2
pob['grupo_pobreza'] = pd.to_numeric(pob['grupo_pobreza'], errors='coerce')
pob = pob[['ubigeo', 'pobreza_pct', 'grupo_pobreza']].dropna(subset=['ubigeo'])

base = base.merge(pob, on='ubigeo', how='left')
print(f"   Pobreza cruzada: {pob['ubigeo'].isin(base['ubigeo']).sum()} de {len(pob)} distritos")


# ─────────────────────────────────────────────
# 3. ESTABLECIMIENTOS DE SALUD (MINSA)
# ─────────────────────────────────────────────
print("3. Cargando minsa_ipress.xlsx...")
salud = pd.read_excel(os.path.join(RAW_DIR, "minsa_ipress.xlsx"))
salud['ubigeo'] = salud['UBIGEO'].apply(ubigeo6)
salud_agg = (salud.groupby('ubigeo')
                  .agg(establec_salud=('ubigeo', 'count'))
                  .reset_index())

base = base.merge(salud_agg, on='ubigeo', how='left')
base['establec_salud'] = base['establec_salud'].fillna(0).astype(int)
print(f"   Salud: {(base['establec_salud'] > 0).sum()} distritos con establecimientos")


# ─────────────────────────────────────────────
# 4. INSTITUCIONES EDUCATIVAS (MINEDU)
# ─────────────────────────────────────────────
print("4. Cargando minedu_servicios_educativos.xlsx...")
edu = pd.read_excel(os.path.join(RAW_DIR, "minedu_servicios_educativos.xlsx"))
edu['ubigeo'] = edu['CODGEO'].apply(ubigeo6)
edu_agg = (edu.groupby('ubigeo')
              .agg(colegios=('ubigeo', 'count'))
              .reset_index())

base = base.merge(edu_agg, on='ubigeo', how='left')
base['colegios'] = base['colegios'].fillna(0).astype(int)
print(f"   Educación: {(base['colegios'] > 0).sum()} distritos con colegios")


# ─────────────────────────────────────────────
# 5. RED VIAL (MTC) — km pavimentado por distrito
# ─────────────────────────────────────────────
print("5. Procesando red vial (spatial join)...")
try:
    shp_vial  = os.path.join(RAW_DIR, "red_vial_nacional", "red_vial_nacional_dic16.shp")
    shp_dist  = os.path.join(RAW_DIR, "shapefile_distritos", "DISTRITOS.shp")

    vial = gpd.read_file(shp_vial)
    dist = gpd.read_file(shp_dist)

    # Reproyectar a UTM zona 18S (metros) para calcular longitudes reales
    vial_utm = vial.to_crs(epsg=32718)
    dist_utm = dist.to_crs(epsg=32718)

    # Calcular longitud de cada segmento en km
    vial_utm['km_total'] = vial_utm.geometry.length / 1000

    # Spatial join: cada segmento de vía → distrito que lo contiene
    joined = gpd.sjoin(vial_utm[['km_total', 'cSuperfici', 'geometry']],
                       dist_utm[['UBIGEO', 'geometry']],
                       how='left', predicate='intersects')

    # Km pavimentado (asfaltado) y total por distrito
    joined['es_pavimentado'] = joined['cSuperfici'].astype(str).str.upper().isin(['ASFALTADO', 'PAVIMENTO'])
    km_total = joined.groupby('UBIGEO')['km_total'].sum().rename('km_vial_total')
    km_pav   = (joined[joined['es_pavimentado']]
                .groupby('UBIGEO')['km_total'].sum()
                .rename('km_vial_pavimentado'))
    vial_dist = pd.concat([km_total, km_pav], axis=1).reset_index()
    vial_dist.rename(columns={'UBIGEO': 'ubigeo'}, inplace=True)
    vial_dist['ubigeo'] = vial_dist['ubigeo'].apply(ubigeo6)
    vial_dist['km_vial_total']       = vial_dist['km_vial_total'].round(2)
    vial_dist['km_vial_pavimentado'] = vial_dist['km_vial_pavimentado'].round(2)

    base = base.merge(vial_dist, on='ubigeo', how='left')
    base['km_vial_total']       = base['km_vial_total'].fillna(0)
    base['km_vial_pavimentado'] = base['km_vial_pavimentado'].fillna(0)
    print(f"   Red vial: {(base['km_vial_total'] > 0).sum()} distritos con vías registradas")

except Exception as e:
    print(f"   ADVERTENCIA red vial: {e}")
    base['km_vial_total']       = np.nan
    base['km_vial_pavimentado'] = np.nan


# ─────────────────────────────────────────────
# 6. GUARDAR TABLA MAESTRA
# ─────────────────────────────────────────────
print("\n6. Guardando tabla maestra...")
out_path = os.path.join(OUT_DIR, "tabla_maestra_distritos.xlsx")
base.to_excel(out_path, index=False, engine='openpyxl')

size_kb = round(os.path.getsize(out_path) / 1024, 1)
print(f"\n✓ Tabla maestra guardada: {out_path}")
print(f"  Filas: {len(base)} | Columnas: {len(base.columns)} | Tamaño: {size_kb} KB")
print(f"\nColumnas finales:")
for col in base.columns:
    nulos = base[col].isna().sum()
    print(f"  {col:<35} nulos={nulos}")
