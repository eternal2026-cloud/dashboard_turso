// ============================================================
// API Client — Fetch wrapper for /api/* endpoints
// ============================================================

const BASE = '/api';

async function fetchJSON<T>(url: string): Promise<T> {
    const res = await fetch(`${BASE}${url}`);
    if (!res.ok) {
        throw new Error(`API Error: ${res.status} ${res.statusText}`);
    }
    return res.json();
}

function buildParams(params: Record<string, string | number | undefined | null>): string {
    const entries = Object.entries(params).filter(
        ([, v]) => v !== undefined && v !== null && v !== ''
    );
    return entries.length ? '?' + new URLSearchParams(entries.map(([k, v]) => [k, String(v)])).toString() : '';
}

// --- Init ---
export const apiInit = () => fetchJSON<{ status: string; loaded: boolean }>('/init');
export const apiHealth = () => fetchJSON<{ status: string }>('/health');

// --- Filters ---
export const apiFilters = () =>
    fetchJSON<{ min_date: string; max_date: string; labors: string[] }>('/filters');

// --- KPIs ---
export const apiKPI = (startDate: string, endDate: string, labor = '(TODAS)') =>
    fetchJSON<{ rendimiento: number; productividad: number; operarios: number }>(
        `/kpi${buildParams({ start_date: startDate, end_date: endDate, labor })}`
    );

// --- Trend ---
export const apiTrend = (startDate: string, endDate: string, labor = '(TODAS)', type = 'metas') =>
    fetchJSON<any[]>(
        `/trend${buildParams({ start_date: startDate, end_date: endDate, labor, type })}`
    );

// --- Distribution ---
export const apiDistribution = (startDate: string, endDate: string, labor = '(TODAS)') =>
    fetchJSON<{ AR: number; MR: number; BR: number; total: number }>(
        `/distribution${buildParams({ start_date: startDate, end_date: endDate, labor })}`
    );

// --- Analysis ---
export const apiAnalysis = (
    startDate: string,
    endDate: string,
    labor = '(TODAS)',
    filters?: Record<string, string | number>
) =>
    fetchJSON<any[]>(
        `/analysis${buildParams({ start_date: startDate, end_date: endDate, labor, ...filters })}`
    );

// --- Weather ---
export const apiWeather = () => fetchJSON<any>('/weather');

// --- Cumplimiento Lotes ---
export const apiCumplimientoLotes = (startDate: string, endDate: string, labor = '(TODAS)') =>
    fetchJSON<any[]>(
        `/cumplimiento_lotes${buildParams({ start_date: startDate, end_date: endDate, labor })}`
    );

// --- Correlacion ---
export const apiCorrelacion = (startDate: string, endDate: string, labor = '(TODAS)') =>
    fetchJSON<any[]>(
        `/correlacion_personas${buildParams({ start_date: startDate, end_date: endDate, labor })}`
    );

// --- Pareto ---
export const apiPareto = (startDate: string, endDate: string, labor = '(TODAS)') =>
    fetchJSON<any[]>(
        `/pareto_lotes${buildParams({ start_date: startDate, end_date: endDate, labor })}`
    );

// --- Evolución ---
export const apiEvolucion = (startDate: string, endDate: string, labor = '(TODAS)') =>
    fetchJSON<any[]>(
        `/evolucion_clasificacion${buildParams({ start_date: startDate, end_date: endDate, labor })}`
    );

// --- Promedio por Lote (operarios únicos) ---
export const apiPromedioLote = (startDate: string, endDate: string, labor = '(TODAS)') =>
    fetchJSON<any[]>(
        `/promedio_por_lote${buildParams({ start_date: startDate, end_date: endDate, labor })}`
    );

// --- Tabla por Lote ---
export const apiTablaLote = (startDate: string, endDate: string, labor = '(TODAS)', lote?: string) =>
    fetchJSON<any[]>(
        `/tabla_por_lote${buildParams({ start_date: startDate, end_date: endDate, labor, lote })}`
    );

// --- Tabla por Tipo ---
export const apiTablaTipo = (startDate: string, endDate: string, labor = '(TODAS)', tipo?: string) =>
    fetchJSON<any[]>(
        `/tabla_por_tipo${buildParams({ start_date: startDate, end_date: endDate, labor, tipo })}`
    );

// --- Export Excel ---
export const apiExportExcel = async (
    startDate: string,
    endDate: string,
    labor = '(TODAS)',
    columnMode = 'classic'
): Promise<Blob> => {
    const res = await fetch(
        `${BASE}/export${buildParams({ start_date: startDate, end_date: endDate, labor, column_mode: columnMode })}`
    );
    return res.blob();
};

// --- Export PDF ---
export const apiExportPDF = async (
    startDate: string,
    endDate: string,
    labor = '(TODAS)'
): Promise<Blob> => {
    const res = await fetch(
        `${BASE}/generate_pdf${buildParams({ start_date: startDate, end_date: endDate, labor })}`
    );
    return res.blob();
};

// --- Zprop Upload ---
export const apiUploadZprop = async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${BASE}/upload_zprop`, { method: 'POST', body: formData });
    return res.json();
};

// --- Zprop Analysis ---
export const apiZpropAnalysis = (
    fechaStart: string,
    fechaEnd: string,
    laborEstrella: string,
    minEficiencia = 1.0
) =>
    fetchJSON<{ data: any[] }>(
        `/zprop_analysis${buildParams({
            fecha_start: fechaStart,
            fecha_end: fechaEnd,
            labor_estrella: laborEstrella,
            min_eficiencia: minEficiencia,
        })}`
    );

// --- Validador Retiros ---
export const apiValidadorUpload = async (files: File[]) => {
    const formData = new FormData();
    files.forEach(f => formData.append('files', f));
    const res = await fetch(`${BASE}/validador/upload_listas`, { method: 'POST', body: formData });
    return res.json();
};

export const apiValidadorProcesar = async () => {
    const res = await fetch(`${BASE}/validador/procesar`, { method: 'POST' });
    return res.json();
};

export const apiValidadorExportExcel = () =>
    `${BASE}/validador/export_excel`;

