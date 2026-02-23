"""
AUDITORÍA DE RETIROS - Comparativo Día Siguiente (Versión Final Corregida)
==========================================================================
Script para comparar Listas de Retiro vs. Asistencia del Día Inmediato Posterior.

Actualizaciones:
- CORRECCIÓN DE ERROR: Solucionado el conflicto de formato de fecha en "Resumen Ejecutivo"
  al mezclar fechas con el texto "TOTAL GENERAL".
- Blindaje de búsqueda de columnas mantenido.
- Estructura de Tabla Dinámica mantenida.
"""

import streamlit as st
import pandas as pd
import numpy as np
import os
import re
from datetime import datetime, timedelta
from io import BytesIO

# =============================================================================
# CONFIGURACIÓN Y CONSTANTES
# =============================================================================

st.set_page_config(page_title="Auditoría Día Siguiente", page_icon="🟢", layout="wide")

# Mapeo de Jefes
LOTES_POR_JEFE = {
    "A. MENDOZA": ["002", "003", "005", "006", "007", "008", "009", "035", "091", "093"],
    "A. HERNANDEZ": ["010", "012", "014", "016", "024"],
    "M. MUÑANTE": ["018", "019", "020", "022", "030", "050"],
    "E. NAVARRO": ["026", "028", "032", "040", "049", "061"],
    "G. MANTARI": ["036", "037", "038", "065", "066", "067"],
    "F. RAMOS": ["071", "072", "081", "082"],
    "J. CHONTA": ["073", "074", "075", "076", "078", "079"]
}

LOTE_A_JEFE = {}
for jefe, lotes in LOTES_POR_JEFE.items():
    for lote in lotes:
        LOTE_A_JEFE[str(lote).zfill(3)] = jefe

# =============================================================================
# FUNCIONES DE CARGA Y LIMPIEZA
# =============================================================================

def limpiar_lote(val):
    if pd.isna(val) or val == "": return ""
    try:
        s = str(val).split('.')[0].strip()
        if s.isdigit(): return s.zfill(3)
        return s
    except: return str(val)

def limpiar_texto_labor(texto):
    if pd.isna(texto): return ""
    texto_limpio = re.sub(r'[^a-zA-ZÁÉÍÓÚáéíóúÑñ\s]', ' ', str(texto).upper())
    return ' '.join(texto_limpio.split())

def normalizar_fecha_robusta(series):
    fechas = pd.to_datetime(series, dayfirst=True, errors='coerce')
    return fechas.dt.normalize()

def extraer_fecha_nombre_archivo(nombre_archivo):
    patron_6 = re.search(r'(\d{6})', nombre_archivo)
    if patron_6:
        try: return datetime.strptime(patron_6.group(1), '%d%m%y')
        except: pass
    patron_4 = re.search(r'(\d{4})', nombre_archivo)
    if patron_4:
        try:
            dia = int(patron_4.group(1)[:2])
            mes = int(patron_4.group(1)[2:4])
            return datetime(datetime.now().year, mes, dia)
        except: pass
    return None

def encontrar_columna_robusta(df, opciones_prioridad, fallback_keyword=None):
    cols_upper = {str(c).upper().strip(): c for c in df.columns}
    
    # 1. Búsqueda exacta por prioridad
    for op in opciones_prioridad:
        op_upper = op.upper()
        if op_upper in cols_upper:
            return cols_upper[op_upper]
            
    # 2. Búsqueda parcial (Fallback)
    if fallback_keyword:
        key_upper = fallback_keyword.upper()
        for c_up, c_orig in cols_upper.items():
            if key_upper in c_up:
                return c_orig
    return None

