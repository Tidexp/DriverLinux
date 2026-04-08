from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Dict, Optional, Tuple


@dataclass
class KeyEvent:
    ch: str
    t: float


class KeyDiagnostics:
    """
    Lightweight diagnostics based on the character stream.
    This can't see true hardware scancodes, but is still useful for:
    - frequency heatmap proxy (per char)
    - latency (inter-key interval)
    - chattering heuristic (same char repeated too quickly)
    """

    def __init__(self, chatter_threshold_ms: int = 15) -> None:
        self.chatter_threshold_ms = chatter_threshold_ms
        self.reset()

    def reset(self) -> None:
        self.total_keys = 0
        self.counts: Dict[str, int] = {}
        self.last_event: Optional[KeyEvent] = None
        self.last_time_by_char: Dict[str, float] = {}
        self.chatter_count = 0
        self.iki_sum_ms = 0.0
        self.iki_count = 0

    def feed(self, ch: str, t: Optional[float] = None) -> None:
        if not ch:
            return
        if t is None:
            t = time.monotonic()

        self.total_keys += 1
        self.counts[ch] = self.counts.get(ch, 0) + 1

        if self.last_event is not None:
            dt_ms = (t - self.last_event.t) * 1000.0
            if dt_ms >= 0:
                self.iki_sum_ms += dt_ms
                self.iki_count += 1

        prev_t = self.last_time_by_char.get(ch)
        if prev_t is not None:
            dt_ch_ms = (t - prev_t) * 1000.0
            # Heuristic: repeats faster than OS repeat rate are suspicious.
            if 0 <= dt_ch_ms < self.chatter_threshold_ms:
                self.chatter_count += 1

        self.last_time_by_char[ch] = t
        self.last_event = KeyEvent(ch=ch, t=t)

    def avg_iki_ms(self) -> float:
        if self.iki_count == 0:
            return 0.0
        return self.iki_sum_ms / self.iki_count

    def top_keys(self, n: int = 10) -> Tuple[Tuple[str, int], ...]:
        return tuple(sorted(self.counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n])

