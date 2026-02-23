import pandas as pd
import numpy as np
from io import BytesIO
import threading
import os
import pickle
import time
from functools import lru_cache
from scipy import stats
from datetime import datetime, timedelta
import re

# ============================================================
# ZPROP INTEGRATION - Mapping de Jefes de Campo
# ============================================================

LOTES_POR_PERSONA = {
    "A. MENDOZA": ["002", "003", "005", "006", "007", "008", "009", "035", "091", "093"],
    "A. HERNANDEZ": ["010", "012", "014", "016", "024"],
    "M. MUÑANTE": ["018", "019", "020", "022", "030", "050"],
    "E. NAVARRO": ["026", "028", "032", "040", "049", "061"],
    "G. MANTARI": ["036", "037", "038", "065", "066", "067"],
    "F. RAMOS": ["071", "072", "081", "082"],
    "J. CHONTA": ["073", "074", "075", "076", "078", "079"]
}

# Invertir para búsqueda rápida: Lote -> Jefe
LOTE_A_JEFE = {}
for jefe, lotes in LOTES_POR_PERSONA.items():
    for lote in lotes:
        LOTE_A_JEFE[str(lote).zfill(3)] = jefe


class DataManager:
    _instance = None
    _lock = threading.Lock()
    
    def __init__(self, file_path="Data_Maestra_Limpia.xlsx"):
        self.file_path = file_path
        self.df = pd.DataFrame()
        self.col_map = {}
        self.is_loaded = False

    @staticmethod
    def get_instance():
        if DataManager._instance is None:
            with DataManager._lock:
                if DataManager._instance is None:
                    DataManager._instance = DataManager()
        return DataManager._instance

    def load_data(self):
        if self.is_loaded:
            return
        
        try:
            print(f"Checking data source: {self.file_path}...")
            cache_path = self.file_path.replace(".xlsx", ".pkl")
            
            # Check if cache exists and is valid
            load_from_cache = False
            if os.path.exists(cache_path) and os.path.exists(self.file_path):
                t_excel = os.path.getmtime(self.file_path)
                t_cache = os.path.getmtime(cache_path)
                if t_cache > t_excel:
                    load_from_cache = True
            
            if load_from_cache:
                print(f"Loading data from cache: {cache_path}...")
                with open(cache_path, 'rb') as f:
                    data = pickle.load(f)
                    self.df = data['df']
                    self.col_map = data['col_map']
                print("Data loaded from cache successfully.")
            else:
                print(f"Loading data from Excel (this may take a while): {self.file_path}...")
                df = pd.read_excel(self.file_path)
                
                # Column mapping logic from original script
                col_map = {
                    'Fecha': next((c for c in df.columns if 'fecha' in c.lower()), None),
                    'Dni': next((c for c in df.columns if 'dni' in c.lower()), None),
                    'Rendimiento_Diario': next((c for c in df.columns if c.strip() == 'Rendimiento'), None),
                    'Rendimiento_Hora': next((c for c in df.columns if 'rend/hr real' in c.lower()), None),
                    'Horas': next((c for c in df.columns if 'horas' in c.lower() and 'totales' in c.lower()), None), 
                    'Labor': next((c for c in df.columns if 'pep' in c.lower() or 'labor' in c.lower()), None),
                    'Operario': next((c for c in df.columns if 'nombre' in c.lower() or 'operario' in c.lower()), None),
                    'Lote': next((c for c in df.columns if 'lote' in c.lower()), None),
                    'Meta_Max': next((c for c in df.columns if 'max' in c.lower() and 'meta' in c.lower()), None),
                    'Meta_Min': next((c for c in df.columns if 'min' in c.lower() and 'meta' in c.lower()), None),
                    'Clasificacion': next((c for c in df.columns if 'clasifi' in c.lower() and 'rend' in c.lower()), next((c for c in df.columns if 'clasifi' in c.lower()), None)),
                    'Tipo': next((c for c in df.columns if 'tipo' in c.lower() or 'vinculo' in c.lower()), None)
                }
                
                c_fecha = col_map['Fecha']
                if c_fecha:
                    df[c_fecha] = pd.to_datetime(df[c_fecha])
                    df['Fecha_Dia'] = df[c_fecha].dt.normalize()
                    col_map['Fecha_Original'] = c_fecha
                    col_map['Fecha'] = 'Fecha_Dia' 
                    
                # Filter DESTAJO as per original script
                c_tipo = col_map.get('Tipo')
                if c_tipo:
                    df = df[df[c_tipo].astype(str).str.contains("DESTAJO", case=False, na=False)]

                self.df = df
                self.col_map = col_map
                
                # Save to cache
                print(f"Saving data to cache: {cache_path}...")
                with open(cache_path, 'wb') as f:
                    pickle.dump({'df': self.df, 'col_map': self.col_map}, f)
                print("Data saved to cache.")

            self.is_loaded = True
            
        except Exception as e:
            print(f"Error loading data: {e}")
            self.df = pd.DataFrame()
            self.col_map = {}

    def get_data(self):
        return self.df, self.col_map

def apply_operator(df, column, operator, value):
    if operator == "Mayor que (>)": return df[df[column] > value]
    if operator == "Menor que (<)": return df[df[column] < value]
    if operator == "Mayor o igual (>=)": return df[df[column] >= value]
    if operator == "Menor o igual (<=)": return df[df[column] <= value]
    if operator == "Igual a (=)": return df[df[column] == value]
    return df

def get_worst_performers_analysis(df, df_global, col_map, filters=None):
    """
    Analyzes worst performers based on filtering criteria.
    filters: dict containing optional 'op_act', 'val_act', 'op_hist', 'val_hist', 
             'labor_actual_filter', 'labor_hist_filter'
    """
    c_dni = col_map.get('Dni')
    c_op = col_map.get('Operario')
    c_fecha = col_map['Fecha']
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_meta_min = col_map.get('Meta_Min')
    c_labor = col_map.get('Labor')
    
    if not (c_dni and c_rend_hr and c_meta_min):
        return []

    # Calculate current efficiency
    df_calc = df.copy()
    df_calc['% Eficiencia'] = (df_calc[c_rend_hr] / df_calc[c_meta_min])
    
    stats_actual = df_calc.groupby([c_dni, c_op]).agg({
        '% Eficiencia': 'mean', 
        c_fecha: 'nunique'
    }).reset_index()
    
    # Base filter: Efficiency < 100%
    peores = stats_actual[stats_actual['% Eficiencia'] < 1.0].copy()
    
    if peores.empty:
        return []

    results = []
    
    # Global historical analysis for these workers
    # Optimized: Get all histories at once instead of per-row if possible, 
    # but strictly following original logic structure for safety first.
    
    # Pre-filter global df for relevant DNIs to speed up
    relevant_dnis = peores[c_dni].unique()
    df_hist_relevant = df_global[df_global[c_dni].isin(relevant_dnis)].copy()
    
    for _, r in peores.iterrows():
        dni_t = r[c_dni]
        nom_t = r[c_op]
        
        op_hist = df_hist_relevant[df_hist_relevant[c_dni] == dni_t].copy()
        if op_hist.empty: continue
        
        op_hist['% Eff_Hist'] = op_hist[c_rend_hr] / op_hist[c_meta_min]
        op_hist.replace([np.inf, -np.inf], 0, inplace=True)
        op_hist.fillna(0, inplace=True)
        
        # Original script filtered hist < 10.0 (1000% ?? likely outlier removal or typo in original, keeping as is)
        op_hist = op_hist[op_hist['% Eff_Hist'] < 10.0]
        
        if op_hist.empty: continue
        
        h_stats = op_hist.groupby(c_labor).agg({
            '% Eff_Hist': 'mean', 
            c_rend_hr: 'mean', 
            c_fecha: 'nunique'
        }).reset_index()
        
        best = h_stats.loc[h_stats['% Eff_Hist'].idxmax()]
        
        # Determine Current Labor (if single labor selected in filter, it's that, else "Varias" or first found)
        # Original: lab_act = df_filtrado...iloc[0]
        # In our case, df passed here is already filtered by date/labor. 
        current_labor_rows = df[df[c_dni] == dni_t]
        lab_act = current_labor_rows[c_labor].iloc[0] if not current_labor_rows.empty else "Varias"
        
        row_data = {
            "DNI": dni_t,
            "Operario": nom_t,
            "Labor Actual": lab_act,
            "% Eficiencia Actual": r['% Eficiencia'],
            "Días Asist (Act)": r[c_fecha],
            "Mejor Labor Hist": best[c_labor],
            "% Eff Histórica": best['% Eff_Hist'],
            "Días Asist (Hist)": best[c_fecha]
        }
        results.append(row_data)
        
    df_res = pd.DataFrame(results)
    
    if df_res.empty:
        return []

    # Apply Advanced Filters if provided
    if filters:
        if filters.get('op_act') and filters.get('val_act'):
            df_res = apply_operator(df_res, "% Eficiencia Actual", filters['op_act'], float(filters['val_act']))
        
        if filters.get('op_hist') and filters.get('val_hist'):
            df_res = apply_operator(df_res, "% Eff Histórica", filters['op_hist'], float(filters['val_hist']))
            
        if filters.get('labor_actual_filter') and filters['labor_actual_filter'] != '(TODAS)':
             df_res = df_res[df_res["Labor Actual"] == filters['labor_actual_filter']]
             
        if filters.get('labor_hist_filter') and filters['labor_hist_filter'] != '(TODAS)':
             df_res = df_res[df_res["Mejor Labor Hist"] == filters['labor_hist_filter']]

    return df_res.to_dict(orient='records')


