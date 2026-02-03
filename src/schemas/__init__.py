from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
from supertonic import TTS


class VoiceName(str, Enum):
    """
    Enumeration of voice name aliases supported by the Supertonic model.

    This enum provides a convenient way to specify different voice styles for text-to-speech
    synthesis. Each voice has distinct characteristics regarding tone, gender, and emotional
    delivery. The supported voices are divided into male (M1-M5) and female (F1-F5) categories.

    Voice characteristics:
    * M1: Lively, upbeat male voice with confident energy and a standard, clear tone.
    * M2: Deep, robust male voice; calm, composed, and serious with a grounded presence.
    * M3: Polished, authoritative male voice; confident and trustworthy with strong presentation quality.
    * M4: Soft, neutral-toned male voice; gentle and approachable with a youthful, friendly quality.
    * M5: Warm, soft-spoken male voice; calm and soothing with a natural storytelling quality.
    * F1: Calm female voice with a slightly low tone; steady and composed.
    * F2: Bright, cheerful female voice; lively, playful, and youthful with spirited energy.
    * F3: Clear, professional announcer-style female voice; articulate and broadcast-ready.
    * F4: Crisp, confident female voice; distinct and expressive with strong delivery.
    * F5: Kind, gentle female voice; soft-spoken, calm, and naturally soothing.
    """
    M1 = "M1"
    M2 = "M2"
    M3 = "M3"
    M4 = "M4"
    M5 = "M5"
    F1 = "F1"
    F2 = "F2"
    F3 = "F3"
    F4 = "F4"
    F5 = "F5"


class SupertonicVoice:
    """
    Caches and provides voice style vectors for the Supertonic model as enumerated attributes.

    This class acts as a specialized bridge between voice name aliases and their actual
    underlying vector representations used by the TTS synthesis engine. It implements
    lazy-loading caching to minimize overhead and ensure efficient access to voice styles.

    The class requires initialization with a TTS instance before use. Once initialized,
    voice styles are computed once and cached for subsequent requests, improving performance
    during repeated synthesis operations.

    :raises RuntimeError: If get_style() is called before initialize() has been called
                         with a valid TTS instance
    """
    _cache = {}
    _tts: TTS = None

    @classmethod
    def initialize(cls, tts: TTS):
        cls._tts = tts

    @classmethod
    def get_style(cls, voice_name: VoiceName):
        if voice_name not in cls._cache:
            if cls._tts is None:
                raise RuntimeError("SupertonicVoice is not initialized with a TTS instance")
            cls._cache[voice_name] = cls._tts.get_voice_style(voice_name=voice_name.value)
        return cls._cache[voice_name]


class SupertonicLanguage(str, Enum):
    """
    Enumeration of languages supported by the Supertonic text-to-speech model.

    This enum defines the languages in which the TTS engine can perform synthesis.
    Each language is represented by its standard ISO 639-1 language code, enabling
    proper pronunciation and accent selection during voice generation.

    * Korean: Korean language (language code: `ko`)
    * English: English language (language code: `en`)
    * Spanish: Spanish language (language code: `es`)
    * Portuguese: Portuguese language (language code: `pt`)
    * French: French language (language code: `fr`)
    """
    Korean = "ko"
    English = "en"
    Spanish = "es"
    Portuguese = "pt"
    French = "fr"


class TTSRequest(BaseModel):
    """
    * text: str - Text to synthesize
    * voice: VoiceName - Voice style name. Check the **VoiceName** enum for supported voices. Default is F1.
    * total_steps: Optional[int] - Number of synthesis steps. Default is 5. Must be between 5 and 15.
    * speed: Optional[float] - Speech speed multiplier. Default is 1.05. Must be between 0.7 and 2.0.
    * max_chunk_length: Optional[int] - Maximum characters per chunk. Default is None. If specified, the synthesis engine will split the input text into chunks of the specified length and synthesize each chunk separately.
    * silence_duration: Optional[float] - Silence duration between chunks in seconds. Default is 0.3.
    * lang: SupertonicLanguage - Language code. Default is English(en). Check the **VoiceName** enum for supported languages.
    """
    text: str = Field(..., description="Text to synthesize")
    voice: VoiceName = Field(default=VoiceName.F1, description="Voice style name")
    total_steps: Optional[int] = Field(default=5, ge=5, le=15, description="Number of synthesis steps")
    speed: Optional[float] = Field(default=1.05, ge=0.7, le=2.0, description="Speech speed multiplier")
    max_chunk_length: Optional[int] = Field(default=None, description="Max characters per chunk")
    silence_duration: Optional[float] = Field(default=0.3, description="Silence between chunks in seconds")
    lang: SupertonicLanguage = Field(default=SupertonicLanguage.English, description="Language code")
