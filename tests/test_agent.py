import json
from unittest.mock import Mock

import pytest
from opsgate import llm
from opsgate.agent import OpsGateL1Agent
from opsgate.db_center import OpsGateDataCenter


@pytest.fixture
def system(tmp_path, monkeypatch):
    db = OpsGateDataCenter(str(tmp_path / "tickets.db"), seed_path="data/kb_seed.json")
    model = llm.ChatModel()
    monkeypatch.setattr(llm, "settings", Mock(groq_api_key="test", openai_api_key=""))
    model.client = Mock()
    model.model = "test"
    create = model.client.chat.completions.create

    def replies(*items):
        def response(item):
            result = Mock()
            result.choices = [Mock()]
            result.choices[0].message.content = json.dumps(item)
            return result
        create.side_effect = [response(item) for item in items]

    return OpsGateL1Agent(db, model), db, replies, create


def test_direct_chat(system):
    agent, _, replies, create = system
    replies({"route": "normal_chat", "answer": "Rayleigh scattering makes the sky appear blue."})
    agent.rag.search = Mock(side_effect=AssertionError)
    res = agent.run("Why is the sky blue?")
    assert res.route == "normal_chat"
    assert "Rayleigh" in res.content
    assert create.call_count == 1


def test_grounded_answer(system):
    agent, db, replies, create = system
    quote = db.get_kb_documents()[0]["content"]
    replies({"route": "hybrid_rag", "search_terms": "Corporate VPN AnyConnect macOS"},
            {"chunk_ids": [0]}, {"excerpts": [{"chunk_id": 0, "quote": quote}]})
    res = agent.run("Hi, my VPN won't connect on macOS.")
    assert res.route == "hybrid_rag" and quote in res.content
    assert res.citations == ["KB-102 §2.1"]
    assert [c.kwargs["messages"][0]["content"] for c in create.call_args_list] == [llm.ROUTER, llm.SELECT, llm.ANSWER]
    final = json.loads(create.call_args.kwargs["messages"][1]["content"])
    assert [chunk["id"] for chunk in final["chunks"]] == [0]


@pytest.mark.parametrize("stages", [
    [{"chunk_ids": []}],
    [{"chunk_ids": [0]}, {"excerpts": []}],
    [{"chunk_ids": [0]}, {"excerpts": [{"chunk_id": 0, "quote": "Invented fix"}]}],
    [{"chunk_ids": [0]}, {"excerpts": [{"chunk_id": 2, "quote": "Wrong source"}]}],
])
def test_insufficient_evidence_offers_ticket(system, stages):
    agent, db, replies, _ = system
    question = "What is our VPN license renewal price?"
    before = db.get_tickets()
    replies({"route": "hybrid_rag"}, *stages)
    result = agent.run(question)
    assert "don’t know" in result.content and "Invented fix" not in result.content
    assert result.hitl.subject == question and not result.hitl.approved
    assert db.get_tickets() == before
    replies({"route": "ticket_escalation_hitl", "use_pending_ticket": True})
    assert agent.run("yes, raise it", result.hitl).hitl == result.hitl


def test_empty_kb(system):
    agent, db, replies, create = system
    with db.connect() as conn:
        conn.execute("DELETE FROM kb_documents")
    replies({"route": "hybrid_rag"})
    assert agent.run("VPN help").hitl
    assert create.call_count == 1


def test_operational_lookup(system):
    agent, _, replies, create = system
    replies({"route": "mcp_tool_lookup"})
    res = agent.run("Check ticket INC001248.")
    assert res.route == "mcp_tool_lookup" and "INC001248" in res.content
    assert create.call_count == 1


def test_escalation_and_approval(system):
    agent, db, replies, _ = system
    replies(*[{"route": "ticket_escalation_hitl"}] * 2)
    first = agent.run("Raise a ticket for my lost MFA phone").hitl
    second = agent.run("Create a ticket for my screen").hitl
    assert first.routed_team == "IAM-L2"
    assert first.ticket_id != second.ticket_id
    before = len(db.get_tickets())
    for _ in range(2):
        db.save_ticket(first.ticket_id, first.subject, first.category, first.priority,
                       first.routed_team, first.assigned_person, first.actions_taken)
    assert len(db.get_tickets()) == before + 1
    assert all(t["ticket_id"] != second.ticket_id for t in db.get_tickets())


def test_guardrail_block(system):
    agent, _, _, create = system
    assert agent.run("My password is test-example").route == "guardrail_block"
    create.assert_not_called()


def test_missing_key(system, monkeypatch):
    agent, _, _, create = system
    monkeypatch.setattr(llm, "settings", Mock(groq_api_key="", openai_api_key=""))
    result = agent.run("Hello")
    assert result.route == "model_error" and "GROQ_API_KEY" in result.content
    create.assert_not_called()


def test_bad_model_output(system):
    agent, _, replies, _ = system
    replies({"route": "make_something_up"})
    result = agent.run("My VPN is down")
    assert result.route == "model_error" and result.hitl is None


def test_long_uploaded_article(system):
    agent, db, _, _ = system
    db.upsert_kb_document("long", "Policy", "Network", "KB-900", "unrelated " * 800 + "Acme renewal uses form QZ618.")
    chunks, _ = agent.rag.search("QZ618 renewal")
    assert "QZ618" in chunks[0]["content"]
    assert all(len(chunk["content"]) <= 1200 for chunk in chunks)


@pytest.mark.parametrize("status,code,hint", [
    (401, "invalid_api_key", "GROQ_API_KEY"), (403, "forbidden", "permissions"),
    (400, "model_decommissioned", "GROQ_MODEL"), (404, "model_not_found", "GROQ_MODEL"),
    (429, "insufficient_quota", "credits"), (429, "rate_limit_exceeded", "retry"),
    (503, "service_unavailable", "server error"),
])
def test_provider_failure_reports_action_without_exposing_payload(system, status, code, hint):
    import httpx
    from groq import Groq

    agent, _, _, _ = system

    def reject(request):
        return httpx.Response(status, json={"error": {"message": "private request details", "code": code}})

    with httpx.Client(transport=httpx.MockTransport(reject)) as client:
        agent.model.client = Groq(api_key="test", http_client=client, max_retries=0)
        response = agent.run("Hello")
    assert response.route == "model_error"
    assert f"HTTP {status}" in response.content and hint in response.content
    assert "private request details" not in response.content
