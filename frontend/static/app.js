/**
 * AgriDash — Turso Edition
 * Dashboard JS — Ported from dash/app.js
 * All chart implementations are EXACT copies from original
 */

const API_URL = "/api";

const state = {
    dates: { start: null, end: null },
    labor: "(TODAS)",
    analysis: {
        op_act: "Menor que (<)",
        val_act: 80,
        op_hist: "Menor o igual (<=)",
        val_hist: 100,
    }
};

// Light theme layout defaults for Plotly (Stitch palette)
const CHART_LAYOUT = {
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    font: { family: 'Outfit, sans-serif', color: '#333', size: 12 },
    xaxis: { gridcolor: '#e5e7eb', zerolinecolor: '#e5e7eb', color: '#555' },
    yaxis: { gridcolor: '#e5e7eb', zerolinecolor: '#e5e7eb', color: '#555' },
};

// Initialize Lucide icons
lucide.createIcons();

document.addEventListener("DOMContentLoaded", async () => {
    await initData();
    setupEventListeners();
});

// ============================================================
// INIT & DATA LOADING
// ============================================================

async function initData() {
    try {
        showLoading(true);
        const res = await fetch(`${API_URL}/filters`);
        const data = await res.json();

        if (data.min_date && data.max_date) {
            document.getElementById("date-start").value = data.min_date;
            document.getElementById("date-end").value = data.max_date;
            state.dates.start = data.min_date;
            state.dates.end = data.max_date;
        }

        if (data.labors) {
            populateSelect("labor-select", data.labors);
        }

        await updateDashboard();
    } catch (error) {
        console.error("Error initializing:", error);
    } finally {
        showLoading(false);
    }
}

function populateSelect(id, options) {
    const select = document.getElementById(id);
    if (!select) return;
    select.innerHTML = '';
    options.forEach(opt => {
        const el = document.createElement('option');
        el.value = opt;
        el.textContent = opt;
        select.appendChild(el);
    });
}

function setupEventListeners() {
    document.getElementById("date-start").addEventListener("change", () => {
        state.dates.start = document.getElementById("date-start").value;
        updateDashboard();
    });
    document.getElementById("date-end").addEventListener("change", () => {
        state.dates.end = document.getElementById("date-end").value;
        updateDashboard();
    });
    document.getElementById("labor-select").addEventListener("change", (e) => {
        state.labor = e.target.value;
        updateDashboard();
    });

    // Chart type radio
    document.querySelectorAll('input[name="chart-type"]').forEach(radio => {
        radio.addEventListener('change', updateTrend);
    });

    // Sliders
    const valAct = document.getElementById("val-act");
    if (valAct) {
        valAct.addEventListener("input", () => {
            state.analysis.val_act = parseInt(valAct.value);
            document.getElementById("val-act-display").textContent = valAct.value + "%";
        });
        valAct.addEventListener("change", () => updateAnalysis());
    }

    const valHist = document.getElementById("val-hist");
    if (valHist) {
        valHist.addEventListener("input", () => {
            state.analysis.val_hist = parseInt(valHist.value);
            document.getElementById("val-hist-display").textContent = valHist.value + "%";
        });
        valHist.addEventListener("change", () => updateAnalysis());
    }

    const opAct = document.getElementById("op-act");
    if (opAct) opAct.addEventListener("change", () => { state.analysis.op_act = opAct.value; updateAnalysis(); });

    const opHist = document.getElementById("op-hist");
    if (opHist) opHist.addEventListener("change", () => { state.analysis.op_hist = opHist.value; updateAnalysis(); });

    // Export
    const btnExport = document.getElementById("btn-export");
    if (btnExport) btnExport.addEventListener("click", downloadReport);
}

async function updateDashboard() {
    showLoading(true);
    try {
        await Promise.all([
            updateKPIs(),
            updateTrend(),
            updateDistribution(),
            updateAnalysis()
        ]);
    } finally {
        showLoading(false);
    }
}

function getBaseParams() {
    const params = new URLSearchParams();
    if (state.dates.start) params.append("start_date", state.dates.start);
    if (state.dates.end) params.append("end_date", state.dates.end);
    if (state.labor && state.labor !== "(TODAS)") params.append("labor", state.labor);
    return params;
}