def get_distribution_classification(df, col_map):
    """
    Returns counts for AR, MR, BR.
    Computes classification from Rendimiento_Hora / Meta_Min (like dashboard_local3.py).
    Deduplicates by DNI — each operator counted once, using their avg rendimiento.
    """
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_meta_min = col_map.get('Meta_Min')
    c_dni = col_map.get('Dni')
    c_op = col_map.get('Operario')
    col_unique = c_dni if c_dni else c_op

    if df.empty or not c_rend_hr or not c_meta_min or not col_unique:
        # Fallback: try existing Clasificacion column
        c_clasif = col_map.get('Clasificacion')
        if not c_clasif or df.empty:
            return {"AR": 0, "MR": 0, "BR": 0}
        counts = df[c_clasif].value_counts().to_dict()
        normalized = {}
        for k, v in counts.items():
            key = str(k).strip().upper()
            if key in ['AR', 'MR', 'BR']:
                normalized[key] = normalized.get(key, 0) + v
        return {
            "AR": normalized.get("AR", 0),
            "MR": normalized.get("MR", 0),
            "BR": normalized.get("BR", 0)
        }

    # Compute cumplimiento per row
    df_calc = df.copy()
    df_calc['_meta_safe'] = df_calc[c_meta_min].replace(0, np.nan)
    df_calc['_cumplimiento'] = (df_calc[c_rend_hr] / df_calc['_meta_safe']) * 100

    # Average cumplimiento per unique operator (deduplicated by DNI)
    op_avg = df_calc.groupby(col_unique)['_cumplimiento'].mean().reset_index()

    # Classify: >= 100 → AR, >= 85 → MR, else → BR (same as dashboard_local3.py)
    conditions = [
        op_avg['_cumplimiento'] >= 100,
        op_avg['_cumplimiento'] >= 85,
        op_avg['_cumplimiento'] < 85
    ]
    op_avg['_clasif'] = np.select(conditions, ['AR', 'MR', 'BR'], default='BR')

    counts = op_avg['_clasif'].value_counts().to_dict()
    return {
        "AR": int(counts.get("AR", 0)),
        "MR": int(counts.get("MR", 0)),
        "BR": int(counts.get("BR", 0))
    }


