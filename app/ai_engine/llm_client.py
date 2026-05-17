"""
Multi-provider LLM client for agricultural reasoning.
Priority: OpenAI → Anthropic → Google Gemini → Ollama (OpenAI-compatible).
"""
from __future__ import annotations

import os
from typing import Generator, List, Literal, Optional

from dotenv import load_dotenv

load_dotenv()

Provider = Literal["openai", "anthropic", "gemini", "ollama", "none"]


def _detect_provider() -> Provider:
    if os.getenv("OPENAI_API_KEY", "").strip():
        return "openai"
    if os.getenv("ANTHROPIC_API_KEY", "").strip():
        return "anthropic"
    key = os.getenv("GOOGLE_API_KEY", "").strip() or os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        return "gemini"
    return "ollama"


def chat_complete(
    messages: List[dict],
    temperature: float = 0.55,
    max_tokens: int = 2048,
) -> str:
    """Non-streaming completion."""
    provider = _detect_provider()
    if provider == "openai":
        from openai import OpenAI

        client = OpenAI()
        model = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
        r = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return (r.choices[0].message.content or "").strip()

    if provider == "anthropic":
        import anthropic

        client = anthropic.Anthropic()
        model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        rest = [m for m in messages if m["role"] != "system"]
        if not rest:
            rest = [{"role": "user", "content": "Hello."}]
        # Anthropic requires a user turn; collapse multi-turn into one user block for compatibility.
        blob = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in rest)
        r = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system or "You are an expert agricultural AI.",
            messages=[{"role": "user", "content": blob}],
        )
        parts = []
        for b in r.content:
            if hasattr(b, "text"):
                parts.append(b.text)
        return "\n".join(parts).strip()

    if provider == "gemini":
        import google.generativeai as genai

        genai.configure(api_key=os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))
        model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        model = genai.GenerativeModel(model_name)
        prompt_lines = []
        for m in messages:
            prompt_lines.append(f"{m['role'].upper()}: {m['content']}")
        prompt = "\n\n".join(prompt_lines)
        try:
            r = model.generate_content(
                prompt, generation_config={"temperature": temperature, "max_output_tokens": max_tokens}
            )
            return (getattr(r, "text", None) or "").strip()
        except Exception as exc:
            return f"Gemini request failed: {exc}"

    if provider == "ollama":
        from openai import OpenAI

        base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/") + "/v1"
        model = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
        client = OpenAI(base_url=base, api_key="ollama")
        r = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return (r.choices[0].message.content or "").strip()

    return "Configure OPENAI_API_KEY, ANTHROPIC_API_KEY, GOOGLE_API_KEY, or run Ollama for intelligent responses."


def chat_stream(
    messages: List[dict],
    temperature: float = 0.55,
    max_tokens: int = 2048,
) -> Generator[str, None, None]:
    provider = _detect_provider()
    if provider == "openai":
        from openai import OpenAI

        client = OpenAI()
        model = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        for ev in stream:
            delta = ev.choices[0].delta.content
            if delta:
                yield delta
        return

    if provider == "ollama":
        from openai import OpenAI

        base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/") + "/v1"
        model = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
        client = OpenAI(base_url=base, api_key="ollama")
        stream = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )
        for ev in stream:
            delta = ev.choices[0].delta.content
            if delta:
                yield delta
        return

    # Anthropic / Gemini streaming is more verbose; fall back to single chunk
    yield chat_complete(messages, temperature=temperature, max_tokens=max_tokens)


def active_provider() -> str:
    return _detect_provider()
