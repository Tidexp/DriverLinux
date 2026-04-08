from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Tuple


_WORD_SPLIT_RE = re.compile(r"(\s+)")


# Base vowel -> [no_tone, s, f, r, x, j]
_TONE_TABLE: Dict[str, List[str]] = {
    "a": ["a", "á", "à", "ả", "ã", "ạ"],
    "ă": ["ă", "ắ", "ằ", "ẳ", "ẵ", "ặ"],
    "â": ["â", "ấ", "ầ", "ẩ", "ẫ", "ậ"],
    "e": ["e", "é", "è", "ẻ", "ẽ", "ẹ"],
    "ê": ["ê", "ế", "ề", "ể", "ễ", "ệ"],
    "i": ["i", "í", "ì", "ỉ", "ĩ", "ị"],
    "o": ["o", "ó", "ò", "ỏ", "õ", "ọ"],
    "ô": ["ô", "ố", "ồ", "ổ", "ỗ", "ộ"],
    "ơ": ["ơ", "ớ", "ờ", "ở", "ỡ", "ợ"],
    "u": ["u", "ú", "ù", "ủ", "ũ", "ụ"],
    "ư": ["ư", "ứ", "ừ", "ử", "ữ", "ự"],
    "y": ["y", "ý", "ỳ", "ỷ", "ỹ", "ỵ"],
}

_TONE_KEY_TO_IDX = {"s": 1, "f": 2, "r": 3, "x": 4, "j": 5}
_VOWELS_ALL = set(_TONE_TABLE.keys())

# reverse: any toned vowel -> (base, tone_idx)
_REVERSE_TONE: Dict[str, Tuple[str, int]] = {}
for base, variants in _TONE_TABLE.items():
    for idx, ch in enumerate(variants):
        _REVERSE_TONE[ch] = (base, idx)


def _is_letter_or_vowel(ch: str) -> bool:
    return ch.isalpha() or ch in _REVERSE_TONE or ch in _VOWELS_ALL or ch in {"đ", "Đ"}


def _strip_tone(ch: str) -> str:
    info = _REVERSE_TONE.get(ch)
    if not info:
        return ch
    base, _idx = info
    return base


def _set_tone(ch: str, tone_idx: int) -> str:
    info = _REVERSE_TONE.get(ch)
    if info:
        base, _old = info
    else:
        base = ch

    base_lower = base.lower()
    variants = _TONE_TABLE.get(base_lower)
    if not variants:
        return ch

    out = variants[tone_idx]
    return out.upper() if ch.isupper() else out


def _normalize_telex_base(token: str) -> str:
    # Collapse sequences: dd->đ, aa->â, aw->ă, ee->ê, oo->ô, ow->ơ, uw->ư
    # We only apply in a greedy pass left-to-right.
    out: List[str] = []
    i = 0
    while i < len(token):
        a = token[i]
        b = token[i + 1] if i + 1 < len(token) else ""

        pair = (a.lower() + b.lower()) if b else ""
        if pair == "dd":
            out.append("Đ" if a.isupper() else "đ")
            i += 2
            continue
        if pair == "aa":
            out.append("Â" if a.isupper() else "â")
            i += 2
            continue
        if pair == "aw":
            out.append("Ă" if a.isupper() else "ă")
            i += 2
            continue
        if pair == "ee":
            out.append("Ê" if a.isupper() else "ê")
            i += 2
            continue
        if pair == "oo":
            out.append("Ô" if a.isupper() else "ô")
            i += 2
            continue
        if pair == "ow":
            out.append("Ơ" if a.isupper() else "ơ")
            i += 2
            continue
        if pair == "uw":
            out.append("Ư" if a.isupper() else "ư")
            i += 2
            continue

        out.append(a)
        i += 1
    return "".join(out)


def _find_vowel_positions(token: str) -> List[int]:
    pos: List[int] = []
    for i, ch in enumerate(token):
        ch_lower = ch.lower()
        if ch_lower in _VOWELS_ALL or ch_lower in _REVERSE_TONE:
            pos.append(i)
    return pos


def _choose_tone_vowel_index(token: str, vowel_positions: List[int]) -> Optional[int]:
    if not vowel_positions:
        return None

    # Heuristic similar to popular Telex engines:
    # - If there is a 3-vowel cluster, put tone on the middle vowel.
    # - For 2-vowel clusters:
    #   - "oa/oe/uy" -> tone on second vowel
    #   - otherwise -> tone on first vowel (common expectation in typing practice)
    vowels = [token[i].lower() for i in vowel_positions]
    vowels = [_strip_tone(v) for v in vowels]

    if len(vowel_positions) >= 3:
        return vowel_positions[1]

    if len(vowel_positions) == 2:
        digraph = (vowels[0] + vowels[1]).lower()
        # For common two-vowel clusters, tone usually applies to the 2nd vowel.
        # Example: "iê" -> vowels are (i, ê) => base digraph "ie", tone on ê.
        if digraph in {"oa", "oe", "uy", "ie", "iê", "uâ", "yê"}:
            return vowel_positions[1]
        return vowel_positions[0]

    return vowel_positions[0]


