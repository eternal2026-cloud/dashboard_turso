const API_URL = "/api";

const state = {
    dates: { start: null, end: null },
    labor: "(TODAS)",
    analysis: {
        op_act: "Menor que (<)",
        val_act: 80,
        op_hist: "Menor o igual (<=)",
        val_hist: 100,
        filters: {}
    }
};

// Initialize Lucide icons
lucide.createIcons();

document.addEventListener("DOMContentLoaded", async () => {
    await initData();
    setupEventListeners();
    updateWeather(); // Load weather independently
});

/**
 * Temperatura RSI - Normalizado por min/max para visualizar cambios
 */
async function updateWeather() {
    try {
        const res = await fetch(`${API_URL}/weather`);
        const data = await res.json();

        if (!data.daily || !data.daily.time || data.daily.time.length === 0) {
            console.warn("No weather data available");
            return;
        }

        const dates = data.daily.time;
        const temps = data.daily.temperature_2m_max;

        // Calcular min/max para normalizar el rango (hace visible el cambio)
        const minTemp = Math.min(...temps);
        const maxTemp = Math.max(...temps);
        const range = maxTemp - minTemp;

        // Normalizar temperaturas a un rango 0-100 tipo RSI
        const tempsNormalized = temps.map(t => {
            if (range === 0) return 50; // Si no hay variación, centro
            return ((t - minTemp) / range) * 100;
        });

        // Trace de temperatura normalizada
        const trace = {
            x: dates,
            y: tempsNormalized,
            type: 'scatter',
            mode: 'lines',
            fill: 'tozeroy',
            fillcolor: 'rgba(255, 152, 0, 0.2)',
            line: {
                color: '#FF9800',
                width: 2.5,
                shape: 'spline'  // Suavizado
            },
            name: 'Temperatura',
            hovertemplate: '<b>%{x}</b><br>Temp: ' + temps.map((t, i) => t.toFixed(1) + '°C').join('<br>Temp: ') + '<extra></extra>',
            customdata: temps  // Guardar valores reales
        };

        // Zonas de temperatura (solo visuales en rango normalizado)
        const shapes = [
            {
                type: 'rect',
                xref: 'paper',
                x0: 0,
                x1: 1,
                y0: 70,
                y1: 100,
                fillcolor: 'rgba(244, 67, 54, 0.1)',
                line: { width: 0 },
                layer: 'below'
            },
            {
                type: 'rect',
                xref: 'paper',
                x0: 0,
                x1: 1,
                y0: 0,
                y1: 30,
                fillcolor: 'rgba(33, 150, 243, 0.1)',
                line: { width: 0 },
                layer: 'below'
            }
        ];

        // Línea central (50%)
        const centerLine = {
            type: 'line',
            xref: 'paper',
            x0: 0,
            x1: 1,
            y0: 50,
            y1: 50,
            line: {
                color: '#666',
                width: 1,
                dash: 'dot'
            }
        };

        shapes.push(centerLine);

        const layout = {
            shapes: shapes,
            xaxis: {
                visible: false,
                showgrid: false
            },
            yaxis: {
                range: [0, 100],
                title: {
                    text: `RSI Temp (${minTemp.toFixed(1)}° - ${maxTemp.toFixed(1)}°C)`,
                    font: { size: 10 }
                },
                tickfont: { size: 9 },
                showgrid: true,
                gridcolor: 'rgba(0,0,0,0.05)'
            },
            margin: { t: 10, r: 30, l: 55, b: 10 },
            paper_bgcolor: 'rgba(0,0,0,0)',
            plot_bgcolor: 'rgba(0,0,0,0)',
            height: 150,
            hovermode: 'x unified'
        };

        Plotly.newPlot('weather-chart', [trace], layout, { displayModeBar: false, responsive: true });

    } catch (e) {
        console.error("Error loading weather:", e);
    }
}


async function initData() {
    showLoading(true);
    try {
        await fetch(`${API_URL}/init`); // Ensure backend has loaded file
        const res = await fetch(`${API_URL}/filters`);
        const data = await res.json();

        // Populate inputs
        const startInput = document.getElementById("date-start");
        const endInput = document.getElementById("date-end");

        // Default dates
        state.dates.start = data.min_date;
        state.dates.end = data.max_date;

        startInput.value = data.min_date;
        endInput.value = data.max_date;
        startInput.min = data.min_date; startInput.max = data.max_date;
        endInput.min = data.min_date; endInput.max = data.max_date;

        populateSelect("labor-select", data.labors);
        populateSelect("labor-actual-filter", data.labors);
        populateSelect("labor-hist-filter", data.labors);

        await updateDashboard();

    } catch (e) {
        console.error("Init failed", e);
    }
    showLoading(false);
}

function populateSelect(id, options) {
    const sel = document.getElementById(id);
    sel.innerHTML = "";
    options.forEach(opt => {
        const el = document.createElement("option");
        el.value = opt;
        el.textContent = opt;
        sel.appendChild(el);
    });
    sel.value = "(TODAS)";
}

