"""
Dashboard Agrícola — FastAPI Backend (Turso Edition)
Basado en dash/main.py, adaptado para usar turso_manager.
"""
from fastapi import FastAPI, Query, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
import os
import pandas as pd
from turso_manager import turso_data_manager
from services import get_worst_performers_analysis, generate_excel_report
import uvicorn
import io
from io import BytesIO

app = FastAPI(title="AgriDashboard API — Turso Edition")

# Enable CORS (para frontend React en otro puerto)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Turso Data Manager — Conexión a libSQL cloud
data_manager = turso_data_manager

# Pre-cargar datos al inicio
@app.on_event("startup")
async def startup_event():
    print("\n" + "=" * 60)
    print("  DASHBOARD AGRICOLA -- TURSO EDITION")
    print("=" * 60)
    try:
        data_manager.load_data()
        print("[OK] Datos cargados desde Turso")
    except Exception as e:
        print(f"[ERROR] Error cargando datos: {e}")
    
    # IP local
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except:
        local_ip = "TU_IP_LOCAL"
    
    print(f"\n  Dashboard: http://localhost:8080")
    print(f"  Red Local: http://{local_ip}:8080")
    print(f"\n" + "=" * 60 + "\n")

# Static files — serve frontend assets
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
STATIC_DIR = os.path.join(FRONTEND_DIR, "static")
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
elif os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

# Serve index.html at root
@app.get("/")
def serve_index():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return JSONResponse({"error": "index.html not found"}, status_code=404)

# ============================================================
# API ENDPOINTS
# ============================================================

@app.get("/api/init")
def initialize_data():
    """Endpoint de inicialización"""
    return {"status": "ok", "loaded": data_manager.data_loaded, "source": "turso"}


@app.get("/api/health")
def health_check():
    """Health check incluyendo conexión Turso"""
    result = data_manager.test_connection()
    return result


def get_filtered_df(fecha_start: str = None, fecha_end: str = None, labor: str = None):
    """Obtiene DataFrame filtrado"""
    df, col_map = data_manager.get_data()
    if df.empty:
        return pd.DataFrame(), col_map

    df_f = df.copy()
    c_fecha = col_map.get('Fecha')
    c_labor = col_map.get('Labor')

    if c_fecha and fecha_start and fecha_end:
        if df_f[c_fecha].dtype == 'object':
            df_f[c_fecha] = pd.to_datetime(df_f[c_fecha])
        df_f = df_f[
            (df_f[c_fecha] >= pd.to_datetime(fecha_start))
            & (df_f[c_fecha] <= pd.to_datetime(fecha_end))
        ]

    if c_labor and labor and labor != '(TODAS)':
        df_f = df_f[df_f[c_labor] == labor]

    return df_f, col_map


@app.get("/api/filters")
def get_filters():
    """Obtiene fechas min/max y labores para los filtros del sidebar"""
    try:
        df, col_map = data_manager.get_data()
        if df.empty:
            return {"dates": [], "labors": []}

        c_fecha = col_map.get('Fecha')
        c_labor = col_map.get('Labor')

        min_dt = pd.to_datetime(df[c_fecha].min())
        max_dt = pd.to_datetime(df[c_fecha].max())

        min_date = min_dt.strftime('%Y-%m-%d')
        max_date = max_dt.strftime('%Y-%m-%d')

        labors = (
            ['(TODAS)'] + sorted(df[c_labor].dropna().unique().tolist())
            if c_labor
            else []
        )

        return {"min_date": min_date, "max_date": max_date, "labors": labors}
    except Exception as e:
        print(f"ERROR in /api/filters: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/kpi")
def get_kpis(start_date: str, end_date: str, labor: str = '(TODAS)'):
    """KPIs principales: rendimiento, productividad, operarios"""
    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    if df_f.empty:
        return {"rendimiento": 0, "productividad": 0, "operarios": 0}

    c_rend_dia = col_map.get('Rendimiento_Diario')
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_dni = col_map.get('Dni')
    c_op = col_map.get('Operario')

    rend_prom = df_f[c_rend_dia].mean() if c_rend_dia else 0
    prod_hr = df_f[c_rend_hr].mean() if c_rend_hr else 0
    col_unique = c_dni if c_dni else c_op
    total_ops = df_f[col_unique].nunique() if col_unique else 0

    return {
        "rendimiento": round(float(rend_prom), 2) if not pd.isna(rend_prom) else 0,
        "productividad": round(float(prod_hr), 2) if not pd.isna(prod_hr) else 0,
        "operarios": int(total_ops),
    }


