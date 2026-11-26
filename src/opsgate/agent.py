import re
import time
from typing import Optional

from opsgate.db_center import OpsGateDataCenter
from opsgate.guardrails import evaluate_input_guardrails
from opsgate.llm import ANSWER, ROUTER, SELECT, ChatModel, Decision, GroundedAnswer, ModelUnavailable, Selection
from opsgate.mcp_tools import MCPToolset
from opsgate.rag_engine import HybridSelfRAG
from opsgate.schemas import AgentResponse, TicketDraft


class OpsGateL1Agent:
    def __init__(self, db: Optional[OpsGateDataCenter] = None, model=None):
        self.db = db or OpsGateDataCenter()
        self.rag = HybridSelfRAG(self.db)
        self.tools = MCPToolset(self.db)
        self.model = model or ChatModel()

    def _classify_category_and_priority(self, lower: str) -> tuple[str, str]:
        if any(k in lower for k in ["stolen", "phishing", "breach", "security", "ransomware"]):
            return "Security", "P1"
        if any(k in lower for k in ["mfa", "iam", "admin account", "lockout", "authenticator", "otp"]):
            return "Identity & Access", "P2"
        if any(k in lower for k in ["laptop", "screen", "battery", "dock", "monitor", "hardware", "power on"]):
            return "Hardware", "P2"
        if any(k in lower for k in ["outlook", "printer", "office", "teams", "app"]):
            return "Software & Apps", "P3"
        return "Network", "P3"

    def _diagnose(self, prompt, t0):
        lower = prompt.lower()
        device = self.tools.inspect_device_context()
        inc_match = re.search(r"inc\d+", lower)
        ticket_id = inc_match.group(0).upper() if inc_match else ""
        ticket_info = self.tools.lookup_tickets(ticket_id)

        if "identity" in lower or "mfa" in lower:
            routing = self.tools.lookup_team_routing("Identity & Access")
            content = (
                f"Identity/MFA escalations route to **{routing['team']}** (`{routing['email']}`), "
                f"lead assignee **{routing['assignee']}**."
            )
            outputs = {"routing": routing, "device": device}
        elif "matched_ticket" in ticket_info:
            tk = ticket_info["matched_ticket"]
            content = (
                f"Ticket **{tk['ticket_id']}** (*{tk['subject']}*) is currently **{tk['status']}** "
                f"with SLA priority **{tk['priority']}**, assigned to **{tk['assignee']}**."
            )
            outputs = {"ticket": tk, "device": device}
        else:
            open_list = ticket_info.get("tickets", [])
            top_tk = open_list[0] if open_list else {}
            content = (
                f"Endpoint **{device['hostname']}** ({device['os_version']}, {device['vpn_client']}) checked. "
                f"Latest diagnostic event: `{device['recent_vpn_event']}`. "
                f"Active tickets in queue: **{len(open_list)}** (latest: **{top_tk.get('ticket_id', 'N/A')}** — {top_tk.get('status', 'N/A')})."
            )
            outputs = {"device": device, "tickets": ticket_info}

        latency = max(38, int((time.perf_counter() - t0) * 1000))
        self.db.record_telemetry("Semantic", "mcp_tool_lookup", "Executed MCP diagnostic & ITSM lookup", latency, 0.0)
        return AgentResponse(
            route="mcp_tool_lookup",
            badge="MCP Tool · Diagnostics",
            content=content,
            latency_ms=latency,
            tool_outputs=outputs,
        )

    def _ticket(self, issue, miss, confidence, t0):
        category, priority = self._classify_category_and_priority(issue.lower())
        routing = self.tools.lookup_team_routing(category)
        actions = ["Prepared ticket for review"]
        if miss:
            actions.insert(0, "Searched the IT knowledge base")
        draft = TicketDraft(
            ticket_id=self.db.reserve_ticket_id(), subject=issue[:72], category=category,
            priority=priority, routed_team=routing["team"], team_email=routing["email"],
            assigned_person=routing["assignee"], actions_taken=actions,
        )
        message = "I don’t know the answer from the IT knowledge base. " if miss else ""
        return self._reply(
            "ticket_escalation_hitl", "Ticket approval", message +
            f"You can raise a ticket with **{draft.routed_team}**. Reply **raise it** or select **Approve & Raise Ticket** to send it.",
            t0, "Procedural", hitl=draft, rag_confidence=confidence, tool_outputs={"routing": routing},
        )

    def _reply(self, route, badge, content, t0, tier, **fields):
        latency = round((time.perf_counter() - t0) * 1000)
        self.db.record_telemetry(tier, route, badge, latency, fields.get("rag_confidence", 0.0))
        return AgentResponse(route=route, badge=badge, content=content, latency_ms=latency, **fields)

    def _answer_it(self, prompt, terms, t0):
        candidates, confidence = self.rag.search(f"{prompt} {terms}")
        chunks = [
            {"id": i, "section": d["section"], "title": d["title"], "content": d["content"]}
            for i, d in enumerate(candidates)
        ]
        if chunks:
            selection = self.model.ask(SELECT, {"question": prompt, "chunks": chunks}, Selection)
            if any(i < 0 or i >= len(chunks) for i in selection.chunk_ids):
                raise ModelUnavailable("The model returned an invalid source reference. Please retry.")
            selected = {i: chunks[i] for i in selection.chunk_ids}
            if selected:
                answer = self.model.ask(ANSWER, {"question": prompt, "chunks": list(selected.values())}, GroundedAnswer)
                lines, citations = [], []
                for excerpt in answer.excerpts:
                    source = selected.get(excerpt.chunk_id)
                    quote = excerpt.quote.strip()
                    if not source or not quote or quote not in source["content"]:
                        # Reject the entire answer if any passage cannot be verified.
                        break
                    lines.append(quote)
                    if source["section"] not in citations:
                        citations.append(source["section"])
                else:
                    if lines:
                        body = "\n\n".join(lines) + "\n\nSource: " + ", ".join(citations)
                        return self._reply("hybrid_rag", "IT knowledge base", body, t0, "Semantic",
                                           citations=citations, rag_confidence=confidence)
        return self._ticket(prompt, True, confidence, t0)

    def run(self, raw_prompt: str, pending_ticket: Optional[TicketDraft] = None) -> AgentResponse:
        t0 = time.perf_counter()
        guard = evaluate_input_guardrails(raw_prompt)
        if not guard.allowed:
            return self._reply("guardrail_block", f"Guardrail · {guard.matched_rule}",
                               guard.reason, t0, "Procedural")
        prompt = raw_prompt.strip()
        try:
            payload = {"question": prompt}
            if pending_ticket:
                payload["pending_ticket_subject"] = pending_ticket.subject
            decision = self.model.ask(ROUTER, payload, Decision)
            if decision.route == "normal_chat":
                if not decision.answer.strip():
                    raise ModelUnavailable("The language model returned an empty answer. Please retry.")
                return self._reply("normal_chat", "L1 Assistant · Direct", decision.answer.strip(), t0, "Episodic")
            if decision.route == "mcp_tool_lookup":
                return self._diagnose(prompt, t0)
            if decision.route == "ticket_escalation_hitl":
                if pending_ticket and decision.use_pending_ticket:
                    return self._reply("ticket_escalation_hitl", "Ticket approval",
                                       "Select **Approve & Raise Ticket** to send the ticket for this issue.",
                                       t0, "Procedural", hitl=pending_ticket)
                return self._ticket(prompt, False, 0.0, t0)
            return self._answer_it(prompt, decision.search_terms, t0)
        except ModelUnavailable as exc:
            return self._reply("model_error", "Language model unavailable", str(exc), t0, "Procedural")
