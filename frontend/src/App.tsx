import React, { useState } from 'react';
import Sidebar from './components/Sidebar';
import GeneralPage from './pages/GeneralPage';
import LotesPage from './pages/LotesPage';
import AnalisisPage from './pages/AnalisisPage';
import OperariosPage from './pages/OperariosPage';
import ValidadorPage from './pages/ValidadorPage';
import { useFilters } from './hooks/useFilters';
import { BarChart3, Layers, Search, Users, ShieldCheck } from 'lucide-react';

type TabId = 'general' | 'lotes' | 'analisis' | 'operarios' | 'validador';

const tabs: { id: TabId; label: string; icon: React.ReactNode }[] = [
    { id: 'general', label: 'General', icon: <BarChart3 size={18} /> },
    { id: 'lotes', label: 'Lotes', icon: <Layers size={18} /> },
    { id: 'analisis', label: 'Análisis', icon: <Search size={18} /> },
    { id: 'operarios', label: 'Operarios', icon: <Users size={18} /> },
    { id: 'validador', label: 'Validador', icon: <ShieldCheck size={18} /> },
];

export default function App() {
    const { filters, filtersData, loading, updateFilter } = useFilters();
    const [activeTab, setActiveTab] = useState<TabId>('general');

    const renderPage = () => {
        if (loading || !filters.startDate) {
            return (
                <div className="loading-screen">
                    <div className="spinner" />
                    <p>Conectando con Turso...</p>
                </div>
            );
        }

        switch (activeTab) {
            case 'general':
                return <GeneralPage filters={filters} />;
            case 'lotes':
                return <LotesPage filters={filters} />;
            case 'analisis':
                return <AnalisisPage filters={filters} />;
            case 'operarios':
                return <OperariosPage filters={filters} />;
            case 'validador':
                return <ValidadorPage />;
        }
    };

    return (
        <div className="app-layout">
            <Sidebar
                filters={filters}
                filtersData={filtersData}
                onFilterChange={updateFilter}
                loading={loading}
            />
            <main className="main-content">
                <nav className="tab-bar">
                    {tabs.map((tab) => (
                        <button
                            key={tab.id}
                            className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
                            onClick={() => setActiveTab(tab.id)}
                        >
                            {tab.icon}
                            <span>{tab.label}</span>
                        </button>
                    ))}
                </nav>
                <div className="page-content">{renderPage()}</div>
            </main>
        </div>
    );
}
