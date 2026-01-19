# Credit Decision Demo

A Human-in-the-Loop credit decision system that combines statistical models, policy rules, AI agent analysis, and human judgment.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Credit Decision Flow                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   ┌──────────────┐    ┌──────────────┐    ┌──────────────┐     │
│   │   ML Model   │    │    Policy    │    │   AI Agent   │     │
│   │              │    │    Rules     │    │   (Claude)   │     │
│   │  Calculates  │───▶│              │───▶│              │     │
│   │     PD       │    │  APPROVE /   │    │  Contextual  │     │
│   │              │    │  REVIEW /    │    │  Analysis    │     │
│   └──────────────┘    │  REJECT      │    └──────────────┘     │
│                       └──────────────┘            │             │
│                              │                    │             │
│                              ▼                    ▼             │
│                       ┌─────────────────────────────┐          │
│                       │      Human Decision         │          │
│                       │    (Final Authority)        │          │
│                       └─────────────────────────────┘          │
│                                    │                            │
│                                    ▼                            │
│                       ┌─────────────────────────────┐          │
│                       │    SQLite Persistence       │          │
│                       │    (Audit Trail)            │          │
│                       └─────────────────────────────┘          │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## Components

### 1. ML Model (PD Calculation)
- Pre-trained statistical model that calculates Probability of Default (PD)
- Output: PD value between 0 and 1

### 2. Policy-Based Rules
Deterministic business rules that evaluate the case:

| Condition | Action |
|-----------|--------|
| PD < 10% | APPROVE |
| PD 10-25% | REVIEW |
| PD > 25% | REJECT |

**Mitigants** (can improve decision):
- Has co-signer
- Full-time employment
- DTI < 30%

**Aggravants** (can worsen decision):
- Unemployed
- DTI > 45%

### 3. AI Agent (Claude)
- Senior credit risk analyst persona
- Provides contextual analysis beyond mechanical rules
- Can agree or disagree with policy recommendation
- Considers holistic risk factors

### 4. Human Decision
- Final authority on credit decisions
- Sees all three perspectives (Model, Policy, AI)
- Decision is persisted to database

## Features

- Real-time AI analysis using Claude API
- Mock mode for demo without API key
- SQLite persistence for audit trail
- Dashboard-style UI with Streamlit
- Semantic color coding (green/yellow/red)

## Installation

```bash
# Clone the repository
cd credit-ai-agent

# Install dependencies
pip install -r requirements.txt
```

## Configuration

Create a `.env` file in the project root:

```
ANTHROPIC_API_KEY=sk-ant-api03-your-key-here
```

To get an API key:
1. Go to https://console.anthropic.com
2. Create an account
3. Navigate to Settings → API Keys
4. Create a new key

## Running the App

```bash
streamlit run app.py
```

The app will be available at `http://localhost:8501`

## Database Schema

SQLite database (`credit_demo.db`) with the following structure:

```sql
CREATE TABLE decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT,
    pd REAL,
    policy_decision TEXT,
    ai_decision TEXT,
    ai_analysis TEXT,
    human_decision TEXT,
    comment TEXT,
    timestamp TEXT
);
```

Query decisions:
```bash
sqlite3 credit_demo.db "SELECT * FROM decisions;"
```

## Project Structure

```
credit-ai-agent/
├── app.py                 # Main Streamlit application
├── requirements.txt       # Python dependencies
├── .env                   # API key (not committed)
├── credit_demo.db         # SQLite database (auto-created)
├── README.md              # This file
├── data/
│   └── processed/
│       └── cases_with_pd.csv  # Dataset with pre-calculated PD
└── src/
    └── train_pd.py        # Model training script
```

## Screenshots

### Main Dashboard
![Dashboard](docs/screenshots/dashboard.png)

*The main interface showing case data, policy recommendation, AI agent analysis, and human decision buttons.*

### Decision Flow
![Decision Flow](docs/screenshots/decision-flow.png)

*Example of a case where Policy and AI Agent disagree, requiring human judgment.*

## Case Examples

### Case 1: Agreement (All recommend REJECT)

| Variable | Value |
|----------|-------|
| PD | 27.1% |
| Employment | Unemployed |
| DTI | 67% |
| Co-Signer | No |

| Layer | Decision | Reasoning |
|-------|----------|-----------|
| **Policy** | REJECT | PD > 25% + Unemployed aggravant |
| **AI Agent** | REJECT | High PD, no income stability, excessive debt burden |
| **Human** | REJECT | Concurs with both analyses |

---

### Case 2: Disagreement (Policy REVIEW, AI REJECT)

| Variable | Value |
|----------|-------|
| PD | 5.6% |
| Employment | Full-time |
| DTI | 87% |
| Co-Signer | No |