function setupEventListeners() {
    document.getElementById("date-start").addEventListener("change", (e) => { state.dates.start = e.target.value; updateDashboard(); });
    document.getElementById("date-end").addEventListener("change", (e) => { state.dates.end = e.target.value; updateDashboard(); });
    document.getElementById("labor-select").addEventListener("change", (e) => { state.labor = e.target.value; updateDashboard(); });

    // Analysis filters - Selects
    document.getElementById("op-act").addEventListener("change", updateAnalysis);
    document.getElementById("op-hist").addEventListener("change", updateAnalysis);
    document.getElementById("labor-actual-filter").addEventListener("change", updateAnalysis);
    document.getElementById("labor-hist-filter").addEventListener("change", updateAnalysis);

    // Filter Sliders
    const sValAct = document.getElementById("val-act");
    const dValAct = document.getElementById("val-act-display");
    sValAct.addEventListener("input", (e) => {
        dValAct.textContent = e.target.value + "%";
    });
    sValAct.addEventListener("change", updateAnalysis); // Update data on release

    const sValHist = document.getElementById("val-hist");
    const dValHist = document.getElementById("val-hist-display");
    sValHist.addEventListener("input", (e) => {
        dValHist.textContent = e.target.value + "%";
    });
    sValHist.addEventListener("change", updateAnalysis);

    // Chart toggle
    document.querySelectorAll('input[name="chart-type"]').forEach(r => {
        r.addEventListener("change", () => updateTrend());
    });

    // Export
    document.getElementById("btn-export").addEventListener("click", downloadReport);
}

async function updateDashboard() {
    showLoading(true);
    await Promise.all([
        updateKPIs(),
        updateTrend(),
        updateDistribution(),
        updateAnalysis()
    ]);
    showLoading(false);
}

function getBaseParams() {
    const params = new URLSearchParams({
        start_date: state.dates.start,
        end_date: state.dates.end,
        labor: state.labor
    });
    return params;
}

async function updateKPIs() {
    const res = await fetch(`${API_URL}/kpi?${getBaseParams()}`);
    const data = await res.json();

    document.getElementById("kpi-rend").textContent = data.rendimiento.toFixed(2);
    document.getElementById("kpi-prod").textContent = data.productividad.toFixed(2);
    document.getElementById("kpi-ops").textContent = data.operarios;
}

async function updateDistribution() {
    const res = await fetch(`${API_URL}/distribution?${getBaseParams()}`);
    const data = await res.json();

    const values = [data.AR, data.MR, data.BR];
    const labels = ["AR (Alto Rend)", "MR (Medio Rend)", "BR (Bajo Rend)"];
    const colors = ['#2E7D32', '#F9A825', '#C62828']; // Green, Yellow, Red
    const total = (data.AR || 0) + (data.MR || 0) + (data.BR || 0);

    const trace = {
        values: values,
        labels: labels,
        type: 'pie',
        marker: { colors: colors },
        textinfo: 'label+percent',
        hoverinfo: 'label+value',
        hole: 0.4
    };

    // Obtener dimensiones del contenedor
    const container = document.getElementById('pie-chart');
    const cWidth = container.offsetWidth || 350;
    const cHeight = container.offsetHeight || 300;

    const layout = {
        width: cWidth,
        height: cHeight,
        margin: { t: 10, b: 30, l: 10, r: 10 },
        showlegend: true,
        legend: { orientation: 'h', y: -0.05, font: { size: 11 } },
        paper_bgcolor: 'rgba(0,0,0,0)',
        annotations: [{
            text: `${total}`,
            showarrow: false,
            font: { size: 20, color: '#333', family: 'Outfit' }
        }]
    };

    Plotly.react('pie-chart', [trace], layout, { responsive: true, displayModeBar: false });
}

async function updateTrend() {
    const type = document.querySelector('input[name="chart-type"]:checked').value;
    const params = getBaseParams();
    params.append("type", type);

    const res = await fetch(`${API_URL}/trend?${params}`);
    const data = await res.json();

    renderTrendChart(data, type);
}