def generate_excel_report(df_filtered, df_global, col_map, modo_cols, analysis_data):
    output = BytesIO()
    writer = pd.ExcelWriter(output, engine='xlsxwriter')
    workbook = writer.book
    
    fmt_header = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'bg_color': '#D7E4BC', 'border': 1})
    fmt_date = workbook.add_format({'bold': True, 'align': 'center', 'bg_color': '#FCE4D6', 'border': 1})
    fmt_num = workbook.add_format({'num_format': '0.00', 'border': 1})
    fmt_pct = workbook.add_format({'num_format': '0%', 'border': 1})
    
    c_fecha = col_map.get('Fecha')
    c_dni = col_map.get('Dni')
    c_op = col_map.get('Operario')
    c_hrs = col_map.get('Horas')
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_meta_min = col_map.get('Meta_Min')
    
    # Check essential columns availability
    if not (c_fecha and c_dni and c_op and c_rend_hr and c_meta_min):
        worksheet = workbook.add_worksheet("Error")
        worksheet.write(0, 0, "Faltan columnas requeridas en el archivo de datos.")
        writer.close()
        return output.getvalue()
    
    if df_filtered.empty:
        worksheet = workbook.add_worksheet("Sin Datos")
        worksheet.write(0, 0, "No hay datos para el rango y filtros seleccionados.")
        writer.close()
        return output.getvalue()

    df_calc = df_filtered.copy()
    
    # Safely calculate efficiency
    df_calc['% Eficiencia'] = (df_calc[c_rend_hr] / df_calc[c_meta_min])
    df_calc.replace([np.inf, -np.inf], 0, inplace=True)
    df_calc.fillna(0, inplace=True)
    
    pivot_hrs = pd.DataFrame()
    if c_hrs:
        pivot_hrs = df_calc.pivot_table(index=[c_dni, c_op], columns=c_fecha, values=c_hrs, aggfunc='sum').fillna(0)
    else:
        # Fallback if no hours column, create dummy or skip
        pass 

    pivot_eff = df_calc.pivot_table(index=[c_dni, c_op], columns=c_fecha, values='% Eficiencia', aggfunc='mean').fillna(0)
    pivot_real = df_calc.pivot_table(index=[c_dni, c_op], columns=c_fecha, values=c_rend_hr, aggfunc='mean').fillna(0)
    
    if pivot_eff.empty:
        worksheet = workbook.add_worksheet("Sin Datos")
        worksheet.write(0, 0, "No data for pivot.")
        writer.close()
        return output.getvalue()

    if not pivot_hrs.empty:
        pivot_hrs['Total Hrs'] = pivot_hrs.sum(axis=1)
    else:
        # Create dummy Total Hrs if column missing
        pivot_hrs = pd.DataFrame(index=pivot_eff.index)
        pivot_hrs['Total Hrs'] = 0

    pivot_eff['Total % Rend'] = df_calc.groupby([c_dni, c_op])['% Eficiencia'].mean()
    pivot_real['Promedio Real'] = df_calc.groupby([c_dni, c_op])[c_rend_hr].mean()
    
    high_perf_idx = pivot_eff[pivot_eff['Total % Rend'] >= 1.0].index
    low_perf_idx = pivot_eff[pivot_eff['Total % Rend'] < 1.0].index

    # Config columns
    if modo_cols == "classic": # "Horas + % Eficiencia (Clásico)"
        width = 2
        sub_headers = ["Hrs Lab", "% Rend"]
    elif modo_cols == "real_eff": # "Rend/Hr Real + % Eficiencia"
        width = 2
        sub_headers = ["Rend/Hr", "% Rend"]
    else: # Full
        width = 3
        sub_headers = ["Hrs Lab", "Rend/Hr", "% Rend"]

    def write_sheet(sheet_name, indices=None):
        worksheet = workbook.add_worksheet(sheet_name)
        
        # Filter by indices
        if indices is not None:
            # Need to intersect with available indices to avoid KeyErrors
            valid_indices = indices.intersection(pivot_eff.index)
            if len(valid_indices) == 0:
                worksheet.write(0, 0, "No hay operarios en esta categoría")
                return
            p_eff_s = pivot_eff.loc[valid_indices]
            p_real_s = pivot_real.loc[valid_indices]
            p_hrs_s = pivot_hrs.loc[valid_indices]
        else:
            p_eff_s = pivot_eff
            p_real_s = pivot_real
            p_hrs_s = pivot_hrs
        
        fechas = sorted([c for c in p_eff_s.columns if c not in ['Total % Rend', 'Promedio Real', 'Total Hrs']])
        
        worksheet.write(0, 0, "DNI", fmt_header)
        worksheet.write(0, 1, "NOMBRE", fmt_header)
        
        col = 2
        for f in fechas:
            date_str = f.strftime('%d-%b') if hasattr(f, 'strftime') else str(f)
            worksheet.merge_range(0, col, 0, col+width-1, date_str, fmt_date)
            col += width
        worksheet.merge_range(0, col, 0, col+width-1, "TOTAL", fmt_header)
        
        col = 2
        for _ in range(len(fechas)+1):
            for i, h in enumerate(sub_headers):
                worksheet.write(1, col+i, h, fmt_header)
            col += width
            
        row = 2
        for idx, r_eff in p_eff_s.iterrows():
            dni, nom = idx
            worksheet.write(row, 0, dni, fmt_header)
            worksheet.write(row, 1, nom, fmt_header)
            col = 2
            
            for f in fechas:
                # Handle missing dates in sparse matrix
                h_val = p_hrs_s.at[idx, f] if f in p_hrs_s.columns else 0
                e_val = r_eff[f]
                r_val = p_real_s.at[idx, f] if f in p_real_s.columns else 0
                
                # Check for NaN
                if pd.isna(h_val): h_val = 0
                if pd.isna(e_val): e_val = 0
                if pd.isna(r_val): r_val = 0

                is_present = (h_val > 0) or (e_val > 0) or (r_val > 0) # Loosened valid check
                
                if modo_cols == "classic":
                    worksheet.write(row, col, h_val if is_present else "", fmt_num)
                    worksheet.write(row, col+1, e_val if is_present else "", fmt_pct)
                elif modo_cols == "real_eff":
                    worksheet.write(row, col, r_val if is_present else "", fmt_num)
                    worksheet.write(row, col+1, e_val if is_present else "", fmt_pct)
                else:
                    worksheet.write(row, col, h_val if is_present else "", fmt_num)
                    worksheet.write(row, col+1, r_val if is_present else "", fmt_num)
                    worksheet.write(row, col+2, e_val if is_present else "", fmt_pct)
                col += width
            
            # Row Totals
            if modo_cols == "classic":
                worksheet.write(row, col, p_hrs_s.at[idx, 'Total Hrs'], fmt_num)
                worksheet.write(row, col+1, r_eff['Total % Rend'], fmt_pct)
            elif modo_cols == "real_eff":
                worksheet.write(row, col, p_real_s.at[idx, 'Promedio Real'], fmt_num)
                worksheet.write(row, col+1, r_eff['Total % Rend'], fmt_pct)
            else:
                worksheet.write(row, col, p_hrs_s.at[idx, 'Total Hrs'], fmt_num)
                worksheet.write(row, col+1, p_real_s.at[idx, 'Promedio Real'], fmt_num)
                worksheet.write(row, col+2, r_eff['Total % Rend'], fmt_pct)
            row += 1
        worksheet.set_column(0, 0, 12)
        worksheet.set_column(1, 1, 35)

    write_sheet("Hoja 1 - General")
    write_sheet("Hoja 2 - Bajo Rendimiento", low_perf_idx)
    write_sheet("Hoja 3 - Alto Rendimiento", high_perf_idx)
    
    # Analysis Sheet
    ws_analisis = workbook.add_worksheet("Hoja 4 - Análisis Peores")
    if analysis_data:
        df_analysis_final = pd.DataFrame(analysis_data)
        for i, col_name in enumerate(df_analysis_final.columns):
            ws_analisis.write(0, i, col_name, fmt_header)
        for r_idx, row_vals in enumerate(df_analysis_final.values):
            for c_idx, val in enumerate(row_vals):
                col_name = df_analysis_final.columns[c_idx]
                fmt = fmt_pct if "%" in col_name or "Eff" in col_name else None
                # Handle potential nan
                if pd.isna(val): val = ""
                ws_analisis.write(r_idx + 1, c_idx, val, fmt)
        ws_analisis.set_column(1, 1, 35)
        ws_analisis.set_column(2, 2, 20)
        ws_analisis.set_column(5, 5, 25)
    else:
        ws_analisis.write(0, 0, "No se generaron datos de análisis (filtros muy estrictos o sin datos base).")

    writer.close()
    return output.getvalue()


# ============================================================
# NUEVAS FUNCIONES ANALÍTICAS AVANZADAS
# ============================================================

def calcular_cumplimiento_lotes(df, col_map, start_date, end_date):
    """
    Calcula % cumplimiento por lote usando la fórmula:
    - Para cada día: (Rend Real/Hr promedio) / (Meta Mín/Hr) * 100
    - Promediado por todos los días del periodo
    
    Returns:
        DataFrame con columnas: lote, cumplimiento_pct, dias_trabajados, operarios_unicos
    """
    c_lote = col_map.get('Lote')
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_meta_min = col_map.get('Meta_Min')
    c_fecha = col_map.get('Fecha')
    c_dni = col_map.get('Dni')
    
    if not (c_lote and c_rend_hr and c_meta_min and c_fecha):
        return pd.DataFrame()
    
    # Filtrar por fechas
    df_filtered = df[
        (df[c_fecha] >= pd.to_datetime(start_date)) &
        (df[c_fecha] <= pd.to_datetime(end_date))
    ].copy()
    
    if df_filtered.empty:
        return pd.DataFrame()
    
    # Calcular % eficiencia por día y lote
    df_filtered['pct_dia'] = (df_filtered[c_rend_hr] / df_filtered[c_meta_min]) * 100
    df_filtered['pct_dia'] = df_filtered['pct_dia'].replace([np.inf, -np.inf], 0).fillna(0)
    
    # Agrupar por lote y fecha para obtener promedio diario
    daily_by_lote = df_filtered.groupby([c_lote, c_fecha]).agg({
        'pct_dia': 'mean',
        c_dni: 'nunique' if c_dni else 'count'
    }).reset_index()
    
    # Promediar por todos los días del periodo para cada lote
    result = daily_by_lote.groupby(c_lote).agg({
        'pct_dia': 'mean',  # Promedio de los promedios diarios
        c_fecha: 'nunique',
        c_dni: 'sum'
    }).reset_index()
    
    result.columns = ['lote', 'cumplimiento_pct', 'dias_trabajados', 'total_asistencias']
    
    # Limpiar valores
    result['cumplimiento_pct'] = result['cumplimiento_pct'].round(2)
    result['lote'] = result['lote'].astype(str)
    
    # Ordenar por cumplimiento descendente
    result = result.sort_values('cumplimiento_pct', ascending=False)
    
    return result