@st.cache_data
def cargar_data_maestra():
    archivo = "Data_Maestra_Limpia.xlsx"
    if not os.path.exists(archivo):
        st.error(f"❌ No se encontró '{archivo}'.")
        return pd.DataFrame(), {}
    
    try:
        df = pd.read_excel(archivo, engine='openpyxl')
        
        col_asistente = next((c for c in df.columns if 'asistentelote' in str(c).lower() or 'asistente' in str(c).lower()), None)
        col_map = {
            'Fecha': next((c for c in df.columns if 'fecha' in str(c).lower()), None),
            'Dni': next((c for c in df.columns if 'dni' in str(c).lower()), None),
            'Nombre': next((c for c in df.columns if 'nombre' in str(c).lower()), None),
            'Labor': next((c for c in df.columns if 'pep' in str(c).lower() or 'descripci' in str(c).lower()), None),
            'Lote': next((c for c in df.columns if str(c).lower() == 'lote'), None),
            'Asistente': col_asistente,
        }
        
        if not col_map['Fecha'] or not col_map['Dni']: return pd.DataFrame(), {}

        df[col_map['Fecha']] = normalizar_fecha_robusta(df[col_map['Fecha']])
        df[col_map['Dni']] = df[col_map['Dni']].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
        if col_map['Lote']: df[col_map['Lote']] = df[col_map['Lote']].apply(limpiar_lote)
        if col_map['Labor']: df['Labor_Limpia'] = df[col_map['Labor']].apply(limpiar_texto_labor)
        
        if col_map['Asistente']:
            df[col_map['Asistente']] = df[col_map['Asistente']].fillna('').astype(str).str.strip()
        else:
            df['Asistente_Dummy'] = ''
            col_map['Asistente'] = 'Asistente_Dummy'

        return df, col_map
    except Exception as e:
        st.error(f"Error cargando maestra: {e}")
        return pd.DataFrame(), {}

@st.cache_data
def cargar_listas_retiro_unificadas():
    archivos = [f for f in os.listdir('.') if f.endswith('.xlsx') and ('retiro' in f.lower() or 'lista' in f.lower()) and not f.startswith('~$')]
    dfs = []
    
    for archivo in archivos:
        try:
            xl = pd.ExcelFile(archivo)
            if 'LISTA' in xl.sheet_names:
                df = pd.read_excel(xl, sheet_name='LISTA', header=1)
                df = df.dropna(how='all', axis=1)
                
                col_dni = encontrar_columna_robusta(df, ['DNI', 'DOCUMENTO'], 'DNI')
                
                if col_dni:
                    df = df.dropna(subset=[col_dni])
                    df[col_dni] = df[col_dni].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
                    
                    fecha = extraer_fecha_nombre_archivo(archivo)
                    if not fecha: fecha = datetime.fromtimestamp(os.path.getmtime(archivo))
                    
                    df['Fecha_Lista_Origen'] = fecha
                    
                    # --- BLINDAJE DE COLUMNAS ---
                    col_labor = encontrar_columna_robusta(df, ['LABOR ACTUAL'], 'LABOR')
                    col_nombre = encontrar_columna_robusta(df, ['NOMBRE OPERARIO', 'OPERARIO', 'APELLIDOS Y NOMBRES'], 'NOMBRE')
                    col_lote = encontrar_columna_robusta(df, ['LOTE', 'LOTE HOY'], 'LOTE')
                    col_jefe = encontrar_columna_robusta(df, ['JEFE', 'JEFE DE CULTIVO'], 'JEFE')
                    col_asistente_lista = encontrar_columna_robusta(df, ['ASISTENTE HOY', 'ASISTENTE'], 'ASISTENTE')

                    rename_dict = {}
                    if col_dni: rename_dict[col_dni] = 'DNI'
                    if col_labor: rename_dict[col_labor] = 'Labor'
                    if col_lote: rename_dict[col_lote] = 'Lote'
                    if col_jefe: rename_dict[col_jefe] = 'Jefe'
                    if col_nombre: rename_dict[col_nombre] = 'Nombre'
                    if col_asistente_lista: rename_dict[col_asistente_lista] = 'Asistente_Lista'
                    
                    df = df.rename(columns=rename_dict)
                    
                    if 'Lote' in df.columns: df['Lote'] = df['Lote'].apply(limpiar_lote)
                    if 'Labor' in df.columns: df['Labor_Limpia'] = df['Labor'].apply(limpiar_texto_labor)
                    
                    if 'Asistente_Lista' not in df.columns: df['Asistente_Lista'] = '-'
                    else: df['Asistente_Lista'] = df['Asistente_Lista'].fillna('-').astype(str).str.strip()
                        
                    dfs.append(df)
        except Exception as e:
            continue
            
    if dfs:
        df_final = pd.concat(dfs, ignore_index=True)
        df_final['Fecha_Lista_Origen'] = pd.to_datetime(df_final['Fecha_Lista_Origen']).dt.normalize()
        return df_final
    return pd.DataFrame()