// ============================================================
// KPIs
// ============================================================

async function updateKPIs() {
    const params = getBaseParams();
    const res = await fetch(`${API_URL}/kpi?${params}`);
    const data = await res.json();

    document.getElementById("kpi-rend").textContent = (data.rendimiento || 0).toFixed(2);
    document.getElementById("kpi-prod").textContent = (data.productividad || 0).toFixed(2);
    document.getElementById("kpi-ops").textContent = data.operarios || 0;
}

// ============================================================
// DISTRIBUTION (Pie Chart)
// ============================================================

async function updateDistribution() {
    const params = getBaseParams();
    const res = await fetch(`${API_URL}/distribution?${params}`);
    const data = await res.json();

    if (!data || Object.keys(data).length === 0) {
        document.getElementById('pie-chart').innerHTML = '<p style="text-align:center; padding: 2rem; color: #6b7085;">Sin datos</p>';
        return;
    }

    const labels = Object.keys(data);
    const values = Object.values(data);

    const colorMap = {
        'AR': '#81c995',
        'MR': '#fdd663',
        'BR': '#f28b82'
    };

    const trace = {
        labels: labels,
        values: values,
        type: 'pie',
        hole: 0.55,
        marker: {
            colors: labels.map(l => colorMap[l] || '#4f8df9'),
            line: { color: '#ffffff', width: 2 }
        },
        textfont: { color: '#333', size: 12, family: 'Outfit' },
        hovertemplate: '%{label}: %{value} (%{percent})<extra></extra>'
    };

    const layout = {
        ...CHART_LAYOUT,
        showlegend: true,
        legend: { font: { color: '#333', size: 11 }, orientation: 'h', y: -0.1 },
        margin: { t: 20, r: 20, l: 20, b: 40 }
    };

    Plotly.newPlot('pie-chart', [trace], layout, { responsive: true, displayModeBar: false });
}

// ============================================================
// TREND CHART (Lines + Volume) — from dash/app.js
// ============================================================

async function updateTrend() {
    const type = document.querySelector('input[name="chart-type"]:checked')?.value || 'metas';
    const params = getBaseParams();
    params.append("type", type);

    const res = await fetch(`${API_URL}/trend?${params}`);
    const data = await res.json();
    renderTrendChart(data, type);
}

function renderTrendChart(data, type) {
    if (!data || data.length === 0) {
        Plotly.purge('trend-chart');
        document.getElementById('trend-chart').innerHTML = '<p style="text-align:center; padding: 2rem; color: #6b7085;">Sin datos de tendencia</p>';
        return;
    }

    const x = data.map(d => d.date);
    const yRend = data.map(d => d.rend_hr);
    const yOps = data.map(d => d.operarios);

    const traces = [];

    // Main Line Chart (Top)
    traces.push({
        x: x, y: yRend, type: 'scatter', mode: 'lines+markers', name: 'Rend/Hr REAL',
        line: { color: '#4f8df9', width: 3 },
        marker: { size: 6 },
        xaxis: 'x', yaxis: 'y'
    });

    if (type === 'bollinger') {
        const upper = data.map(d => d.upper);
        const lower = data.map(d => d.lower);
        traces.push({
            x: x, y: upper, type: 'scatter', mode: 'lines', line: { width: 0 },
            showlegend: false, hoverinfo: "skip", xaxis: 'x', yaxis: 'y'
        });
        traces.push({
            x: x, y: lower, type: 'scatter', mode: 'lines', fill: 'tonexty',
            fillcolor: 'rgba(79,141,249,0.12)', line: { width: 0 },
            showlegend: false, hoverinfo: "skip", xaxis: 'x', yaxis: 'y'
        });
    } else {
        const metaMax = data.map(d => d.meta_max);
        const metaMin = data.map(d => d.meta_min);
        traces.push({
            x: x, y: metaMax, type: 'scatter', mode: 'lines',
            line: { color: '#2ecc71', dash: 'dash', width: 2 },
            name: 'Meta Max', xaxis: 'x', yaxis: 'y'
        });
        traces.push({
            x: x, y: metaMin, type: 'scatter', mode: 'lines',
            line: { color: '#e74c3c', dash: 'dash', width: 2 },
            name: 'Meta Min', xaxis: 'x', yaxis: 'y'
        });
    }

    // Volume Bars (Bottom)
    traces.push({
        x: x, y: yOps, type: 'bar', name: 'Volumen Op.',
        marker: { color: 'rgba(231, 76, 60, 0.45)' },
        xaxis: 'x', yaxis: 'y2'
    });

    const layout = {
        ...CHART_LAYOUT,
        grid: { rows: 2, columns: 1, pattern: 'coupled', roworder: 'top to bottom' },
        yaxis: { ...CHART_LAYOUT.yaxis, title: 'Rendimiento', domain: [0.3, 1], autorange: true },
        yaxis2: { ...CHART_LAYOUT.yaxis, title: 'Operarios', domain: [0, 0.2], showgrid: false, autorange: true },
        xaxis: { ...CHART_LAYOUT.xaxis, anchor: 'y2', title: '' },
        margin: { t: 20, r: 20, l: 55, b: 35 },
        showlegend: true,
        legend: { orientation: 'h', y: 1.08, x: 0.1, font: { color: '#555', size: 11 } }
    };

    Plotly.newPlot('trend-chart', traces, layout, { responsive: true, displayModeBar: false });
}