def correlacion_personas_produccion(df, col_map, start_date, end_date):
    """
    Calcula correlación entre personas únicas asistentes vs producción promedio
    Agrupa por LOTE para mostrar dispersión entre lotes (no por día)
    
    Returns:
        DataFrame con: lote, personas_unicas, produccion_promedio
    """
    c_fecha = col_map.get('Fecha')
    c_dni = col_map.get('Dni')
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_lote = col_map.get('Lote')
    
    if not (c_fecha and c_dni and c_rend_hr and c_lote):
        return pd.DataFrame()
    
    # Filtrar por fechas
    df_filtered = df[
        (df[c_fecha] >= pd.to_datetime(start_date)) &
        (df[c_fecha] <= pd.to_datetime(end_date))
    ].copy()
    
    if df_filtered.empty:
        return pd.DataFrame()
    
    # Limpiar lote y convertir a string
    df_filtered['lote_str'] = df_filtered[c_lote].astype(str)
    
    # Agrupar por LOTE: personas únicas y producción promedio
    lote_stats = df_filtered.groupby('lote_str').agg(
        personas_unicas=(c_dni, 'nunique'),
        produccion_promedio=(c_rend_hr, 'mean')
    ).reset_index()
    
    lote_stats.columns = ['lote', 'personas_unicas', 'produccion_promedio']
    lote_stats['produccion_promedio'] = lote_stats['produccion_promedio'].round(2)
    
    # Ordenar por personas_unicas
    lote_stats = lote_stats.sort_values('personas_unicas')
    
    return lote_stats


def analisis_pareto_lotes(df, col_map, start_date, end_date):
    """
    Análisis Pareto 80/20 para identificar lotes que representan
    el 80% de la producción total
    
    Returns:
        DataFrame con: lote, produccion, pct_total, cumsum_pct
    """
    c_lote = col_map.get('Lote')
    c_rend_dia = col_map.get('Rendimiento_Diario')
    c_fecha = col_map.get('Fecha')
    
    if not (c_lote and c_rend_dia and c_fecha):
        return pd.DataFrame()
    
    # Filtrar por fechas
    df_filtered = df[
        (df[c_fecha] >= pd.to_datetime(start_date)) &
        (df[c_fecha] <= pd.to_datetime(end_date))
    ].copy()
    
    if df_filtered.empty:
        return pd.DataFrame()
    
    # Sumar producción total por lote
    lote_produccion = df_filtered.groupby(c_lote)[c_rend_dia].sum().reset_index()
    lote_produccion.columns = ['lote', 'produccion']
    
    # Calcular porcentajes
    total_produccion = lote_produccion['produccion'].sum()
    lote_produccion['pct_total'] = (lote_produccion['produccion'] / total_produccion * 100).round(2)
    
    # Ordenar por producción descendente
    lote_produccion = lote_produccion.sort_values('produccion', ascending=False)
    
    # Calcular porcentaje acumulado
    lote_produccion['cumsum_pct'] = lote_produccion['pct_total'].cumsum().round(2)
    
    # Limpiar lote
    lote_produccion['lote'] = lote_produccion['lote'].astype(str)
    lote_produccion = lote_produccion.reset_index(drop=True)
    
    return lote_produccion


def evolucion_rendimiento(df, col_map, start_date, end_date):
    """
    Evolución de la clasificación AR/MR/BR como % diario.
    Calcula Clasificacion_Calc a partir de Rendimiento_Hora / Meta_Min,
    exactamente como pru.py y dashboard_local3.py.
    
    Returns:
        list of dicts: [{fecha, AR, MR, BR, total}, ...]
    """
    c_fecha = col_map.get('Fecha')
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_meta_min = col_map.get('Meta_Min')
    c_dni = col_map.get('Dni')
    c_op = col_map.get('Operario')
    
    if not (c_fecha and c_rend_hr and c_meta_min):
        return []
    
    col_unique = c_dni if c_dni else c_op
    
    df_filtered = df[
        (df[c_fecha] >= pd.to_datetime(start_date)) &
        (df[c_fecha] <= pd.to_datetime(end_date))
    ].copy()
    
    if df_filtered.empty:
        return []
    
    # Compute Cumplimiento and Clasificacion_Calc just like dashboard_local3.py
    df_filtered['_meta_safe'] = df_filtered[c_meta_min].replace(0, np.nan)
    df_filtered['Cumplimiento'] = (df_filtered[c_rend_hr] / df_filtered['_meta_safe']) * 100
    conditions = [
        df_filtered['Cumplimiento'] >= 100,
        df_filtered['Cumplimiento'] >= 85,
        df_filtered['Cumplimiento'] < 85
    ]
    df_filtered['Clasificacion_Calc'] = np.select(conditions, ['AR', 'MR', 'BR'], default='BR')
    
    # Count per day per classification
    df_ev = df_filtered.groupby([c_fecha, 'Clasificacion_Calc']).size().reset_index(name='Conteo')
    df_totals = df_filtered.groupby(c_fecha).size().reset_index(name='Total')
    df_ev = pd.merge(df_ev, df_totals, on=c_fecha)
    df_ev['Pct'] = (df_ev['Conteo'] / df_ev['Total']) * 100
    
    # Pivot to get AR/MR/BR columns per date
    pivot = df_ev.pivot_table(index=c_fecha, columns='Clasificacion_Calc', values='Pct', fill_value=0).reset_index()
    pivot = pivot.sort_values(c_fecha)
    
    # Also get totals per day for the operarios count
    totals_dict = dict(zip(df_totals[c_fecha], df_totals['Total']))
    
    result = []
    for _, row in pivot.iterrows():
        fecha = row[c_fecha]
        item = {
            'fecha': fecha.strftime('%Y-%m-%d') if hasattr(fecha, 'strftime') else str(fecha),
            'AR': round(float(row.get('AR', 0)), 1),
            'MR': round(float(row.get('MR', 0)), 1),
            'BR': round(float(row.get('BR', 0)), 1),
            'total': int(totals_dict.get(fecha, 0))
        }
        result.append(item)
    
    return result


def get_promedio_operarios_por_lote(df, col_map, start_date, end_date):
    """
    Calcula el rendimiento promedio por lote con operarios únicos (deduplicados por DNI).
    Para cada operario se calcula primero su promedio individual, luego se promedia por lote.
    Esto evita que un operario que aparece 10 días pese más que uno que aparece 2.
    
    Returns:
        DataFrame con: lote, rendimiento_promedio, operarios_unicos, jefe_campo
    """
    c_fecha = col_map.get('Fecha')
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_lote = col_map.get('Lote')
    c_dni = col_map.get('Dni')
    
    if not (c_fecha and c_rend_hr and c_lote and c_dni):
        return pd.DataFrame()
    
    # Filtrar por fechas
    df_filtered = df[
        (df[c_fecha] >= pd.to_datetime(start_date)) &
        (df[c_fecha] <= pd.to_datetime(end_date))
    ].copy()
    
    if df_filtered.empty:
        return pd.DataFrame()
    
    # Paso 1: Promedio de rendimiento por operario por lote (deduplicación)
    op_avg = df_filtered.groupby([c_lote, c_dni]).agg({
        c_rend_hr: 'mean'
    }).reset_index()
    
    # Paso 2: Promedio de los promedios por lote + conteo de operarios únicos
    lote_avg = op_avg.groupby(c_lote).agg(
        rendimiento_promedio=(c_rend_hr, 'mean'),
        operarios_unicos=(c_dni, 'nunique')
    ).reset_index()
    
    lote_avg.columns = ['lote', 'rendimiento_promedio', 'operarios_unicos']
    lote_avg['rendimiento_promedio'] = lote_avg['rendimiento_promedio'].round(2)
    lote_avg['lote'] = lote_avg['lote'].astype(str)
    lote_avg['jefe_campo'] = lote_avg['lote'].apply(lambda x: LOTE_A_JEFE.get(x, 'SIN MAPEO'))
    
    lote_avg = lote_avg.sort_values('rendimiento_promedio', ascending=False)
    
    return lote_avg