# =============================================================================
# LOGICA DE COMPARACIÓN
# =============================================================================

def procesar_lista_vs_dia_siguiente(df_lista, df_maestra, col_map_maestra):
    fecha_origen = df_lista['Fecha_Lista_Origen'].iloc[0]
    fecha_analisis = fecha_origen + timedelta(days=1)
    
    df_maestra_dia = df_maestra[df_maestra[col_map_maestra['Fecha']] == fecha_analisis].copy()
    
    cols_base = ['DNI', 'Nombre', 'Labor', 'Labor_Limpia', 'Lote', 'Jefe', 'Fecha_Lista_Origen', 'Asistente_Lista']
    cols_existentes = [c for c in cols_base if c in df_lista.columns]
    
    df_base = df_lista[cols_existentes].rename(columns={
        'Labor': 'ORG_Labor', 
        'Labor_Limpia': 'ORG_Labor_Limpia',
        'Lote': 'ORG_Lote', 
        'Jefe': 'ORG_Jefe', 
        'Fecha_Lista_Origen': 'ORG_Fecha', 
        'Nombre': 'ORG_Nombre',
        'Asistente_Lista': 'ORG_Asistente_Lista'
    })
    
    df_resultado = pd.merge(
        df_base, 
        df_maestra_dia, 
        left_on='DNI', 
        right_on=col_map_maestra['Dni'], 
        how='left', 
        suffixes=('', '_Maestra')
    )
    
    df_resultado['RES_Fecha'] = fecha_analisis
    df_resultado['RES_Labor'] = df_resultado[col_map_maestra['Labor']].fillna('-')
    df_resultado['RES_Labor_Limpia'] = df_resultado['Labor_Limpia'].fillna('')
    df_resultado['RES_Lote'] = df_resultado[col_map_maestra['Lote']].fillna('-')
    df_resultado['RES_Asistente'] = df_resultado[col_map_maestra['Asistente']].fillna('-')
    
    df_resultado['RES_Jefe'] = df_resultado['RES_Lote'].apply(lambda x: LOTE_A_JEFE.get(str(x), '-') if x != '-' else '-')
    
    df_resultado['Asistio_Dia_Siguiente'] = np.where(df_resultado[col_map_maestra['Dni']].notna(), 1, 0)
    
    df_resultado['Misma_Labor_Flag'] = np.where(
        (df_resultado['Asistio_Dia_Siguiente'] == 1) & 
        (df_resultado['ORG_Labor_Limpia'] == df_resultado['RES_Labor_Limpia']), True, False
    )
    
    df_resultado['Retiro_Proyectado'] = 1
    
    df_resultado['Retiro_No_Ejec_Mismo_Lote'] = np.where(
        (df_resultado['Misma_Labor_Flag'] == True) & 
        (df_resultado['ORG_Lote'].astype(str) == df_resultado['RES_Lote'].astype(str)), 1, 0
    )
    df_resultado['Retiro_No_Ejec_Diferente_Lote'] = np.where(
        (df_resultado['Misma_Labor_Flag'] == True) & 
        (df_resultado['ORG_Lote'].astype(str) != df_resultado['RES_Lote'].astype(str)), 1, 0
    )
    
    cols_finales_orden = [
        'ORG_Fecha', 'ORG_Nombre', 'DNI', 
        'ORG_Labor', 'ORG_Asistente_Lista', 'ORG_Jefe', 'ORG_Lote', 
        'RES_Fecha', 'RES_Labor', 'RES_Jefe', 'RES_Asistente', 'RES_Lote', 
        'Retiro_Proyectado', 'Retiro_No_Ejec_Mismo_Lote', 'Retiro_No_Ejec_Diferente_Lote'
    ]
    
    cols_reales = [c for c in cols_finales_orden if c in df_resultado.columns]
    return df_resultado[cols_reales]