// ============================================================
// ANALYSIS TABLE — from dash/app.js
// ============================================================

async function updateAnalysis() {
    const params = getBaseParams();
    params.append("op_act", state.analysis.op_act);
    params.append("val_act", state.analysis.val_act);
    params.append("op_hist", state.analysis.op_hist);
    params.append("val_hist", state.analysis.val_hist);

    try {
        const res = await fetch(`${API_URL}/analysis?${params}`);
        const data = await res.json();
        renderTable(data);
    } catch (e) {
        console.error("Analysis error:", e);
    }
}

function renderTable(data) {
    const tbody = document.querySelector('#analysis-table tbody');
    const countEl = document.getElementById('table-count');

    if (!data || data.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" style="text-align:center; color: #6b7085;">Sin operarios encontrados con estos filtros</td></tr>';
        countEl.textContent = '0 operarios';
        return;
    }

    countEl.textContent = `${data.length} operarios`;
    tbody.innerHTML = data.map(row => {
        const effColor = (row.eficiencia_actual || 0) >= 100 ? '#2ecc71' : (row.eficiencia_actual || 0) >= 80 ? '#f39c12' : '#e74c3c';
        return `<tr>
            <td>${row.dni || ''}</td>
            <td>${row.operario || ''}</td>
            <td>${row.labor_actual || ''}</td>
            <td style="color:${effColor}; font-weight:bold;">${(row.eficiencia_actual || 0).toFixed(1)}%</td>
            <td>${row.dias_actual || 0}</td>
            <td>${row.mejor_labor_hist || ''}</td>
            <td style="font-weight:bold;">${(row.eficiencia_hist || 0).toFixed(1)}%</td>
            <td>${row.dias_hist || 0}</td>
        </tr>`;
    }).join('');
}

// ============================================================
// CUMPLIMIENTO POR LOTE — EXACT from dash/app.js
// Thick colored bars (green >=100%, red <100%) + 100% reference line
// ============================================================