def get_tabla_por_lote(df, col_map, start_date, end_date, lote=None):
    """
    Obtiene datos detallados por lote para tabla clickeable
    Si lote es None, retorna resumen de todos los lotes
    Si lote es específico, retorna desglose por fecha/operario
    
    Returns:
        DataFrame con detalles según el nivel solicitado
    """
    c_lote = col_map.get('Lote')
    c_fecha = col_map.get('Fecha')
    c_dni = col_map.get('Dni')
    c_op = col_map.get('Operario')
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_meta_min = col_map.get('Meta_Min')
    c_hrs = col_map.get('Horas')
    
    if not c_lote:
        return pd.DataFrame()
    
    # Filtrar por fechas
    df_filtered = df[
        (df[c_fecha] >= pd.to_datetime(start_date)) &
        (df[c_fecha] <= pd.to_datetime(end_date))
    ].copy()
    
    if df_filtered.empty:
        return pd.DataFrame()
    
    # Si se especifica un lote, filtrar
    if lote:
        df_filtered = df_filtered[df_filtered[c_lote].astype(str) == str(lote)]
        
        if df_filtered.empty:
            return pd.DataFrame()
        
        # Desglose detallado por fecha y operario
        result = df_filtered.groupby([c_fecha, c_dni, c_op]).agg({
            c_rend_hr: 'mean',
            c_meta_min: 'mean',
            c_hrs: 'sum' if c_hrs else 'count'
        }).reset_index()
        
        result['pct_cumplimiento'] = (result[c_rend_hr] / result[c_meta_min] * 100).round(2)
        result.columns = ['fecha', 'dni', 'operario', 'rend_hr', 'meta_min', 'horas', 'pct_cumplimiento']
        
    else:
        # Resumen por lote
        df_filtered['pct'] = (df_filtered[c_rend_hr] / df_filtered[c_meta_min] * 100)
        
        result = df_filtered.groupby(c_lote).agg({
            c_dni: 'nunique',
            c_rend_hr: 'mean',
            c_meta_min: 'mean',
            'pct': 'mean',
            c_fecha: 'nunique'
        }).reset_index()
        
        result.columns = ['lote', 'operarios', 'rend_hr_prom', 'meta_min', 'pct_cumplimiento', 'dias']
        result['pct_cumplimiento'] = result['pct_cumplimiento'].round(2)
        result['rend_hr_prom'] = result['rend_hr_prom'].round(2)
    
    return result


def get_tabla_por_tipo_rendimiento(df, col_map, start_date, end_date, tipo=None):
    """
    Obtiene datos por tipo de rendimiento (AR/MR/BR)
    Si tipo es None, retorna resumen de todos
    Si tipo es específico, retorna desglose por operario
    
    Returns:
        DataFrame con detalles por tipo de rendimiento
    """
    c_clasif = col_map.get('Clasificacion')
    c_fecha = col_map.get('Fecha')
    c_dni = col_map.get('Dni')
    c_op = col_map.get('Operario')
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_meta_min = col_map.get('Meta_Min')
    c_hrs = col_map.get('Horas')
    
    if not c_clasif:
        return pd.DataFrame()
    
    # Filtrar por fechas
    df_filtered = df[
        (df[c_fecha] >= pd.to_datetime(start_date)) &
        (df[c_fecha] <= pd.to_datetime(end_date))
    ].copy()
    
    if df_filtered.empty:
        return pd.DataFrame()
    
    # Si se especifica un tipo, filtrar
    if tipo:
        df_filtered = df_filtered[df_filtered[c_clasif].astype(str).str.upper() == tipo.upper()]
        
        if df_filtered.empty:
            return pd.DataFrame()
        
        # Desglose por operario
        result = df_filtered.groupby([c_dni, c_op]).agg({
            c_rend_hr: 'mean',
            c_meta_min: 'mean',
            c_hrs: 'sum' if c_hrs else 'count',
            c_fecha: 'nunique'
        }).reset_index()
        
        result['pct_eficiencia'] = (result[c_rend_hr] / result[c_meta_min] * 100).round(2)
        result.columns = ['dni', 'operario', 'rend_hr_prom', 'meta_min', 'horas_prom', 'dias', 'pct_eficiencia']
        
    else:
        # Resumen por tipo — COLUMNAS QUE EL FRONTEND ESPERA: operarios, pct_total
        total_operarios_global = df_filtered[c_dni].nunique() if c_dni else len(df_filtered)
        
        result = df_filtered.groupby(c_clasif).agg(
            operarios=(c_dni, 'nunique'),
            rend_hr_prom=(c_rend_hr, 'mean')
        ).reset_index()
        result.columns = ['clasificacion', 'operarios', 'rend_hr_prom']
        
        result['pct_total'] = (result['operarios'] / result['operarios'].sum() * 100).round(2)
        result['rend_hr_prom'] = result['rend_hr_prom'].round(2)
    
    return result


# ============================================================
# ZPROP ANALYSIS FUNCTIONS
# ============================================================

def limpiar_lote_pro(val):
    """Normaliza el lote a formato de 3 dígitos (ej: 7 -> 007, 12.0 -> 012)"""
    try:
        s = str(val).split('.')[0].strip()
        return s.zfill(3) if s.isdigit() else s
    except:
        return str(val)


def limpiar_texto_labor(texto):
    """Elimina números, guiones y símbolos, dejando solo letras y espacios limpios"""
    if pd.isna(texto):
        return ""
    # Reemplaza todo lo que NO sea letra (a-z, ñ, acentos) por espacio
    texto_limpio = re.sub(r'[^a-zA-ZÁÉÍÓÚáéíóúÑñ\s]', ' ', str(texto).upper())
    # Quita espacios dobles y devuelve
    return ' '.join(texto_limpio.split())


