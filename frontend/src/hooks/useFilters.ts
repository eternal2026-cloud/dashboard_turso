import { useState, useEffect, useCallback } from 'react';
import type { Filters, FiltersResponse } from '../types';
import { apiFilters } from '../api/client';

export function useFilters() {
    const [filtersData, setFiltersData] = useState<FiltersResponse | null>(null);
    const [filters, setFilters] = useState<Filters>({
        startDate: '',
        endDate: '',
        labor: '(TODAS)',
    });
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        apiFilters()
            .then((data) => {
                setFiltersData(data);
                setFilters({
                    startDate: data.min_date,
                    endDate: data.max_date,
                    labor: '(TODAS)',
                });
            })
            .catch(console.error)
            .finally(() => setLoading(false));
    }, []);

    const updateFilter = useCallback(
        (key: keyof Filters, value: string) => {
            setFilters((prev) => ({ ...prev, [key]: value }));
        },
        []
    );

    return { filters, filtersData, loading, updateFilter };
}