async function updateCumplimientoLotes() {
    const params = getBaseParams();
    const res = await fetch(`${API_URL}/cumplimiento_lotes?${params}`);
    const data = await res.json();

    if (!data || data.length === 0) {
        document.getElementById('cumplimiento-chart').innerHTML = '<p style="text-align:center; padding: 2rem; color: #6b7085;">No hay datos disponibles</p>';
        return;
    }

    const lotes = data.map(d => d.lote);
    const cumplimiento = data.map(d => d.cumplimiento_pct);

    // Colors: green if >=100%, red if <100%
    const colors = cumplimiento.map(val => val >= 100 ? '#2ecc71' : '#e74c3c');

    const trace = {
        x: lotes,
        y: cumplimiento,
        type: 'bar',
        name: '% Cumplimiento',
        marker: { color: colors, opacity: 0.85 },
        text: cumplimiento.map(v => v.toFixed(1) + '%'),
        textposition: 'outside',
        textfont: { color: '#9ba1b5', size: 10 },
        hovertemplate: 'Lote: %{x}<br>Cumplimiento: %{y:.1f}%<extra></extra>'
    };

    // Reference line at 100%
    const refLine = {
        x: lotes,
        y: new Array(lotes.length).fill(100),
        type: 'scatter',
        mode: 'lines',
        name: 'Meta 100%',
        line: { color: '#f39c12', width: 2, dash: 'dash' }
    };

    const layout = {
        ...CHART_LAYOUT,
        title: { text: '% Cumplimiento por Lote', font: { color: '#1a1a1a', size: 15 } },
        xaxis: { ...CHART_LAYOUT.xaxis, title: 'Lote', type: 'category' },
        yaxis: { ...CHART_LAYOUT.yaxis, title: '% Cumplimiento' },
        showlegend: true,
        legend: { font: { color: '#555', size: 11 }, orientation: 'h', y: 1.08 },
        margin: { t: 50, r: 30, l: 60, b: 80 }
    };

    Plotly.newPlot('cumplimiento-chart', [trace, refLine], layout, { responsive: true, displayModeBar: false });
}

// ============================================================
// PARETO 80/20 — EXACT from dash/app.js
// Bars (production) + Line (cumulative %) + 80% reference
// ============================================================

async function updateParetoLotes() {
    const params = getBaseParams();
    const res = await fetch(`${API_URL}/pareto_lotes?${params}`);
    const data = await res.json();

    if (!data || data.length === 0) {
        document.getElementById('pareto-chart').innerHTML = '<p style="text-align:center; padding: 2rem; color: #6b7085;">No hay datos disponibles</p>';
        return;
    }

    const lotes = data.map(d => d.lote);
    const produccion = data.map(d => d.produccion);
    const cumsum = data.map(d => d.cumsum_pct);

    // Blue bars for production
    const bars = {
        x: lotes,
        y: produccion,
        type: 'bar',
        name: 'Producción',
        marker: { color: '#4f8df9', opacity: 0.75 },
        yaxis: 'y',
        hovertemplate: 'Lote: %{x}<br>Producción: %{y:.0f}<extra></extra>'
    };

    // Red cumulative line on secondary axis
    const line = {
        x: lotes,
        y: cumsum,
        type: 'scatter',
        mode: 'lines+markers',
        name: '% Acumulado',
        line: { color: '#e74c3c', width: 3 },
        marker: { size: 8, color: '#e74c3c' },
        yaxis: 'y2',
        hovertemplate: '%{y:.1f}%<extra></extra>'
    };

    // 80% reference line
    const ref80 = {
        x: lotes,
        y: new Array(lotes.length).fill(80),
        type: 'scatter',
        mode: 'lines',
        name: '80% Pareto',
        line: { color: '#f39c12', width: 2, dash: 'dot' },
        yaxis: 'y2'
    };

    const layout = {
        ...CHART_LAYOUT,
        title: { text: 'Análisis Pareto 80/20 - Lotes', font: { color: '#1a1a1a', size: 15 } },
        xaxis: { ...CHART_LAYOUT.xaxis, title: 'Lote', type: 'category' },
        yaxis: { ...CHART_LAYOUT.yaxis, title: 'Producción Total', side: 'left' },
        yaxis2: {
            ...CHART_LAYOUT.yaxis,
            title: '% Acumulado',
            overlaying: 'y',
            side: 'right',
            range: [0, 105]
        },
        showlegend: true,
        legend: { x: 0.6, y: 1.12, orientation: 'h', font: { color: '#555', size: 11 } },
        margin: { t: 50, r: 70, l: 70, b: 80 }
    };

    Plotly.newPlot('pareto-chart', [bars, line, ref80], layout, { responsive: true, displayModeBar: false });
}

// ============================================================
// CORRELACIÓN — EXACT from dash/app.js
// SCATTER plot + trend line + correlation coefficient
// ============================================================

