import os
import sys
import json
import streamlit as st

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from opsgate.schemas import TicketDraft
from opsgate.agent import OpsGateL1Agent
from opsgate.db_center import OpsGateDataCenter
from opsgate.mcp_tools import MCPToolset

st.set_page_config(
    page_title="OpsGate L1 Virtual Agent",
    layout="wide",
    initial_sidebar_state="expanded",
)

db = OpsGateDataCenter()
agent = OpsGateL1Agent(db)
tools = MCPToolset(db)

def approve_ticket(hitl):
    db.save_ticket(
        ticket_id=hitl["ticket_id"],
        subject=hitl["subject"],
        category=hitl["category"],
        priority=hitl["priority"],
        team=hitl["routed_team"],
        assignee=hitl["assigned_person"],
        actions_taken=hitl["actions_taken"],
    )
    dispatch = tools.dispatch_outlook_notification(hitl)
    hitl["approved"] = True
    hitl["outlook_dispatch"] = dispatch


st.markdown("""
<style>
    .stApp {
        background-color: #f8fafc;
        color: #0f172a;
    }
    section[data-testid="stSidebar"] {
        background-color: #ffffff;
        border-right: 1px solid #e2e8f0;
    }
    .top-header {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 12px 18px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 14px;
    }
    .brand-title {
        font-size: 17px;
        font-weight: 700;
        color: #0f172a;
    }
    .status-pill {
        font-size: 12px;
        font-weight: 600;
        color: #166534;
        background: #f0fdf4;
        border: 1px solid #bbf7d0;
        padding: 4px 12px;
        border-radius: 999px;
    }
    .ticket-card-progress {
        background: #fffbeb;
        border: 1px solid #fcd34d;
        border-left: 4px solid #f59e0b;
        border-radius: 10px;
        padding: 11px 12px;
        margin-bottom: 10px;
    }
    .ticket-card-unassigned {
        background: #fef2f2;
        border: 1px solid #fca5a5;
        border-left: 4px solid #ef4444;
        border-radius: 10px;
        padding: 11px 12px;
        margin-bottom: 10px;
    }
    .badge-amber {
        background: #fef3c7;
        color: #92400e;
        border: 1px solid #f59e0b;
        font-size: 11px;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 999px;
    }
    .badge-red {
        background: #fee2e2;
        color: #991b1b;
        border: 1px solid #ef4444;
        font-size: 11px;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 999px;
    }
</style>
""", unsafe_allow_html=True)

if "threads" not in st.session_state:
    st.session_state.threads = {
        "t-1": {
            "title": "VPN Connection Error",
            "group": "Today",
            "messages": [
                {"role": "user", "content": "My VPN won't connect on macOS."},
                {
                    "role": "assistant",
                    "badge": "Hybrid RAG · KB-102 §2.1",
                    "content": "Retrieved runbook guidance from **KB-102 §2.1** (**Corporate VPN & Intranet DNS**):\n\nOpen Cisco AnyConnect, verify gateway `vpn.corp.local`, flush local DNS cache (`sudo dscacheutil -flushcache`), and verify Error 619 vs Error 809.",
                },
            ],
        },
        "t-2": {
            "title": "MFA Reset Request",
            "group": "Today",
            "messages": [
                {"role": "user", "content": "I lost my phone and cannot complete MFA prompt—please raise a ticket."},
                {
                    "role": "assistant",
                    "badge": "HITL Escalation · P2",
                    "content": "Automatic L1 resolution is exhausted or escalated by policy. Review and approve the ticket below to assign it to **Ananya Nair (IAM-L2)** (IAM-L2).",
                    "hitl": {
                        "ticket_id": "INC001410",
                        "subject": "I lost my phone and cannot complete MFA prompt—please raise a ticket.",
                        "category": "Identity & Access",
                        "priority": "P2",
                        "routed_team": "IAM-L2",
                        "team_email": "iam-helpdesk@corp.example.com",
                        "assigned_person": "Ananya Nair (IAM-L2)",
                        "actions_taken": ["Verified user session", "Confirmed MFA push failure"],
                        "approved": False,
                    },
                },
            ],
        },
    }

if "active_thread" not in st.session_state:
    st.session_state.active_thread = "t-1"

