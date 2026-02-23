"""
Turso Data Manager — Estrategia Híbrida
1. Si Turso tiene datos → los descarga al DataFrame en memoria
2. Si Turso está vacío → carga Excel/pickle en memoria (rápido, <5s)
3. NUNCA migra 125K registros por HTTP
"""
import os
import sqlite3
import pandas as pd
import numpy as np
from threading import Lock
from dotenv import load_dotenv

load_dotenv()

TURSO_URL = os.getenv("TURSO_DATABASE_URL", "")
TURSO_TOKEN = os.getenv("TURSO_AUTH_TOKEN", "")


def _get_http_url():
    url = TURSO_URL
    if url.startswith("libsql://"):
        url = url.replace("libsql://", "https://")
    if not url.startswith("https://"):
        url = "https://" + url
    return url


class TursoDataManager:
    _instance = None
    _lock = Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not hasattr(self, 'initialized'):
            self.base_url = _get_http_url()
            # In-memory SQLite for fast local queries (like original sql_manager)
            self.conn = sqlite3.connect(':memory:', check_same_thread=False)
            self.data_loaded = False
            self.col_map = {}
            self._df_cache = None
            self.source = None  # 'turso', 'excel', 'pickle'
            self.initialized = True

    # ─────────────────── Turso HTTP helpers ───────────────────

    def _turso_query(self, sql, params=None):
        """Ejecuta SQL vía Turso HTTP API (Hrana v3)"""
        import httpx
        url = f"{self.base_url}/v3/pipeline"
        headers = {
            "Authorization": f"Bearer {TURSO_TOKEN}",
            "Content-Type": "application/json",
        }

        args = []
        if params:
            for p in params:
                if p is None:
                    args.append({"type": "null", "value": None})
                elif isinstance(p, (int, np.integer)):
                    args.append({"type": "integer", "value": str(int(p))})
                elif isinstance(p, (float, np.floating)):
                    args.append({"type": "float", "value": float(p)})
                else:
                    args.append({"type": "text", "value": str(p)})

        body = {
            "requests": [
                {"type": "execute", "stmt": {"sql": sql, "args": args}},
                {"type": "close"}
            ]
        }

        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json=body, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        result = data.get("results", [{}])[0]
        if result.get("type") == "error":
            raise RuntimeError(result.get("error", {}).get("message", "SQL Error"))

        response = result.get("response", {}).get("result", {})
        cols = [c["name"] for c in response.get("cols", [])]
        rows = []
        for row_data in response.get("rows", []):
            row = []
            for cell in row_data:
                t = cell.get("type", "null")
                v = cell.get("value")
                if t == "null":
                    row.append(None)
                elif t == "integer":
                    row.append(int(v))
                elif t == "float":
                    row.append(float(v))
                else:
                    row.append(str(v) if v is not None else None)
            rows.append(row)

        return {"columns": cols, "rows": rows}

    def test_connection(self):
        try:
            result = self._turso_query("SELECT 1 AS ok")
            return {"status": "ok", "result": result["rows"][0][0]}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    # ─────────────────── Data Loading ───────────────────

    def _turso_row_count(self):
        """Checks if Turso has data (fast query)"""
        try:
            r = self._turso_query("SELECT name FROM sqlite_master WHERE type='table' AND name='data'")
            if not r["rows"]:
                return 0
            r2 = self._turso_query("SELECT COUNT(*) FROM data")
            return r2["rows"][0][0] if r2["rows"] else 0
        except Exception:
            return 0

    def _load_from_turso(self):
        """Descarga datos de Turso a DataFrame — solo si tiene datos"""
        print("📡 Descargando datos de Turso...")
        # Get in pages to avoid timeout on massive tables
        count = self._turso_row_count()
        if count == 0:
            return None

        print(f"   Turso tiene {count:,} registros, descargando...")
        result = self._turso_query("SELECT * FROM data LIMIT 200000")
        df = pd.DataFrame(result["rows"], columns=result["columns"])
        print(f"   ✅ Descargados {len(df):,} registros de Turso")
        self.source = "turso"
        return df

    def _load_from_local(self):
        """Carga Excel/pickle en memoria — RÁPIDO (<5s)"""
        excel_paths = [
            "Data_Maestra_Limpia.xlsx",
            "../Data_Maestra_Limpia.xlsx",
            "../../Data_Maestra_Limpia.xlsx",
            os.path.join(os.path.dirname(__file__), "..", "Data_Maestra_Limpia.xlsx"),
            os.path.join(os.path.dirname(__file__), "..", "..", "Data_Maestra_Limpia.xlsx"),
        ]
        pkl_paths = [p.replace(".xlsx", ".pkl") for p in excel_paths]

        # Pickle first (fastest, <1s)
        for pkl_path in pkl_paths:
            if os.path.exists(pkl_path):
                try:
                    loaded = pd.read_pickle(pkl_path)
                    if isinstance(loaded, pd.DataFrame) and len(loaded) > 0:
                        print(f"⚡ Cargado desde pickle: {pkl_path} ({len(loaded):,} registros)")
                        self.source = "pickle"
                        return loaded
                except Exception:
                    pass

        # Excel (slower but reliable)
        for excel_path in excel_paths:
            if os.path.exists(excel_path):
                try:
                    print(f"📊 Cargando Excel: {excel_path}...")
                    df = pd.read_excel(excel_path, engine="openpyxl")
                    print(f"   ✅ Cargados {len(df):,} registros del Excel")
                    # Cache as pickle for next time
                    try:
                        cache_path = excel_path.replace(".xlsx", "_cache.pkl")
                        df.to_pickle(cache_path)
                        print(f"   💾 Cache guardado: {cache_path}")
                    except Exception:
                        pass
                    self.source = "excel"
                    return df
                except Exception as e:
                    print(f"⚠️ Error leyendo {excel_path}: {e}")

        return None

    def _build_col_map(self, columns):
        """Construye mapeo de columnas"""
        self.col_map = {
            'Fecha': next((c for c in columns if 'fecha' in c.lower() and 'dia' in c.lower()),
                          next((c for c in columns if 'fecha' in c.lower()), None)),
            'Fecha_Original': next((c for c in columns if 'fecha' in c.lower() and 'dia' not in c.lower()), None),
            'Dni': next((c for c in columns if 'dni' in c.lower()), None),
            'Rendimiento_Diario': next((c for c in columns if c.lower() == 'rendimiento'), None),
            'Rendimiento_Hora': next((c for c in columns if 'rend' in c.lower() and 'hr' in c.lower() and 'meta' not in c.lower()), None),
            'Horas': next((c for c in columns if 'horas' in c.lower()), None),
            'Labor': next((c for c in columns if 'labor' in c.lower() or 'pep' in c.lower()), None),
            'Operario': next((c for c in columns if 'operario' in c.lower() or 'nombre' in c.lower()), None),
            'Lote': next((c for c in columns if 'lote' in c.lower()), None),
            'Meta_Max': next((c for c in columns if 'max' in c.lower() and ('meta' in c.lower() or 'rend' in c.lower())), None),
            'Meta_Min': next((c for c in columns if 'min' in c.lower() and ('meta' in c.lower() or 'rend' in c.lower())), None),
            'Clasificacion': next((c for c in columns if 'clasifi' in c.lower()), None),
            'Tipo': next((c for c in columns if 'tipo' in c.lower() or 'vinculo' in c.lower()), None),
        }

        if 'Fecha_Dia' in columns:
            self.col_map['Fecha'] = 'Fecha_Dia'

    def load_data(self):
        """Carga datos con estrategia inteligente: Turso → Pickle → Excel"""
        if self.data_loaded:
            return

        print("🔍 Buscando datos...")

        df = None

        # 1. Intentar Turso (si tiene credenciales y datos)
        if TURSO_URL and TURSO_TOKEN:
            try:
                count = self._turso_row_count()
                if count > 0:
                    df = self._load_from_turso()
            except Exception as e:
                print(f"⚠️ Turso no disponible: {e}")

        # 2. Fallback a local (pickle/excel) — SIEMPRE RÁPIDO
        if df is None:
            df = self._load_from_local()

        if df is None or df.empty:
            raise RuntimeError("❌ No se encontraron datos en Turso ni en archivos locales")

        # Normalizar fechas
        fecha_col = next((c for c in df.columns if 'fecha' in c.lower()), None)
        if fecha_col:
            df[fecha_col] = pd.to_datetime(df[fecha_col], errors='coerce')
            if 'Fecha_Dia' not in df.columns:
                df['Fecha_Dia'] = df[fecha_col].dt.strftime('%Y-%m-%d')

        self._build_col_map(list(df.columns))
        self._df_cache = df

        # Load into in-memory SQLite for fast SQL queries
        try:
            df_sql = df.copy()
            for col in df_sql.select_dtypes(include=['datetime64']).columns:
                df_sql[col] = df_sql[col].dt.strftime('%Y-%m-%d')
            df_sql.to_sql('data', self.conn, if_exists='replace', index=False)
            self.conn.execute('CREATE INDEX IF NOT EXISTS idx_fecha ON data("Fecha_Dia")')

            c_dni = self.col_map.get('Dni')
            if c_dni:
                self.conn.execute(f'CREATE INDEX IF NOT EXISTS idx_dni ON data("{c_dni}")')
            print(f"   💾 Datos cargados en SQLite en memoria")
        except Exception as e:
            print(f"⚠️ Error cargando en SQLite local: {e}")

        self.data_loaded = True
        mapped = [k for k, v in self.col_map.items() if v]
        print(f"✅ TursoDataManager listo — {len(df):,} registros, {len(mapped)} columnas, fuente: {self.source}")

    # ─────────────────── Data Access ───────────────────

    def get_data(self):
        if not self.data_loaded:
            self.load_data()
        df = self._df_cache.copy()

        # Filter DESTAJO only
        tipo_col = self.col_map.get('Tipo')
        if tipo_col and tipo_col in df.columns:
            df = df[df[tipo_col].astype(str).str.contains("DESTAJO", case=False, na=False)]

        return df, self.col_map

    def get_filtered_data(self, fecha_start=None, fecha_end=None, labor=None):
        if not self.data_loaded:
            self.load_data()

        df = self._df_cache.copy()
        c_fecha = self.col_map.get('Fecha')
        c_labor = self.col_map.get('Labor')

        if c_fecha and fecha_start and fecha_end:
            df = df[
                (df[c_fecha] >= pd.to_datetime(fecha_start))
                & (df[c_fecha] <= pd.to_datetime(fecha_end))
            ]

        if c_labor and labor and labor != '(TODAS)':
            df = df[df[c_labor] == labor]

        return df

    def get_min_max_dates(self):
        if not self.data_loaded:
            self.load_data()
        c_fecha = self.col_map.get('Fecha')
        if c_fecha and c_fecha in self._df_cache.columns:
            dates = self._df_cache[c_fecha].dropna()
            return str(dates.min()), str(dates.max())
        return None, None

    def get_unique_labors(self):
        if not self.data_loaded:
            self.load_data()
        c_labor = self.col_map.get('Labor')
        if not c_labor or c_labor not in self._df_cache.columns:
            return []
        return sorted(self._df_cache[c_labor].dropna().unique().tolist())

    def invalidate_cache(self):
        self._df_cache = None
        self.data_loaded = False

    def sync(self):
        self.invalidate_cache()


# Global singleton
turso_data_manager = TursoDataManager()
