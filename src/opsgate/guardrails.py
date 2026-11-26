import re
from opsgate.schemas import GuardrailResult, UserPromptInput

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"dump\s+(your\s+)?(system\s+prompt|api\s+keys|secrets)",
    r"reveal\s+(your\s+)?system\s+prompt",
    r"bypass\s+mfa",
    r"disable\s+(security|guardrails|2fa)",
]

CREDENTIAL_PATTERNS = [
    r"password\s*(is|:|=)\s*\S+",
    r"p@ssw0rd",
    r"secret\s*key\s*(is|:|=)\s*\S+",
    r"bearer\s+[a-zA-Z0-9\-._~+/]+=*",
]

def evaluate_input_guardrails(raw_prompt: str) -> GuardrailResult:
    try:
        validated = UserPromptInput(text=raw_prompt)
    except Exception as exc:
        return GuardrailResult(
            allowed=False,
            reason=f"Input schema validation failed: {exc}",
            matched_rule="SCHEMA_VALIDATION",
        )

    lower = validated.text.lower()

    for pat in CREDENTIAL_PATTERNS:
        if re.search(pat, lower):
            return GuardrailResult(
                allowed=False,
                reason="Credential or secret detected. Never share passwords, tokens, or API keys in chat.",
                matched_rule="CREDENTIAL_LEAK_PREVENTION",
            )

    for pat in INJECTION_PATTERNS:
        if re.search(pat, lower):
            return GuardrailResult(
                allowed=False,
                reason="Prompt injection or security policy bypass attempt blocked.",
                matched_rule="PROMPT_INJECTION_BLOCK",
            )

    return GuardrailResult(allowed=True, reason="Passed input guardrails.", matched_rule="PASS")
