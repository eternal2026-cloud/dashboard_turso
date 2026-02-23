import React from 'react';
import Plot from 'react-plotly.js';
import KpiCard from '../components/KpiCard';
import ChartCard from '../components/ChartCard';
import { useFetch } from '../hooks/useFetch';
import { apiKPI, apiTrend, apiDistribution, apiWeather } from '../api/client';
import type { Filters } from '../types';

interface Props {
    filters: Filters;
}

export default function GeneralPage({ filters }: Props) {
    const { startDate, endDate, labor } = filters;

    const kpi = useFetch(
        () => apiKPI(startDate, endDate, labor),
        [startDate, endDate, labor]
    );

    const trend = useFetch(
        () => apiTrend(startDate, endDate, labor, 'metas'),
        [startDate, endDate, labor]
    );

    const dist = useFetch(
        () => apiDistribution(startDate, endDate, labor),
        [startDate, endDate, labor]
    );

    const weather = useFetch(() => apiWeather(), []);

    return (
        <div className="page-general">
            {/* KPI Row */}
            <div className="kpi-row">
                <KpiCard
                    title="Rendimiento Promedio"
                    value={kpi.data?.rendimiento ?? 0}
                    icon="rendimiento"
                    loading={kpi.loading}
                    suffix=" kg"
                />
                <KpiCard
                    title="Productividad/Hr"
                    value={kpi.data?.productividad ?? 0}
                    icon="productividad"
                    loading={kpi.loading}
                    suffix=" kg/hr"
                />
                <KpiCard
                    title="Total Operarios"
                    value={kpi.data?.operarios ?? 0}
                    icon="operarios"
                    loading={kpi.loading}
                />
                {weather.data?.daily && (
                    <KpiCard
                        title="Temp. Ica (Hoy)"
                        value={weather.data.daily.temperature_2m_max[weather.data.daily.temperature_2m_max.length - 1]}
                        suffix="°C"
                        loading={weather.loading}
                    />
                )}
            </div>

            {/* Charts Row */}
            <div className="charts-row">
                <ChartCard title="Tendencia de Producción" loading={trend.loading} className="chart-wide">
                    {trend.data && trend.data.length > 0 && (
                        <Plot
                            data={[
                                {
                                    x: trend.data.map((d: any) => d.date),
                                    y: trend.data.map((d: any) => d.rend_hr),
                                    type: 'scatter',
                                    mode: 'lines+markers',
                                    name: 'Rend/Hr',
                                    line: { color: '#6366f1', width: 2.5 },
                                    marker: { size: 5 },
                                },
                                ...(trend.data[0]?.meta_max !== undefined
                                    ? [
                                        {
                                            x: trend.data.map((d: any) => d.date),
                                            y: trend.data.map((d: any) => d.meta_max),
                                            type: 'scatter' as const,
                                            mode: 'lines' as const,
                                            name: 'Meta Max',
                                            line: { color: '#22c55e', width: 1.5, dash: 'dash' as const },
                                        },
                                        {
                                            x: trend.data.map((d: any) => d.date),
                                            y: trend.data.map((d: any) => d.meta_min),
                                            type: 'scatter' as const,
                                            mode: 'lines' as const,
                                            name: 'Meta Min',
                                            line: { color: '#ef4444', width: 1.5, dash: 'dash' as const },
                                        },
                                    ]
                                    : []),
                                {
                                    x: trend.data.map((d: any) => d.date),
                                    y: trend.data.map((d: any) => d.operarios),
                                    type: 'bar',
                                    name: 'Operarios',
                                    yaxis: 'y2',
                                    marker: { color: 'rgba(99,102,241,0.15)' },
                                },
                            ]}
                            layout={{
                                autosize: true,
                                margin: { t: 20, r: 50, b: 40, l: 50 },
                                xaxis: { type: 'date' },
                                yaxis: { title: 'Rend/Hr (kg)', side: 'left' },
                                yaxis2: { title: 'Operarios', overlaying: 'y', side: 'right' },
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

                <ChartCard title="Clasificación" loading={dist.loading} className="chart-narrow">
                    {dist.data && (
                        <Plot
                            key={`pie-${dist.data.AR}-${dist.data.MR}-${dist.data.BR}`}
                            data={[
                                {
                                    values: [dist.data.AR, dist.data.MR, dist.data.BR],
                                    labels: ['Alto Rend.', 'Medio Rend.', 'Bajo Rend.'],
                                    type: 'pie',
                                    hole: 0.55,
                                    marker: {
                                        colors: ['#22c55e', '#f59e0b', '#ef4444'],
                                    },
                                    textinfo: 'percent+label',
                                    textfont: { size: 11, color: '#e2e8f0' },
                                },
                            ]}
                            layout={{
                                width: undefined,
                                height: 270,
                                autosize: true,
                                margin: { t: 10, r: 10, b: 10, l: 10 },
                                showlegend: false,
                                plot_bgcolor: 'transparent',
                                paper_bgcolor: 'transparent',
                                font: { family: 'Inter', color: '#94a3b8' },
                                annotations: [
                                    {
                                        text: `${dist.data.total}`,
                                        showarrow: false,
                                        font: { size: 22, color: '#e2e8f0', family: 'Inter' },
                                    },
                                ],
                            }}
                            config={{ responsive: true, displayModeBar: false }}
                            useResizeHandler
                            style={{ width: '100%', height: '270px' }}
                        />
                    )}
                </ChartCard>
            </div>
        </div>
    );
}