async function updateCorrelacionPersonas() {
    const params = getBaseParams();
    const res = await fetch(`${API_URL}/correlacion_personas?${params}`);
    const data = await res.json();

    if (!data || data.length === 0) {
        document.getElementById('correlacion-chart').innerHTML = '<p style="text-align:center; padding: 2rem; color: #6b7085;">No hay datos disponibles</p>';
        return;
    }

    const personas = data.map(d => d.personas_unicas);
    const produccion = data.map(d => d.produccion_promedio);

    // Calculate correlation
    const n = personas.length;
    const sum_x = personas.reduce((a, b) => a + b, 0);
    const sum_y = produccion.reduce((a, b) => a + b, 0);
    const sum_xy = personas.reduce((sum, x, i) => sum + x * produccion[i], 0);
    const sum_x2 = personas.reduce((sum, x) => sum + x * x, 0);
    const sum_y2 = produccion.reduce((sum, y) => sum + y * y, 0);

    const denom = Math.sqrt((n * sum_x2 - sum_x * sum_x) * (n * sum_y2 - sum_y * sum_y));
    const correlation = denom !== 0 ? (n * sum_xy - sum_x * sum_y) / denom : 0;

    const lotes = data.map(d => d.lote || '?');

    // SCATTER with lote labels
    const scatter = {
        x: personas,
        y: produccion,
        mode: 'markers+text',
        type: 'scatter',
        name: 'Lotes',
        text: lotes,
        textposition: 'top center',
        textfont: { size: 10, color: '#e74c3c', family: 'Outfit, sans-serif' },
        marker: {
            size: 14,
            color: '#4f8df9',
            opacity: 0.8,
            line: { color: '#1c1f2e', width: 2 }
        },
        hovertemplate: 'Lote: %{text}<br>Personas: %{x}<br>Producción: %{y:.2f}<extra></extra>'
    };

    // Trend line
    const avgX = sum_x / n;
    const avgY = sum_y / n;
    const slope = personas.reduce((sum, x, i) => sum + (x - avgX) * (produccion[i] - avgY), 0) /
        personas.reduce((sum, x) => sum + (x - avgX) * (x - avgX), 0);
    const intercept = avgY - slope * avgX;

    const trendX = [Math.min(...personas), Math.max(...personas)];
    const trendY = trendX.map(x => slope * x + intercept);

    const trendLine = {
        x: trendX,
        y: trendY,
        mode: 'lines',
        type: 'scatter',
        name: 'Tendencia',
        line: { color: '#e74c3c', width: 2.5, dash: 'dash' }
    };

    const layout = {
        ...CHART_LAYOUT,
        title: {
            text: `Correlación Personas vs Producción (r=${correlation.toFixed(3)})`,
            font: { size: 15, color: '#1a1a1a' }
        },
        xaxis: { ...CHART_LAYOUT.xaxis, title: 'Personas Únicas Asistentes' },
        yaxis: { ...CHART_LAYOUT.yaxis, title: 'Producción Promedio (Rend/Hr)' },
        showlegend: true,
        legend: { font: { color: '#555', size: 11 }, orientation: 'h', y: 1.08 },
        margin: { t: 60, r: 30, l: 70, b: 60 }
    };

    Plotly.newPlot('correlacion-chart', [scatter, trendLine], layout, { responsive: true, displayModeBar: false });
}

// ============================================================
// EVOLUCIÓN CLASIFICACIÓN — from dash/app.js
// Multi-line AR/MR/BR over time
// ============================================================

