"""Text generation via the Gemini API (google-genai SDK)."""

from __future__ import annotations

from google import genai
from google.genai import types

from agentic_rag.config import Settings


def complete(
    prompt: str,
    settings: Settings,
    *,
    system: str | None = None,
    json_mode: bool = False,
) -> str:
    """Generate a single completion for ``prompt``.

    Args:
        prompt: the user-turn content.
        settings: application settings (model name, API key).
        system: optional system instruction.
        json_mode: if True, forces ``response_mime_type="application/json"``.

    Returns:
        The generated text.

    Raises:
        RuntimeError: if the API call fails, with a clear, actionable message.
    """
    client = genai.Client(api_key=settings.gemini_api_key)

    config = types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json" if json_mode else "text/plain",
    )

    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=config,
        )
    except Exception as exc:  # noqa: BLE001 - normalize any SDK/network error
        raise RuntimeError(
            f"Gemini generate_content call failed (model={settings.gemini_model}): {exc}"
        ) from exc

    text = response.text
    if text is None:
        raise RuntimeError(
            "Gemini generate_content returned no text (the response may have been "
            "blocked by safety filters); check response.candidates for details"
        )
    return text
