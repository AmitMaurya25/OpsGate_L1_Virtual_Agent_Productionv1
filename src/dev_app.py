import os
import sys
import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from opsgate.db_center import OpsGateDataCenter

st.set_page_config(
    page_title="OpsGate L1 Virtual Agent — Developer & Admin Portal",
    layout="wide",
)

db = OpsGateDataCenter()

st.markdown("""
<style>
    .stApp {
        background-color: #f8fafc;
        color: #0f172a;
    }
    .dev-header {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 14px;
        padding: 16px 20px;
        margin-bottom: 16px;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .dev-badge {
        background: #f0fdfa;
        color: #0f766e;
        border: 1px solid #99f6e4;
        padding: 6px 12px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 600;
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="dev-header">
    <div>
        <div style="font-size:18px;font-weight:700;color:#0f172a;">OpsGate L1 Virtual Agent — Developer & Admin Portal</div>
        <div style="font-size:12.5px;color:#475569;">Live Telemetry • Hybrid RAG Document Ingestion • Mem0 Memory Inspector • Team Roster Config</div>
    </div>
    <div class="dev-badge">Developer Portal • Port 8502</div>
</div>
""", unsafe_allow_html=True)

kb_docs = db.get_kb_documents()
teams = db.get_teams()
telemetry = db.get_telemetry_summary()
total_chunks = sum(int(d.get("chunks", 1)) for d in kb_docs)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Avg Flow Latency", f"{telemetry['avg_latency_ms']} ms")
k2.metric("Avg RAG Confidence", f"{telemetry['avg_rag_confidence']:.2f}")
k3.metric("KB Chunks Indexed", total_chunks)
k4.metric("Configured Teams", len(teams))

tab_perf, tab_kb, tab_mem, tab_teams = st.tabs([
    "Agent & Flow Telemetry",
    "KB & RAG Manager",
    "Mem0 Memory Store",
    "Team Email & Roster Config",
])

with tab_perf:
    st.subheader("Live Route Telemetry & Architecture Stages")
    counts = telemetry["route_counts"]
    perf_df = pd.DataFrame([
        {"Route / Stage": "model_error", "Observed Calls": counts.get("model_error", 0), "Description": "Language model configuration or response error"},
        {"Route / Stage": "guardrail_block", "Observed Calls": counts.get("guardrail_block", 0), "Description": "Schema, credential leak, prompt injection checks"},
        {"Route / Stage": "normal_chat", "Observed Calls": counts.get("normal_chat", 0), "Description": "Basic LLM response for general questions"},
        {"Route / Stage": "hybrid_rag", "Observed Calls": counts.get("hybrid_rag", 0), "Description": "LLM-selected passages with verified runbook quotes"},
        {"Route / Stage": "mcp_tool_lookup", "Observed Calls": counts.get("mcp_tool_lookup", 0), "Description": "Endpoint diagnostic & live ITSM ticket/team queries"},
        {"Route / Stage": "ticket_escalation_hitl", "Observed Calls": counts.get("ticket_escalation_hitl", 0), "Description": "Human-in-the-loop ticket creation, assignment & Outlook dispatch"},
    ])
    st.dataframe(perf_df, use_container_width=True, hide_index=True)

with tab_kb:
    st.subheader("Knowledge Base & RAG Store")
    uploaded_files = st.file_uploader(
        "Upload RAG Documents (TXT, MD, CSV, JSON, LOG)",
        type=["txt", "md", "csv", "json", "log"],
        accept_multiple_files=True,
    )
    upload_cat = st.selectbox(
        "Target Category for Uploaded Documents",
        ["Network", "Hardware", "Identity & Access", "Software & Apps", "Security"],
    )
    if uploaded_files and st.button("Index Uploaded RAG Documents", type="primary"):
        existing_count = len(db.get_kb_documents())
        for idx, up in enumerate(uploaded_files, start=1):
            text_content = up.read().decode("utf-8", errors="ignore").strip()
            if not text_content:
                text_content = f"Uploaded file {up.name}"
            doc_id = f"KB-{100 + existing_count + idx}"
            title = up.name.rsplit(".", 1)[0]
            db.upsert_kb_document(doc_id, title, upload_cat, f"{doc_id} §1.0", text_content)
        st.success(f"Indexed {len(uploaded_files)} file(s) into SQLite RAG store.")
        st.rerun()

    st.divider()
    with st.form("manual_kb_form"):
        c1, c2, c3 = st.columns([1, 2, 1.2])
        doc_id = c1.text_input("Doc ID", value="KB-009")
        title = c2.text_input("Article Title", value="Corporate Proxy & Root Certificate Renewal")
        category = c3.selectbox("Category", ["Network", "Hardware", "Identity & Access", "Software & Apps", "Security"])
        body = st.text_area(
            "Article Content",
            value="1. Download updated corporate root certificate. 2. Install into Trusted Root store. 3. Restart browser and re-test.",
            height=90,
        )
        if st.form_submit_button("Add / Re-Index KB Document") and doc_id.strip() and title.strip() and body.strip():
            db.upsert_kb_document(doc_id.strip(), title.strip(), category, f"{doc_id.strip()} §1.0", body.strip())
            st.success(f"Indexed {doc_id.strip()} into SQLite RAG store.")
            st.rerun()

    st.dataframe(
        pd.DataFrame(db.get_kb_documents())[["id", "title", "category", "section", "chunks", "updated_at"]],
        use_container_width=True,
        hide_index=True,
    )

with tab_mem:
    st.subheader("3-Tier Mem0 Memory Log (Semantic • Episodic • Procedural)")
    st.dataframe(pd.DataFrame(db.get_recent_memories(25)), use_container_width=True, hide_index=True)

with tab_teams:
    st.subheader("Team Email IDs & Engineer Rosters")
    for t in teams:
        with st.form(f"team_form_{t['category']}"):
            col1, col2, col3, col4 = st.columns([1.1, 1.5, 2.0, 0.7])
            col1.markdown(
                f"**{t['category']}**<br><span style='font-size:12px;color:#64748b;'>{t['team_name']}</span>",
                unsafe_allow_html=True,
            )
            new_email = col2.text_input("Team Email", value=t["email"], label_visibility="collapsed")
            new_members = col3.text_input("Members", value=t["members"], label_visibility="collapsed")
            if col4.form_submit_button("Save"):
                db.update_team(t["category"], new_email.strip(), new_members.strip())
                st.success(f"Updated {t['category']} team configuration.")
                st.rerun()