def _apply_tone_to_token(token: str, tone_key: str) -> str:
    tone_idx = _TONE_KEY_TO_IDX[tone_key]
    vowel_positions = _find_vowel_positions(token)
    v_idx = _choose_tone_vowel_index(token, vowel_positions)
    if v_idx is None:
        return token
    ch = token[v_idx]
    # Special handling: when tone is applied on 'e' in pattern 'ie'/'ye',
    # Telex expects it to become 'ê' before applying tone (iê/yê).
    if ch.lower() == "e" and v_idx > 0:
        prev = token[v_idx - 1]
        if prev.lower() in {"i", "y"}:
            ch = "ê" if not ch.isupper() else "Ê"
    token_list = list(token)
    token_list[v_idx] = _set_tone(ch, tone_idx)
    return "".join(token_list)


def _remove_telex_marks(token: str) -> str:
    # Remove tone marks and revert â/ă/ê/ô/ơ/ư and đ to base (as a simple “escape”).
    out: List[str] = []
    for ch in token:
        base = _strip_tone(ch)
        base_lower = base.lower()
        if base_lower == "â":
            out.append("A" if ch.isupper() else "a")
        elif base_lower == "ă":
            out.append("A" if ch.isupper() else "a")
        elif base_lower == "ê":
            out.append("E" if ch.isupper() else "e")
        elif base_lower == "ô":
            out.append("O" if ch.isupper() else "o")
        elif base_lower == "ơ":
            out.append("O" if ch.isupper() else "o")
        elif base_lower == "ư":
            out.append("U" if ch.isupper() else "u")
        elif base_lower == "đ":
            out.append("D" if ch.isupper() else "d")
        else:
            out.append(base)
    return "".join(out)


@dataclass(frozen=True)
class TelexDebugState:
    token: str
    composed: str
    raw: str


class TelexEngine:
    """
    Minimal Telex composer for typing practice.
    - Feed ASCII characters (already Shift-processed by driver).
    - Engine composes within current token (syllable-ish), flushes on whitespace.
    - Backspace restores previous state (history-based).
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._raw: str = ""
        self._composed: str = ""
        self._token: str = ""
        self._history: List[Tuple[str, str, str]] = []
        # If tone key converts "ie" -> "iê" (for example: viejet),
        # some inputs include a redundant 'e' immediately after.
        # We ignore exactly one next 'e' to match expected Vietnamese output.
        self._ignore_next_e: bool = False

    @property
    def raw(self) -> str:
        return self._raw

    @property
    def composed(self) -> str:
        return self._composed

    @property
    def token(self) -> str:
        return self._token

    def snapshot(self) -> TelexDebugState:
        return TelexDebugState(token=self._token, composed=self._composed, raw=self._raw)

    def _push_history(self) -> None:
        self._history.append((self._raw, self._composed, self._token))

    def _pop_history(self) -> None:
        if not self._history:
            return
        self._raw, self._composed, self._token = self._history.pop()

    def feed_key(self, ch: str) -> TelexDebugState:
        if not ch:
            return self.snapshot()

        ignore_for_comp = False
        if self._ignore_next_e:
            if ch.lower() == "e":
                ignore_for_comp = True
            # Only ignore one 'e' immediately after the tone key.
            self._ignore_next_e = False

        # Backspace: undo last key fully.
        if ch == "\b":
            self._pop_history()
            return self.snapshot()

        self._push_history()
        self._raw += ch

        if ignore_for_comp:
            return self.snapshot()

        # Newline treated as whitespace flush.
        if ch.isspace():
            self._composed += self._token + ch
            self._token = ""
            return self.snapshot()

        # Punctuation flushes token then inserts punctuation.
        if not _is_letter_or_vowel(ch):
            self._composed += self._token + ch
            self._token = ""
            return self.snapshot()

        cmd = ch.lower()
        if cmd in _TONE_KEY_TO_IDX:
            # If token has no vowels, treat tone key as literal.
            if _find_vowel_positions(self._token):
                # If this tone key applies to "ie"/"ye" (iê/yê typing via "ie"/"ye"),
                # some users type an extra 'e' after the tone key (e.g. "viejet").
                # We ignore exactly one next 'e' in that case.
                vpos = _find_vowel_positions(self._token)
                v_idx = _choose_tone_vowel_index(self._token, vpos)
                self._ignore_next_e = False
                if v_idx is not None and v_idx > 0 and self._token[v_idx].lower() == "e":
                    prev = self._token[v_idx - 1].lower()
                    if prev in {"i", "y"}:
                        self._ignore_next_e = True

                self._token = _apply_tone_to_token(self._token, cmd)
                # Telex: dấu thanh kết thúc "âm tiết" hiện tại.
                # Flush token vào composed để hỗ trợ từ dài/multi-syllable
                # (trong đó tone key của âm tiết sau xuất hiện ngay sau).
                self._composed += self._token
                self._token = ""
                return self.snapshot()
            self._token += ch
            return self.snapshot()

        if cmd == "z":
            # Escape: remove marks in current token.
            self._token = _remove_telex_marks(self._token)
            return self.snapshot()

        # Regular char: append then normalize base diacritics.
        self._token += ch
        self._token = _normalize_telex_base(self._token)
        return self.snapshot()

