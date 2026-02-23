import React from 'react';
import Plot from 'react-plotly.js';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import { useFetch } from '../hooks/useFetch';
import { apiCumplimientoLotes, apiCorrelacion, apiPareto, apiTablaLote } from '../api/client';
import type { Filters } from '../types';

interface Props {
    filters: Filters;
}

export default function LotesPage({ filters }: Props) {
    const { startDate, endDate, labor } = filters;
    const [selectedLote, setSelectedLote] = React.useState<string | undefined>();

    const cumpl = useFetch(
        () => apiCumplimientoLotes(startDate, endDate, labor),
        [startDate, endDate, labor]
    );

    const corr = useFetch(
        () => apiCorrelacion(startDate, endDate, labor),
        [startDate, endDate, labor]
    );

    const pareto = useFetch(
        () => apiPareto(startDate, endDate, labor),
        [startDate, endDate, labor]
    );

    const tablaLote = useFetch(
        () => apiTablaLote(startDate, endDate, labor, selectedLote),
        [startDate, endDate, labor, selectedLote]
    );

    return (
        <div className="page-lotes">
            <div className="charts-row">
                {/* Cumplimiento */}
                <ChartCard title="Cumplimiento por Lote" loading={cumpl.loading} className="chart-wide">
                    {cumpl.data && cumpl.data.length > 0 && (
                        <Plot
                            data={[
                                {
                                    x: cumpl.data.map((d: any) => d.lote || d.Lote || ''),
                                    y: cumpl.data.map((d: any) => d.cumplimiento_pct ?? d.pct_cumplimiento ?? 0),
                                    type: 'bar',
                                    marker: {
                                        color: cumpl.data.map((d: any) => {
                                            const pct = d.cumplimiento_pct ?? d.pct_cumplimiento ?? 0;
                                            return pct >= 80 ? '#22c55e' : pct >= 50 ? '#f59e0b' : '#ef4444';
                                        }),
                                        line: { width: 0 },
                                    },
                                },
                            ]}
                            layout={{
                                autosize: true,
                                margin: { t: 10, r: 20, b: 60, l: 50 },
                                xaxis: { title: 'Lote', tickangle: -45 },
                                yaxis: { title: '% Cumplimiento', range: [0, 100] },
                                plot_bgcolor: 'transparent',
                                paper_bgcolor: 'transparent',
                                font: { family: 'Inter', color: '#94a3b8' },
                                shapes: [
                                    {
                                        type: 'line',
                                        x0: 0, x1: 1, xref: 'paper',
                                        y0: 80, y1: 80,
                                        line: { color: '#22c55e', width: 1.5, dash: 'dash' },
                                    },
                                ],
                            }}
                            config={{ responsive: true, displayModeBar: false }}
                            useResizeHandler
                            style={{ width: '100%', height: '100%' }}
                        />
                    )}
                </ChartCard>

                {/* Pareto */}
                <ChartCard title="Pareto 80/20" loading={pareto.loading} className="chart-narrow">
                    {pareto.data && pareto.data.length > 0 && (
                        <Plot
                            data={[
                                {
                                    x: pareto.data.map((d: any) => d.lote || d.Lote || ''),
                                    y: pareto.data.map((d: any) => d.produccion ?? d.rendimiento ?? 0),
                                    type: 'bar',
                                    name: 'Producción',
                                    marker: { color: '#6366f1' },
                                },
                                {
                                    x: pareto.data.map((d: any) => d.lote || d.Lote || ''),
                                    y: pareto.data.map((d: any) => d.cumsum_pct ?? d.pct_acumulado ?? 0),
                                    type: 'scatter',
                                    mode: 'lines+markers',
                                    name: '% Acumulado',
                                    yaxis: 'y2',
                                    line: { color: '#f59e0b', width: 2 },
                                    marker: { size: 5 },
                                },
                            ]}
                            layout={{
                                autosize: true,
                                margin: { t: 10, r: 50, b: 60, l: 50 },
                                xaxis: { tickangle: -45 },
                                yaxis: { title: 'Producción' },
                                yaxis2: { title: '% Acumulado', overlaying: 'y', side: 'right', range: [0, 105] },
                                showlegend: false,
                                plot_bgcolor: 'transparent',
                                paper_bgcolor: 'transparent',
                                font: { family: 'Inter', color: '#94a3b8' },
                                shapes: [
                                    {
                                        type: 'line',
                                        x0: 0, x1: 1, xref: 'paper',
                                        y0: 80, y1: 80, yref: 'y2',
                                        line: { color: '#ef4444', width: 1, dash: 'dash' },
                                    },
                                ],
                            }}
                            config={{ responsive: true, displayModeBar: false }}
                            useResizeHandler
                            style={{ width: '100%', height: '100%' }}
                        />
                    )}
                </ChartCard>
            </div>

            {/* Correlacion */}
            <div className="charts-row">
                <ChartCard title="Correlación Personas vs Producción" loading={corr.loading} className="chart-full">
                    {corr.data && corr.data.length > 0 && (
                        <Plot
                            data={[
                                {
                                    x: corr.data.map((d: any) => d.fecha),
                                    y: corr.data.map((d: any) => d.produccion_promedio ?? d.rendimiento_promedio ?? 0),
                                    type: 'scatter',
                                    mode: 'lines+markers',
                                    name: 'Producción Prom',
                                    line: { color: '#6366f1', width: 2 },
                                },
                                {
                                    x: corr.data.map((d: any) => d.fecha),
                                    y: corr.data.map((d: any) => d.personas_unicas ?? d.operarios ?? 0),
                                    type: 'bar',
                                    name: 'Personas',
                                    yaxis: 'y2',
                                    marker: { color: 'rgba(99,102,241,0.15)' },
                                },
                            ]}
                            layout={{
                                autosize: true,
                                margin: { t: 10, r: 50, b: 40, l: 50 },
                                xaxis: { type: 'date' },
                                yaxis: { title: 'Producción' },
                                yaxis2: { title: 'Personas', overlaying: 'y', side: 'right' },
                                legend: { orientation: 'h', y: -0.2 },
                                plot_bgcolor: 'transparent',
                                paper_bgcolor: 'transparent',
                                font: { family: 'Inter', color: '#94a3b8' },
                            }}
                            config={{ responsive: true, displayModeBar: false }}
                            useResizeHandler
                            style={{ width: '100%', height: '100%' }}
                        />
                    )}
                </ChartCard>
            </div>

            {/* Tabla por lote */}
            <ChartCard title="Detalle por Lote" loading={tablaLote.loading}>
                <DataTable
                    columns={[
                        { key: 'lote', label: 'Lote' },
                        { key: 'fecha', label: 'Fecha' },
                        { key: 'promedio_rend', label: 'Rend. Prom', format: (v: number) => v?.toFixed(2) ?? '-' },
                        { key: 'total_operarios', label: 'Operarios' },
                    ]}
                    data={tablaLote.data || []}
                    onRowClick={(row) => setSelectedLote(row.lote)}
                    maxRows={50}
                />
            </ChartCard>
        </div>
    );
}