function renderTrendChart(data, type) {
    if (!data || data.length === 0) {
        Plotly.purge('trend-chart');
        return;
    }

    const x = data.map(d => d.date);
    const yRend = data.map(d => d.rend_hr);
    const yOps = data.map(d => d.operarios);

    const traces = [];

    // Main Line Chart (Top)
    traces.push({
        x: x, y: yRend, type: 'scatter', mode: 'lines+markers', name: 'Rend/Hr REAL',
        line: { color: '#1E88E5', width: 3 },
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
            fillcolor: 'rgba(128,128,128,0.2)', line: { width: 0 },
            showlegend: false, hoverinfo: "skip", xaxis: 'x', yaxis: 'y'
        });
    } else {
        const metaMax = data.map(d => d.meta_max);
        const metaMin = data.map(d => d.meta_min);

        traces.push({
            x: x, y: metaMax, type: 'scatter', mode: 'lines', line: { color: 'green', dash: 'dash' },
            name: 'Meta Max', xaxis: 'x', yaxis: 'y'
        });
        traces.push({
            x: x, y: metaMin, type: 'scatter', mode: 'lines', line: { color: 'red', dash: 'dash' },
            name: 'Meta Min', xaxis: 'x', yaxis: 'y'
        });
    }

    // Volume Bars (Bottom)
    traces.push({
        x: x, y: yOps, type: 'bar', name: 'Volumen Op.',
        marker: { color: 'rgba(198, 40, 40, 0.5)' },
        xaxis: 'x', yaxis: 'y2'
    });

    const layout = {
        grid: { rows: 2, columns: 1, pattern: 'coupled', roworder: 'top to bottom' },

        // Axis 1: Main Chart (Top 70%)
        yaxis: {
            title: 'Rendimiento',
            domain: [0.3, 1],
            autorange: true
        },

        // Axis 2: Volume (Bottom 20%)
        yaxis2: {
            title: 'Operarios',
            domain: [0, 0.2],
            showgrid: false,
            autorange: true
        },

        xaxis: {
            anchor: 'y2', // Shared X axis anchored to bottom chart
            title: 'Fecha'
        },

        margin: { t: 30, r: 20, l: 60, b: 40 },
        showlegend: true,
        legend: { orientation: 'h', y: 1.1, x: 0.1 },
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(0,0,0,0)'
    };

    Plotly.newPlot('trend-chart', traces, layout, { responsive: true, displayModeBar: false });
}

async function updateWeather() {
    try {
        const res = await fetch(`${API_URL}/weather`);
        if (!res.ok) throw new Error("Weather API Error");

        const json = await res.json();
        if (!json.daily) throw new Error("No daily data received");

        const dates = json.daily.time;
        const temps = json.daily.temperature_2m_max;

        // Temperature RSI-like Visualization
        const trace = {
            x: dates,
            y: temps,
            type: 'scatter',
            mode: 'lines',
            name: 'Temp Max',
            line: { color: '#FF5722', width: 3, shape: 'spline' },
            fill: 'tozeroy',
            fillcolor: 'rgba(255, 87, 34, 0.2)'
        };

        const layout = {
            margin: { t: 10, r: 20, l: 40, b: 30 },
            showlegend: false,
            yaxis: { title: '°C' },
            xaxis: { title: 'Fecha (14 días)' },
            paper_bgcolor: 'rgba(0,0,0,0)',
            plot_bgcolor: 'rgba(0,0,0,0)'
        };

        Plotly.newPlot('weather-chart', [trace], layout, { responsive: true, displayModeBar: false });

    } catch (e) {
        console.error("Weather load failed", e);
        document.getElementById("weather-chart").innerHTML = "<p style='text-align:center; padding-top:4rem; color:#666'>Datos del clima no disponibles</p>";
    }
}

async function updateAnalysis() {
    const params = getBaseParams();

    const sValAct = document.getElementById("val-act");
    const sValHist = document.getElementById("val-hist");

    // Add analysis specific params
    params.append("op_act", document.getElementById("op-act").value);
    params.append("val_act", sValAct.value / 100);

    params.append("op_hist", document.getElementById("op-hist").value);
    params.append("val_hist", sValHist.value / 100);

    params.append("labor_actual_filter", document.getElementById("labor-actual-filter").value);
    params.append("labor_hist_filter", document.getElementById("labor-hist-filter").value);

    const res = await fetch(`${API_URL}/analysis?${params}`);
    const data = await res.json();

    renderTable(data);
}

function renderTable(data) {
    const tbody = document.querySelector("#analysis-table tbody");
    document.getElementById("table-count").textContent = `${data.length} operarios`;

    tbody.innerHTML = "";

    if (data.length === 0) {
        tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; padding: 2rem;">No se encontraron resultados</td></tr>`;
        return;
    }

    data.forEach(row => {
        const tr = document.createElement("tr");
        const effAct = (row["% Eficiencia Actual"] * 100).toFixed(1);
        const effHist = (row["% Eff Histórica"] * 100).toFixed(1);

        // Dynamic color for efficiency
        const colorAct = effAct < 85 ? '#e53935' : (effAct < 100 ? '#fbc02d' : '#43a047');

        tr.innerHTML = `
            <td>${row.DNI}</td>
            <td>${row["Operario"]}</td>
            <td>${row["Labor Actual"]}</td>
            <td><span style="color:${colorAct}; font-weight:700">${effAct}%</span></td>
            <td>${row["Días Asist (Act)"]}</td>
            <td>${row["Mejor Labor Hist"]}</td>
            <td>${effHist}%</td>
            <td>${row["Días Asist (Hist)"]}</td>
        `;
        tbody.appendChild(tr);
    });
}

