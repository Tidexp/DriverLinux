import tkinter as tk
from tkinter import messagebox
import threading
import os
import time
import queue
import random

from telex_engine import TelexEngine
from diagnostics import KeyDiagnostics
from trainer import SessionScoring, compare_prefix

WORD_POOL = [
    # Individual words for typing practice
    "tiếng", "việt", "nam", "thành", "phố", "điện", "thoại", "tự", "động",
    "tương", "lai", "đường", "sinh", "viên", "học", "nghiên", "cứu", "kỹ", "thuật",
    "văn", "hoá", "sáng", "tạo", "thông", "minh", "tình", "yêu", "chăm", "chỉ",
    "trải", "nghiệm", "thay", "đổi", "tối", "ưu", "tư", "duy", "hưởng", "thụ",
    "khoảnh", "khắc", "lập", "trình", "máy", "tính", "công", "nghệ", "phần", "mềm",
    "cứng", "mạng", "lưới", "internet", "thế", "giới", "dữ", "liệu", "cơ", "sở",
    "bảo", "mật", "mật", "khẩu", "tài", "khoản", "đăng", "nhập", "xuất", "giao",
    "diện", "ứng", "dụng", "hệ", "thống", "chương", "trình", "quản", "lý", "nhân",
    "viên", "công", "ty", "phòng", "ban", "dự", "án", "tối", "nay", "ngày",
    "mai", "tuần", "này", "tháng", "năm", "sáng", "hôm", "chiều", "buổi", "trưa",
    "ăn", "cơm", "uống", "nước", "ngủ", "ngon", "thức", "dậy", "đi", "học",
    "làm", "bài", "viết", "đọc", "sách", "xem", "phim", "nghe", "nhạc", "chơi",
    "game", "tập", "thể", "dục", "chạy", "bộ", "bộ", "quay", "về", "nhà",
    "nấu", "rửa", "bát", "lau", "quét", "giặt", "quần", "áo", "vệ", "sinh",
    "trang", "sức", "tóc", "tây", "cắt", "nhuộm", "độ", "tơi", "xốp", "phục",
    "giày", "dép", "mũ", "nón", "thun", "khoác", "len", "tất", "cả", "mọi",
    "thứ", "bác", "sĩ", "bệnh", "viện", "thuốc", "men", "tế", "sức", "khoẻ",
    "tật", "chữa", "khám", "tiêm", "chủng", "vắc", "xin", "giáo", "dục", "trường",
    "lớp", "thầy", "cô", "vở", "bút", "chì", "giấy", "cặp", "bảng", "đen",
    "giảng", "dạy", "kiểm", "tra", "thi", "cử", "kết", "quả", "điểm", "số",
    "thắng", "bại", "thành", "công", "thất", "bại", "cố", "gắng", "kiên", "nhẫn",
    "siêng", "năng", "lười", "biếng", "buồn", "tỉnh", "táo", "vui", "lên", "bã",
    "hạnh", "phúc", "bất",
]

# Some tokens above may contain diacritics; ensure we don't have spaces inside tokens.
_WORD_POOL_NO_SPACES = [w.replace(" ", "") for w in WORD_POOL if w and w.strip()]