async function updateEvolucionClasificacion() {
    const params = getBaseParams();
    const res = await fetch(`${API_URL}/evolucion_clasificacion?${params}`);
    const data = await res.json();

    if (!data || data.length === 0) {
        document.getElementById('evolucion-chart').innerHTML = '<p style="text-align:center; padding: 2rem; color: #6b7085;">No hay datos disponibles</p>';
        return;
    }

    const fechas = data.map(d => d.fecha);

    const traceAR = {
        x: fechas, y: data.map(d => d.AR),
        mode: 'lines+markers', name: 'AR (Alto Rend)',
        line: { color: '#2ecc71', width: 3 },
        marker: { size: 8 }
    };

    const traceMR = {
        x: fechas, y: data.map(d => d.MR),
        mode: 'lines+markers', name: 'MR (Medio Rend)',
        line: { color: '#f39c12', width: 3 },
        marker: { size: 8, symbol: 'square' }
    };

    const traceBR = {
        x: fechas, y: data.map(d => d.BR),
        mode: 'lines+markers', name: 'BR (Bajo Rend)',
        line: { color: '#e74c3c', width: 3 },
        marker: { size: 8, symbol: 'triangle-up' }
    };

    const layout = {
        ...CHART_LAYOUT,
        title: { text: 'Evolución de Clasificación de Rendimiento', font: { color: '#1a1a1a', size: 15 } },
        xaxis: { ...CHART_LAYOUT.xaxis, title: 'Fecha' },
        yaxis: { ...CHART_LAYOUT.yaxis, title: 'Cantidad de Operarios' },
        showlegend: true,
        legend: { x: 0, y: 1.12, orientation: 'h', font: { color: '#555', size: 11 } },
        margin: { t: 50, r: 30, l: 60, b: 80 }
    };

    Plotly.newPlot('evolucion-chart', [traceAR, traceMR, traceBR], layout, { responsive: true, displayModeBar: false });
}

// ============================================================
// TABLA POR LOTE — from dash/app.js (clickable rows)
// ============================================================

async function updateTablaLotes(lote = null) {
    const params = getBaseParams();
    if (lote) params.append('lote', lote);

    const res = await fetch(`${API_URL}/tabla_por_lote?${params}`);
    const data = await res.json();

    const container = document.getElementById('tabla-lotes-container');

    if (!data || data.length === 0) {
        container.innerHTML = '<p style="text-align:center; padding: 2rem; color: #6b7085;">No hay datos disponibles</p>';
        return;
    }

    let html = '<div class="table-responsive"><table class="data-table">';

    if (!lote) {
        html += '<thead><tr>';
        html += '<th>Lote</th><th>Operarios</th><th>Rend/Hr Prom</th><th>Meta Mín</th><th>% Cumplimiento</th><th>Días</th>';
        html += '</tr></thead><tbody>';

        data.forEach(row => {
            const color = row.pct_cumplimiento >= 100 ? '#2ecc71' : row.pct_cumplimiento >= 85 ? '#f39c12' : '#e74c3c';
            html += `<tr class="clickable-row" onclick="updateTablaLotes('${row.lote}')">`;
            html += `<td><strong>${row.lote}</strong></td>`;
            html += `<td>${row.operarios}</td>`;
            html += `<td>${row.rend_hr_prom.toFixed(2)}</td>`;
            html += `<td>${row.meta_min.toFixed(2)}</td>`;
            html += `<td style="color:${color}; font-weight:bold;">${row.pct_cumplimiento.toFixed(1)}%</td>`;
            html += `<td>${row.dias}</td>`;
            html += '</tr>';
        });
    } else {
        html += `<thead><tr><th colspan="7" style="background:var(--bg-secondary);">Detalle del Lote ${lote} <button onclick="updateTablaLotes()" style="float:right; background:var(--accent-blue); color:white; border:none; padding:3px 10px; border-radius:4px; cursor:pointer;">← Volver</button></th></tr><tr>`;
        html += '<th>Fecha</th><th>DNI</th><th>Operario</th><th>Rend/Hr</th><th>Meta Mín</th><th>Horas</th><th>% Cumplimiento</th>';
        html += '</tr></thead><tbody>';

        data.forEach(row => {
            const color = row.pct_cumplimiento >= 100 ? '#2ecc71' : row.pct_cumplimiento >= 85 ? '#f39c12' : '#e74c3c';
            html += '<tr>';
            html += `<td>${row.fecha}</td>`;
            html += `<td>${row.dni}</td>`;
            html += `<td>${row.operario}</td>`;
            html += `<td>${row.rend_hr.toFixed(2)}</td>`;
            html += `<td>${row.meta_min.toFixed(2)}</td>`;
            html += `<td>${row.horas.toFixed(1)}</td>`;
            html += `<td style="color:${color}; font-weight:bold;">${row.pct_cumplimiento.toFixed(1)}%</td>`;
            html += '</tr>';
        });
    }

    html += '</tbody></table></div>';
    container.innerHTML = html;
}