async function downloadReport() {
    const params = getBaseParams();

    const sValAct = document.getElementById("val-act");
    const sValHist = document.getElementById("val-hist");

    params.append("op_act", document.getElementById("op-act").value);
    params.append("val_act", sValAct.value / 100);
    params.append("op_hist", document.getElementById("op-hist").value);
    params.append("val_hist", sValHist.value / 100);
    params.append("labor_actual_filter", document.getElementById("labor-actual-filter").value);
    params.append("labor_hist_filter", document.getElementById("labor-hist-filter").value);
    params.append("column_mode", document.getElementById("export-mode").value);

    const btn = document.getElementById("btn-export");
    const originalText = btn.textContent;
    btn.textContent = "Generando...";
    btn.disabled = true;

    try {
        const response = await fetch(`${API_URL}/export?${params.toString()}`);
        if (!response.ok) throw new Error("Error en la descarga");

        const contentType = response.headers.get("content-type");
        if (contentType && contentType.indexOf("application/json") !== -1) {
            const error = await response.json();
            throw new Error(error.detail || "Error en el servidor");
        }

        const blob = await response.blob();

        // Validation: Check if blob is too small (likely error text)
        if (blob.size < 100) {
            console.warn("Downloaded file is too small, likely an error.");
            // Optional: read it as text to debug?
        }

        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        // Force filename
        a.download = "Reporte_Agricola_Inteligente.xlsx";
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        a.remove();
    } catch (error) {
        console.error("Download failed:", error);
        alert("Hubo un error al generar el reporte.");
    } finally {
        btn.textContent = originalText;
        btn.disabled = false;
    }
}

function showLoading(show) {
    const el = document.getElementById("loading-indicator");
    if (show) el.classList.remove("hidden");
    else el.classList.add("hidden");
}

// ============================================================
// NUEVAS FUNCIONES ANALÍTICAS
// ============================================================

async function updateCumplimientoLotes() {
    /**
     * Gráfico de cumplimiento por lote
     * Barras con colores verde/rojo según >100% o <100%
     * Línea horizontal de referencia al 100%
     */
    const params = getBaseParams();
    const res = await fetch(`${API_URL}/cumplimiento_lotes?${params}`);
    const data = await res.json();

    if (!data || data.length === 0) {
        document.getElementById('cumplimiento-chart').innerHTML = '<p style="text-align:center; padding: 2rem;">No hay datos disponibles</p>';
        return;
    }

    const lotes = data.map(d => d.lote);
    const cumplimiento = data.map(d => d.cumplimiento_pct);

    // Colores: verde si >=100%, rojo si <100%
    const colors = cumplimiento.map(val => val >= 100 ? '#2E7D32' : '#C62828');

    const trace = {
        x: lotes,
        y: cumplimiento,
        type: 'bar',
        name: '% Cumplimiento',
        marker: { color: colors },
        text: cumplimiento.map(v => v.toFixed(1) + '%'),
        textposition: 'outside',
        hovertemplate: 'Lote: %{x}<br>Cumplimiento: %{y:.1f}%<extra></extra>'
    };

    // Línea de referencia al 100%
    const refLine = {
        x: lotes,
        y: new Array(lotes.length).fill(100),
        type: 'scatter',
        mode: 'lines',
        name: 'Meta 100%',
        line: { color: 'black', width: 2, dash: 'dash' }
    };

    const layout = {
        title: '% Cumplimiento por Lote',
        xaxis: { title: 'Lote' },
        yaxis: { title: '% Cumplimiento' },
        showlegend: true,
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(0,0,0,0)',
        margin: { t: 50, r: 30, l: 60, b: 80 }
    };

    Plotly.newPlot('cumplimiento-chart', [trace, refLine], layout, { responsive: true, displayModeBar: false });
}