def generar_tabla_resumen(df_input, columna_agrupacion):
    if columna_agrupacion not in df_input.columns:
        return pd.DataFrame()
    
    df_input[columna_agrupacion] = df_input[columna_agrupacion].fillna('NO ASIGNADO')
        
    df_res = df_input.groupby(columna_agrupacion).agg({
        'Retiro_Proyectado': 'sum',
        'Retiro_No_Ejec_Mismo_Lote': 'sum',
        'Retiro_No_Ejec_Diferente_Lote': 'sum'
    }).reset_index()
    
    df_res['% Cump. Jefe'] = np.where(
        df_res['Retiro_Proyectado'] > 0,
        (df_res['Retiro_Proyectado'] - df_res['Retiro_No_Ejec_Mismo_Lote']) / df_res['Retiro_Proyectado'], 0
    )
    
    df_res['% Cump. Talento'] = np.where(
        df_res['Retiro_Proyectado'] > 0,
        (df_res['Retiro_Proyectado'] - df_res['Retiro_No_Ejec_Mismo_Lote'] - df_res['Retiro_No_Ejec_Diferente_Lote']) / df_res['Retiro_Proyectado'], 0
    )
    
    total_row = pd.DataFrame({
        columna_agrupacion: ['TOTAL GENERAL'],
        'Retiro_Proyectado': [df_res['Retiro_Proyectado'].sum()],
        'Retiro_No_Ejec_Mismo_Lote': [df_res['Retiro_No_Ejec_Mismo_Lote'].sum()],
        'Retiro_No_Ejec_Diferente_Lote': [df_res['Retiro_No_Ejec_Diferente_Lote'].sum()]
    })
    
    proj_total = total_row['Retiro_Proyectado'].iloc[0]
    mismo_total = total_row['Retiro_No_Ejec_Mismo_Lote'].iloc[0]
    dif_total = total_row['Retiro_No_Ejec_Diferente_Lote'].iloc[0]
    
    if proj_total > 0:
        total_row['% Cump. Jefe'] = (proj_total - mismo_total) / proj_total
        total_row['% Cump. Talento'] = (proj_total - mismo_total - dif_total) / proj_total
    else:
        total_row['% Cump. Jefe'] = 0
        total_row['% Cump. Talento'] = 0
        
    return pd.concat([df_res, total_row], ignore_index=True)