@app.get("/api/trend")
def get_trend(
    start_date: str,
    end_date: str,
    labor: str = '(TODAS)',
    type: str = 'metas',
):
    """Datos de tendencia temporal para gráfico principal"""
    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    if df_f.empty:
        return []

    c_fecha = col_map.get('Fecha')
    c_rend_hr = col_map.get('Rendimiento_Hora')
    c_meta_max = col_map.get('Meta_Max')
    c_meta_min = col_map.get('Meta_Min')
    c_dni = col_map.get('Dni')
    c_op = col_map.get('Operario')
    col_unique = c_dni if c_dni else c_op

    if not c_rend_hr:
        return []

    agg_dict = {c_rend_hr: 'mean', col_unique: 'nunique'}
    if c_meta_max:
        agg_dict[c_meta_max] = 'mean'
    if c_meta_min:
        agg_dict[c_meta_min] = 'mean'

    df_trend = (
        df_f.groupby(c_fecha).agg(agg_dict).reset_index().sort_values(c_fecha)
    )

    if type == 'bollinger':
        sma = df_trend[c_rend_hr].rolling(window=5, min_periods=1).mean()
        std = df_trend[c_rend_hr].rolling(window=5, min_periods=1).std()
        df_trend['upper'] = sma + 2 * std
        df_trend['lower'] = sma - 2 * std

    result = []
    for _, row in df_trend.iterrows():
        item = {
            "date": row[c_fecha].strftime('%Y-%m-%d') if hasattr(row[c_fecha], 'strftime') else str(row[c_fecha]),
            "rend_hr": round(float(row[c_rend_hr]), 2) if not pd.isna(row[c_rend_hr]) else None,
            "operarios": int(row[col_unique]),
        }
        if type == 'bollinger':
            item['upper'] = round(float(row['upper']), 2) if not pd.isna(row.get('upper', float('nan'))) else None
            item['lower'] = round(float(row['lower']), 2) if not pd.isna(row.get('lower', float('nan'))) else None
        else:
            if c_meta_max:
                item['meta_max'] = round(float(row[c_meta_max]), 2) if not pd.isna(row[c_meta_max]) else None
            if c_meta_min:
                item['meta_min'] = round(float(row[c_meta_min]), 2) if not pd.isna(row[c_meta_min]) else None

        result.append(item)

    return result


@app.get("/api/analysis")
def get_analysis(
    start_date: str,
    end_date: str,
    labor: str = '(TODAS)',
    op_act: str = None,
    val_act: float = None,
    op_hist: str = None,
    val_hist: float = None,
    labor_actual_filter: str = '(TODAS)',
    labor_hist_filter: str = '(TODAS)',
):
    """Análisis de bajo rendimiento (Enfoque A)"""
    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    df_global, _ = data_manager.get_data()

    if df_f.empty:
        return []

    filters = {
        "op_act": op_act,
        "val_act": val_act,
        "op_hist": op_hist,
        "val_hist": val_hist,
        "labor_actual_filter": labor_actual_filter,
        "labor_hist_filter": labor_hist_filter,
    }

    analysis = get_worst_performers_analysis(df_f, df_global, col_map, filters)
    
    # Normalize keys to snake_case for frontend JS access
    def normalize(row):
        return {
            'dni': row.get('DNI', ''),
            'operario': row.get('Operario', ''),
            'labor_actual': row.get('Labor Actual', ''),
            'eficiencia_actual': round(float(row.get('% Eficiencia Actual', 0)) * 100, 2),
            'dias_actual': row.get('Días Asist (Act)', 0),
            'mejor_labor_hist': row.get('Mejor Labor Hist', ''),
            'eficiencia_hist': round(float(row.get('% Eff Histórica', 0)) * 100, 2),
            'dias_hist': row.get('Días Asist (Hist)', 0),
        }
    
    return [normalize(r) for r in analysis]


