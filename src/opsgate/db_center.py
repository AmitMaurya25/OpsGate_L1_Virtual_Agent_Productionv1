import json
import os
import sqlite3
from datetime import datetime
from typing import Any, Dict, List
from opsgate.config import settings

DEFAULT_TEAMS = [
    {
        "category": "Network",
        "team_name": "Network-Ops",
        "email": "network-ops@corp.example.com",
        "members": "Rohan Verma, Aarav Nair, Neha Kulkarni, Ananya Iyer",
    },
    {
        "category": "Hardware",
        "team_name": "Endpoint-Field-Ops",
        "email": "hardware-support@corp.example.com",
        "members": "Pooja Sharma, Siddharth Menon, Kavita Joshi, Devansh Rao",
    },
    {
        "category": "Identity & Access",
        "team_name": "IAM-L2",
        "email": "iam-helpdesk@corp.example.com",
        "members": "Ananya Nair, Vikramaditya Sen, Meera Krishnan, Karan Kapoor",
    },
    {
        "category": "Software & Apps",
        "team_name": "Workplace-Support",
        "email": "apps-support@corp.example.com",
        "members": "Vikram Sethi, Pranav Tiwari, Divya Malhotra, Ritika Saxena",
    },
    {
        "category": "Security",
        "team_name": "SOC-Incidents",
        "email": "soc-incidents@corp.example.com",
        "members": "Kabir Chatterjee, Nandini Pillai, Arjun Sethi, Tanvi Hegde",
    },
]

DEFAULT_TICKETS = [
    {
        "ticket_id": "INC001248",
        "subject": "VPN Access Error 809 on macOS",
        "category": "Network",
        "priority": "P3",
        "status": "In-Progress",
        "team": "Network-Ops",
        "assignee": "Rohan Verma (Network-Ops)",
        "actions_taken": "Verified gateway vpn.corp.local; flushed local DNS cache",
        "created_at": "2026-11-26 09:15:00",
    },
    {
        "ticket_id": "INC001302",
        "subject": "MFA Hardware Token Reset Request",
        "category": "Identity & Access",
        "priority": "P2",
        "status": "Not Assigned",
        "team": "IAM-L2",
        "assignee": "Unassigned — Queued for IAM-L2 Triage",
        "actions_taken": "Confirmed push delivery timeout on secondary device",
        "created_at": "2026-11-26 10:05:00",
    },
]