class Neo75Pro:
    def __init__(self, root):
        self.root = root
        self.root.title("NEO CODE 75 - Telex Typing Trainer")
        self.root.geometry("1020x680")
        self.root.configure(bg="#121212")

        # --- HEADER ---
        header = tk.Frame(root, bg="#1e1e1e", height=60)
        header.pack(fill=tk.X)
        tk.Label(header, text="NEO CODE 75", font=("Segoe UI", 16, "bold"),
                 bg="#1e1e1e", fg="#00ff9d").pack(side=tk.LEFT, padx=20)
        tk.Label(header, text="Telex typing trainer + diagnostics", font=("Segoe UI", 10),
                 bg="#1e1e1e", fg="#bdbdbd").pack(side=tk.LEFT, padx=6)

        # --- STATUS BAR ---
        self.status_frame = tk.Frame(root, bg="#252525")
        self.status_frame.pack(fill=tk.X, pady=2)
        self.indicator = tk.Label(self.status_frame, text="●", fg="#ff4d4d", bg="#252525", font=("Arial", 12))
        self.indicator.pack(side=tk.LEFT, padx=(20, 5))
        self.status_lbl = tk.Label(self.status_frame, text="ĐANG ĐỢI DRIVER...", font=("Arial", 9), bg="#252525", fg="#ffffff")
        self.status_lbl.pack(side=tk.LEFT)
        self.bytes_lbl = tk.Label(self.status_frame, text="0 bytes", font=("Arial", 9), bg="#252525", fg="#bdbdbd")
        self.bytes_lbl.pack(side=tk.RIGHT, padx=(5, 20))

        # --- MAIN DISPLAY ---
        main_container = tk.Frame(root, bg="#121212")
        main_container.pack(expand=True, fill=tk.BOTH, padx=20, pady=20)

        # Left: trainer controls + stats
        info_frame = tk.LabelFrame(main_container, text=" TRAINER ", bg="#121212", fg="#00ff9d", font=("Arial", 10, "bold"))
        info_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))
        self.dev_path_var = tk.StringVar(value="/dev/neo_kbd")
        tk.Label(info_frame, text="Device path", bg="#121212", fg="#bdbdbd").pack(anchor="w", padx=10, pady=(10, 2))
        self.dev_entry = tk.Entry(info_frame, textvariable=self.dev_path_var, bg="#1e1e1e", fg="white",
                                  insertbackground="white", relief=tk.FLAT, width=22)
        self.dev_entry.pack(anchor="w", padx=10, pady=(0, 10))
        self.lbl_time = tk.Label(info_frame, text="Uptime: 00:00", bg="#121212", fg="white")
        self.lbl_time.pack(anchor="w", padx=10, pady=5)

        tk.Label(info_frame, text="Target: random (Web WPM style)", bg="#121212", fg="#bdbdbd").pack(anchor="w", padx=10, pady=(10, 2))

        btn_row = tk.Frame(info_frame, bg="#121212")
        btn_row.pack(fill=tk.X, padx=10, pady=(0, 10))
        self.btn_reset = tk.Button(btn_row, text="Reset", command=self.reset_session,
                                   bg="#333333", fg="white", relief=tk.FLAT, padx=10, pady=6)
        self.btn_reset.pack(side=tk.LEFT)
        self.pause_var = tk.BooleanVar(value=False)
        pause_btn = tk.Checkbutton(
            btn_row,
            text="Pause",
            variable=self.pause_var,
            bg="#121212",
            fg="#bdbdbd",
            selectcolor="#121212",
            activebackground="#121212",
            activeforeground="#ffffff",
        )
        pause_btn.pack(side=tk.RIGHT)

        # WPM test controls (web WPM-style)
        wpm_row = tk.Frame(info_frame, bg="#121212")
        wpm_row.pack(fill=tk.X, padx=10, pady=(0, 10))
        tk.Label(wpm_row, text="WPM test duration", bg="#121212", fg="#bdbdbd").pack(side=tk.LEFT)
        self.duration_var = tk.StringVar(value="60")
        self.duration_menu = tk.OptionMenu(
            wpm_row,
            self.duration_var,
            "15",
            "30",
            "60",
            "90",
        )
        self.duration_menu.config(bg="#1e1e1e", fg="white", activebackground="#333333", relief=tk.FLAT, highlightthickness=0)
        self.duration_menu["menu"].config(bg="#1e1e1e", fg="white")
        self.duration_menu.pack(side=tk.LEFT, padx=8)
        self.btn_start_wpm = tk.Button(
            wpm_row,
            text="Start",
            command=self.start_wpm_test,
            bg="#00ff9d",
            fg="#121212",
            relief=tk.FLAT,
            padx=12,
            pady=6,
        )
        self.btn_start_wpm.pack(side=tk.RIGHT)

        tk.Label(info_frame, text="Stats", bg="#121212", fg="#bdbdbd").pack(anchor="w", padx=10, pady=(10, 2))
        self.stats_lbl = tk.Label(info_frame, text="WPM: 0.0\nAcc: 100%\nChatter: 0\nAvg IKI: 0 ms",
                                  bg="#121212", fg="white", justify="left")
        self.stats_lbl.pack(anchor="w", padx=10, pady=(0, 8))
        self.topkeys_lbl = tk.Label(info_frame, text="Top keys: (empty)", bg="#121212", fg="#bdbdbd",
                                    wraplength=220, justify="left")
        self.topkeys_lbl.pack(anchor="w", padx=10, pady=(0, 10))

        tk.Label(info_frame, text="Tip: gõ Telex trực tiếp từ bàn phím.", bg="#121212", fg="#bdbdbd",
                 wraplength=220, justify="left").pack(anchor="w", padx=10, pady=(10, 0))

        # Right: target + composed + raw
        right = tk.Frame(main_container, bg="#121212")
        right.pack(side=tk.RIGHT, expand=True, fill=tk.BOTH)

        # Countdown timer display
        countdown_frame = tk.Frame(right, bg="#1e1e1e", height=80)
        countdown_frame.pack(fill=tk.X, pady=(0, 10))
        countdown_frame.pack_propagate(False)
        tk.Label(countdown_frame, text="THỜI GIAN", font=("Arial", 9, "bold"), 
                 bg="#1e1e1e", fg="#bdbdbd").pack(pady=(5, 0))
        self.countdown_lbl = tk.Label(countdown_frame, text="--:--", font=("Courier New", 48, "bold"),
                                      bg="#1e1e1e", fg="#00ff9d")
        self.countdown_lbl.pack(pady=(0, 5))

        target_frame = tk.LabelFrame(right, text=" TARGET (có dấu) ", bg="#121212", fg="#00ff9d", font=("Arial", 10, "bold"))
        target_frame.pack(fill=tk.X, pady=(0, 10))
        self.target_text = tk.Text(target_frame, height=3, bg="#1e1e1e", fg="#ffffff",
                                   font=("Segoe UI", 12), borderwidth=0, wrap="word")
        self.target_text.pack(fill=tk.X, padx=10, pady=10)
        self.target_text.config(state="disabled")
        self.target_text.tag_config("correct", foreground="#00ff9d")
        self.target_text.tag_config("wrong", foreground="#ff4d4d")
        self.target_text.tag_config("current", background="#303030")

        composed_frame = tk.LabelFrame(right, text=" COMPOSED (engine output) ", bg="#121212", fg="#00ff9d", font=("Arial", 10, "bold"))
        composed_frame.pack(expand=True, fill=tk.BOTH, pady=(0, 10))
        self.composed_text = tk.Text(composed_frame, bg="#1e1e1e", fg="#ffffff",
                                     font=("Consolas", 13), borderwidth=0, wrap="word")
        self.composed_text.pack(expand=True, fill=tk.BOTH, padx=10, pady=10)
        self.composed_text.config(state="disabled")

        raw_frame = tk.LabelFrame(right, text=" RAW KEYS (telex input) ", bg="#121212", fg="#00ff9d", font=("Arial", 10, "bold"))
        raw_frame.pack(fill=tk.X)
        self.raw_text = tk.Text(raw_frame, height=3, bg="#1e1e1e", fg="#bdbdbd",
                                font=("Consolas", 11), borderwidth=0, wrap="word")
        self.raw_text.pack(fill=tk.X, padx=10, pady=10)
        self.raw_text.config(state="disabled")

        # Footer
        footer = tk.Frame(root, bg="#121212")
        footer.pack(fill=tk.X, padx=20, pady=(0, 16))
        btn_copy = tk.Button(footer, text="Copy all", command=self.copy_all,
                             bg="#333333", fg="white", relief=tk.FLAT, padx=14, pady=8)
        btn_copy.pack(side=tk.LEFT, padx=0)
        self.progress_lbl = tk.Label(footer, text="Progress: 0/0", bg="#121212", fg="#bdbdbd")
        self.progress_lbl.pack(side=tk.RIGHT)

        # IO worker + UI loop (Tkinter must be updated from main thread)
        self.start_time = time.time()
        self._q = queue.Queue()
        self._bytes_total = 0
        self._stop_evt = threading.Event()
        self._worker = threading.Thread(target=self.monitor_driver_worker, daemon=True)
        self._worker.start()
        self.root.after(50, self.ui_tick)

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Trainer core
        self.engine = TelexEngine()
        self.diag = KeyDiagnostics()
        self.score = SessionScoring()
        self.current_target = ""
        self.test_running = False
        self.test_armed = True
        self.test_end_at = None
        self._score_shown = False
        self.reset_session()

    def on_close(self):
        self._stop_evt.set()
        self.root.destroy()

    def copy_all(self):
        txt = (
            "TARGET:\n" + self.current_target + "\n\n"
            "COMPOSED:\n" + (self.engine.composed + self.engine.token) + "\n\n"
            "RAW:\n" + self.engine.raw + "\n"
        )
        self.root.clipboard_clear()
        self.root.clipboard_append(txt)

    def reset_session(self, min_chars: int = 500):
        self.test_running = False
        self.test_armed = True
        self.test_end_at = None
        self._score_shown = False

        self.engine.reset()
        self.diag.reset()
        self.score.reset()
        self.current_target = self.generate_random_target(min_chars=min_chars)
        self._render_target_highlight("")
        self._render_texts()
        self._render_stats()

    def start_wpm_test(self):
        # Manual start (optional). Typing the first key will also auto-start.
        duration = int(self.duration_var.get() or "60")
        min_chars = 200 + duration * 8
        self.reset_session(min_chars=min_chars)

        now = time.monotonic()
        self.test_running = True
        self.test_armed = False
        self.test_end_at = now + max(1, duration)

        self.score.started_at = now
        self.score.ended_at = None
        self._score_shown = False

        composed = self.engine.composed + self.engine.token
        self._update_progress_label(composed)
        self._render_stats()

    def _auto_start_if_needed(self):
        if self.test_running or not self.test_armed:
            return

        duration = int(self.duration_var.get() or "60")
        now = time.monotonic()
        self.test_running = True
        self.test_armed = False
        self.test_end_at = now + max(1, duration)
        self.score.started_at = now
        self.score.ended_at = None
        self._score_shown = False

    def _render_target(self):
        self._render_target_highlight("")

    def _render_target_highlight(self, composed: str):
        target = self.current_target or ""

        # Clear previous tags.
        self.target_text.tag_remove("correct", "1.0", tk.END)
        self.target_text.tag_remove("wrong", "1.0", tk.END)
        self.target_text.tag_remove("current", "1.0", tk.END)

        self.target_text.config(state="normal")
        self.target_text.delete("1.0", tk.END)
        self.target_text.insert(tk.END, target)

        # Tag per-character correctness (strict_char style).
        max_cmp = min(len(target), len(composed))
        for i in range(max_cmp):
            start = f"1.0+{i}c"
            end = f"1.0+{i+1}c"
            if composed[i] == target[i]:
                self.target_text.tag_add("correct", start, end)
            else:
                self.target_text.tag_add("wrong", start, end)

        # Caret highlight: first wrong char (strict).
        if len(target) > 0:
            correct, typed = compare_prefix(target, composed)
            if typed == 0:
                caret_i = 0
            else:
                # If user typed past the first mismatch, caret stays on first wrong.
                caret_i = correct if typed > correct else typed

            if caret_i >= len(target):
                caret_i = len(target) - 1

            start = f"1.0+{caret_i}c"
            end = f"1.0+{caret_i+1}c"
            self.target_text.tag_add("current", start, end)

        self.target_text.config(state="disabled")

    def generate_random_target(self, min_chars: int = 500) -> str:
        # Join random tokens with spaces like web typing sites.
        parts: list[str] = []
        while len(" ".join(parts)) < min_chars:
            parts.append(random.choice(_WORD_POOL_NO_SPACES))

        return " ".join(parts).strip()

    def _update_progress_label(self, composed: str):
        correct, _typed = compare_prefix(self.current_target, composed)
        if self.test_running and self.test_end_at is not None:
            remaining = max(0, int(self.test_end_at - time.monotonic()))
            mm, ss = divmod(remaining, 60)
            self.progress_lbl.config(
                text=f"Time: {mm:02d}:{ss:02d} | {correct}/{max(1, len(self.current_target))}"
            )
        else:
            if self.test_armed:
                duration = int(self.duration_var.get() or "60")
                self.progress_lbl.config(text=f"Ready: start typing (Time: {duration}s)")
            else:
                self.progress_lbl.config(text="Ended: press Reset to try again")

    def _render_texts(self):
        composed = self.engine.composed + self.engine.token
        raw = self.engine.raw

        self.composed_text.config(state="normal")
        self.composed_text.delete("1.0", tk.END)
        self.composed_text.insert(tk.END, composed)
        self.composed_text.config(state="disabled")

        self.raw_text.config(state="normal")
        self.raw_text.delete("1.0", tk.END)
        self.raw_text.insert(tk.END, raw)
        self.raw_text.config(state="disabled")

        self._render_target_highlight(composed)
        self._update_progress_label(composed)

    def _render_stats(self):
        wpm = self.score.wpm()
        acc = self.score.accuracy() * 100.0
        avg_iki = self.diag.avg_iki_ms()
        self.stats_lbl.config(
            text=f"WPM: {wpm:.1f}\nAcc: {acc:.0f}%\nChatter: {self.diag.chatter_count}\nAvg IKI: {avg_iki:.0f} ms"
        )
        top = self.diag.top_keys(8)
        if not top:
            self.topkeys_lbl.config(text="Top keys: (empty)")
        else:
            items = ", ".join([f"{repr(k)[1:-1]}×{v}" for k, v in top])
            self.topkeys_lbl.config(text=f"Top keys: {items}")

    def ui_tick(self):
        elapsed = int(time.time() - self.start_time)
        mins, secs = divmod(elapsed, 60)
        self.lbl_time.config(text=f"Uptime: {mins:02d}:{secs:02d}")

        dev_path = self.dev_path_var.get().strip()
        if dev_path and os.path.exists(dev_path):
            self.indicator.config(fg="#00ff9d")
            self.status_lbl.config(text="DRIVER ONLINE")
        else:
            self.indicator.config(fg="#ff4d4d")
            self.status_lbl.config(text="DRIVER OFFLINE")

        if not self.pause_var.get():
            while True:
                try:
                    chunk = self._q.get_nowait()
                except queue.Empty:
                    break
                self.process_input(chunk)

        self.bytes_lbl.config(text=f"{self._bytes_total} bytes")

        # Update countdown timer display
        if self.test_running and self.test_end_at is not None and not self.pause_var.get():
            remaining = max(0, int(self.test_end_at - time.monotonic()))
            mm, ss = divmod(remaining, 60)
            timer_text = f"{mm:02d}:{ss:02d}"
            
            # Change color based on time remaining
            if remaining <= 10:
                timer_color = "#ff4d4d"  # Red for danger
            elif remaining <= 30:
                timer_color = "#ffaa00"  # Orange for warning
            else:
                timer_color = "#00ff9d"  # Green for normal
            
            self.countdown_lbl.config(text=timer_text, fg=timer_color)
            
            if remaining <= 0:
                self.test_running = False
                self.test_end_at = None
                self.score.stop()
                if not self._score_shown:
                    self._score_shown = True
                    self._show_score()
            
            composed = self.engine.composed + self.engine.token
            self._update_progress_label(composed)
        elif self.test_running and self.pause_var.get():
            # Show paused state
            self.countdown_lbl.config(text="PAUSE", fg="#ffaa00")
        else:
            # Show default state when test not running
            if self.test_armed:
                self.countdown_lbl.config(text="--:--", fg="#666666")
            else:
                self.countdown_lbl.config(text="XONG", fg="#999999")

        self._render_stats()
        self.root.after(30, self.ui_tick)

    def monitor_driver_worker(self):
        last_path = None
        fh = None

        while not self._stop_evt.is_set():
            dev_path = self.dev_path_var.get().strip()

            if dev_path != last_path:
                last_path = dev_path
                if fh:
                    try:
                        fh.close()
                    except Exception:
                        pass
                    fh = None

            if not dev_path or not os.path.exists(dev_path):
                time.sleep(0.1)
                continue

            if fh is None:
                try:
                    # Open as binary: driver can output raw bytes (e.g. \b)
                    fh = open(dev_path, "rb", buffering=0)
                except Exception:
                    time.sleep(0.2)
                    continue

            try:
                data = fh.read(64)
                if data:
                    self._bytes_total += len(data)
                    self._q.put(data)
                else:
                    time.sleep(0.01)
            except Exception:
                try:
                    fh.close()
                except Exception:
                    pass
                fh = None
                time.sleep(0.1)

    def process_input(self, char):
        if isinstance(char, (bytes, bytearray)):
            try:
                text = char.decode("utf-8", errors="ignore")
            except Exception:
                text = ""
        else:
            text = str(char)

        for ch in text:
            # Auto-start on first keypress after Reset.
            if not self.test_running:
                if self.test_armed and ch not in {"\n", "\r"}:
                    self._auto_start_if_needed()
                else:
                    continue

            self.diag.feed(ch)
            self.engine.feed_key(ch)

            composed = self.engine.composed + self.engine.token

            if self.test_running:
                if ch not in {"\n", "\r"}:
                    self.score.start_if_needed()

                correct, typed = compare_prefix(self.current_target, composed)
                self.score.total_typed = typed
                self.score.total_correct = correct

                if correct >= len(self.current_target) and len(self.current_target) > 0:
                    self.test_running = False
                    self.test_end_at = None
                    self.score.stop()
                    if not self._score_shown:
                        self._score_shown = True
                        self._show_score()

        self._render_texts()

    def _show_score(self):
        wpm = self.score.wpm()
        acc = self.score.accuracy() * 100.0
        avg_iki = self.diag.avg_iki_ms()
        top = self.diag.top_keys(8)
        top_s = ", ".join([f"{k}×{v}" for k, v in top]) if top else "(empty)"

        messagebox.showinfo(
            "Score",
            f"WPM: {wpm:.1f}\n"
            f"Accuracy: {acc:.0f}%\n"
            f"Chatter: {self.diag.chatter_count}\n"
            f"Avg IKI: {avg_iki:.0f} ms\n"
            f"Top keys: {top_s}",
        )

if __name__ == "__main__":
    root = tk.Tk()
    app = Neo75Pro(root)
    root.mainloop()