| Layer | Decision | Reasoning |
|-------|----------|-----------|
| **Policy** | REVIEW | PD < 10% (approve) → DTI > 45% aggravant → REVIEW |
| **AI Agent** | REJECT | "DTI of 87% indicates severe over-indebtedness. Minimal payment capacity. High vulnerability to any income shock." |
| **Human** | ? | Must decide: follow policy (REVIEW) or AI (REJECT) |

**Why the disagreement?**
- Policy rules are mechanical: they see PD < 10% as good, DTI > 45% as bad → REVIEW
- AI Agent applies holistic judgment: 87% DTI is extreme, regardless of low PD
- This case shows the value of multi-layer analysis

---

### Case 3: Disagreement (Policy APPROVE, AI REVIEW)

| Variable | Value |
|----------|-------|
| PD | 8% |
| Employment | Full-time |
| DTI | 42% |
| Co-Signer | No |

| Layer | Decision | Reasoning |
|-------|----------|-----------|
| **Policy** | APPROVE | PD < 10%, Full-time mitigant, DTI < 45% |
| **AI Agent** | REVIEW | "While PD suggests acceptable baseline risk, DTI of 42% indicates limited financial flexibility. Recommend verifying income stability." |
| **Human** | ? | AI suggests caution despite policy approval |

---

### Case 4: Mitigants Override Base Decision

| Variable | Value |
|----------|-------|
| PD | 27% |
| Employment | Full-time |
| DTI | 28% |
| Co-Signer | Yes |

| Layer | Decision | Reasoning |
|-------|----------|-----------|
| **Policy** | REVIEW | PD > 25% (reject) → Co-signer + Full-time + low DTI mitigants → REVIEW |
| **AI Agent** | REVIEW | "Borderline PD mitigated by strong employment and co-signer support. Recommend enhanced due diligence." |
| **Human** | APPROVE | Strong mitigants justify approval with monitoring |

## Tech Stack

- **Frontend**: Streamlit
- **AI**: Anthropic Claude API
- **Database**: SQLite
- **ML**: scikit-learn, pandas

---

# Demo de Decisiones de Crédito

Sistema de decisiones de crédito con Human-in-the-Loop que combina modelos estadísticos, reglas de política, análisis de agente IA y juicio humano.

## Arquitectura

```
┌─────────────────────────────────────────────────────────────────┐
│                    Flujo de Decisión de Crédito                  │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│   ┌──────────────┐    ┌──────────────┐    ┌──────────────┐     │
│   │  Modelo ML   │    │   Reglas de  │    │  Agente IA   │     │
│   │              │    │   Política   │    │   (Claude)   │     │
│   │  Calcula     │───▶│              │───▶│              │     │
│   │     PD       │    │  APPROVE /   │    │  Análisis    │     │
│   │              │    │  REVIEW /    │    │  Contextual  │     │
│   └──────────────┘    │  REJECT      │    └──────────────┘     │
│                       └──────────────┘            │             │
│                              │                    │             │
│                              ▼                    ▼             │
│                       ┌─────────────────────────────┐          │
│                       │      Decisión Humana        │          │
│                       │    (Autoridad Final)        │          │
│                       └─────────────────────────────┘          │
│                                    │                            │
│                                    ▼                            │
│                       ┌─────────────────────────────┐          │
│                       │    Persistencia SQLite      │          │
│                       │    (Registro de Auditoría)  │          │
│                       └─────────────────────────────┘          │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## Componentes

### 1. Modelo ML (Cálculo de PD)
- Modelo estadístico pre-entrenado que calcula la Probabilidad de Default (PD)
- Salida: valor de PD entre 0 y 1

### 2. Reglas de Política
Reglas de negocio determinísticas que evalúan el caso:

| Condición | Acción |
|-----------|--------|
| PD < 10% | APPROVE |
| PD 10-25% | REVIEW |
| PD > 25% | REJECT |

**Mitigantes** (pueden mejorar la decisión):
- Tiene co-firmante
- Empleo full-time
- DTI < 30%

**Agravantes** (pueden empeorar la decisión):
- Desempleado
- DTI > 45%

### 3. Agente IA (Claude)
- Persona de analista senior de riesgo crediticio
- Provee análisis contextual más allá de reglas mecánicas
- Puede coincidir o discrepar con la recomendación de política
- Considera factores de riesgo holísticos

### 4. Decisión Humana
- Autoridad final sobre decisiones de crédito
- Ve las tres perspectivas (Modelo, Política, IA)
- La decisión se persiste en base de datos

## Características

- Análisis de IA en tiempo real usando API de Claude
- Modo mock para demo sin API key
- Persistencia SQLite para registro de auditoría
- UI estilo dashboard con Streamlit
- Codificación de colores semántica (verde/amarillo/rojo)

## Instalación

```bash
# Clonar el repositorio
cd credit-ai-agent