def obtener_talentos_desaprovechados(df_global, df_filtrado, col_map, labor_estrella, min_eff_estrella, df_zprop):
    """
    Encuentra operarios con ALTA eficiencia histórica en labor_estrella
    que HOY (según zprop) están trabajando en otra labor diferente.
    
    Args:
        df_global: DataFrame completo histórico
        df_filtrado: DataFrame del período seleccionado
        col_map: Mapeo de columnas
        labor_estrella: Labor objetivo donde son estrellas
        min_eff_estrella: Eficiencia mínima para ser considerado estrella (ej: 1.0 = 100%)
        df_zprop: DataFrame de asistencia (zprop) con DNI, Labor, Lote, Asistente
    
    Returns:
        DataFrame con estrellas desaprovechadas
    """
    c_dni = col_map.get('Dni')
    c_op = col_map.get('Operario')
    c_fecha = col_map['Fecha']
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_meta_min = col_map.get('Meta_Min')
    c_labor = col_map.get('Labor')
    
    if not all([c_dni, c_rend_hr, c_meta_min, c_labor]):
        return pd.DataFrame()
    
    # 1. Identificar Estrellas Históricas en labor_estrella
    df_star = df_global[df_global[c_labor] == labor_estrella].copy()
    if df_star.empty:
        return pd.DataFrame()
    
    df_star['pct_eff'] = (df_star[c_rend_hr] / df_star[c_meta_min]).replace([np.inf, -np.inf], 0).fillna(0)
    
    stats_star = df_star.groupby([c_dni, c_op]).agg({
        'pct_eff': 'mean',
        c_fecha: 'nunique'
    }).reset_index()
    
    estrellas = stats_star[stats_star['pct_eff'] >= min_eff_estrella].copy()
    
    if estrellas.empty or df_zprop is None or df_zprop.empty:
        return pd.DataFrame()
    
    # 2. Preparar Zprop (normalizar columnas)
    df_z = df_zprop.copy()
    df_z.columns = [c.upper().strip() for c in df_z.columns]
    
    c_dni_z = next((c for c in df_z.columns if 'DNI' in c), None)
    c_labor_z = next((c for c in df_z.columns if 'LABOR' in c), None)
    c_lote_z = next((c for c in df_z.columns if 'LOTE' in c), None)
    c_asist_z = next((c for c in df_z.columns if 'ASISTENTE' in c), None)
    
    if not (c_dni_z and c_labor_z):
        return pd.DataFrame()
    
    # Normalizar DNI
    estrellas['DNI_STR'] = estrellas[c_dni].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
    df_z['DNI_STR'] = df_z[c_dni_z].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
    
    # 3. Merge con Zprop
    cols_to_merge = ['DNI_STR']
    if c_dni_z: cols_to_merge.append(c_dni_z)
    if c_labor_z: cols_to_merge.append(c_labor_z)
    if c_lote_z: cols_to_merge.append(c_lote_z)
    if c_asist_z: cols_to_merge.append(c_asist_z)
    
    merged = pd.merge(
        estrellas,
        df_z[list(set(cols_to_merge))],
        on='DNI_STR',
        how='inner'
    )
    
    if merged.empty:
        return pd.DataFrame()
    
    # 4. Filtrado Difuso - verificar si labor HOY es DIFERENTE de labor estrella
    def get_keywords(text):
        """Extrae palabras clave de 3+ letras"""
        return set(re.findall(r'[a-zA-ZÁÉÍÓÚáéíóúÑñ]{3,}', str(text).upper()))
    
    star_keywords = get_keywords(labor_estrella)
    
    def is_different_labor(labor_hoy):
        hoy_keywords = get_keywords(labor_hoy)
        # Si NO hay overlap de keywords -> es labor diferente
        return len(star_keywords.intersection(hoy_keywords)) == 0
    
    # Filtrar solo los que están en labor DIFERENTE
    desaprovechados = merged[merged[c_labor_z].apply(is_different_labor)].copy()
    
    if desaprovechados.empty:
        return pd.DataFrame()
    
    # 5. Calcular eficiencia ACTUAL en período filtrado
    results = []
    for _, r in desaprovechados.iterrows():
        labor_hoy_raw = r.get(c_labor_z, '')
        labor_hoy_limpia = limpiar_texto_labor(labor_hoy_raw)
        dni_val = r[c_dni]
        lote_hoy = limpiar_lote_pro(r.get(c_lote_z, '')) if c_lote_z in r else ''
        jefe = LOTE_A_JEFE.get(lote_hoy, 'SIN MAPEO')
        asistente = r.get(c_asist_z, '') if c_asist_z in r else ''
        
        # Buscar en df_filtrado (período seleccionado)
        hist_filtrado = df_filtrado[df_filtrado[c_dni] == dni_val].copy()
        
        eff_actual = 0.0
        dias_actual = 0
        
        if not hist_filtrado.empty:
            hist_filtrado['LABOR_LIMPIA'] = hist_filtrado[c_labor].apply(limpiar_texto_labor)
            coincidencias = hist_filtrado[hist_filtrado['LABOR_LIMPIA'] == labor_hoy_limpia]
            
            if not coincidencias.empty:
                eff_s = (coincidencias[c_rend_hr] / coincidencias[c_meta_min]).replace([np.inf, -np.inf], 0).fillna(0)
                eff_actual = eff_s.mean()
                dias_actual = coincidencias[c_fecha].nunique()
        
        results.append({
            'DNI': dni_val,
            'Operario': r[c_op],
            'Labor Actual': labor_hoy_raw,
            'Labor Actual (Limpia)': labor_hoy_limpia,
            'Lote HOY': lote_hoy,
            'Jefe de Campo': jefe,
            'Asistente': asistente,
            '% Eficiencia Actual': eff_actual,
            'Días Asist (Act)': dias_actual,
            'Labor Objetivo': labor_estrella,
            '% Eff Objetivo': r['pct_eff'],
            'Días Asist (Obj)': r[c_fecha]
        })
    
    return pd.DataFrame(results)


# ============================================================
# VALIDADOR RETIROS — Ported from validador1d.py
# ============================================================

def _normalizar_fecha_robusta(series):
    """Intenta múltiples formatos para parsear fechas de manera robusta."""
    fechas = pd.to_datetime(series, dayfirst=True, errors='coerce')
    return fechas.dt.normalize()


def _extraer_fecha_nombre_archivo(nombre_archivo):
    """Extrae fecha del nombre del archivo (formatos: 6 dígitos ddmmyy, 4 dígitos ddmm)."""
    patron_6 = re.search(r'(\d{6})', nombre_archivo)
    if patron_6:
        try:
            return datetime.strptime(patron_6.group(1), '%d%m%y')
        except:
            pass
    patron_4 = re.search(r'(\d{4})', nombre_archivo)
    if patron_4:
        try:
            dia = int(patron_4.group(1)[:2])
            mes = int(patron_4.group(1)[2:4])
            return datetime(datetime.now().year, mes, dia)
        except:
            pass
    return None


def _encontrar_columna_robusta(df, opciones_prioridad, fallback_keyword=None):
    """Busca columnas de manera flexible por nombre exacto o parcial."""
    cols_upper = {str(c).upper().strip(): c for c in df.columns}
    for op in opciones_prioridad:
        op_upper = op.upper()
        if op_upper in cols_upper:
            return cols_upper[op_upper]
    if fallback_keyword:
        key_upper = fallback_keyword.upper()
        for c_up, c_orig in cols_upper.items():
            if key_upper in c_up:
                return c_orig
    return None


