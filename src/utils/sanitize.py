import re


_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_SPACES = re.compile(r'\s+')


def sanitize_filename(text: str, max_len: int = 60) -> str:
    text = _UNSAFE.sub('', text)
    text = _SPACES.sub('_', text.strip())
    return text[:max_len]


def sanitize_slug(text: str) -> str:
    text = text.upper().strip()
    text = _UNSAFE.sub('', text)
    return _SPACES.sub('_', text)
