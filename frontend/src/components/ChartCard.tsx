import React from 'react';

interface ChartCardProps {
    title: string;
    children: React.ReactNode;
    loading?: boolean;
    className?: string;
    actions?: React.ReactNode;
}

export default function ChartCard({ title, children, loading, className = '', actions }: ChartCardProps) {
    return (
        <div className={`chart-card ${className} ${loading ? 'loading' : ''}`}>
            <div className="chart-card-header">
                <h3>{title}</h3>
                {actions && <div className="chart-actions">{actions}</div>}
            </div>
            <div className="chart-card-body">
                {loading ? (
                    <div className="chart-skeleton">
                        <div className="skeleton-bar" style={{ height: '60%' }} />
                        <div className="skeleton-bar" style={{ height: '80%' }} />
                        <div className="skeleton-bar" style={{ height: '45%' }} />
                        <div className="skeleton-bar" style={{ height: '70%' }} />
                        <div className="skeleton-bar" style={{ height: '55%' }} />
                    </div>
                ) : (
                    children
                )}
            </div>
        </div>
    );
}
