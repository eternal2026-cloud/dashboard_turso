import React, { useCallback, useState } from 'react';
import ChartCard from '../components/ChartCard';
import DataTable from '../components/DataTable';
import { apiValidadorUpload, apiValidadorProcesar, apiValidadorExportExcel } from '../api/client';
import { Upload, FileSpreadsheet, Download, CheckCircle, AlertTriangle, Users } from 'lucide-react';

type SubTab = 'detalle' | 'resumen' | 'ejecutivo' | 'reincidentes';

export default function ValidadorPage() {
    const [subTab, setSubTab] = useState<SubTab>('detalle');
    const [loading, setLoading] = useState(false);
    const [uploadStatus, setUploadStatus] = useState('');
    const [dragOver, setDragOver] = useState(false);
    const [data, setData] = useState<{
        detalle: any[];
        resumen_jefes: any[];
        resumen_ejecutivo: any[];
        reincidentes: any[];
    }>({ detalle: [], resumen_jefes: [], resumen_ejecutivo: [], reincidentes: [] });

    const handleFiles = useCallback(async (files: File[]) => {
        if (files.length === 0) return;
        setLoading(true);
        setUploadStatus(`Subiendo ${files.length} archivo(s)...`);
        try {
            await apiValidadorUpload(files);
            setUploadStatus('Procesando contra Data Maestra...');
            const result = await apiValidadorProcesar();
            setData(result);
            const total = result.detalle?.length || 0;
            const reincidentes = result.reincidentes?.length || 0;
            setUploadStatus(`✅ ${total} registros procesados — ${reincidentes} reincidentes encontrados`);
        } catch (err: any) {
            setUploadStatus(`❌ Error: ${err.message}`);
        } finally {
            setLoading(false);
        }
    }, []);

    const handleDrop = useCallback((e: React.DragEvent) => {
        e.preventDefault();
        setDragOver(false);
        const files = Array.from(e.dataTransfer.files).filter(
            f => f.name.endsWith('.xlsx') || f.name.endsWith('.xls')
        );
        handleFiles(files);
    }, [handleFiles]);

    const handleFileInput = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
        const files = Array.from(e.target.files || []);
        handleFiles(files);
    }, [handleFiles]);

    const handleExport = () => {
        window.open(apiValidadorExportExcel(), '_blank');
    };

    const hasData = data.detalle.length > 0;

    return (
        <div className="page-validador">
            {/* Upload zone */}
            <ChartCard title="Validador de Retiros — Auditoría 1D" loading={loading}>
                <div
                    className={`drop-zone ${dragOver ? 'drop-zone-active' : ''}`}
                    onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
                    onDragLeave={() => setDragOver(false)}
                    onDrop={handleDrop}
                >
                    <Upload size={36} strokeWidth={1.5} />
                    <p className="drop-zone-title">
                        Arrastra archivos de listas de retiro aquí
                    </p>
                    <p className="drop-zone-subtitle">
                        o haz clic para seleccionar archivos .xlsx
                    </p>
                    <input
                        type="file"
                        multiple
                        accept=".xlsx,.xls"
                        onChange={handleFileInput}
                        className="drop-zone-input"
                    />
                </div>
                {uploadStatus && (
                    <div className={`upload-status ${uploadStatus.startsWith('❌') ? 'error' : uploadStatus.startsWith('✅') ? 'success' : ''}`}>
                        {uploadStatus}
                    </div>
                )}
            </ChartCard>

            {hasData && (
                <>
                    {/* Sub-tabs */}
                    <div className="validador-tabs">
                        <button
                            className={`vtab ${subTab === 'detalle' ? 'active' : ''}`}
                            onClick={() => setSubTab('detalle')}
                        >
                            <FileSpreadsheet size={16} /> Detalle
                        </button>
                        <button
                            className={`vtab ${subTab === 'resumen' ? 'active' : ''}`}
                            onClick={() => setSubTab('resumen')}
                        >
                            <CheckCircle size={16} /> Resumen Jefes
                        </button>
                        <button
                            className={`vtab ${subTab === 'ejecutivo' ? 'active' : ''}`}
                            onClick={() => setSubTab('ejecutivo')}
                        >
                            <AlertTriangle size={16} /> Resumen Ejecutivo
                        </button>
                        <button
                            className={`vtab ${subTab === 'reincidentes' ? 'active' : ''}`}
                            onClick={() => setSubTab('reincidentes')}
                        >
                            <Users size={16} /> Reincidentes
                        </button>
                        <button className="vtab vtab-export" onClick={handleExport}>
                            <Download size={16} /> Descargar Excel
                        </button>
                    </div>

                    {/* Content */}
                    {subTab === 'detalle' && (
                        <ChartCard title="Detalle Completo" loading={false}>
                            <DataTable
                                columns={[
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
                                    { key: 'RES_Asistente', label: 'Asistente (Día Sig)' },
                                    { key: 'Retiro_Proyectado', label: 'Proyectado' },
                                    { key: 'Retiro_No_Ejec_Mismo_Lote', label: 'No Ejec Mismo Lote' },
                                    { key: 'Retiro_No_Ejec_Diferente_Lote', label: 'No Ejec Dif Lote' },
                                ]}
                                data={data.detalle}
                                maxRows={200}
                            />
                        </ChartCard>
                    )}

                    {subTab === 'resumen' && (
                        <ChartCard title="Resumen por Jefes de Campo" loading={false}>
                            <DataTable
                                columns={[
                                    { key: 'ORG_Jefe', label: 'Jefe' },
                                    { key: 'Retiro_Proyectado', label: 'Proyectados' },
                                    { key: 'Retiro_No_Ejec_Mismo_Lote', label: 'No Ejec (Mismo Lote)' },
                                    { key: 'Retiro_No_Ejec_Diferente_Lote', label: 'No Ejec (Dif Lote)' },
                                    { key: 'pct_cump_jefe', label: '% Cump. Jefe', format: (v: number) => `${v}%` },
                                    { key: 'pct_cump_talento', label: '% Cump. Talento', format: (v: number) => `${v}%` },
                                ]}
                                data={data.resumen_jefes}
                                maxRows={100}
                            />
                        </ChartCard>
                    )}

                    {subTab === 'ejecutivo' && (
                        <ChartCard title="Resumen Ejecutivo" loading={false}>
                            <DataTable
                                columns={[
                                    { key: 'ORG_Fecha', label: 'Fecha' },
                                    { key: 'ORG_Labor', label: 'Labor' },
                                    { key: 'ORG_Asistente_Lista', label: 'Asistente' },
                                    { key: 'ORG_Jefe', label: 'Jefe' },
                                    { key: 'ORG_Lote', label: 'Lote' },
                                    { key: 'Retiro_Proyectado', label: 'Proyectados' },
                                    { key: 'Retiro_No_Ejec_Mismo_Lote', label: 'No Ejec Mismo' },
                                    { key: 'Retiro_No_Ejec_Diferente_Lote', label: 'No Ejec Dif' },
                                    { key: 'pct_cump_jefe', label: '% Cump Jefe', format: (v: number) => `${v}%` },
                                    { key: 'pct_cump_talento', label: '% Cump Talento', format: (v: number) => `${v}%` },
                                ]}
                                data={data.resumen_ejecutivo}
                                maxRows={100}
                            />
                        </ChartCard>
                    )}

                    {subTab === 'reincidentes' && (
                        <ChartCard title="Reincidentes Unificados (con Zprop)" loading={false}>
                            <p className="reincidentes-note">
                                DNIs únicos que reincidieron, cruzados con Zprop para ubicarlos.
                                {data.reincidentes.length === 0 && ' No se encontraron reincidentes o no hay Zprop cargado.'}
                            </p>
                            <DataTable
                                columns={[
                                    { key: 'DNI', label: 'DNI' },
                                    { key: 'ORG_Nombre', label: 'Nombre' },
                                    { key: 'veces_reincidio', label: 'Veces Reincidió' },
                                    { key: 'Labor_Actual_Zprop', label: 'Labor Actual (Zprop)' },
                                    { key: 'Lote_Actual_Zprop', label: 'Lote Actual (Zprop)' },
                                    { key: 'Jefe_Campo_Zprop', label: 'Jefe de Campo' },
                                    { key: 'Asistente_Zprop', label: 'Asistente (Zprop)' },
                                ]}
                                data={data.reincidentes}
                                maxRows={200}
                            />
                        </ChartCard>
                    )}
                </>
            )}
        </div>
    );
}