# Función ESPECÍFICA para el Resumen Ejecutivo (Corrección de error de fecha)
def generar_resumen_ejecutivo(df_input):
    # 1. Agregamos 'ORG_Asistente_Lista' en el orden deseado (entre Labor y Jefe)
    cols_group = ['ORG_Fecha', 'ORG_Labor', 'ORG_Asistente_Lista', 'ORG_Jefe', 'ORG_Lote']
    
    # Verificar que existan las columnas
    cols_validas = [c for c in cols_group if c in df_input.columns]
    
    if not cols_validas:
        return pd.DataFrame()

    df_res = df_input.groupby(cols_validas).agg({
        'Retiro_Proyectado': 'sum',
        'Retiro_No_Ejec_Mismo_Lote': 'sum',
        'Retiro_No_Ejec_Diferente_Lote': 'sum'
    }).reset_index()
    
    # Convertir fecha a texto para evitar el error de formato
    if 'ORG_Fecha' in df_res.columns:
        df_res = df_res.sort_values('ORG_Fecha', ascending=False)
        df_res['ORG_Fecha'] = df_res['ORG_Fecha'].apply(lambda x: x.strftime('%d/%m/%Y') if pd.notnull(x) else '-')
    
    # Cálculos de %
    df_res['% Cump. Jefe'] = np.where(
        df_res['Retiro_Proyectado'] > 0,
        (df_res['Retiro_Proyectado'] - df_res['Retiro_No_Ejec_Mismo_Lote']) / df_res['Retiro_Proyectado'], 0
    )
    
    df_res['% Cump. Talento'] = np.where(
        df_res['Retiro_Proyectado'] > 0,
        (df_res['Retiro_Proyectado'] - df_res['Retiro_No_Ejec_Mismo_Lote'] - df_res['Retiro_No_Ejec_Diferente_Lote']) / df_res['Retiro_Proyectado'], 0
    )
    
    # 2. Agregar el campo vacío para Asistente en la fila de TOTALES
    total_row = pd.DataFrame({
        'ORG_Fecha': ['TOTAL GENERAL'],
        'ORG_Labor': [''], 
        'ORG_Asistente_Lista': [''], # <--- Nuevo campo vacío para que cuadre la tabla
        'ORG_Jefe': [''], 
        'ORG_Lote': [''],
        'Retiro_Proyectado': [df_res['Retiro_Proyectado'].sum()],
        'Retiro_No_Ejec_Mismo_Lote': [df_res['Retiro_No_Ejec_Mismo_Lote'].sum()],
        'Retiro_No_Ejec_Diferente_Lote': [df_res['Retiro_No_Ejec_Diferente_Lote'].sum()]
    })
    
    proj_total = total_row['Retiro_Proyectado'].iloc[0]
    mismo_total = total_row['Retiro_No_Ejec_Mismo_Lote'].iloc[0]
    dif_total = total_row['Retiro_No_Ejec_Diferente_Lote'].iloc[0]
    
    if proj_total > 0:
        total_row['% Cump. Jefe'] = (proj_total - mismo_total) / proj_total
        total_row['% Cump. Talento'] = (proj_total - mismo_total - dif_total) / proj_total
    else:
        total_row['% Cump. Jefe'] = 0
        total_row['% Cump. Talento'] = 0
    
    return pd.concat([df_res, total_row], ignore_index=True)
# =============================================================================
# INTERFAZ
# =============================================================================

st.title("🟢 Auditoría: Listas vs. Día Siguiente")
st.markdown("""
Esta herramienta compara las **Listas de Retiro** seleccionadas estrictamente contra la asistencia del **Día Siguiente**.
""")

with st.spinner("Cargando bases de datos..."):
    df_maestra, col_map = cargar_data_maestra()
    df_listas_raw = cargar_listas_retiro_unificadas()

if df_maestra.empty or df_listas_raw.empty:
    st.warning("Faltan archivos (Data Maestra o Listas).")
    st.stop()

fechas_disponibles = sorted(df_listas_raw['Fecha_Lista_Origen'].unique(), reverse=True)
fechas_fmt = {d: d.strftime('%d/%m/%Y') for d in fechas_disponibles}

st.sidebar.header("Configuración")
fechas_seleccionadas = st.sidebar.multiselect(
    "Selecciona las Listas a Auditar:", options=fechas_disponibles, format_func=lambda x: fechas_fmt[x]
)

if not fechas_seleccionadas:
    st.info("👈 Por favor selecciona al menos una lista.")
    st.stop()

dfs_procesados = []
for fecha in fechas_seleccionadas:
    sub_df_lista = df_listas_raw[df_listas_raw['Fecha_Lista_Origen'] == fecha].copy()
    if not sub_df_lista.empty:
        df_proc = procesar_lista_vs_dia_siguiente(sub_df_lista, df_maestra, col_map)
        dfs_procesados.append(df_proc)

