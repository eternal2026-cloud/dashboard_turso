# 🌾 Dashboard Agrícola — Turso Edition

Dashboard BI modular con **React + TypeScript** (frontend) y **FastAPI + Python** (backend), conectado a **Turso (libSQL)** como base de datos en la nube.

## 🚀 Inicio Rápido

### Opción 1: Script automático
```bash
run_dashboard.bat
```

### Opción 2: Manual
```bash
# Terminal 1 — Backend
cd backend
pip install -r requirements.txt
python main.py

# Terminal 2 — Frontend
cd frontend
npm install
npm run dev
```

Abre **http://localhost:5173** en tu navegador.

## 📁 Estructura
```
dashboard_turso/
├── backend/            # Python FastAPI
│   ├── main.py         # API (18+ endpoints)
│   ├── turso_manager.py # Conexión Turso
│   ├── services.py     # Lógica analítica
│   └── .env            # Credenciales Turso
├── frontend/           # React + TypeScript
│   ├── src/
│   │   ├── pages/      # Tabs: General, Lotes, Análisis, Operarios
│   │   ├── components/ # KpiCard, ChartCard, DataTable, Sidebar
│   │   ├── api/        # API client
│   │   └── hooks/      # useFilters, useFetch
└── run_dashboard.bat   # Arranque automático
```

## 🔧 Agregar nuevos módulos

1. Backend: Crear `backend/mi_modulo.py` + endpoint en `main.py`
2. Frontend: Crear `frontend/src/pages/MiPagina.tsx`
3. Registrar en `App.tsx` (tabs array)

## ⚙️ Configuración Turso

Editar `backend/.env`:
```env
TURSO_DATABASE_URL=libsql://tu-base.turso.io
TURSO_AUTH_TOKEN=tu-token
```
