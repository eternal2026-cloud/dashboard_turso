import React from 'react';
import { TrendingUp, TrendingDown, Users, Activity } from 'lucide-react';

interface KpiCardProps {
    title: string;
    value: number | string;
    icon?: 'rendimiento' | 'productividad' | 'operarios';
    suffix?: string;
    loading?: boolean;
    trend?: 'up' | 'down' | 'neutral';
}

const icons = {
    rendimiento: <Activity size={22} />,
    productividad: <TrendingUp size={22} />,
    operarios: <Users size={22} />,
};

export default function KpiCard({ title, value, icon, suffix = '', loading, trend }: KpiCardProps) {
    return (
        <div className={`kpi-card ${loading ? 'loading' : ''}`}>
            <div className="kpi-header">
                <span className="kpi-icon">{icon ? icons[icon] : <Activity size={22} />}</span>
                <span className="kpi-title">{title}</span>
            </div>
            <div className="kpi-value">
                {loading ? (
                    <span className="skeleton" />
                ) : (
                    <>
                        {typeof value === 'number' ? value.toLocaleString('es-PE', { maximumFractionDigits: 2 }) : value}
                        {suffix && <span className="kpi-suffix">{suffix}</span>}
                    </>
                )}
            </div>
            {trend && !loading && (
                <div className={`kpi-trend ${trend}`}>
                    {trend === 'up' ? <TrendingUp size={14} /> : <TrendingDown size={14} />}
                </div>
            )}
        </div>
    );
}
