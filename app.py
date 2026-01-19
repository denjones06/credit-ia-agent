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

# -------- COMPACT CSS --------
st.markdown("""
<style>
    .block-container {
        padding-top: 1rem;
        padding-bottom: 0rem;
        padding-left: 2rem;
        padding-right: 2rem;
    }
    header {visibility: hidden;}
    .stDeployButton {display: none;}
    div[data-testid="stMetric"] {
        background-color: #262730;
        border-radius: 8px;
        padding: 10px 15px;
        border-left: 4px solid #1f77b4;
    }
    div[data-testid="stMetric"] label {
        color: #FAFAFA !important;
        font-weight: 600 !important;
    }
    .stAlert {padding: 0.5rem 1rem; margin: 0.25rem 0;}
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
            analisis = f"Absence of stable income represents fundamental credit risk. DTI of {dti_pct} with no employment severely compromises debt servicing capacity."
        elif dti_val > 0.5:
            analisis = f"Debt burden ({dti_pct}) exceeds prudent thresholds. Limited capacity to absorb additional debt service."
        else:
            analisis = f"PD of {pd_pct} places application in high-risk segment with elevated loss-given-default rates."
    elif pd_val < 0.10 and dti_val < 0.35:
        rec = "APPROVE"
        analisis = f"Strong profile: low PD ({pd_pct}), healthy debt capacity ({dti_pct} DTI). Standard terms recommended."
    else:
        rec = "REVIEW"
        if pd_val < 0.10 and dti_val >= 0.35:
            analisis = f"Mixed signals: PD ({pd_pct}) acceptable but DTI of {dti_pct} limits financial flexibility. Verify income stability before approval."
        elif pd_val >= 0.10 and dti_val < 0.35:
            analisis = f"Borderline PD ({pd_pct}) but conservative DTI ({dti_pct}) provides cushion. Enhanced due diligence recommended."
        else:
            analisis = f"Case at margin of risk appetite. Recommend committee review focusing on employment tenure and savings buffer."

    return rec, analisis


def obtener_recomendacion_ia(pd_value, decision_auto, employment_type, dti, has_cosigner):
    client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))
    prompt = f"""Actuá como un analista de riesgo crediticio senior. Caso: PD={pd_value}, Recomendación automática={decision_auto}, EmploymentType={employment_type}, DTIRatio={dti}, HasCoSigner={has_cosigner}. Respondé en formato: DECISION|ANALISIS (máximo 2 líneas). DECISION debe ser APPROVE, REVIEW o REJECT."""

    message = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=150,
        messages=[{"role": "user", "content": prompt}]
    )

    response = message.content[0].text
    if "|" in response:
        parts = response.split("|", 1)
        return parts[0].strip(), parts[1].strip()
    return "REVIEW", response


# -------- DATA --------
# Caso donde Policy=APPROVE pero AI=REVIEW (PD baja, DTI moderado-alto)
row = pd.Series({
    "LoanID": "DEMO-001",
    "PD": 0.08,
    "EmploymentType": "Full-time",
    "DTIRatio": 0.42,
    "HasCoSigner": "No"
})
case_id = row["LoanID"]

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
            row["PD"], decision, row["EmploymentType"],
            row["DTIRatio"], row["HasCoSigner"]
        )
    else:
        rec, analisis = obtener_recomendacion_ia(
            row["PD"], decision, row["EmploymentType"],
            row["DTIRatio"], row["HasCoSigner"]
        )
    st.session_state["ia_recommendation"] = rec
    st.session_state["ia_analysis"] = analisis

# -------- UI (COMPACT - NO SCROLL) --------

# Header
col_title, col_mode = st.columns([5, 1])
with col_title:
    st.markdown("## Credit Decision Demo")
with col_mode:
    if modo_mock:
        st.caption("Demo Mode")

# ============ ROW 1: METRICS ============
col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric("Case ID", case_id)
with col2:
    st.metric("PD", f"{row['PD'] * 100:.1f}%")
with col3:
    st.metric("Employment", row["EmploymentType"])
with col4:
    st.metric("DTI", f"{row['DTIRatio'] * 100:.0f}%")
with col5:
    st.metric("Co-Signer", row["HasCoSigner"])

st.divider()

# ============ ROW 2: THREE DECISIONS ============
col_policy, col_ai, col_human = st.columns(3)

with col_policy:
    with st.container(border=True):
        st.markdown("**Policy-based**")
        if decision == "APPROVE":
            st.success(f"✅ APPROVE")
        elif decision == "REVIEW":
            st.warning(f"🟡 REVIEW")
        else:
            st.error(f"❌ REJECT")
        st.caption("Deterministic rules")

with col_ai:
    with st.container(border=True):
        st.markdown("**AI Agent**")
        ia_rec = st.session_state["ia_recommendation"]
        if ia_rec == "APPROVE":
            st.success(f"✅ APPROVE")
        elif ia_rec == "REVIEW":
            st.warning(f"🟡 REVIEW")
        else:
            st.error(f"❌ REJECT")
        st.caption(st.session_state["ia_analysis"][:100] + "..." if len(st.session_state["ia_analysis"]) > 100 else st.session_state["ia_analysis"])

with col_human:
    with st.container(border=True):
        st.markdown("**Human Decision**")

        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("✅", key="approve", use_container_width=True):
                st.session_state["human_decision"] = "APPROVE"
                save_decision(case_id, float(row["PD"]), decision,
                            st.session_state["ia_recommendation"],
                            st.session_state["ia_analysis"], "APPROVE")
                st.rerun()
        with c2:
            if st.button("🟡", key="review", use_container_width=True):
                st.session_state["human_decision"] = "REVIEW"
                save_decision(case_id, float(row["PD"]), decision,
                            st.session_state["ia_recommendation"],
                            st.session_state["ia_analysis"], "REVIEW")
                st.rerun()
        with c3:
            if st.button("❌", key="reject", use_container_width=True):
                st.session_state["human_decision"] = "REJECT"
                save_decision(case_id, float(row["PD"]), decision,
                            st.session_state["ia_recommendation"],
                            st.session_state["ia_analysis"], "REJECT")
                st.rerun()

        decision_humana = st.session_state.get("human_decision")
        if decision_humana:
            if decision_humana == "APPROVE":
                st.success(f"✅ {decision_humana}")
            elif decision_humana == "REVIEW":
                st.warning(f"🟡 {decision_humana}")
            else:
                st.error(f"❌ {decision_humana}")
        else:
            st.info("⏳ Pending")

# ============ ROW 3: DISCREPANCY ALERT + ANALYSIS ============
st.divider()

col_alert, col_analysis = st.columns([1, 2])

with col_alert:
    if decision != st.session_state["ia_recommendation"]:
        st.warning(f"⚠️ **Discrepancy detected**\n\nPolicy: {decision}\n\nAI Agent: {st.session_state['ia_recommendation']}")
    else:
        st.success(f"✓ Policy and AI agree: **{decision}**")

with col_analysis:
    st.markdown("**AI Analysis**")
    st.write(st.session_state["ia_analysis"])
