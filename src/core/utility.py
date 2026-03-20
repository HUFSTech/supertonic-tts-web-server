import secrets
import time


def generate_temp_wav_file_name() -> str:
    """
    Generates a unique temporary file name using the current timestamp and some random characters with the .wav extension.
    """
    return str(int(time.time())) + "_" + secrets.token_hex(nbytes=2) + ".wav"


def substitution(text: str, character_substitution: dict[str, str]) -> str:
    """
    Performs character-by-character substitution in a text string based on a
    provided mapping dictionary.

    This function iterates through all key-value pairs in the substitution
    dictionary and replaces every occurrence of each key in the input text with
    its corresponding value. The replacements are performed sequentially in the
    order the items appear in the dictionary.

    For example, if the input text is "Hello, world!" and the substitution dictionary is {",": "!", "!": ","},
    the resulting string will be "Hello!world,".

    :param text: The input string in which substitutions will be performed
    :param character_substitution: A dictionary mapping characters or substrings
        to their replacement values, where keys are the strings to be replaced
        and values are their replacements
    :return: The modified string with all substitutions applied
    """
    for key, value in character_substitution.items():
        text = text.replace(key, value)
    return text
