import secrets
import time


def generate_temp_wav_file_name() -> str:
    """
    Generates a unique temporary file name using the current timestamp and some random characters with the .wav extension.
    """
    return str(int(time.time())) + "_" + secrets.token_hex(nbytes=2) + ".wav"