@app.get("/api/distribution")
def get_distribution(start_date: str, end_date: str, labor: str = '(TODAS)'):
    """Distribución de clasificación AR/MR/BR (deduplicado por DNI)"""
    from services import get_distribution_classification

    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    result = get_distribution_classification(df_f, col_map)
    result['total'] = result['AR'] + result['MR'] + result['BR']
    return result


@app.get("/api/weather")
def get_weather():
    """Clima Ica — API Open Meteo"""
    import urllib.request
    import json

    url = "https://api.open-meteo.com/v1/forecast?latitude=-14.0678&longitude=-75.7286&daily=temperature_2m_max&timezone=America%2FLima&past_days=14&forecast_days=1"

    try:
        with urllib.request.urlopen(url) as response:
            data = json.loads(response.read().decode())
            return data
    except Exception as e:
        return {"error": str(e)}


@app.get("/api/export")
def export_excel(
    start_date: str,
    end_date: str,
    labor: str = '(TODAS)',
    op_act: str = None,
    val_act: float = None,
    op_hist: str = None,
    val_hist: float = None,
    labor_actual_filter: str = '(TODAS)',
    labor_hist_filter: str = '(TODAS)',
    column_mode: str = 'classic',
):
    """Exportar reporte Excel avanzado"""
    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    df_global, _ = data_manager.get_data()

    filters = {
        "op_act": op_act,
        "val_act": val_act,
        "op_hist": op_hist,
        "val_hist": val_hist,
        "labor_actual_filter": labor_actual_filter,
        "labor_hist_filter": labor_hist_filter,
    }

    analysis_data = get_worst_performers_analysis(df_f, df_global, col_map, filters)
    excel_bytes = generate_excel_report(df_f, df_global, col_map, column_mode, analysis_data)

    if not excel_bytes:
        raise HTTPException(status_code=500, detail="Could not generate report")

    return StreamingResponse(
        io.BytesIO(excel_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="Reporte_Agricola.xlsx"'
        },
    )


# ============================================================
# ENDPOINTS ANALÍTICOS AVANZADOS
# ============================================================

@app.get("/api/cumplimiento_lotes")
def get_cumplimiento_lotes(start_date: str, end_date: str, labor: str = '(TODAS)'):
    """% cumplimiento por lote"""
    from services import calcular_cumplimiento_lotes

    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    if df_f.empty:
        return []
    result_df = calcular_cumplimiento_lotes(df_f, col_map, start_date, end_date)
    return result_df.to_dict(orient='records') if not result_df.empty else []


@app.get("/api/correlacion_personas")
def get_correlacion_personas(start_date: str, end_date: str, labor: str = '(TODAS)'):
    """Correlación personas únicas vs producción, agrupado por LOTE"""
    from services import correlacion_personas_produccion

    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    if df_f.empty:
        return []
    result_df = correlacion_personas_produccion(df_f, col_map, start_date, end_date)
    if result_df.empty:
        return []
    # Lote is already a string, no datetime formatting needed
    return result_df.to_dict(orient='records')


@app.get("/api/pareto_lotes")
def get_pareto_lotes(start_date: str, end_date: str, labor: str = '(TODAS)'):
    """Análisis Pareto 80/20"""
    from services import analisis_pareto_lotes

    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    if df_f.empty:
        return []
    result_df = analisis_pareto_lotes(df_f, col_map, start_date, end_date)
    return result_df.to_dict(orient='records') if not result_df.empty else []


@app.get("/api/evolucion_clasificacion")
def get_evolucion_clasificacion(start_date: str, end_date: str, labor: str = '(TODAS)'):
    """Evolución temporal de clasificación AR/MR/BR como % diario"""
    from services import evolucion_rendimiento

    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    if df_f.empty:
        return []
    return evolucion_rendimiento(df_f, col_map, start_date, end_date)


@app.get("/api/promedio_por_lote")
def get_promedio_por_lote(start_date: str, end_date: str, labor: str = '(TODAS)'):
    """Promedio rendimiento por lote con operarios únicos (deduplicados)"""
    from services import get_promedio_operarios_por_lote

    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    if df_f.empty:
        return []
    result_df = get_promedio_operarios_por_lote(df_f, col_map, start_date, end_date)
    return result_df.to_dict(orient='records') if not result_df.empty else []