with st.sidebar:
    if st.button("+ New chat", use_container_width=True):
        new_id = f"t-{len(st.session_state.threads) + 1}"
        st.session_state.threads[new_id] = {
            "title": "New Support Chat",
            "group": "Today",
            "messages": [
                {
                    "role": "assistant",
                    "badge": "L1 Assistant",
                    "content": "Hello! I am OpsGate L1 Virtual Agent.",
                }
            ],
        }
        st.session_state.active_thread = new_id
        st.rerun()

    st.markdown("**TODAY**")
    for tid, tdata in list(st.session_state.threads.items()):
        btn_type = "primary" if tid == st.session_state.active_thread else "secondary"
        if st.button(tdata["title"], key=f"nav_{tid}", type=btn_type, use_container_width=True):
            st.session_state.active_thread = tid
            st.rerun()

st.markdown("""
<div class="top-header">
    <div class="brand-title">OpsGate L1 Virtual Agent</div>
    <div class="status-pill">IT Service Desk Active</div>
</div>
""", unsafe_allow_html=True)

chat_col, ticket_col = st.columns([2.4, 1.0], gap="large")

with chat_col:
    current = st.session_state.threads[st.session_state.active_thread]
    for idx, msg in enumerate(current["messages"]):
        with st.chat_message(msg["role"]):
            if msg["role"] == "assistant":
                st.caption(f"OpsGate L1 Virtual Agent · {msg.get('badge', 'L1 Assistant')}")
                st.markdown(msg["content"])

                if msg.get("hitl"):
                    hitl = msg["hitl"]
                    if not hitl.get("approved"):
                        st.warning(
                            f"Escalation Approval Required — **{hitl['routed_team']}** ({hitl['assigned_person']})"
                        )
                    st.code(json.dumps(hitl, indent=2), language="json")

                    if not hitl.get("approved"):
                        c1, c2 = st.columns(2)
                        if c1.button(
                            "Approve & Raise Ticket",
                            key=f"app_{st.session_state.active_thread}_{idx}",
                            type="primary",
                        ):
                            approve_ticket(hitl)
                            st.rerun()
                        if c2.button("Do Not Raise", key=f"rej_{st.session_state.active_thread}_{idx}"):
                            msg["hitl"] = None
                            st.rerun()
                    else:
                        st.success(
                            f"Ticket **{hitl['ticket_id']}** created & Outlook dispatch logged for `{hitl['team_email']}`."
                        )
            else:
                st.write(msg["content"])

    user_prompt = st.chat_input("Message OpsGate L1 Virtual Agent...")
    if user_prompt:
        if current["title"] == "New Support Chat":
            current["title"] = user_prompt[:30]
        previous = current["messages"][-1]
        pending = previous.get("hitl")
        draft = TicketDraft(**pending) if pending and not pending.get("approved") else None
        current["messages"].append({"role": "user", "content": user_prompt})
        res = agent.run(user_prompt, pending_ticket=draft)
        if draft and res.hitl and res.hitl.ticket_id == draft.ticket_id:
            previous.pop("hitl")
        assistant_entry = {
            "role": "assistant",
            "badge": f"{res.badge} · {res.latency_ms} ms",
            "content": res.content,
        }
        if res.hitl:
            assistant_entry["hitl"] = res.hitl.model_dump()
        if draft and res.hitl and res.hitl.ticket_id == draft.ticket_id:
            consent = user_prompt.strip().casefold().rstrip(".!")
            if consent in {"yes", "yes please", "raise it", "raise the ticket", "yes, raise it",
                           "yes, raise the ticket", "approve", "approve and raise ticket"}:
                approve_ticket(assistant_entry["hitl"])
                assistant_entry["content"] = f"Raised **{draft.ticket_id}** with **{draft.routed_team}**."
        current["messages"].append(assistant_entry)
        st.rerun()

with ticket_col:
    tickets = db.get_tickets()
    st.markdown(f"### Raised Tickets ({len(tickets)})")
    for tk in tickets:
        is_prog = tk["status"] == "In-Progress"
        card_cls = "ticket-card-progress" if is_prog else "ticket-card-unassigned"
        badge_cls = "badge-amber" if is_prog else "badge-red"
        st.markdown(
            f"""
            <div class="{card_cls}">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
                    <span style="font-family:monospace;font-weight:700;font-size:12px;">{tk['ticket_id']} · {tk['priority']}</span>
                    <span class="{badge_cls}">{tk['status']}</span>
                </div>
                <div style="font-weight:600;font-size:13.5px;margin-bottom:4px;">{tk['subject']}</div>
                <div style="font-size:12px;color:#475569;margin-bottom:4px;">Category: <b>{tk['category']}</b> · Team: <b>{tk['team']}</b></div>
                <div style="font-size:12px;font-weight:600;color:#0f172a;">Assigned to: {tk['assignee']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
