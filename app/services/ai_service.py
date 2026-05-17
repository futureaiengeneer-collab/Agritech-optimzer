import os
from typing import Generator, List, Optional

from dotenv import load_dotenv

from app.ai_engine.llm_client import active_provider, chat_complete, chat_stream

load_dotenv()


def _sanitize_chat_messages(messages: list) -> list:
    """Ensure conversation starts with a user turn for chat-completions APIs."""
    out = []
    for m in messages:
        if m.get("role") not in ("user", "assistant", "system"):
            continue
        if m.get("role") == "system":
            continue
        out.append({"role": m["role"], "content": m.get("content") or ""})
    if not out:
        return [{"role": "user", "content": "Hello."}]
    if out[0]["role"] == "assistant":
        out.insert(0, {"role": "user", "content": "(Continue our farm advisory conversation.)"})
    return out


class AIService:
    """Routes chat and research through the unified LLM stack (OpenAI / Anthropic / Gemini / Ollama)."""

    def generate_research_report(
        self,
        topic: str,
        depth: str,
        sources: list,
        context: str = "",
        web_snippets: str = "",
    ) -> str:
        system_prompt = (
            "You are a senior agricultural research analyst. Write rigorous, practical content for farmers "
            "and agronomists. Prefer structured sections, quantify when reasonable, and flag uncertainty."
        )
        user_prompt = (
            f"Research topic: {topic}\nDepth: {depth}\n"
            f"Requested source angles: {', '.join(sources) if sources else 'general'}\n\n"
            f"User / document context:\n{context or 'None'}\n\n"
            f"Web snippets (may be incomplete):\n{web_snippets or 'None'}\n\n"
            "Deliver: Executive summary, detailed findings, actionable recommendations, and a short 'Further reading' list."
        )
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        try:
            return chat_complete(messages, temperature=0.45, max_tokens=4096)
        except Exception as exc:
            return f"Research generation failed ({active_provider()}): {exc}"

    def chat_response_stream(
        self,
        messages: list,
        memory_context: Optional[str] = None,
        system_extra: Optional[str] = None,
    ) -> Generator[str, None, None]:
        base = (
            "You are an elite AgriTech AI: agronomy, soil science, livestock, climate risk, and farm economics. "
            "Give specific, non-generic answers. Reference the user's context when provided."
        )
        if memory_context:
            base += "\n\n" + memory_context.strip()
        if system_extra:
            base += "\n\n" + system_extra.strip()
        full_messages: List[dict] = [{"role": "system", "content": base}] + _sanitize_chat_messages(list(messages))
        try:
            yield from chat_stream(full_messages, temperature=0.55, max_tokens=2048)
        except Exception as exc:
            yield f"Chat error ({active_provider()}): {exc}"


ai_service = AIService()
