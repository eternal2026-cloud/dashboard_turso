import React from 'react';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import { useFetch } from '../hooks/useFetch';
import { apiAnalysis, apiZpropAnalysis } from '../api/client';
import type { Filters } from '../types';
import { AlertTriangle, Star } from 'lucide-react';

interface Props {
    filters: Filters;
}

export default function AnalisisPage({ filters }: Props) {
    const { startDate, endDate, labor } = filters;
    const [mode, setMode] = React.useState<'bajo_rendimiento' | 'estrellas'>('bajo_rendimiento');
    const [laborEstrella, setLaborEstrella] = React.useState('');
    const [minEff, setMinEff] = React.useState(1.0);

    // Bajo rendimiento analysis
    const analysis = useFetch(
        () => (mode === 'bajo_rendimiento' ? apiAnalysis(startDate, endDate, labor) : Promise.resolve([])),
        [startDate, endDate, labor, mode]
    );

    // Zprop / estrellas analysis
    const zprop = useFetch(
        () =>
            mode === 'estrellas' && laborEstrella
                ? apiZpropAnalysis(startDate, endDate, laborEstrella, minEff)
                : Promise.resolve({ data: [] }),
        [startDate, endDate, laborEstrella, minEff, mode]
    );

    const analysisColumns = [
        { key: 'DNI', label: 'DNI' },
        { key: 'Operario', label: 'Operario' },
        { key: 'Labor Actual', label: 'Labor Actual' },
        { key: '% Eficiencia Actual', label: '% Eff Actual', format: (v: number) => v ? `${v.toFixed(1)}%` : '-' },
        { key: 'Días Asist (Act)', label: 'Días Act' },
        { key: 'Labor Objetivo', label: 'Labor Objetivo' },
        { key: '% Eff Objetivo', label: '% Eff Obj', format: (v: number) => v ? `${v.toFixed(1)}%` : '-' },
        { key: 'Días Asist (Obj)', label: 'Días Obj' },
    ];

    const zpropColumns = [
        { key: 'DNI', label: 'DNI' },
        { key: 'Operario', label: 'Operario' },
        { key: 'labor_actual', label: 'Labor Actual' },
        { key: 'eff_estrella', label: '% Eff Estrella', format: (v: number) => v ? `${(v * 100).toFixed(1)}%` : '-' },
        { key: 'dias_estrella', label: 'Días Estrella' },
        { key: 'lote_actual', label: 'Lote Actual' },
        { key: 'supervisor', label: 'Supervisor' },
    ];

    return (
        <div className="page-analysis">
            <div className="analysis-mode-switch">
                <button
                    className={`mode-btn ${mode === 'bajo_rendimiento' ? 'active' : ''}`}
                    onClick={() => setMode('bajo_rendimiento')}
                >
                    <AlertTriangle size={16} /> Bajo Rendimiento
                </button>
                <button
                    className={`mode-btn ${mode === 'estrellas' ? 'active' : ''}`}
                    onClick={() => setMode('estrellas')}
                >
                    <Star size={16} /> Recuperar Talentos
                </button>
            </div>

            {mode === 'bajo_rendimiento' && (
                <ChartCard title="Análisis de Bajo Rendimiento" loading={analysis.loading}>
                    <DataTable
                        columns={analysisColumns}
                        data={analysis.data || []}
                        maxRows={100}
                        emptyMessage="No hay operarios con bajo rendimiento en el periodo seleccionado"
                    />
                </ChartCard>
            )}

            {mode === 'estrellas' && (
                <>
                    <div className="estrella-filters">
                        <div className="filter-group inline">
                            <label>Labor Estrella</label>
                            <input
                                type="text"
                                placeholder="Ej: COSECHA DE ESPARRAGO"
                                value={laborEstrella}
                                onChange={(e) => setLaborEstrella(e.target.value)}
                            />
                        </div>
                        <div className="filter-group inline">
                            <label>Min Eficiencia</label>
                            <input
                                type="number"
                                step="0.1"
                                min="0"
                                max="5"
                                value={minEff}
                                onChange={(e) => setMinEff(parseFloat(e.target.value) || 1)}
                            />
                        </div>
                    </div>
                    <ChartCard title="Talentos Desaprovechados" loading={zprop.loading}>
                        <DataTable
                            columns={zpropColumns}
                            data={zprop.data?.data || []}
                            maxRows={100}
                            emptyMessage="Ingresa una labor estrella y sube un archivo Zprop para identificar talentos"
                        />
                    </ChartCard>
                </>
            )}
        </div>
    );
}
