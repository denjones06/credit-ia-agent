import streamlit as st
import pandas as pd
import anthropic
import os
import sqlite3
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# -------- DATABASE --------
def init_db():
    conn = sqlite3.connect("credit_demo.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id TEXT,
            pd REAL,
            policy_decision TEXT,
            ai_decision TEXT,
            ai_analysis TEXT,
            human_decision TEXT,
            comment TEXT,
            timestamp TEXT
        )
    """)
    conn.commit()
    conn.close()

def save_decision(case_id, pd_value, policy_decision, ai_decision, ai_analysis, human_decision, comment=""):
    conn = sqlite3.connect("credit_demo.db")
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO decisions (case_id, pd, policy_decision, ai_decision, ai_analysis, human_decision, comment, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (case_id, pd_value, policy_decision, ai_decision, ai_analysis, human_decision, comment, datetime.now().isoformat()))
    conn.commit()
    conn.close()

init_db()

# -------- PAGE CONFIG --------
st.set_page_config(page_title="Credit Decision Demo", layout="wide", initial_sidebar_state="collapsed")

# -------- CUSTOM CSS --------
st.markdown("""
<style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    .card {
        background-color: #f8f9fa;
        border-radius: 10px;
        padding: 1.5rem;
        border: 1px solid #e9ecef;
        margin-bottom: 1rem;
    }

    .card-dark {
        background-color: #1e1e1e;
        border-radius: 10px;
        padding: 1.5rem;
        border: 1px solid #333;
        margin-bottom: 1rem;
    }

    .metric-card {
        text-align: center;
        padding: 1rem;
    }

    .big-number {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
    }

    .section-header {
        font-size: 1.1rem;
        font-weight: 600;
        margin-bottom: 1rem;
        padding-bottom: 0.5rem;
        border-bottom: 2px solid #1f77b4;
    }

    .decision-box {
        padding: 1rem;
        border-radius: 8px;
        text-align: center;
        font-weight: bold;
        font-size: 1.2rem;
    }

    .approve { background-color: #d4edda; color: #155724; border: 2px solid #28a745; }
    .review { background-color: #fff3cd; color: #856404; border: 2px solid #ffc107; }
    .reject { background-color: #f8d7da; color: #721c24; border: 2px solid #dc3545; }

    div[data-testid="stVerticalBlock"] > div:has(> div.stButton) {
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

# -------- DECISION POLICY --------
def decidir(pd, employment_type, dti, has_cosigner):
    if pd < 0.10:
        decision = "APPROVE"
    elif pd <= 0.25:
        decision = "REVIEW"
    else:
        decision = "REJECT"

    if has_cosigner == "Yes" or employment_type == "Full-time" or dti < 0.30:
        if decision == "REVIEW":
            decision = "APPROVE"
        elif decision == "REJECT":
            decision = "REVIEW"

    if employment_type == "Unemployed" or dti > 0.45:
        if decision == "REVIEW":
            decision = "REJECT"
        elif decision == "APPROVE":
            decision = "REVIEW"

    return decision


# -------- LLM (CLAUDE) --------
def obtener_recomendacion_ia_mock(pd_value, decision_auto, employment_type, dti, has_cosigner):
    pd_pct = f"{float(pd_value) * 100:.1f}%"
    dti_pct = f"{float(dti) * 100:.0f}%"
    pd_val = float(pd_value)
    dti_val = float(dti)

    if pd_val > 0.25 or employment_type == "Unemployed" or dti_val > 0.5:
        rec = "REJECT"
        if employment_type == "Unemployed":
            analisis = f"Despite the model output, the absence of stable income represents a fundamental credit risk that cannot be mitigated by other factors. With a DTI of {dti_pct} and no employment, debt servicing capacity is severely compromised. Recommend declining or requiring a qualified co-signer with verifiable income before reconsidering."
        elif dti_val > 0.5:
            analisis = f"The debt burden ({dti_pct}) exceeds prudent lending thresholds. Even with a PD of {pd_pct}, the borrower's capacity to absorb additional debt service is limited. This creates concentration risk in the event of income disruption. Suggest restructuring existing obligations before new credit extension."
        else:
            analisis = f"The PD of {pd_pct} places this application in the high-risk segment. Historical portfolio data indicates elevated loss-given-default rates for this profile. Recommend declining unless strategic relationship considerations or substantial collateral justify exception pricing."
    elif pd_val < 0.10 and dti_val < 0.35:
        rec = "APPROVE"
        if has_cosigner == "Yes":
            analisis = f"Strong credit profile: PD of {pd_pct} combined with conservative leverage ({dti_pct} DTI) and co-signer support. Risk-adjusted return is favorable. Recommend approval at standard pricing with periodic review."
        else:
            analisis = f"The fundamentals support approval: low default probability ({pd_pct}), healthy debt capacity ({dti_pct} DTI), and {employment_type} employment provides income stability. Recommend standard terms with potential for relationship expansion."
    else:
        rec = "REVIEW"
        if pd_val < 0.10 and dti_val >= 0.35:
            analisis = f"Mixed signals warrant closer examination. While the PD ({pd_pct}) suggests acceptable baseline risk, the DTI of {dti_pct} indicates limited financial flexibility. Recommend verifying income stability and assessing sensitivity to rate increases before final determination. Consider reduced exposure or shorter tenor as risk mitigation."
        elif pd_val >= 0.10 and dti_val < 0.35:
            analisis = f"The PD of {pd_pct} is borderline but the conservative DTI ({dti_pct}) provides cushion. {employment_type} employment adds stability. Recommend enhanced due diligence on income documentation and recent credit behavior. Conditional approval with covenant monitoring may be appropriate."
        else:
            analisis = f"This case sits at the margin of our risk appetite. The combination of {pd_pct} PD and {dti_pct} DTI requires judgment beyond automated rules. Recommend committee review with focus on qualitative factors: employment tenure, savings buffer, and purpose of credit."

    return rec, analisis


def obtener_recomendacion_ia(pd_value, decision_auto, employment_type, dti, has_cosigner):
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

    prompt = f"""Actuá como un analista de riesgo crediticio senior.

Contexto:
- La probabilidad de default (PD) ya fue calculada por un modelo estadístico.
- Existe una recomendación automática basada en reglas de política.
- La decisión final será tomada por un analista humano.

Tu rol NO es recalcular la PD ni aplicar reglas mecánicamente.
Tu tarea es interpretar el caso considerando riesgo, contexto y criterio profesional.

Caso:
- PD={pd_value}
- Recomendación automática={decision_auto}
- EmploymentType={employment_type}
- DTIRatio={dti}
- HasCoSigner={has_cosigner}

Instrucciones:
- Podés coincidir o discrepar con la recomendación automática.
- Si discrepás, explicá por qué.
- Considerá mitigantes, señales de estrés y posibles acciones intermedias.
- Usá un tono balanceado y profesional.

Respondé en el siguiente formato exacto:
DECISION|ANALISIS

Donde:
- DECISION ∈ {{APPROVE, REVIEW, REJECT}}
- ANALISIS = máximo 3 líneas, explicando los principales drivers y, si aplica, qué revisar o mitigar.

Ejemplo:
REVIEW|Aunque la PD es baja, el DTI elevado reduce la holgura financiera. Se recomienda validar estabilidad de ingresos o ajustar condiciones antes de aprobar.
"""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=200,
        messages=[{"role": "user", "content": prompt}]
    )

    response = message.content[0].text
    if "|" in response:
        parts = response.split("|", 1)
        return parts[0].strip(), parts[1].strip()
    return "REVIEW", response


# -------- DATA --------
df = pd.read_csv("data/processed/cases_with_pd.csv")
row = df.iloc[443]
case_id = str(row.get("LoanID", row.get("case_id", "443")))

decision = decidir(
    pd=row["PD"],
    employment_type=row["EmploymentType"],
    dti=row["DTIRatio"],
    has_cosigner=row["HasCoSigner"]
)

api_key = os.environ.get("ANTHROPIC_API_KEY")
modo_mock = not api_key

if "ia_recommendation" not in st.session_state:
    if modo_mock:
        rec, analisis = obtener_recomendacion_ia_mock(
            row.get("PD", 0), decision, row.get("EmploymentType", "N/A"),
            row.get("DTIRatio", 0), row.get("HasCoSigner", "N/A")
        )
    else:
        rec, analisis = obtener_recomendacion_ia(
            row.get("PD", 0), decision, row.get("EmploymentType", "N/A"),
            row.get("DTIRatio", 0), row.get("HasCoSigner", "N/A")
        )
    st.session_state["ia_recommendation"] = rec
    st.session_state["ia_analysis"] = analisis

# -------- UI --------

# Header
col_title, col_badge = st.columns([4, 1])
with col_title:
    st.title("Credit Decision Demo")
with col_badge:
    if modo_mock:
        st.warning("Demo Mode")

st.markdown("---")

# ============ ROW 1: KEY METRICS ============
st.markdown("### Key Metrics")

col1, col2, col3, col4 = st.columns(4)

with col1:
    with st.container(border=True):
        st.metric(
            label="Probability of Default",
            value=f"{row['PD'] * 100:.1f}%",
            delta="High Risk" if row['PD'] > 0.25 else ("Medium" if row['PD'] > 0.10 else "Low Risk"),
            delta_color="inverse"
        )

with col2:
    with st.container(border=True):
        st.metric(
            label="Employment Type",
            value=row["EmploymentType"]
        )

with col3:
    with st.container(border=True):
        st.metric(
            label="Debt-to-Income Ratio",
            value=f"{row['DTIRatio'] * 100:.0f}%",
            delta="Critical" if row['DTIRatio'] > 0.5 else ("High" if row['DTIRatio'] > 0.45 else "OK"),
            delta_color="inverse"
        )

with col4:
    with st.container(border=True):
        st.metric(
            label="Co-Signer",
            value=row["HasCoSigner"]
        )

st.markdown("---")

# ============ ROW 2: DECISIONS ============
st.markdown("### Decision Layers")

col_policy, col_ai, col_human = st.columns(3)

# Policy Decision
with col_policy:
    with st.container(border=True):
        st.markdown("#### Policy-based")
        st.caption("Deterministic business rules")

        if decision == "APPROVE":
            st.success(f"APPROVE", icon="✅")
        elif decision == "REVIEW":
            st.warning(f"REVIEW", icon="🟡")
        else:
            st.error(f"REJECT", icon="❌")

        with st.expander("View Rules"):
            st.markdown("""
            **Base Decision:**
            - PD < 10% → APPROVE
            - PD 10-25% → REVIEW
            - PD > 25% → REJECT

            **Mitigants:** Co-signer, Full-time, DTI<30%

            **Aggravants:** Unemployed, DTI>45%
            """)

# AI Decision
with col_ai:
    with st.container(border=True):
        st.markdown("#### AI Agent")
        st.caption("Contextual analysis by Claude")

        ia_rec = st.session_state["ia_recommendation"]
        if ia_rec == "APPROVE":
            st.success(f"APPROVE", icon="✅")
        elif ia_rec == "REVIEW":
            st.warning(f"REVIEW", icon="🟡")
        else:
            st.error(f"REJECT", icon="❌")

        with st.expander("View Analysis"):
            st.write(st.session_state["ia_analysis"])

# Human Decision
with col_human:
    with st.container(border=True):
        st.markdown("#### Human Decision")
        st.caption("Final authority")

        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("✅", key="approve", help="Approve", use_container_width=True):
                st.session_state["human_decision"] = "APPROVE"
                save_decision(case_id, float(row["PD"]), decision,
                            st.session_state["ia_recommendation"],
                            st.session_state["ia_analysis"], "APPROVE")
                st.rerun()
        with c2:
            if st.button("🟡", key="review", help="Review", use_container_width=True):
                st.session_state["human_decision"] = "REVIEW"
                save_decision(case_id, float(row["PD"]), decision,
                            st.session_state["ia_recommendation"],
                            st.session_state["ia_analysis"], "REVIEW")
                st.rerun()
        with c3:
            if st.button("❌", key="reject", help="Reject", use_container_width=True):
                st.session_state["human_decision"] = "REJECT"
                save_decision(case_id, float(row["PD"]), decision,
                            st.session_state["ia_recommendation"],
                            st.session_state["ia_analysis"], "REJECT")
                st.rerun()

        decision_humana = st.session_state.get("human_decision")
        if decision_humana:
            if decision_humana == "APPROVE":
                st.success(f"✅ {decision_humana}", icon="✅")
            elif decision_humana == "REVIEW":
                st.warning(f"🟡 {decision_humana}", icon="🟡")
            else:
                st.error(f"❌ {decision_humana}", icon="❌")
            st.caption("Saved to database")
        else:
            st.info("Pending decision", icon="⏳")

st.markdown("---")

# ============ ROW 3: CASE DETAILS ============
col_case, col_analysis = st.columns([1, 2])

with col_case:
    with st.container(border=True):
        st.markdown("#### Case Details")
        st.markdown(f"**Case ID:** `{case_id}`")

        case_data = pd.DataFrame({
            "Variable": ["PD", "Employment", "DTI Ratio", "Co-Signer"],
            "Value": [
                f"{row['PD']:.4f}",
                row["EmploymentType"],
                f"{row['DTIRatio']:.2f}",
                row["HasCoSigner"]
            ]
        })
        st.dataframe(case_data, use_container_width=True, hide_index=True)

with col_analysis:
    with st.container(border=True):
        st.markdown("#### AI Agent Full Analysis")
        st.write(st.session_state["ia_analysis"])

        # Decision comparison
        st.markdown("---")
        st.markdown("**Decision Comparison:**")

        comparison_data = pd.DataFrame({
            "Layer": ["Policy", "AI Agent", "Human"],
            "Decision": [
                decision,
                st.session_state["ia_recommendation"],
                st.session_state.get("human_decision", "Pending")
            ]
        })

        st.dataframe(comparison_data, use_container_width=True, hide_index=True)

        # Discrepancy alert
        if decision != st.session_state["ia_recommendation"]:
            st.warning("Policy and AI Agent disagree. Human judgment required.", icon="⚠️")