// ============================================================
// TABLA POR TIPO — from dash/app.js (clickable rows)
// ============================================================

async function updateTablaTipos(tipo = null) {
    const params = getBaseParams();
    if (tipo) params.append('tipo', tipo);

    const res = await fetch(`${API_URL}/tabla_por_tipo?${params}`);
    const data = await res.json();

    const container = document.getElementById('tabla-tipos-container');

    if (!data || data.length === 0) {
        container.innerHTML = '<p style="text-align:center; padding: 2rem; color: #6b7085;">No hay datos disponibles</p>';
        return;
    }

    let html = '<div class="table-responsive"><table class="data-table">';

    if (!tipo) {
        html += '<thead><tr>';
        html += '<th>Clasificación</th><th>Operarios</th><th>Rend/Hr Prom</th><th>% del Total</th>';
        html += '</tr></thead><tbody>';

        data.forEach(row => {
            const colorMap = { 'AR': '#2ecc71', 'MR': '#f39c12', 'BR': '#e74c3c' };
            const color = colorMap[row.clasificacion] || '#9ba1b5';
            html += `<tr class="clickable-row" onclick="updateTablaTipos('${row.clasificacion}')">`;
            html += `<td style="color:${color}; font-weight:bold;">${row.clasificacion}</td>`;
            html += `<td>${row.operarios}</td>`;
            html += `<td>${row.rend_hr_prom.toFixed(2)}</td>`;
            html += `<td>${row.pct_total.toFixed(1)}%</td>`;
            html += '</tr>';
        });
    } else {
        html += `<thead><tr><th colspan="5" style="background:var(--bg-secondary);">Operarios con clasificación ${tipo} <button onclick="updateTablaTipos()" style="float:right; background:var(--accent-blue); color:white; border:none; padding:3px 10px; border-radius:4px; cursor:pointer;">← Volver</button></th></tr><tr>`;
        html += '<th>DNI</th><th>Operario</th><th>Rend/Hr Prom</th><th>Días</th><th>Horas Prom</th>';
        html += '</tr></thead><tbody>';

        data.forEach(row => {
            html += '<tr>';
            html += `<td>${row.dni}</td>`;
            html += `<td>${row.operario}</td>`;
            html += `<td>${(row.rend_hr_prom || row.rend_hr || 0).toFixed(2)}</td>`;
            html += `<td>${row.dias || 0}</td>`;
            html += `<td>${(row.horas_prom || row.horas || 0).toFixed(1)}</td>`;
            html += '</tr>';
        });
    }

    html += '</tbody></table></div>';
    container.innerHTML = html;
}

// ============================================================
// ADVANCED DASHBOARD UPDATE
// ============================================================

async function updateDashboardAdvanced() {
    await Promise.all([
        updateParetoLotes(),
        updateCorrelacionPersonas(),
        updateEvolucionClasificacion()
    ]);
}

// ============================================================
// EXPORT & UTILS
// ============================================================

async function downloadReport() {
    const params = getBaseParams();
    const mode = document.getElementById('export-mode')?.value || 'classic';
    params.append('mode', mode);

    try {
        const res = await fetch(`${API_URL}/export?${params}`);
        if (!res.ok) throw new Error("Export failed");
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `reporte_agri_${state.dates.start}_${state.dates.end}.xlsx`;
        a.click();
        URL.revokeObjectURL(url);
    } catch (e) {
        alert("Error generando reporte: " + e.message);
    }
}

async function downloadPDF() {
    const params = getBaseParams();
    try {
        const res = await fetch(`${API_URL}/generate_pdf?${params}`);
        if (!res.ok) throw new Error("PDF generation failed");
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `reporte_agri_${state.dates.start}_${state.dates.end}.pdf`;
        a.click();
        URL.revokeObjectURL(url);
    } catch (e) {
        alert("Error generando PDF: " + e.message);
    }
}

function showLoading(show) {
    const el = document.getElementById('loading-indicator');
    if (el) el.classList.toggle('hidden', !show);
}
