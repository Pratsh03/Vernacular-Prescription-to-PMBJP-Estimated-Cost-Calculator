"""Vernacular text-to-speech via edge-tts neural voices (async in-memory MP3 streaming)."""

from __future__ import annotations

import re

SUPPORTED_LANGS = {"en": "en", "hi": "hi", "kn": "kn"}
VOICE_BY_LANG = {
    "kn": "kn-IN-SapnaNeural",
    "hi": "hi-IN-SwaraNeural",
    "en": "en-IN-NeerjaNeural",
}
ALT_VOICE_BY_LANG = {
    "kn": "kn-IN-GaganNeural",
    "hi": "hi-IN-MadhurNeural",
    "en": "en-IN-PrabhatNeural",
}
RUPEE_WORD_BY_LANG = {
    "kn": " ರೂಪಾಯಿ ",
    "hi": " रुपये ",
    "en": " rupees ",
}
MAX_TTS_CHARS = 1500
_AUDIO_CACHE: dict[tuple[str, str, str], bytes] = {}


class TTSUnavailable(RuntimeError):
    """Raised when edge-tts is missing or the machine is offline."""


def tts_status() -> dict:
    try:
        import edge_tts  # noqa: F401
    except Exception as exc:  # pragma: no cover - depends on host
        return {"available": False, "reason": f"Speech service unavailable: {exc}"}
    return {
        "available": True,
        "provider": "edge-tts",
        "accent": "Indian (en-IN / hi-IN / kn-IN)",
        "voices": VOICE_BY_LANG,
        "alt_voices": ALT_VOICE_BY_LANG,
    }


def sanitize_tts_text(text: str, lang: str) -> str:
    """Replace currency symbols with spoken words and strip XML-unsafe characters."""
    rupee_word = RUPEE_WORD_BY_LANG.get(lang, " rupees ")
    cleaned = (text or "").replace("₹", rupee_word)
    cleaned = re.sub(r"[&<>]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:MAX_TTS_CHARS]


async def synthesize_mp3(text: str, lang: str, voice_gender: str = "female") -> bytes:
    """Return MP3 bytes for ``text`` spoken in ``lang`` (en / hi / kn) with Indian accent."""
    lang = SUPPORTED_LANGS.get((lang or "en").lower())
    if not lang:
        raise TTSUnavailable("Unsupported language. Choose English, Hindi or Kannada.")

    clean = sanitize_tts_text(text, lang)
    if not clean:
        raise TTSUnavailable("There is no text to speak.")

    try:
        import edge_tts
    except Exception as exc:  # pragma: no cover
        raise TTSUnavailable(
            "Server-side neural speech is not installed. The browser voice will be used instead."
        ) from exc

    voice = ALT_VOICE_BY_LANG[lang] if (voice_gender or "").lower() == "male" else VOICE_BY_LANG[lang]
    cache_key = (lang, voice, clean)
    if cache_key in _AUDIO_CACHE:
        return _AUDIO_CACHE[cache_key]
    try:
        communicate = edge_tts.Communicate(
            clean,
            voice,
            connect_timeout=6,
            receive_timeout=20,
        )
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                data = chunk.get("data")
                if data:
                    chunks.append(data)
        audio = b"".join(chunks)
    except Exception as exc:
        raise TTSUnavailable(
            "Neural voice service could not be reached (internet connection required). "
            "The browser voice will be used instead."
        ) from exc

    if not audio:
        raise TTSUnavailable("Speech generation returned no audio.")
    if len(_AUDIO_CACHE) >= 32:
        _AUDIO_CACHE.clear()
    _AUDIO_CACHE[cache_key] = audio
    return audio