# Instalar dependencias
pip install -r requirements.txt
```

## Configuración

Crear un archivo `.env` en la raíz del proyecto:

```
ANTHROPIC_API_KEY=sk-ant-api03-tu-key-aqui
```

Para obtener una API key:
1. Ir a https://console.anthropic.com
2. Crear una cuenta
3. Navegar a Settings → API Keys
4. Crear una nueva key

## Ejecutar la App

```bash
streamlit run app.py
```

La app estará disponible en `http://localhost:8501`

## Esquema de Base de Datos

Base de datos SQLite (`credit_demo.db`) con la siguiente estructura:

```sql
CREATE TABLE decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    case_id TEXT,
    pd REAL,
    policy_decision TEXT,
    ai_decision TEXT,
    ai_analysis TEXT,
    human_decision TEXT,
    comment TEXT,
    timestamp TEXT
);
```

Consultar decisiones:
```bash
sqlite3 credit_demo.db "SELECT * FROM decisions;"
```

## Estructura del Proyecto

```
credit-ai-agent/
├── app.py                 # Aplicación principal Streamlit
├── requirements.txt       # Dependencias Python
├── .env                   # API key (no se commitea)
├── credit_demo.db         # Base de datos SQLite (auto-creada)
├── README.md              # Este archivo
├── data/
│   └── processed/
│       └── cases_with_pd.csv  # Dataset con PD pre-calculada
└── src/
    └── train_pd.py        # Script de entrenamiento del modelo
```

## Capturas de Pantalla

### Dashboard Principal
![Dashboard](docs/screenshots/dashboard.png)

*Interfaz principal mostrando datos del caso, recomendación de política, análisis del agente IA y botones de decisión humana.*

### Flujo de Decisión
![Flujo de Decisión](docs/screenshots/decision-flow.png)

*Ejemplo de un caso donde Policy y AI Agent discrepan, requiriendo juicio humano.*

## Ejemplos de Casos

### Caso 1: Acuerdo (Todos recomiendan REJECT)

| Variable | Valor |
|----------|-------|
| PD | 27.1% |
| Empleo | Desempleado |
| DTI | 67% |
| Co-Firmante | No |

| Capa | Decisión | Razonamiento |
|------|----------|--------------|
| **Policy** | REJECT | PD > 25% + agravante Desempleado |
| **Agente IA** | REJECT | PD alta, sin estabilidad de ingresos, carga de deuda excesiva |
| **Humano** | REJECT | Concuerda con ambos análisis |

---

### Caso 2: Discrepancia (Policy REVIEW, IA REJECT)

| Variable | Valor |
|----------|-------|
| PD | 5.6% |
| Empleo | Full-time |
| DTI | 87% |
| Co-Firmante | No |

| Capa | Decisión | Razonamiento |
|------|----------|--------------|
| **Policy** | REVIEW | PD < 10% (approve) → agravante DTI > 45% → REVIEW |
| **Agente IA** | REJECT | "DTI de 87% indica sobreendeudamiento severo. Capacidad de pago mínima. Alta vulnerabilidad ante cualquier shock de ingresos." |
| **Humano** | ? | Debe decidir: seguir policy (REVIEW) o IA (REJECT) |

**¿Por qué la discrepancia?**
- Las reglas de política son mecánicas: ven PD < 10% como bueno, DTI > 45% como malo → REVIEW
- El Agente IA aplica juicio holístico: 87% DTI es extremo, independientemente de la PD baja
- Este caso muestra el valor del análisis multicapa

---

### Caso 3: Discrepancia (Policy APPROVE, IA REVIEW)

| Variable | Valor |
|----------|-------|
| PD | 8% |
| Empleo | Full-time |
| DTI | 42% |
| Co-Firmante | No |

| Capa | Decisión | Razonamiento |
|------|----------|--------------|
| **Policy** | APPROVE | PD < 10%, mitigante Full-time, DTI < 45% |
| **Agente IA** | REVIEW | "Aunque la PD sugiere riesgo base aceptable, el DTI de 42% indica flexibilidad financiera limitada. Recomienda verificar estabilidad de ingresos." |
| **Humano** | ? | La IA sugiere cautela a pesar de la aprobación de política |

---

### Caso 4: Mitigantes Anulan Decisión Base

| Variable | Valor |
|----------|-------|
| PD | 27% |
| Empleo | Full-time |
| DTI | 28% |
| Co-Firmante | Sí |

| Capa | Decisión | Razonamiento |
|------|----------|--------------|
| **Policy** | REVIEW | PD > 25% (reject) → mitigantes Co-firmante + Full-time + DTI bajo → REVIEW |
| **Agente IA** | REVIEW | "PD borderline mitigada por empleo estable y soporte de co-firmante. Recomienda due diligence mejorado." |
| **Humano** | APPROVE | Mitigantes fuertes justifican aprobación con monitoreo |

## Stack Tecnológico

- **Frontend**: Streamlit
- **IA**: Anthropic Claude API
- **Base de Datos**: SQLite
- **ML**: scikit-learn, pandas

---

## License / Licencia

MIT