@app.get("/api/tabla_por_lote")
def get_tabla_lote(
    start_date: str, end_date: str, labor: str = '(TODAS)', lote: str = None
):
    """Tabla clickeable de lotes"""
    from services import get_tabla_por_lote

    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    if df_f.empty:
        return []
    result_df = get_tabla_por_lote(df_f, col_map, start_date, end_date, lote)
    if result_df.empty:
        return []
    if 'fecha' in result_df.columns:
        result_df['fecha'] = pd.to_datetime(result_df['fecha']).dt.strftime('%Y-%m-%d')
    return result_df.to_dict(orient='records')


@app.get("/api/tabla_por_tipo")
def get_tabla_tipo(
    start_date: str, end_date: str, labor: str = '(TODAS)', tipo: str = None
):
    """Tabla clickeable por tipo de rendimiento"""
    from services import get_tabla_por_tipo_rendimiento

    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    if df_f.empty:
        return []
    result_df = get_tabla_por_tipo_rendimiento(df_f, col_map, start_date, end_date, tipo)
    return result_df.to_dict(orient='records') if not result_df.empty else []


@app.get("/api/generate_pdf")
def generate_pdf_endpoint(start_date: str, end_date: str, labor: str = '(TODAS)'):
    """Generar PDF con logo y gráficos"""
    from pdf_generator import generate_pdf_report
    from services import (
        calcular_cumplimiento_lotes,
        analisis_pareto_lotes,
        correlacion_personas_produccion,
        evolucion_clasificacion,
    )

    df_f, col_map = get_filtered_df(start_date, end_date, labor)
    if df_f.empty:
        raise HTTPException(status_code=400, detail="No hay datos para el periodo")

    analysis_data = {
        'cumplimiento': calcular_cumplimiento_lotes(df_f, col_map, start_date, end_date),
        'pareto': analisis_pareto_lotes(df_f, col_map, start_date, end_date),
        'correlacion': correlacion_personas_produccion(df_f, col_map, start_date, end_date),
        'evolucion': evolucion_clasificacion(df_f, col_map, start_date, end_date),
    }

    try:
        logo_path = os.path.join(os.path.dirname(__file__), "logo.png")
        pdf_bytes = generate_pdf_report(
            analysis_data, start_date, end_date, logo_path=logo_path
        )
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="Reporte_{start_date}_{end_date}.pdf"'
            },
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generando PDF: {str(e)}")