async function updateCorrelacionPersonas() {
    /**
     * Scatter plot: Personas únicas vs Producción promedio
     * Con línea de tendencia
     */
    const params = getBaseParams();
    const res = await fetch(`${API_URL}/correlacion_personas?${params}`);
    const data = await res.json();

    if (!data || data.length === 0) {
        document.getElementById('correlacion-chart').innerHTML = '<p style="text-align:center; padding: 2rem;">No hay datos disponibles</p>';
        return;
    }

    const personas = data.map(d => d.personas_unicas);
    const produccion = data.map(d => d.produccion_promedio);

    // Calcular correlación
    const n = personas.length;
    const sum_x = personas.reduce((a, b) => a + b, 0);
    const sum_y = produccion.reduce((a, b) => a + b, 0);
    const sum_xy = personas.reduce((sum, x, i) => sum + x * produccion[i], 0);
    const sum_x2 = personas.reduce((sum, x) => sum + x * x, 0);
    const sum_y2 = produccion.reduce((sum, y) => sum + y * y, 0);

    const correlation = (n * sum_xy - sum_x * sum_y) /
        Math.sqrt((n * sum_x2 - sum_x * sum_x) * (n * sum_y2 - sum_y * sum_y));

    // Preparar datos con lotes
    const lotes = data.map(d => d.lote || '?');

    const scatter = {
        x: personas,
        y: produccion,
        mode: 'markers+text',
        type: 'scatter',
        name: 'Lotes',
        text: lotes,  // LABELS DE LOTE VISIBLES
        textposition: 'top center',
        textfont: {
            size: 10,
            color: '#C62828',
            family: 'Outfit, sans-serif',
            weight: 'bold'
        },
        marker: {
            size: 13,
            color: '#1976D2',
            opacity: 0.7,
            line: {
                color: 'white',
                width: 2
            }
        },
        hovertemplate: 'Lote: %{text}<br>Personas: %{x}<br>Producción: %{y:.2f}<extra></extra>'
    };

    // Línea de tendencia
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
        line: { color: '#C62828', width: 2.5, dash: 'dash' }
    };

    const layout = {
        title: {
            text: `Correlación Personas vs Producción (r=${correlation.toFixed(3)})`,
            font: { size: 15 }
        },
        xaxis: { title: 'Personas Únicas Asistentes' },
        yaxis: { title: 'Producción Promedio (Rend/Hr)' },
        showlegend: true,
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(0,0,0,0)',
        margin: { t: 60, r: 30, l: 70, b: 60 }
    };

    Plotly.newPlot('correlacion-chart', [scatter, trendLine], layout, { responsive: true, displayModeBar: false });
}

async function updateParetoLotes() {
    /**
     * Gráfico Pareto 80/20
     * Barras de producción + línea acumulada
     */
    const params = getBaseParams();
    const res = await fetch(`${API_URL}/pareto_lotes?${params}`);
    const data = await res.json();

    if (!data || data.length === 0) {
        document.getElementById('pareto-chart').innerHTML = '<p style="text-align:center; padding: 2rem;">No hay datos disponibles</p>';
        return;
    }

    const lotes = data.map(d => d.lote);
    const produccion = data.map(d => d.produccion);
    const cumsum = data.map(d => d.cumsum_pct);

    const bars = {
        x: lotes,
        y: produccion,
        type: 'bar',
        name: 'Producción',
        marker: { color: '#1976D2', opacity: 0.7 },
        yaxis: 'y',
        hovertemplate: 'Lote: %{x}<br>Producción: %{y:.0f}<extra></extra>'
    };

    const line = {
        x: lotes,
        y: cumsum,
        type: 'scatter',
        mode: 'lines+markers',
        name: '% Acumulado',
        line: { color: '#C62828', width: 3 },
        marker: { size: 8 },
        yaxis: 'y2',
        hovertemplate: '%{y:.1f}%<extra></extra>'
    };

    // Línea de referencia 80%
    const ref80 = {
        x: lotes,
        y: new Array(lotes.length).fill(80),
        type: 'scatter',
        mode: 'lines',
        name: '80% Pareto',
        line: { color: 'red', width: 2, dash: 'dot' },
        yaxis: 'y2'
    };

    const layout = {
        title: 'Análisis Pareto 80/20 - Lotes',
        xaxis: { title: 'Lote' },
        yaxis: {
            title: 'Producción Total',
            side: 'left'
        },
        yaxis2: {
            title: '% Acumulado',
            overlaying: 'y',
            side: 'right',
            range: [0, 105]
        },
        showlegend: true,
        legend: { x: 0.7, y: 1.1, orientation: 'h' },
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(0,0,0,0)',
        margin: { t: 50, r: 70, l: 70, b: 80 }
    };

    Plotly.newPlot('pareto-chart', [bars, line, ref80], layout, { responsive: true, displayModeBar: false });
}

async function updateEvolucionClasificacion() {
    /**
     * Evolución temporal del rendimiento promedio real con metas y operarios
     * Estilo financiero: línea principal + metas + barras de volumen
     */
    const params = getBaseParams();
    const res = await fetch(`${API_URL}/evolucion_clasificacion?${params}`);
    const data = await res.json();

    if (!data || data.length === 0) {
        document.getElementById('evolucion-chart').innerHTML = '<p style="text-align:center; padding: 2rem;">No hay datos disponibles</p>';
        return;
    }

    const fechas = data.map(d => d.fecha);
    const rendimiento = data.map(d => d.rendimiento_promedio);
    const metaMin = data.map(d => d.meta_min);
    const metaMax = data.map(d => d.meta_max);
    const operarios = data.map(d => d.operarios);

    const traces = [];

    // Línea principal de rendimiento
    traces.push({
        x: fechas, y: rendimiento,
        type: 'scatter', mode: 'lines+markers',
        name: 'Rend/Hr Promedio',
        line: { color: '#1E88E5', width: 3 },
        marker: { size: 6 },
        yaxis: 'y'
    });

    // Meta máxima
    traces.push({
        x: fechas, y: metaMax,
        type: 'scatter', mode: 'lines',
        name: 'Meta Max',
        line: { color: '#2E7D32', width: 1.5, dash: 'dash' },
        yaxis: 'y'
    });

    // Meta mínima
    traces.push({
        x: fechas, y: metaMin,
        type: 'scatter', mode: 'lines',
        name: 'Meta Min',
        line: { color: '#C62828', width: 1.5, dash: 'dash' },
        yaxis: 'y'
    });

    // Barras de operarios (volumen)
    traces.push({
        x: fechas, y: operarios,
        type: 'bar',
        name: 'Operarios',
        marker: { color: 'rgba(198, 40, 40, 0.3)' },
        yaxis: 'y2'
    });

    const layout = {
        title: 'Evolución del Rendimiento Promedio',
        grid: { rows: 2, columns: 1, pattern: 'coupled', roworder: 'top to bottom' },
        yaxis: {
            title: 'Rend/Hr (kg)',
            domain: [0.3, 1],
            autorange: true
        },
        yaxis2: {
            title: 'Operarios',
            domain: [0, 0.2],
            showgrid: false,
            autorange: true
        },
        xaxis: {
            anchor: 'y2',
            title: 'Fecha'
        },
        showlegend: true,
        legend: { x: 0, y: 1.12, orientation: 'h' },
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(0,0,0,0)',
        margin: { t: 50, r: 30, l: 60, b: 40 }
    };

    Plotly.newPlot('evolucion-chart', traces, layout, { responsive: true, displayModeBar: false });
}

