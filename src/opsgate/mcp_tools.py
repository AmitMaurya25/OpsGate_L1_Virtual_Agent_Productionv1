from typing import Any, Dict
from opsgate.db_center import OpsGateDataCenter


class MCPToolset:
    """Sandboxed MCP-style operational diagnostic and ITSM lookup tools."""

    def __init__(self, db: OpsGateDataCenter) -> None:
        self.db = db

    def inspect_device_context(self) -> Dict[str, Any]:
        return {
            "hostname": "MacBook-Pro-09.corp.local",
            "os_version": "macOS Sequoia 15.1",
            "vpn_client": "Cisco Secure Client 5.1.4",
            "wifi_ssid": "Corp-Secure (802.1X EAP-TLS)",
            "recent_vpn_event": "AnyConnect gateway heartbeat timeout (Code 809) on UDP 443",
        }

    def lookup_tickets(self, ticket_id: str = "") -> Dict[str, Any]:
        tickets = self.db.get_tickets()
        if ticket_id:
            for tk in tickets:
                if tk["ticket_id"].upper() == ticket_id.upper():
                    return {"matched_ticket": tk, "total_open": len(tickets)}
        return {"tickets": tickets, "total_open": len(tickets)}

    def lookup_team_routing(self, category: str) -> Dict[str, str]:
        teams = {t["category"]: t for t in self.db.get_teams()}
        info = teams.get(category) or teams.get("Software & Apps")
        members = [m.strip() for m in info["members"].split(",") if m.strip()]
        lead = members[0] if members else "L2 Support Engineer"
        return {
            "category": category,
            "team": info["team_name"],
            "email": info["email"],
            "assignee": f"{lead} ({info['team_name']})",
            "roster": info["members"],
        }

    def dispatch_outlook_notification(self, ticket_payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "channel": "Outlook / SMTP Bridge",
            "recipient": ticket_payload.get("team_email", "service-desk@corp.example.com"),
            "subject": f"[{ticket_payload['ticket_id']}] {ticket_payload['priority']} Escalation: {ticket_payload['subject']}",
            "delivery_status": "QUEUED_AND_LOGGED",
        }