def parsear_lista_retiro(file_bytes, filename):
    """
    Parsea un archivo de lista de retiro (.xlsx) con blindaje robusto de fechas.
    Busca la hoja 'LISTA' y extrae DNIs con columnas estandarizadas.
    """
    try:
        xl = pd.ExcelFile(BytesIO(file_bytes))
        if 'LISTA' in xl.sheet_names:
            df = pd.read_excel(xl, sheet_name='LISTA', header=1)
        else:
            df = pd.read_excel(xl, sheet_name=0, header=1)
        
        df = df.dropna(how='all', axis=1)
        
        col_dni = _encontrar_columna_robusta(df, ['DNI', 'DOCUMENTO'], 'DNI')
        if not col_dni:
            return pd.DataFrame()
        
        df = df.dropna(subset=[col_dni])
        df[col_dni] = df[col_dni].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
        
        # Fecha: intentar extraer del nombre del archivo primero
        fecha = _extraer_fecha_nombre_archivo(filename)
        if not fecha:
            col_fecha = _encontrar_columna_robusta(df, ['FECHA', 'FECHA LISTA'], 'FECHA')
            if col_fecha:
                fechas_parsed = _normalizar_fecha_robusta(df[col_fecha])
                fecha = fechas_parsed.dropna().iloc[0] if not fechas_parsed.dropna().empty else None
        if not fecha:
            fecha = datetime.now()
        
        df['Fecha_Lista_Origen'] = pd.to_datetime(fecha).normalize()
        
        col_labor = _encontrar_columna_robusta(df, ['LABOR ACTUAL'], 'LABOR')
        col_nombre = _encontrar_columna_robusta(df, ['NOMBRE OPERARIO', 'OPERARIO', 'APELLIDOS Y NOMBRES'], 'NOMBRE')
        col_lote = _encontrar_columna_robusta(df, ['LOTE', 'LOTE HOY'], 'LOTE')
        col_jefe = _encontrar_columna_robusta(df, ['JEFE', 'JEFE DE CULTIVO'], 'JEFE')
        col_asistente = _encontrar_columna_robusta(df, ['ASISTENTE HOY', 'ASISTENTE'], 'ASISTENTE')
        
        rename_dict = {}
        if col_dni: rename_dict[col_dni] = 'DNI'
        if col_labor: rename_dict[col_labor] = 'Labor'
        if col_lote: rename_dict[col_lote] = 'Lote'
        if col_jefe: rename_dict[col_jefe] = 'Jefe'
        if col_nombre: rename_dict[col_nombre] = 'Nombre'
        if col_asistente: rename_dict[col_asistente] = 'Asistente_Lista'
        
        df = df.rename(columns=rename_dict)
        
        if 'Lote' in df.columns:
            df['Lote'] = df['Lote'].apply(limpiar_lote_pro)
        if 'Labor' in df.columns:
            df['Labor_Limpia'] = df['Labor'].apply(limpiar_texto_labor)
        if 'Asistente_Lista' not in df.columns:
            df['Asistente_Lista'] = '-'
        else:
            df['Asistente_Lista'] = df['Asistente_Lista'].fillna('-').astype(str).str.strip()
        
        return df
    except Exception as e:
        print(f"Error parsing lista {filename}: {e}")
        return pd.DataFrame()


def procesar_lista_vs_dia_siguiente(df_lista, df_maestra, col_map_maestra):
    """Compara DNIs de lista de retiro contra asistencia del día siguiente."""
    fecha_origen = df_lista['Fecha_Lista_Origen'].iloc[0]
    fecha_analisis = fecha_origen + timedelta(days=1)
    
    c_fecha_m = col_map_maestra['Fecha']
    c_dni_m = col_map_maestra.get('Dni')
    c_labor_m = col_map_maestra.get('Labor')
    c_lote_m = col_map_maestra.get('Lote')
    c_asist_m = col_map_maestra.get('Asistente')
    
    df_maestra_dia = df_maestra[df_maestra[c_fecha_m] == fecha_analisis].copy()
    
    # Add Labor_Limpia to maestra if not present
    if c_labor_m and 'Labor_Limpia' not in df_maestra_dia.columns:
        df_maestra_dia['Labor_Limpia'] = df_maestra_dia[c_labor_m].apply(limpiar_texto_labor)
    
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
    
    if c_dni_m:
        df_resultado = pd.merge(
            df_base, df_maestra_dia,
            left_on='DNI', right_on=c_dni_m,
            how='left', suffixes=('', '_Maestra')
        )
    else:
        df_resultado = df_base.copy()
    
    df_resultado['RES_Fecha'] = fecha_analisis
    
    if c_labor_m and c_labor_m in df_resultado.columns:
        df_resultado['RES_Labor'] = df_resultado[c_labor_m].fillna('-')
    else:
        df_resultado['RES_Labor'] = '-'
    
    if 'Labor_Limpia' in df_resultado.columns:
        df_resultado['RES_Labor_Limpia'] = df_resultado['Labor_Limpia'].fillna('')
    else:
        df_resultado['RES_Labor_Limpia'] = ''
    
    if c_lote_m and c_lote_m in df_resultado.columns:
        df_resultado['RES_Lote'] = df_resultado[c_lote_m].fillna('-')
    else:
        df_resultado['RES_Lote'] = '-'
    
    if c_asist_m and c_asist_m in df_resultado.columns:
        df_resultado['RES_Asistente'] = df_resultado[c_asist_m].fillna('-')
    else:
        df_resultado['RES_Asistente'] = '-'
    
    df_resultado['RES_Jefe'] = df_resultado['RES_Lote'].apply(
        lambda x: LOTE_A_JEFE.get(str(x), '-') if x != '-' else '-'
    )
    
    asistio = (c_dni_m and c_dni_m in df_resultado.columns and df_resultado[c_dni_m].notna())
    df_resultado['Asistio_Dia_Siguiente'] = np.where(asistio, 1, 0)
    
    has_org_labor = 'ORG_Labor_Limpia' in df_resultado.columns
    df_resultado['Misma_Labor_Flag'] = np.where(
        (df_resultado['Asistio_Dia_Siguiente'] == 1) &
        (df_resultado['ORG_Labor_Limpia'] == df_resultado['RES_Labor_Limpia']) if has_org_labor else False,
        True, False
    )
    
    df_resultado['Retiro_Proyectado'] = 1
    
    has_org_lote = 'ORG_Lote' in df_resultado.columns
    df_resultado['Retiro_No_Ejec_Mismo_Lote'] = np.where(
        (df_resultado['Misma_Labor_Flag'] == True) &
        (df_resultado['ORG_Lote'].astype(str) == df_resultado['RES_Lote'].astype(str)) if has_org_lote else False,
        1, 0
    )
    df_resultado['Retiro_No_Ejec_Diferente_Lote'] = np.where(
        (df_resultado['Misma_Labor_Flag'] == True) &
        (df_resultado['ORG_Lote'].astype(str) != df_resultado['RES_Lote'].astype(str)) if has_org_lote else False,
        1, 0
    )
    
    cols_finales = [
        'ORG_Fecha', 'ORG_Nombre', 'DNI',
        'ORG_Labor', 'ORG_Asistente_Lista', 'ORG_Jefe', 'ORG_Lote',
        'RES_Fecha', 'RES_Labor', 'RES_Jefe', 'RES_Asistente', 'RES_Lote',
        'Retiro_Proyectado', 'Retiro_No_Ejec_Mismo_Lote', 'Retiro_No_Ejec_Diferente_Lote'
    ]
    cols_reales = [c for c in cols_finales if c in df_resultado.columns]
    return df_resultado[cols_reales]


