import React from 'react';
import type { Filters, FiltersResponse } from '../types';
import { apiExportExcel, apiExportPDF, apiUploadZprop } from '../api/client';
import { Download, FileText, Upload, Calendar, Filter, Database, Zap } from 'lucide-react';

interface SidebarProps {
    filters: Filters;
    filtersData: FiltersResponse | null;
    onFilterChange: (key: keyof Filters, value: string) => void;
    loading: boolean;
}

function downloadBlob(blob: Blob, filename: string) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
}

export default function Sidebar({ filters, filtersData, onFilterChange, loading }: SidebarProps) {
    const [exporting, setExporting] = React.useState(false);

    const handleExportExcel = async () => {
        setExporting(true);
        try {
            const blob = await apiExportExcel(filters.startDate, filters.endDate, filters.labor);
            downloadBlob(blob, 'Reporte_Agricola.xlsx');
        } catch (e) {
            alert('Error exportando Excel');
        }
        setExporting(false);
    };

    const handleExportPDF = async () => {
        setExporting(true);
        try {
            const blob = await apiExportPDF(filters.startDate, filters.endDate, filters.labor);
            downloadBlob(blob, 'Reporte.pdf');
        } catch (e) {
            alert('Error generando PDF');
        }
        setExporting(false);
    };

    const handleZpropUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (!file) return;
        try {
            const result = await apiUploadZprop(file);
            alert(`✅ Zprop cargado: ${result.rows} registros`);
        } catch {
            alert('Error cargando Zprop');
        }
    };

    return (
        <aside className="sidebar">
            <div className="sidebar-header">
                <div className="logo-area">
                    <Zap size={28} className="logo-icon" />
                    <div>
                        <h1 className="sidebar-title">AgriDash</h1>
                        <span className="sidebar-subtitle">Turso Edition</span>
                    </div>
                </div>
            </div>

            <div className="sidebar-section">
                <h3 className="section-label"><Calendar size={14} /> Periodo</h3>
                <div className="filter-group">
                    <label>Desde</label>
                    <input
                        type="date"
                        value={filters.startDate}
                        min={filtersData?.min_date}
                        max={filtersData?.max_date}
                        onChange={(e) => onFilterChange('startDate', e.target.value)}
                        disabled={loading}
                    />
                </div>
                <div className="filter-group">
                    <label>Hasta</label>
                    <input
                        type="date"
                        value={filters.endDate}
                        min={filtersData?.min_date}
                        max={filtersData?.max_date}
                        onChange={(e) => onFilterChange('endDate', e.target.value)}
                        disabled={loading}
                    />
                </div>
            </div>

            <div className="sidebar-section">
                <h3 className="section-label"><Filter size={14} /> Labor</h3>
                <select
                    value={filters.labor}
                    onChange={(e) => onFilterChange('labor', e.target.value)}
                    disabled={loading}
                >
                    {filtersData?.labors.map((l) => (
                        <option key={l} value={l}>{l}</option>
                    ))}
                </select>
            </div>

            <div className="sidebar-section">
                <h3 className="section-label"><Download size={14} /> Exportar</h3>
                <button className="btn btn-primary" onClick={handleExportExcel} disabled={exporting}>
                    <Download size={16} /> Excel
                </button>
                <button className="btn btn-secondary" onClick={handleExportPDF} disabled={exporting}>
                    <FileText size={16} /> PDF
                </button>
            </div>

            <div className="sidebar-section">
                <h3 className="section-label"><Upload size={14} /> Zprop</h3>
                <label className="btn btn-outline upload-btn">
                    <Upload size={16} /> Subir Zprop
                    <input type="file" accept=".xlsx,.xls" onChange={handleZpropUpload} hidden />
                </label>
            </div>

            <div className="sidebar-footer">
                <Database size={12} />
                <span>Turso Cloud</span>
            </div>
        </aside>
    );
}