if not dfs_procesados:
    st.error("Error procesando las listas.")
    st.stop()

df_final_detallado = pd.concat(dfs_procesados, ignore_index=True)
df_final_detallado = df_final_detallado.sort_values(['ORG_Fecha', 'ORG_Nombre'])

# --- MUESTRA EN PANTALLA (Dashboard) ---
tab1, tab2, tab3 = st.tabs(["📋 Detalle Completo", "📊 Resumen Jefes", "📈 Resumen Ejecutivo"])

with tab1:
    st.dataframe(
        df_final_detallado.style.format({
            'ORG_Fecha': '{:%d-%b}', 'RES_Fecha': '{:%d-%b}',
            'Retiro_No_Ejec_Mismo_Lote': '{:.0f}', 'Retiro_No_Ejec_Diferente_Lote': '{:.0f}'
        }).background_gradient(subset=['Retiro_No_Ejec_Mismo_Lote'], cmap='Reds'),
        use_container_width=True, height=600
    )

with tab2:
    st.info("Resumen agrupado por Jefe.")
    df_res_global = generar_tabla_resumen(df_final_detallado, 'ORG_Jefe')
    st.dataframe(df_res_global.style.format({'% Cump. Jefe': '{:.1%}', '% Cump. Talento': '{:.1%}'}), use_container_width=True)

with tab3:
    st.info("Resumen Ejecutivo (Dinámico).")
    df_res_exec = generar_resumen_ejecutivo(df_final_detallado)
    # NOTA: Ya no formateamos ORG_Fecha aquí porque ya lo convertimos a texto seguro arriba
    st.dataframe(df_res_exec.style.format({
        '% Cump. Jefe': '{:.1%}', 
        '% Cump. Talento': '{:.1%}'
    }), use_container_width=True)

# =============================================================================
# EXPORTACIÓN EXCEL AVANZADA
# =============================================================================

st.markdown("---")
output = BytesIO()