async function updateTablaLotes(lote = null) {
    /**
     * Tabla clickeable de lotes
     * Si lote es null, muestra resumen
     * Si lote está definido, muestra detalle
     */
    const params = getBaseParams();
    if (lote) params.append('lote', lote);

    const res = await fetch(`${API_URL}/tabla_por_lote?${params}`);
    const data = await res.json();

    const container = document.getElementById('tabla-lotes-container');

    if (!data || data.length === 0) {
        container.innerHTML = '<p style="text-align:center; padding: 2rem;">No hay datos disponibles</p>';
        return;
    }

    // Crear tabla HTML
    let html = '<div class="table-responsive"><table class="data-table">';

    if (!lote) {
        // Vista resumen
        html += '<thead><tr>';
        html += '<th>Lote</th><th>Operarios</th><th>Rend/Hr Prom</th><th>Meta Mín</th><th>% Cumplimiento</th><th>Días</th>';
        html += '</tr></thead><tbody>';

        data.forEach(row => {
            const color = row.pct_cumplimiento >= 100 ? '#2E7D32' : row.pct_cumplimiento >= 85 ? '#F9A825' : '#C62828';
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
        // Vista detalle
        html += `<thead><tr><th colspan="7" style="background:#e3f2fd;">Detalle del Lote ${lote} <button onclick="updateTablaLotes()" style="float:right;">← Volver</button></th></tr><tr>`;
        html += '<th>Fecha</th><th>DNI</th><th>Operario</th><th>Rend/Hr</th><th>Meta Mín</th><th>Horas</th><th>% Cumplimiento</th>';
        html += '</tr></thead><tbody>';

        data.forEach(row => {
            const color = row.pct_cumplimiento >= 100 ? '#2E7D32' : row.pct_cumplimiento >= 85 ? '#F9A825' : '#C62828';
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

async function updateTablaTipos(tipo = null) {
    /**
     * Tabla clickeable por tipo de rendimiento
     */
    const params = getBaseParams();
    if (tipo) params.append('tipo', tipo);

    const res = await fetch(`${API_URL}/tabla_por_tipo?${params}`);
    const data = await res.json();

    const container = document.getElementById('tabla-tipos-container');

    if (!data || data.length === 0) {
        container.innerHTML = '<p style="text-align:center; padding: 2rem;">No hay datos disponibles</p>';
        return;
    }

    let html = '<div class="table-responsive"><table class="data-table">';

    if (!tipo) {
        // Vista resumen
        html += '<thead><tr>';
        html += '<th>Tipo</th><th>Total Operarios</th><th>Rend/Hr Prom</th><th>Horas Prom</th><th>% Eficiencia Prom</th>';
        html += '</tr></thead><tbody>';

        data.forEach(row => {
            const colorMap = { 'AR': '#2E7D32', 'MR': '#F9A825', 'BR': '#C62828' };
            const color = colorMap[row.tipo] || '#666';
            html += `<tr class="clickable-row" onclick="updateTablaTipos('${row.tipo}')">`;
            html += `<td style="color:${color}; font-weight:bold;">${row.tipo}</td>`;
            html += `<td>${row.total_operarios}</td>`;
            html += `<td>${row.rend_hr_prom.toFixed(2)}</td>`;
            html += `<td>${row.horas_prom.toFixed(1)}</td>`;
            html += `<td>${row.pct_eficiencia_prom.toFixed(1)}%</td>`;
            html += '</tr>';
        });
    } else {
        // Vista detalle
        html += `<thead><tr><th colspan="7" style="background:#e3f2fd;">Operarios tipo ${tipo} <button onclick="updateTablaTipos()" style="float:right;">← Volver</button></th></tr><tr>`;
        html += '<th>DNI</th><th>Operario</th><th>Rend/Hr Prom</th><th>Meta Mín</th><th>Horas Total</th><th>Días</th><th>% Eficiencia</th>';
        html += '</tr></thead><tbody>';

        data.forEach(row => {
            html += '<tr>';
            html += `<td>${row.dni}</td>`;
            html += `<td>${row.operario}</td>`;
            html += `<td>${row.rend_hr_prom.toFixed(2)}</td>`;
            html += `<td>${row.meta_min.toFixed(2)}</td>`;
            html += `<td>${row.horas_total.toFixed(1)}</td>`;
            html += `<td>${row.dias}</td>`;
            html += `<td>${row.pct_eficiencia.toFixed(1)}%</td>`;
            html += '</tr>';
        });
    }

    html += '</tbody></table></div>';
    container.innerHTML = html;
}

async function downloadPDF() {
    /**
     * Descargar PDF con gráficos y análisis
     */
    const btn = document.getElementById('btn-download-pdf');
    const originalText = btn.innerHTML;
    btn.innerHTML = '<i data-lucide="loader-2"></i> Generando PDF...';
    btn.disabled = true;

    try {
        const params = getBaseParams();
        const response = await fetch(`${API_URL}/generate_pdf?${params}`);

        if (!response.ok) {
            throw new Error('Error al generar PDF');
        }

        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `Reporte_Productividad_Ica_${state.dates.start}_al_${state.dates.end}.pdf`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        a.remove();

    } catch (error) {
        console.error('Error descargando PDF:', error);
        alert('Hubo un error al generar el PDF. Por favor intenta nuevamente.');
    } finally {
        btn.innerHTML = originalText;
        btn.disabled = false;
        lucide.createIcons(); // Recrear iconos
    }
}

/**
 * Actualizar dashboard completo con nuevos gráficos
 */
async function updateDashboardAdvanced() {
    showLoading(true);
    await Promise.all([
        updateCumplimientoLotes(),
        updateCorrelacionPersonas(),
        updateParetoLotes(),
        updateEvolucionClasificacion(),
        updateTablaLotes(),
        updateTablaTipos()
    ]);
    showLoading(false);
}


// ============================================================
// VALIDADOR DE RETIROS
// ============================================================

let validadorData = { detalle: [], resumen_jefes: [], resumen_ejecutivo: [], reincidentes: [] };

function handleValidadorDrop(event) {
    event.preventDefault();
    event.currentTarget.classList.remove('drop-zone-active');
    const files = Array.from(event.dataTransfer.files).filter(
        f => f.name.endsWith('.xlsx') || f.name.endsWith('.xls')
    );
    if (files.length > 0) processValidadorFiles(files);
}

function handleValidadorFileInput(event) {
    const files = Array.from(event.target.files || []);
    if (files.length > 0) processValidadorFiles(files);
}

async function processValidadorFiles(files) {
    const statusEl = document.getElementById('validador-status');
    statusEl.style.display = 'block';
    statusEl.className = 'upload-status';
    statusEl.textContent = `Subiendo ${files.length} archivo(s)...`;

    try {
        // Step 1: Upload
        const formData = new FormData();
        files.forEach(f => formData.append('files', f));
        const uploadRes = await fetch(`${API_URL}/validador/upload_listas`, { method: 'POST', body: formData });
        if (!uploadRes.ok) throw new Error('Error en la subida');

        // Step 2: Process
        statusEl.textContent = 'Procesando contra Data Maestra...';
        const procRes = await fetch(`${API_URL}/validador/procesar`, { method: 'POST' });
        if (!procRes.ok) throw new Error('Error en el procesamiento');
        const result = await procRes.json();

        validadorData = result;
        const total = result.detalle?.length || 0;
        const reincidentes = result.reincidentes?.length || 0;

        statusEl.className = 'upload-status success';
        statusEl.textContent = `✅ ${total} registros procesados — ${reincidentes} reincidentes encontrados`;

        // Show results
        document.getElementById('validador-results').style.display = 'block';
        renderValidadorTable('detalle');
        renderValidadorTable('resumen');
        renderValidadorTable('ejecutivo');
        renderValidadorTable('reincidentes');
        lucide.createIcons();

    } catch (err) {
        statusEl.className = 'upload-status error';
        statusEl.textContent = `❌ Error: ${err.message}`;
    }
}

function switchValidadorTab(tabName) {
    document.querySelectorAll('.vtab').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.vtab-content').forEach(c => c.classList.remove('active'));
    document.querySelector(`.vtab[data-vtab="${tabName}"]`).classList.add('active');
    document.getElementById(`vtab-${tabName}`).classList.add('active');
}

function renderValidadorTable(type) {
    let containerId, data, columns;

    switch (type) {
        case 'detalle':
            containerId = 'validador-detalle-container';
            data = validadorData.detalle || [];
            columns = [
                { key: 'ORG_Fecha', label: 'Fecha Lista' },
                { key: 'ORG_Nombre', label: 'Nombre' },
                { key: 'DNI', label: 'DNI' },
                { key: 'ORG_Labor', label: 'Labor (Lista)' },
                { key: 'ORG_Lote', label: 'Lote (Lista)' },
                { key: 'ORG_Jefe', label: 'Jefe (Lista)' },
                { key: 'RES_Fecha', label: 'Fecha Análisis' },
                { key: 'RES_Labor', label: 'Labor (Día Sig)' },
                { key: 'RES_Lote', label: 'Lote (Día Sig)' },
                { key: 'RES_Jefe', label: 'Jefe (Día Sig)' },
                { key: 'Retiro_Proyectado', label: 'Proyectado' },
                { key: 'Retiro_No_Ejec_Mismo_Lote', label: 'No Ejec Mismo Lote' },
                { key: 'Retiro_No_Ejec_Diferente_Lote', label: 'No Ejec Dif Lote' },
            ];
            break;
        case 'resumen':
            containerId = 'validador-resumen-container';
            data = validadorData.resumen_jefes || [];
            columns = [
                { key: 'ORG_Jefe', label: 'Jefe' },
                { key: 'Retiro_Proyectado', label: 'Proyectados' },
                { key: 'Retiro_No_Ejec_Mismo_Lote', label: 'No Ejec (Mismo Lote)' },
                { key: 'Retiro_No_Ejec_Diferente_Lote', label: 'No Ejec (Dif Lote)' },
                { key: 'pct_cump_jefe', label: '% Cump. Jefe' },
                { key: 'pct_cump_talento', label: '% Cump. Talento' },
            ];
            break;
        case 'ejecutivo':
            containerId = 'validador-ejecutivo-container';
            data = validadorData.resumen_ejecutivo || [];
            columns = [
                { key: 'ORG_Fecha', label: 'Fecha' },
                { key: 'ORG_Labor', label: 'Labor' },
                { key: 'ORG_Jefe', label: 'Jefe' },
                { key: 'ORG_Lote', label: 'Lote' },
                { key: 'Retiro_Proyectado', label: 'Proyectados' },
                { key: 'Retiro_No_Ejec_Mismo_Lote', label: 'No Ejec Mismo' },
                { key: 'Retiro_No_Ejec_Diferente_Lote', label: 'No Ejec Dif' },
                { key: 'pct_cump_jefe', label: '% Cump Jefe' },
                { key: 'pct_cump_talento', label: '% Cump Talento' },
            ];
            break;
        case 'reincidentes':
            containerId = 'validador-reincidentes-container';
            data = validadorData.reincidentes || [];
            columns = [
                { key: 'DNI', label: 'DNI' },
                { key: 'ORG_Nombre', label: 'Nombre' },
                { key: 'veces_reincidio', label: 'Veces Reincidió' },
                { key: 'Labor_Actual_Zprop', label: 'Labor Actual (Zprop)' },
                { key: 'Lote_Actual_Zprop', label: 'Lote Actual (Zprop)' },
                { key: 'Jefe_Campo_Zprop', label: 'Jefe de Campo' },
                { key: 'Asistente_Zprop', label: 'Asistente (Zprop)' },
            ];
            break;
    }

    const container = document.getElementById(containerId);
    if (!data || data.length === 0) {
        container.innerHTML = '<p style="text-align:center; padding:2rem; color:#888;">No hay datos para mostrar</p>';
        return;
    }

    let html = '<div class="table-responsive"><table class="data-table"><thead><tr>';
    columns.forEach(col => { html += `<th>${col.label}</th>`; });
    html += '</tr></thead><tbody>';

    data.slice(0, 200).forEach(row => {
        html += '<tr>';
        columns.forEach(col => {
            let val = row[col.key] ?? '';
            // Format percentage columns
            if (col.key.startsWith('pct_') && typeof val === 'number') {
                val = val.toFixed(1) + '%';
            }
            // Highlight retiro columns
            if (col.key === 'Retiro_Proyectado' && val === 1) {
                html += `<td style="color:#2E7D32;font-weight:bold;">✔</td>`;
            } else if ((col.key === 'Retiro_No_Ejec_Mismo_Lote' || col.key === 'Retiro_No_Ejec_Diferente_Lote') && val === 1) {
                html += `<td style="color:#C62828;font-weight:bold;">✘</td>`;
            } else {
                html += `<td>${val}</td>`;
            }
        });
        html += '</tr>';
    });

    if (data.length > 200) {
        html += `<tr><td colspan="${columns.length}" style="text-align:center;color:#888;">... y ${data.length - 200} registros más (descarga Excel para ver todos)</td></tr>`;
    }

    html += '</tbody></table></div>';
    container.innerHTML = html;
}

function downloadValidadorExcel() {
    window.open(`${API_URL}/validador/export_excel`, '_blank');
}