def generar_tabla_resumen_validador(df_input, columna_agrupacion):
    """Genera tabla resumen agrupada por la columna dada (jefe, lote, etc)."""
    if columna_agrupacion not in df_input.columns:
        return pd.DataFrame()
    
    df_input = df_input.copy()
    df_input[columna_agrupacion] = df_input[columna_agrupacion].fillna('NO ASIGNADO')
    
    df_res = df_input.groupby(columna_agrupacion).agg({
        'Retiro_Proyectado': 'sum',
        'Retiro_No_Ejec_Mismo_Lote': 'sum',
        'Retiro_No_Ejec_Diferente_Lote': 'sum'
    }).reset_index()
    
    proj = df_res['Retiro_Proyectado']
    mismo = df_res['Retiro_No_Ejec_Mismo_Lote']
    dif = df_res['Retiro_No_Ejec_Diferente_Lote']
    
    df_res['pct_cump_jefe'] = np.where(proj > 0, ((proj - mismo) / proj * 100).round(1), 0)
    df_res['pct_cump_talento'] = np.where(proj > 0, ((proj - mismo - dif) / proj * 100).round(1), 0)
    
    total = pd.DataFrame({
        columna_agrupacion: ['TOTAL GENERAL'],
        'Retiro_Proyectado': [int(proj.sum())],
        'Retiro_No_Ejec_Mismo_Lote': [int(mismo.sum())],
        'Retiro_No_Ejec_Diferente_Lote': [int(dif.sum())],
    })
    t_proj = total['Retiro_Proyectado'].iloc[0]
    t_mismo = total['Retiro_No_Ejec_Mismo_Lote'].iloc[0]
    t_dif = total['Retiro_No_Ejec_Diferente_Lote'].iloc[0]
    total['pct_cump_jefe'] = round((t_proj - t_mismo) / t_proj * 100, 1) if t_proj > 0 else 0
    total['pct_cump_talento'] = round((t_proj - t_mismo - t_dif) / t_proj * 100, 1) if t_proj > 0 else 0
    
    return pd.concat([df_res, total], ignore_index=True)


def generar_resumen_ejecutivo_validador(df_input):
    """Genera resumen ejecutivo dinámico."""
    cols_group = ['ORG_Fecha', 'ORG_Labor', 'ORG_Asistente_Lista', 'ORG_Jefe', 'ORG_Lote']
    cols_validas = [c for c in cols_group if c in df_input.columns]
    
    if not cols_validas:
        return pd.DataFrame()
    
    df_res = df_input.groupby(cols_validas).agg({
        'Retiro_Proyectado': 'sum',
        'Retiro_No_Ejec_Mismo_Lote': 'sum',
        'Retiro_No_Ejec_Diferente_Lote': 'sum'
    }).reset_index()
    
    if 'ORG_Fecha' in df_res.columns:
        df_res = df_res.sort_values('ORG_Fecha', ascending=False)
        df_res['ORG_Fecha'] = df_res['ORG_Fecha'].apply(
            lambda x: x.strftime('%d/%m/%Y') if pd.notnull(x) and hasattr(x, 'strftime') else str(x)
        )
    
    proj = df_res['Retiro_Proyectado']
    mismo = df_res['Retiro_No_Ejec_Mismo_Lote']
    dif = df_res['Retiro_No_Ejec_Diferente_Lote']
    
    df_res['pct_cump_jefe'] = np.where(proj > 0, ((proj - mismo) / proj * 100).round(1), 0)
    df_res['pct_cump_talento'] = np.where(proj > 0, ((proj - mismo - dif) / proj * 100).round(1), 0)
    
    return df_res


def obtener_reincidentes_con_zprop(df_detallado, df_zprop):
    """
    Obtiene DNIs únicos que reincidieron, los deduplica y cruza con Zprop.
    """
    if df_detallado.empty:
        return pd.DataFrame()
    
    reincidentes = df_detallado[
        (df_detallado.get('Retiro_No_Ejec_Mismo_Lote', pd.Series(dtype=int)) == 1) |
        (df_detallado.get('Retiro_No_Ejec_Diferente_Lote', pd.Series(dtype=int)) == 1)
    ].copy()
    
    if reincidentes.empty:
        return pd.DataFrame()
    
    cols_keep = [c for c in ['DNI', 'ORG_Nombre'] if c in reincidentes.columns]
    reincidentes_unicos = reincidentes.drop_duplicates(subset=['DNI'])[cols_keep].copy()
    
    conteo = reincidentes.groupby('DNI').agg(
        veces_reincidio=('Retiro_Proyectado', 'sum')
    ).reset_index()
    reincidentes_unicos = pd.merge(reincidentes_unicos, conteo, on='DNI', how='left')
    
    if df_zprop is not None and not df_zprop.empty:
        df_z = df_zprop.copy()
        df_z.columns = [c.upper().strip() for c in df_z.columns]
        c_dni_z = next((c for c in df_z.columns if 'DNI' in c), None)
        c_labor_z = next((c for c in df_z.columns if 'LABOR' in c), None)
        c_lote_z = next((c for c in df_z.columns if 'LOTE' in c), None)
        c_asist_z = next((c for c in df_z.columns if 'ASISTENTE' in c), None)
        
        if c_dni_z:
            df_z['DNI_STR'] = df_z[c_dni_z].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
            reincidentes_unicos['DNI'] = reincidentes_unicos['DNI'].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
            
            cols_z = ['DNI_STR']
            if c_labor_z: cols_z.append(c_labor_z)
            if c_lote_z: cols_z.append(c_lote_z)
            if c_asist_z: cols_z.append(c_asist_z)
            
            df_z_sub = df_z.drop_duplicates(subset=['DNI_STR'])[cols_z]
            reincidentes_unicos = pd.merge(reincidentes_unicos, df_z_sub, left_on='DNI', right_on='DNI_STR', how='left')
            
            rename = {}
            if c_labor_z and c_labor_z in reincidentes_unicos.columns: rename[c_labor_z] = 'Labor_Actual_Zprop'
            if c_lote_z and c_lote_z in reincidentes_unicos.columns:
                reincidentes_unicos[c_lote_z] = reincidentes_unicos[c_lote_z].apply(limpiar_lote_pro)
                rename[c_lote_z] = 'Lote_Actual_Zprop'
            if c_asist_z and c_asist_z in reincidentes_unicos.columns: rename[c_asist_z] = 'Asistente_Zprop'
            reincidentes_unicos.rename(columns=rename, inplace=True)
            
            if 'Lote_Actual_Zprop' in reincidentes_unicos.columns:
                reincidentes_unicos['Jefe_Campo_Zprop'] = reincidentes_unicos['Lote_Actual_Zprop'].apply(
                    lambda x: LOTE_A_JEFE.get(str(x), 'SIN MAPEO') if pd.notna(x) else ''
                )
            if 'DNI_STR' in reincidentes_unicos.columns:
                reincidentes_unicos.drop(columns=['DNI_STR'], inplace=True, errors='ignore')
    
    return reincidentes_unicos.fillna('')


def generar_excel_validador(df_detallado, resumen_jefes, resumen_ejecutivo, reincidentes):
    """Genera Excel de auditoría completo con múltiples hojas."""
    output = BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        wb = writer.book
        fmt_header = wb.add_format({'bold': True, 'border': 1, 'bg_color': '#EFEFEF'})
        fmt_rosa = wb.add_format({'bg_color': '#F4CCCC', 'bold': True, 'border': 1})
        fmt_verde = wb.add_format({'bg_color': '#D9EAD3', 'bold': True, 'border': 1})
        
        if not df_detallado.empty:
            df_detallado.to_excel(writer, sheet_name='Detalle', index=False)
            ws = writer.sheets['Detalle']
            for cn, val in enumerate(df_detallado.columns.values):
                v = str(val)
                ws.write(0, cn, val, fmt_rosa if v.startswith('ORG_') else fmt_verde if v.startswith('RES_') else fmt_header)
            ws.set_column(0, len(df_detallado.columns), 18)
        
        if not resumen_jefes.empty:
            resumen_jefes.to_excel(writer, sheet_name='Resumen_Jefes', index=False)
        
        if not resumen_ejecutivo.empty:
            resumen_ejecutivo.to_excel(writer, sheet_name='Resumen_Ejecutivo', index=False)
        
        if not reincidentes.empty:
            reincidentes.to_excel(writer, sheet_name='Reincidentes_Zprop', index=False)
    
    return output.getvalue()