@app.post("/api/upload_zprop")
async def upload_zprop(file: UploadFile):
    """Subir archivo zprop (asistencia) para análisis de talentos"""
    try:
        contents = await file.read()
        df_zprop = pd.read_excel(BytesIO(contents))
        df_zprop.to_pickle("zprop_temp.pkl")
        return {"status": "success", "rows": len(df_zprop)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error: {str(e)}")


@app.get("/api/zprop_analysis")
def zprop_analysis(
    fecha_start: str,
    fecha_end: str,
    labor_estrella: str,
    min_eficiencia: float = 1.0,
):
    """Análisis de talentos desaprovechados usando zprop"""
    try:
        from services import obtener_talentos_desaprovechados

        df, col_map = data_manager.get_data()
        if df.empty:
            return {"data": []}

        df_zprop = None
        if os.path.exists("zprop_temp.pkl"):
            df_zprop = pd.read_pickle("zprop_temp.pkl")

        c_fecha = col_map.get('Fecha')
        df_filtrado = df[
            (df[c_fecha] >= pd.to_datetime(fecha_start))
            & (df[c_fecha] <= pd.to_datetime(fecha_end))
        ]

        result = obtener_talentos_desaprovechados(
            df_global=df,
            df_filtrado=df_filtrado,
            col_map=col_map,
            labor_estrella=labor_estrella,
            min_eff_estrella=min_eficiencia,
            df_zprop=df_zprop,
        )

        if result.empty:
            return {"data": []}
        return {"data": result.to_dict(orient='records')}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================
# VALIDADOR RETIROS ENDPOINTS
# ============================================================

# Temporary storage for validador data (in-memory for single server)
_validador_store = {
    "listas_raw": [],       # list of (filename, bytes)
    "df_detallado": None,
    "resumen_jefes": None,
    "resumen_ejecutivo": None,
    "reincidentes": None,
}


@app.post("/api/validador/upload_listas")
async def validador_upload_listas(files: List[UploadFile]):
    """Sube listas de retiro para validación (multipart upload)"""
    try:
        _validador_store["listas_raw"] = []
        for f in files:
            content = await f.read()
            _validador_store["listas_raw"].append((f.filename, content))
        return {"status": "success", "files": len(files)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error: {str(e)}")


@app.post("/api/validador/procesar")
def validador_procesar():
    """Procesa las listas de retiro subidas contra Data Maestra"""
    try:
        from services import (
            parsear_lista_retiro,
            procesar_lista_vs_dia_siguiente,
            generar_tabla_resumen_validador,
            generar_resumen_ejecutivo_validador,
            obtener_reincidentes_con_zprop,
        )

        if not _validador_store["listas_raw"]:
            raise HTTPException(status_code=400, detail="No hay listas subidas")

        df_maestra, col_map = data_manager.get_data()
        if df_maestra.empty:
            raise HTTPException(status_code=400, detail="Data Maestra vacía")

        # Ensure fecha column is datetime
        c_fecha = col_map['Fecha']
        if df_maestra[c_fecha].dtype == 'object':
            df_maestra[c_fecha] = pd.to_datetime(df_maestra[c_fecha], dayfirst=True, errors='coerce')

        all_results = []
        for filename, file_bytes in _validador_store["listas_raw"]:
            df_lista = parsear_lista_retiro(file_bytes, filename)
            if df_lista.empty:
                continue
            resultado = procesar_lista_vs_dia_siguiente(df_lista, df_maestra, col_map)
            if not resultado.empty:
                all_results.append(resultado)

        if not all_results:
            _validador_store["df_detallado"] = pd.DataFrame()
            return {"detalle": [], "resumen_jefes": [], "resumen_ejecutivo": [], "reincidentes": []}

        df_detallado = pd.concat(all_results, ignore_index=True)

        resumen_jefes = generar_tabla_resumen_validador(df_detallado, 'ORG_Jefe')
        resumen_ejecutivo = generar_resumen_ejecutivo_validador(df_detallado)

        # Load Zprop if available
        df_zprop = None
        if os.path.exists("zprop_temp.pkl"):
            df_zprop = pd.read_pickle("zprop_temp.pkl")

        reincidentes = obtener_reincidentes_con_zprop(df_detallado, df_zprop)

        # Store for Excel export
        _validador_store["df_detallado"] = df_detallado
        _validador_store["resumen_jefes"] = resumen_jefes
        _validador_store["resumen_ejecutivo"] = resumen_ejecutivo
        _validador_store["reincidentes"] = reincidentes

        # Format dates for JSON
        def safe_serialize(df):
            if df is None or df.empty:
                return []
            df_out = df.copy()
            for col in df_out.select_dtypes(include=['datetime64']).columns:
                df_out[col] = df_out[col].dt.strftime('%Y-%m-%d')
            return df_out.fillna('').to_dict(orient='records')

        return {
            "detalle": safe_serialize(df_detallado),
            "resumen_jefes": safe_serialize(resumen_jefes),
            "resumen_ejecutivo": safe_serialize(resumen_ejecutivo),
            "reincidentes": safe_serialize(reincidentes),
        }
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/validador/export_excel")
def validador_export_excel():
    """Exporta auditoría de retiros como Excel"""
    try:
        from services import generar_excel_validador

        df_det = _validador_store.get("df_detallado")
        if df_det is None or df_det.empty:
            raise HTTPException(status_code=400, detail="No hay datos procesados")

        excel_bytes = generar_excel_validador(
            df_det,
            _validador_store.get("resumen_jefes", pd.DataFrame()),
            _validador_store.get("resumen_ejecutivo", pd.DataFrame()),
            _validador_store.get("reincidentes", pd.DataFrame()),
        )

        return StreamingResponse(
            io.BytesIO(excel_bytes),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": 'attachment; filename="Auditoria_Retiros.xlsx"'},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/sync")
def sync_turso():
    """Forzar sincronización con Turso"""
    try:
        data_manager.sync()
        return {"status": "synced"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)

