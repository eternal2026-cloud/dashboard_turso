import React from 'react';
import Plot from 'react-plotly.js';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import { useFetch } from '../hooks/useFetch';
import { apiEvolucion, apiTablaTipo, apiPromedioLote } from '../api/client';
import type { Filters } from '../types';

interface Props {
    filters: Filters;
}

export default function OperariosPage({ filters }: Props) {
    const { startDate, endDate, labor } = filters;
    const [selectedTipo, setSelectedTipo] = React.useState<string | undefined>();

    const evolucion = useFetch(
        () => apiEvolucion(startDate, endDate, labor),
        [startDate, endDate, labor]
    );

    const promedioLote = useFetch(
        () => apiPromedioLote(startDate, endDate, labor),
        [startDate, endDate, labor]
    );

    const tablaTipo = useFetch(
        () => apiTablaTipo(startDate, endDate, labor, selectedTipo),
        [startDate, endDate, labor, selectedTipo]
    );

    return (
        <div className="page-operarios">
            {/* Evolucion Rendimiento — Area chart AR/MR/BR % como pru.py */}
            <ChartCard
                title="Evolución de Clasificación (AR/MR/BR %)"
                loading={evolucion.loading}
                className="chart-full"
            >
                {evolucion.data && evolucion.data.length > 0 && (
                    <Plot
                        data={[
                            {
                                x: evolucion.data.map((d: any) => d.fecha),
                                y: evolucion.data.map((d: any) => d.AR),
                                type: 'scatter',
                                mode: 'lines',
                                name: 'Alto Rend. (AR)',
                                fill: 'tozeroy',
                                fillcolor: 'rgba(34,197,94,0.35)',
                                line: { color: '#22c55e', width: 2 },
                                stackgroup: 'one',
                            },
                            {
                                x: evolucion.data.map((d: any) => d.fecha),
                                y: evolucion.data.map((d: any) => d.MR),
                                type: 'scatter',
                                mode: 'lines',
                                name: 'Medio Rend. (MR)',
                                fill: 'tonexty',
                                fillcolor: 'rgba(245,158,11,0.35)',
                                line: { color: '#f59e0b', width: 2 },
                                stackgroup: 'one',
                            },
                            {
                                x: evolucion.data.map((d: any) => d.fecha),
                                y: evolucion.data.map((d: any) => d.BR),
                                type: 'scatter',
                                mode: 'lines',
                                name: 'Bajo Rend. (BR)',
                                fill: 'tonexty',
                                fillcolor: 'rgba(239,68,68,0.35)',
                                line: { color: '#ef4444', width: 2 },
                                stackgroup: 'one',
                            },
                        ]}
                        layout={{
                            autosize: true,
                            margin: { t: 20, r: 50, b: 40, l: 50 },
                            xaxis: { type: 'date' },
                            yaxis: { title: '% Personal', range: [0, 100] },
                            legend: { orientation: 'h', y: -0.2 },
                            plot_bgcolor: 'transparent',
                            paper_bgcolor: 'transparent',
                            font: { family: 'Inter', color: '#94a3b8' },
                            hovermode: 'x unified',
                        }}
                        config={{ responsive: true, displayModeBar: false }}
                        useResizeHandler
                        style={{ width: '100%', height: '100%' }}
                    />
                )}
            </ChartCard>

            {/* Promedio por Lote (operarios únicos) */}
            <ChartCard title="Promedio por Lote (Operarios Únicos)" loading={promedioLote.loading}>
                <DataTable
                    columns={[
                        { key: 'lote', label: 'Lote' },
                        { key: 'jefe_campo', label: 'Jefe de Campo' },
                        {
                            key: 'rendimiento_promedio',
                            label: 'Rend. Prom (kg/hr)',
                            format: (v: number) => v?.toFixed(2) ?? '-',
                        },
                        { key: 'operarios_unicos', label: 'Operarios Únicos' },
                    ]}
                    data={promedioLote.data || []}
                    maxRows={50}
                />
            </ChartCard>

            {/* Tabla por tipo */}
            <ChartCard title="Detalle por Tipo de Rendimiento" loading={tablaTipo.loading}>
                <div className="tipo-buttons">
                    {['AR', 'MR', 'BR'].map((tipo) => (
                        <button
                            key={tipo}
                            className={`tipo-btn ${selectedTipo === tipo ? 'active' : ''
                                } tipo-${tipo.toLowerCase()}`}
                            onClick={() => setSelectedTipo(selectedTipo === tipo ? undefined : tipo)}
                        >
                            {tipo === 'AR' ? 'Alto' : tipo === 'MR' ? 'Medio' : 'Bajo'}
                        </button>
                    ))}
                </div>
                <DataTable
                    columns={[
                        { key: 'operario', label: 'Operario' },
                        { key: 'dni', label: 'DNI' },
                        { key: 'labor', label: 'Labor' },
                        {
                            key: 'rendimiento_promedio',
                            label: 'Rend. Prom',
                            format: (v: number) => v?.toFixed(2) ?? '-',
                        },
                        { key: 'dias', label: 'Días' },
                        { key: 'clasificacion', label: 'Clasificación' },
                    ]}
                    data={tablaTipo.data || []}
                    maxRows={50}
                />
            </ChartCard>
        </div>
    );
}