with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
    wb = writer.book
    
    fmt_rosa = wb.add_format({'bg_color': '#F4CCCC', 'bold': True, 'border': 1})
    fmt_verde = wb.add_format({'bg_color': '#D9EAD3', 'bold': True, 'border': 1})
    fmt_header = wb.add_format({'bold': True, 'border': 1, 'bg_color': '#EFEFEF'})
    fmt_date = wb.add_format({'num_format': 'dd/mm/yyyy'})
    fmt_pct = wb.add_format({'num_format': '0.0%'})
    fmt_title = wb.add_format({'bold': True, 'font_size': 12, 'font_color': '#333333'})
    
    # ---------------------------------------------------------
    # HOJA 1: DETALLE
    # ---------------------------------------------------------
    df_final_detallado.to_excel(writer, sheet_name='Detalle_Comparativo', index=False)
    ws = writer.sheets['Detalle_Comparativo']
    
    for col_num, value in enumerate(df_final_detallado.columns.values):
        val_str = str(value)
        if val_str.startswith('ORG_'): ws.write(0, col_num, value, fmt_rosa)
        elif val_str.startswith('RES_'): ws.write(0, col_num, value, fmt_verde)
        else: ws.write(0, col_num, value, fmt_header)
            
    ws.set_column(0, len(df_final_detallado.columns), 18)
    if 'ORG_Fecha' in df_final_detallado.columns:
        col_idx_f1 = df_final_detallado.columns.get_loc('ORG_Fecha')
        ws.set_column(col_idx_f1, col_idx_f1, 15, fmt_date)
    if 'RES_Fecha' in df_final_detallado.columns:
        col_idx_f2 = df_final_detallado.columns.get_loc('RES_Fecha')
        ws.set_column(col_idx_f2, col_idx_f2, 15, fmt_date)

    fechas_ordenadas = sorted(df_final_detallado['ORG_Fecha'].unique(), reverse=True)

    # ---------------------------------------------------------
    # HOJA 2: RESUMEN POR JEFE
    # ---------------------------------------------------------
    ws_jefe = wb.add_worksheet('Resumen_Jefes')
    writer.sheets['Resumen_Jefes'] = ws_jefe
    row_cursor = 0
    
    for fecha in fechas_ordenadas:
        df_sub = df_final_detallado[df_final_detallado['ORG_Fecha'] == fecha]
        df_table = generar_tabla_resumen(df_sub, 'ORG_Jefe')
        
        fecha_str = pd.to_datetime(fecha).strftime('%d/%m/%Y')
        ws_jefe.write(row_cursor, 0, f"Resumen Lista: {fecha_str}", fmt_title)
        row_cursor += 1
        
        headers = df_table.columns.tolist()
        for col_idx, h in enumerate(headers):
            ws_jefe.write(row_cursor, col_idx, h, fmt_header)
            
        for r_idx, row in df_table.iterrows():
            row_cursor += 1
            for c_idx, val in enumerate(row):
                if c_idx >= len(row) - 2: ws_jefe.write(row_cursor, c_idx, val, fmt_pct)
                else: ws_jefe.write(row_cursor, c_idx, val)
        row_cursor += 3
    ws_jefe.set_column(0, 0, 25)

    # ---------------------------------------------------------
    # HOJA 3: RESUMEN POR LOTE
    # ---------------------------------------------------------
    ws_lote = wb.add_worksheet('Resumen_Lotes')
    writer.sheets['Resumen_Lotes'] = ws_lote
    row_cursor = 0
    
    for fecha in fechas_ordenadas:
        df_sub = df_final_detallado[df_final_detallado['ORG_Fecha'] == fecha]
        df_table = generar_tabla_resumen(df_sub, 'ORG_Lote')
        
        fecha_str = pd.to_datetime(fecha).strftime('%d/%m/%Y')
        ws_lote.write(row_cursor, 0, f"Resumen Lista: {fecha_str}", fmt_title)
        row_cursor += 1
        
        headers = df_table.columns.tolist()
        for col_idx, h in enumerate(headers):
            ws_lote.write(row_cursor, col_idx, h, fmt_header)
            
        for r_idx, row in df_table.iterrows():
            row_cursor += 1
            for c_idx, val in enumerate(row):
                if c_idx >= len(row) - 2: ws_lote.write(row_cursor, c_idx, val, fmt_pct)
                else: ws_lote.write(row_cursor, c_idx, val)
        row_cursor += 3
    ws_lote.set_column(0, 0, 20)

    # ---------------------------------------------------------
    # HOJA 4: RESUMEN EJECUTIVO (Tabla Dinámica Completa)
    # ---------------------------------------------------------
    ws_exec = wb.add_worksheet('Resumen_Ejecutivo')
    writer.sheets['Resumen_Ejecutivo'] = ws_exec
    
    df_exec = generar_resumen_ejecutivo(df_final_detallado)
    
    row_cursor = 0
    ws_exec.write(row_cursor, 0, "Resumen Ejecutivo - Tabla Dinámica", fmt_title)
    row_cursor += 1
    
    headers = df_exec.columns.tolist()
    for col_idx, h in enumerate(headers):
        ws_exec.write(row_cursor, col_idx, h, fmt_header)
        
    for r_idx, row in df_exec.iterrows():
        row_cursor += 1
        for c_idx, val in enumerate(row):
            # Como ya convertimos fecha a string, simplemente la escribimos
            if c_idx >= len(row) - 2:
                ws_exec.write(row_cursor, c_idx, val, fmt_pct)
            else:
                ws_exec.write(row_cursor, c_idx, val)
                
    ws_exec.set_column(0, 0, 15)
    ws_exec.set_column(1, 1, 30)
    ws_exec.set_column(2, 2, 20)

st.download_button(
    label="📥 Descargar Auditoría Completa (Excel)",
    data=output.getvalue(),
    file_name=f"Auditoria_Blindada_{datetime.now().strftime('%d%m%y')}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)