class OpsGateDataCenter:
    """SQLite database, knowledge base index, ticket store, and 3-tier Mem0-style memory persistence."""

    def __init__(self, db_path: str = settings.sqlite_db_path, seed_path: str = settings.kb_seed_path) -> None:
        self.db_path = db_path
        self.seed_path = seed_path
        os.makedirs(os.path.dirname(self.db_path) or ".", exist_ok=True)
        self.init_schema()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def init_schema(self) -> None:
        conn = self.connect()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS kb_documents (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                section TEXT NOT NULL,
                content TEXT NOT NULL,
                chunks INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS support_teams (
                category TEXT PRIMARY KEY,
                team_name TEXT NOT NULL,
                email TEXT NOT NULL,
                members TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS service_tickets (
                ticket_id TEXT PRIMARY KEY,
                subject TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
                team TEXT NOT NULL,
                assignee TEXT NOT NULL,
                actions_taken TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS memory_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tier TEXT NOT NULL,
                route_path TEXT NOT NULL,
                summary TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS telemetry_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                route_path TEXT NOT NULL,
                latency_ms INTEGER NOT NULL,
                rag_confidence REAL NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        if cur.execute("SELECT COUNT(*) FROM kb_documents").fetchone()[0] == 0 and os.path.exists(self.seed_path):
            with open(self.seed_path, "r", encoding="utf-8") as f:
                seed_docs = json.load(f)
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for d in seed_docs:
                cur.execute(
                    """
                    INSERT INTO kb_documents (id, title, category, section, content, chunks, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (d["id"], d["title"], d["category"], d["section"], d["content"], int(d.get("chunks", 1)), now),
                )

        if cur.execute("SELECT COUNT(*) FROM support_teams").fetchone()[0] == 0:
            for t in DEFAULT_TEAMS:
                cur.execute(
                    "INSERT INTO support_teams (category, team_name, email, members) VALUES (?, ?, ?, ?)",
                    (t["category"], t["team_name"], t["email"], t["members"]),
                )

        if cur.execute("SELECT COUNT(*) FROM service_tickets").fetchone()[0] == 0:
            for tk in DEFAULT_TICKETS:
                cur.execute(
                    """
                    INSERT INTO service_tickets (ticket_id, subject, category, priority, status, team, assignee, actions_taken, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        tk["ticket_id"],
                        tk["subject"],
                        tk["category"],
                        tk["priority"],
                        tk["status"],
                        tk["team"],
                        tk["assignee"],
                        tk["actions_taken"],
                        tk["created_at"],
                    ),
                )

        if cur.execute("SELECT COUNT(*) FROM memory_entries").fetchone()[0] == 0:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cur.executemany(
                "INSERT INTO memory_entries (tier, route_path, summary, created_at) VALUES (?, ?, ?, ?)",
                [
                    ("Semantic", "seed_init", "Endpoint profile: macOS 15.1, Cisco AnyConnect 5.1, Corporate UPN active", now),
                    ("Procedural", "seed_init", "Escalation rule: Always require explicit user approval before ticket creation", now),
                    ("Episodic", "seed_init", "Prior ticket INC001248 logged for VPN Error 809 on macOS", now),
                ],
            )

        conn.commit()
        conn.close()

    def get_kb_documents(self) -> List[Dict[str, Any]]:
        conn = self.connect()
        rows = [dict(r) for r in conn.execute("SELECT * FROM kb_documents ORDER BY id ASC").fetchall()]
        conn.close()
        return rows

    def upsert_kb_document(self, doc_id: str, title: str, category: str, section: str, content: str) -> None:
        chunks = max(1, (len(content.split()) + 59) // 60)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = self.connect()
        conn.execute(
            """
            INSERT INTO kb_documents (id, title, category, section, content, chunks, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                category=excluded.category,
                section=excluded.section,
                content=excluded.content,
                chunks=excluded.chunks,
                updated_at=excluded.updated_at
            """,
            (doc_id, title, category, section, content, chunks, now),
        )
        conn.commit()
        conn.close()

    def get_teams(self) -> List[Dict[str, Any]]:
        conn = self.connect()
        rows = [dict(r) for r in conn.execute("SELECT * FROM support_teams ORDER BY category ASC").fetchall()]
        conn.close()
        return rows

    def update_team(self, category: str, email: str, members: str) -> None:
        conn = self.connect()
        conn.execute("UPDATE support_teams SET email = ?, members = ? WHERE category = ?", (email, members, category))
        conn.commit()
        conn.close()

    def get_tickets(self) -> List[Dict[str, Any]]:
        conn = self.connect()
        rows = [dict(r) for r in conn.execute("SELECT * FROM service_tickets ORDER BY rowid DESC").fetchall()]
        conn.close()
        return rows

    def reserve_ticket_id(self) -> str:
        # Reserve numbers independently of approval so concurrent drafts stay distinct.
        conn = self.connect()
        try:
            with conn:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("CREATE TABLE IF NOT EXISTS ticket_sequence (last_number INTEGER NOT NULL)")
                row = conn.execute("SELECT last_number FROM ticket_sequence").fetchone()
                if row is None:
                    largest = conn.execute(
                        "SELECT MAX(CAST(SUBSTR(ticket_id, 4) AS INTEGER)) FROM service_tickets"
                    ).fetchone()[0]
                    number = max(largest or 0, 1410) + 1
                    conn.execute("INSERT INTO ticket_sequence VALUES (?)", (number,))
                else:
                    number = row[0] + 1
                    conn.execute("UPDATE ticket_sequence SET last_number = ?", (number,))
            return f"INC00{number}"
        finally:
            conn.close()

    def save_ticket(
        self,
        ticket_id: str,
        subject: str,
        category: str,
        priority: str,
        team: str,
        assignee: str,
        actions_taken: List[str],
    ) -> Dict[str, Any]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        actions_str = "; ".join(actions_taken) if actions_taken else "L1 triage completed"
        conn = self.connect()
        inserted = conn.execute(
            """
            INSERT INTO service_tickets
            (ticket_id, subject, category, priority, status, team, assignee, actions_taken, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(ticket_id) DO NOTHING
            """,
            (ticket_id, subject, category, priority, "In-Progress", team, assignee, actions_str, now),
        )
        if not inserted.rowcount:
            existing = dict(conn.execute("SELECT * FROM service_tickets WHERE ticket_id = ?", (ticket_id,)).fetchone())
            conn.close()
            return existing
        conn.execute(
            "INSERT INTO memory_entries (tier, route_path, summary, created_at) VALUES (?, ?, ?, ?)",
            ("Episodic", "ticket_escalation_hitl", f"Approved ticket {ticket_id} routed to {assignee} ({team})", now),
        )
        conn.commit()
        conn.close()
        return {
            "ticket_id": ticket_id,
            "subject": subject,
            "category": category,
            "priority": priority,
            "status": "In-Progress",
            "team": team,
            "assignee": assignee,
            "actions_taken": actions_str,
            "created_at": now,
        }

    def record_telemetry(self, tier: str, route_path: str, summary: str, latency_ms: int, rag_confidence: float) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = self.connect()
        conn.execute(
            "INSERT INTO memory_entries (tier, route_path, summary, created_at) VALUES (?, ?, ?, ?)",
            (tier, route_path, summary, now),
        )
        conn.execute(
            "INSERT INTO telemetry_events (route_path, latency_ms, rag_confidence, created_at) VALUES (?, ?, ?, ?)",
            (route_path, latency_ms, rag_confidence, now),
        )
        conn.commit()
        conn.close()

    def get_recent_memories(self, limit: int = 12) -> List[Dict[str, Any]]:
        conn = self.connect()
        rows = [
            dict(r)
            for r in conn.execute("SELECT * FROM memory_entries ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        ]
        conn.close()
        return rows

    def get_telemetry_summary(self) -> Dict[str, Any]:
        conn = self.connect()
        rows = [dict(r) for r in conn.execute("SELECT * FROM telemetry_events").fetchall()]
        conn.close()
        if not rows:
            return {"total_queries": 0, "avg_latency_ms": 215, "avg_rag_confidence": 0.84, "route_counts": {}}
        total = len(rows)
        avg_lat = round(sum(r["latency_ms"] for r in rows) / total)
        rag_rows = [r["rag_confidence"] for r in rows if r["rag_confidence"] > 0]
        avg_conf = round(sum(rag_rows) / len(rag_rows), 2) if rag_rows else 0.84
        counts: Dict[str, int] = {}
        for r in rows:
            counts[r["route_path"]] = counts.get(r["route_path"], 0) + 1
        return {
            "total_queries": total,
            "avg_latency_ms": avg_lat,
            "avg_rag_confidence": avg_conf,
            "route_counts": counts,
        }
