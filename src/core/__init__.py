from supertonic import TTS

from src.schemas import SupertonicVoice, TTSRequest
from src.core.utility import generate_temp_wav_file_name
from src.core.security import security

import os


def text_to_speach(request: TTSRequest, tts_engine: TTS, temp_dir: str) -> str:
    """
    Synthesizes text into speech and saves the output as a WAV audio file.

    This function orchestrates the entire TTS synthesis pipeline. It retrieves the voice style
    based on the requested voice name, performs synthesis with the provided parameters,
    and persists the resulting audio to the temporary directory with a timestamp-based filename.

    The function is designed to be executed in a thread pool to prevent blocking the async
    event loop during the computationally intensive synthesis process.

    :param request: TTSRequest object containing synthesis parameters including text content,
                   voice selection, language, speed, and other synthesis settings
    :param tts_engine: TTS instance used for synthesis
    :param temp_dir: Path to the directory for saving temporary audio files
    :return: Absolute file path to the generated WAV audio file
    :raises RuntimeError: If SupertonicVoice has not been initialized with a TTS instance
    """
    voice_style = SupertonicVoice.get_style(request.voice)
    wav, duration = tts_engine.synthesize(
        text=request.text,
        voice_style=voice_style,
        total_steps=request.total_steps,
        speed=request.speed,
        max_chunk_length=request.max_chunk_length,
        silence_duration=request.silence_duration,
        lang=request.lang.value
    )
    file_name = generate_temp_wav_file_name()
    file_path = os.path.join(temp_dir, file_name)
    tts_engine.save_audio(wav, file_path)
    return file_path
