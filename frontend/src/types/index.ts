// ============================================================
// TypeScript interfaces for the AgriDashboard API
// ============================================================

export interface Filters {
    startDate: string;
    endDate: string;
    labor: string;
}

export interface FiltersResponse {
    min_date: string;
    max_date: string;
    labors: string[];
}

export interface KpiData {
    rendimiento: number;
    productividad: number;
    operarios: number;
}

export interface TrendPoint {
    date: string;
    rend_hr: number | null;
    operarios: number;
    meta_max?: number | null;
    meta_min?: number | null;
    upper?: number | null;
    lower?: number | null;
}

export interface DistributionData {
    AR: number;
    MR: number;
    BR: number;
    total: number;
}

export interface AnalysisRow {
    DNI: string;
    Operario: string;
    "Labor Actual": string;
    "% Eficiencia Actual": number;
    "Días Asist (Act)": number;
    "Labor Objetivo": string;
    "% Eff Objetivo": number;
    "Días Asist (Obj)": number;
    [key: string]: string | number;
}

export interface AnalysisFilters {
    op_act: string;
    val_act: number;
    op_hist: string;
    val_hist: number;
    labor_actual_filter: string;
    labor_hist_filter: string;
}

export interface CumplimientoLote {
    lote: string;
    cumplimiento_pct: number;
    dias_trabajados: number;
    operarios_unicos: number;
    jefe_campo?: string;
}

export interface CorrelacionPoint {
    fecha: string;
    personas_unicas: number;
    produccion_promedio: number;
}

export interface ParetoItem {
    lote: string;
    produccion: number;
    pct_total: number;
    cumsum_pct: number;
}

export interface EvolucionItem {
    fecha: string;
    AR: number;
    MR: number;
    BR: number;
}

export interface TablaLoteRow {
    lote?: string;
    fecha?: string;
    promedio_rend?: number;
    total_operarios?: number;
    [key: string]: string | number | undefined;
}

export interface WeatherData {
    daily?: {
        time: string[];
        temperature_2m_max: number[];
    };
    error?: string;
}
