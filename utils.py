import configparser
import random
import secrets
from pathlib import Path

_WORDLIST_PATH = Path(__file__).with_name("bip39_english.txt")
_WORDLIST: list[str] | None = None


def generate_password(size: int = 16) -> str:
    return ''.join(secrets.choice('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#$()+,-./:;_') for _ in
                   range(size))


def load_config():
    defaults = {
        'database': {'dbname': 'mail.db'},
        'app': {'debug': 'false',
                'domain': 'example.com',
                'admin': 'admin@example.com',
                'matchsender': 'true',
                'token': 'true',
                },
        'smtp': {'host': '0.0.0.0', 'port': '25'},
        'pop3': {'host': '0.0.0.0', 'port': '110'},
    }

    cfg = configparser.ConfigParser()
    cfg.read_dict(defaults)
    cfg.read('config.ini')

    return cfg


def _load_wordlist() -> list[str]:
    """Lazy wordlist loading."""
    if not _WORDLIST_PATH.is_file():
        raise FileNotFoundError(
            f"BIP‑39 wordlist not found: {_WORDLIST_PATH}. "
            "https://github.com/bitcoin/bips/blob/master/bip-0039/english.txt"
        )
    with open(_WORDLIST_PATH, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def get_random_words(n: int = 2) -> list[str]:
    """Gets 2 random words from wordlist."""
    global _WORDLIST
    if _WORDLIST is None:
        _WORDLIST = _load_wordlist()
    return random.sample(_WORDLIST, n)
