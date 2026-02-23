import React from 'react';

interface Column {
    key: string;
    label: string;
    format?: (v: any) => string;
}

interface DataTableProps {
    columns: Column[];
    data: any[];
    loading?: boolean;
    onRowClick?: (row: any) => void;
    maxRows?: number;
    emptyMessage?: string;
}

export default function DataTable({
    columns,
    data,
    loading,
    onRowClick,
    maxRows = 100,
    emptyMessage = 'Sin datos',
}: DataTableProps) {
    if (loading) {
        return (
            <div className="table-skeleton">
                {[...Array(5)].map((_, i) => (
                    <div key={i} className="skeleton-row" />
                ))}
            </div>
        );
    }

    if (!data?.length) {
        return <div className="table-empty">{emptyMessage}</div>;
    }

    return (
        <div className="data-table-container">
            <table className="data-table">
                <thead>
                    <tr>
                        {columns.map((col) => (
                            <th key={col.key}>{col.label}</th>
                        ))}
                    </tr>
                </thead>
                <tbody>
                    {data.slice(0, maxRows).map((row, idx) => (
                        <tr
                            key={idx}
                            onClick={() => onRowClick?.(row)}
                            className={onRowClick ? 'clickable' : ''}
                        >
                            {columns.map((col) => (
                                <td key={col.key}>
                                    {col.format ? col.format(row[col.key]) : row[col.key] ?? '-'}
                                </td>
                            ))}
                        </tr>
                    ))}
                </tbody>
            </table>
            {data.length > maxRows && (
                <p className="table-truncated">
                    Mostrando {maxRows} de {data.length} filas
                </p>
            )}
        </div>
    );
}
