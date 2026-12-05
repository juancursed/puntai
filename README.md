# UnitEval 🔬
**Evaluador automático de pruebas unitarias Python con IA**

Trabajo de grado — Aplicación web local que detecta, ejecuta y analiza pruebas unitarias usando Claude o GPT-4o.

---

## Requisitos

- Python 3.10+
- pip

---

## Instalación

```bash
# 1. Clona o descarga el proyecto
cd uniteval

# 2. (Opcional pero recomendado) Crea un entorno virtual
python -m venv .venv
source .venv/bin/activate        # Linux/Mac
.venv\Scripts\activate           # Windows

# 3. Instala dependencias
pip install -r requirements.txt
```

---

## Uso

```bash
python main.py          # o bien: python -m uniteval
```

Abre el navegador en: **http://localhost:6060** (puedes cambiar el puerto con la variable `UNITEVAL_PORT`).

Para correr las pruebas de UnitEval:

```bash
python -m pytest
```

---

## Configuración

1. Ve a la pestaña **Configuración** en la interfaz
2. Ingresa la ruta a tu proyecto Python
3. Agrega tu API Key desde Configuración, o defínela en `.env` (ver `.env.example`)
4. Guarda la configuración

---

## Flujo de uso

```
1. Escanear proyecto  →  Detecta archivos test_*.py con AST
2. Ejecutar pruebas   →  Corre pytest, captura resultados y mide la cobertura (líneas y ramas)
3. Evaluar con IA     →  Envía cada prueba a Claude/GPT-4o
4. Ver análisis       →  Calidad, sugerencias, casos no cubiertos
```

---

## Despliegue en Vercel (demo en línea)

La app se despliega como demo de solo lectura que evalúa el proyecto de ejemplo
`Proyecto_test/proyecto_test_tg` incluido en el repositorio.

1. En [vercel.com](https://vercel.com): **Add New → Project** e importa este repositorio.
   Vercel detecta FastAPI y usa el punto de entrada `uniteval.app:app` (definido en `pyproject.toml`).
2. En **Settings → Environment Variables** agrega la API key del modelo que usarás
   (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY` o `LAGUNA_API_KEY`). Nunca la subas al repositorio.
3. Pulsa **Deploy**. Cada `git push` a `main` vuelve a desplegar.

Cuando corre en Vercel (variable `VERCEL` definida):

- Solo se puede escanear, ejecutar y evaluar el proyecto de ejemplo.
- La configuración es de solo lectura; el modelo por defecto es el primero con clave configurada.
- Los reportes se guardan en `/tmp` y se pierden cuando Vercel recicla la instancia.

> Pon un límite de gasto en tu proveedor de IA: cada visitante usa tu API key.

---

## Estructura del proyecto

```
tg/
├── main.py                    # Punto de entrada (python main.py)
├── pyproject.toml             # Metadatos y configuración de pytest
├── requirements.txt
├── config.json                # Generado al guardar la configuración
├── uniteval/                  # Paquete de la aplicación
│   ├── __main__.py            # Arranque del servidor (python -m uniteval)
│   ├── app.py                 # Construye la app FastAPI
│   ├── routes.py              # Endpoints /api/...
│   ├── schemas.py             # Modelos de entrada (Pydantic)
│   ├── config.py              # Rutas, config.json y API keys (.env)
│   ├── reports.py             # Guarda y lee reportes en reports/
│   ├── core/
│   │   ├── scanner.py         # Detecta pruebas con AST (sin ejecutar código)
│   │   ├── runner.py          # Ejecuta pytest y parsea resultados
│   │   ├── coverage_report.py # Cobertura de líneas y ramas (pytest-cov)
│   │   └── source_resolver.py # Localiza el código que ejercita cada prueba
│   └── ai/
│       ├── client.py          # analyze_test: elige el proveedor
│       ├── providers.py       # Llamadas HTTP a Claude, OpenAI y Laguna
│       ├── parser.py          # Convierte la respuesta en análisis estructurado
│       ├── prompts.py         # Carga y rellena los prompts
│       └── prompts/
│           ├── system.md      # Prompt de sistema (rol, 4 pasos, few-shot)
│           └── user.md        # Plantilla con el código fuente y la prueba
├── frontend/
│   ├── templates/index.html   # Estructura de la interfaz
│   └── static/
│       ├── css/styles.css     # Estilos (tema claro y oscuro)
│       └── js/app.js          # Lógica de la interfaz
├── tests/                     # Pruebas de UnitEval, una por módulo
└── Proyecto_test/             # Proyecto de ejemplo a evaluar
```

---

## API REST (endpoints)

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/config` | Obtiene configuración actual |
| POST | `/api/config` | Guarda configuración |
| POST | `/api/scan` | Escanea el proyecto en busca de pruebas |
| POST | `/api/run` | Ejecuta pytest en el proyecto |
| POST | `/api/analyze` | Analiza una prueba con IA |

---

## Modelos soportados

- **Claude Sonnet 4** (Anthropic) — recomendado
- **GPT-4o** (OpenAI)

---

## Próximas funcionalidades (roadmap)

- [ ] Exportar reporte PDF
- [ ] Historial de análisis por sesión
- [ ] Sugerencias automáticas de pruebas faltantes
- [ ] Soporte para clases de prueba (`TestCase`)
