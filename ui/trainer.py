from __future__ import annotations

from dataclasses import dataclass
import time
from typing import List, Optional, Tuple


@dataclass(frozen=True)
class Lesson:
    title: str
    text: str  # target composed Vietnamese text (with diacritics)


def default_lessons() -> List[Lesson]:
    return [
        Lesson(
            title="Cơ bản 1",
            text="Tôi đang luyện gõ tiếng Việt bằng Telex.",
        ),
        Lesson(
            title="Cơ bản 2",
            text="Chậm mà chắc; đúng dấu, đúng chính tả.",
        ),
        Lesson(
            title="Dấu thanh",
            text="á à ả ã ạ; é è ẻ ẽ ẹ; ó ò ỏ õ ọ.",
        ),
        Lesson(
            title="Â Ă Ê Ô Ơ Ư Đ",
            text="â ă ê ô ơ ư đ: Cần phân biệt rõ ràng.",
        ),
        Lesson(
            title="Câu dài",
            text="Hôm nay trời đẹp, tôi muốn viết một đoạn văn tiếng Việt thật trôi chảy và đúng dấu.",
        ),
    ]


class SessionScoring:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.started_at: Optional[float] = None
        self.ended_at: Optional[float] = None
        self.total_typed = 0
        self.total_correct = 0

    def start_if_needed(self) -> None:
        if self.started_at is None:
            self.started_at = time.monotonic()

    def stop(self) -> None:
        if self.started_at is not None and self.ended_at is None:
            self.ended_at = time.monotonic()

    def elapsed_seconds(self) -> float:
        if self.started_at is None:
            return 0.0
        end = self.ended_at if self.ended_at is not None else time.monotonic()
        return max(0.0, end - self.started_at)

    def wpm(self) -> float:
        secs = self.elapsed_seconds()
        if secs <= 0:
            return 0.0
        minutes = secs / 60.0
        return (self.total_correct / 5.0) / minutes

    def accuracy(self) -> float:
        if self.total_typed == 0:
            return 1.0
        return self.total_correct / self.total_typed


def compare_prefix(target: str, typed: str) -> Tuple[int, int]:
    """
    Returns (correct_chars, typed_chars) for prefix comparison.
    """
    typed_chars = len(typed)
    correct = 0
    for i, ch in enumerate(typed):
        if i >= len(target):
            break
        if target[i] == ch:
            correct += 1
    return correct, typed_chars

