"""
The Royal Banquet — Desktop Edition (tkinter)
==============================================
No notebook, no extra installs. Keep this file in the same folder as
royal_banquet_backend.py and run:

    python royal_banquet_desktop.py

How to play: click a guest in the tray, then click a seat to seat them.
Click a seated guest to send them back. Satisfy every demand, then Submit.
"""

import random
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import simpledialog, messagebox

from royal_banquet_backend import (
    GUESTS,
    NUM_SEATS,
    MAX_HINTS,
    AVATARS,
    load_high_score,
    save_high_score,
    generate_puzzle,
    check_partial_constraints,
    is_solved,
    first_wrong_seat,
)

# ---- palette (dark, minimal, one gold accent) ---------------------------
BG = "#14121f"
CARD = "#1f1c33"
CARD_ON = "#2a2547"
LINE = "#3a3560"
TEXT = "#f1ecff"
MUTED = "#8b86a8"
GOLD = "#ffd166"
ACCENT = "#7c73ff"
GREEN = "#3ddc97"
AMBER = "#ffb703"
RED = "#ff5c7a"

STATE = {
    "satisfied": (GREEN, "✓  Satisfied"),
    "pending": (AMBER, "…  Pending"),
    "violated": (RED, "✗  Violated"),
}

# Platform-appropriate fonts
if sys.platform.startswith("win"):
    EMOJI_FONT, UI_FONT = "Segoe UI Emoji", "Segoe UI"
elif sys.platform == "darwin":
    EMOJI_FONT, UI_FONT = "Apple Color Emoji", "Helvetica Neue"
else:
    EMOJI_FONT, UI_FONT = "Noto Color Emoji", "DejaVu Sans"

SEAT_W, SEAT_H = 104, 132


def round_rect(c, x1, y1, x2, y2, r=18, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


class RoyalBanquetApp:
    def __init__(self, root):
        self.root = root
        root.title("The Royal Banquet")
        root.configure(bg=BG)
        root.geometry("680x860")
        root.minsize(640, 780)
        root.resizable(True, True)

        root.protocol("WM_DELETE_WINDOW", self.on_quit)   # window X / Alt+F4 saves scores too
        self._closing = False

        self.fullscreen = False
        root.bind("<F11>", self.toggle_fullscreen)
        root.bind("<Escape>", self.exit_fullscreen)

        self.level = 1
        self.total_score = 0
        self.hints_used = 0
        self.start_time = time.time()
        self.high_score, self.high_holder = load_high_score()

        self.seats = [None] * NUM_SEATS
        self.selected = None
        self.hover = None
        self.flash = None
        self.err_flash = False
        self.locked = False
        self.progress_now = 0.0
        self.progress_target = 0.0

        self.constraints, self.solution = generate_puzzle(self.level)

        self._build_ui()
        self.refresh()
        self._animate_progress()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def toggle_fullscreen(self, event=None):
        self.fullscreen = not self.fullscreen
        self.root.attributes("-fullscreen", self.fullscreen)

    def exit_fullscreen(self, event=None):
        self.fullscreen = False
        self.root.attributes("-fullscreen", False)

    def _build_ui(self):
        # Scrollable, horizontally centered container so tall puzzles never clip.
        self.scroll_canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0,
                                       yscrollincrement=20)
        self.vscroll = tk.Scrollbar(self.root, orient="vertical",
                                    command=self.scroll_canvas.yview)
        self.scroll_canvas.configure(yscrollcommand=self.vscroll.set)
        self.scroll_canvas.pack(side="left", fill="both", expand=True)

        self.main = tk.Frame(self.scroll_canvas, bg=BG)
        self.main_window = self.scroll_canvas.create_window((0, 0), window=self.main, anchor="n")
        self.main.bind("<Configure>", self._layout_content)
        self.scroll_canvas.bind("<Configure>", self._layout_content)

        self.root.bind_all("<MouseWheel>", self._on_wheel)   # Windows / macOS
        self.root.bind_all("<Button-4>", self._on_wheel)     # Linux
        self.root.bind_all("<Button-5>", self._on_wheel)
        r = self.main

        tk.Label(r, text="👑  The Royal Banquet", bg=BG, fg=GOLD,
                 font=(EMOJI_FONT, 22, "bold")).pack(pady=(18, 0))
        tk.Label(r, text="Master of Ceremonies", bg=BG, fg=MUTED,
                 font=(UI_FONT, 10)).pack()

        self.stats = tk.Label(r, bg=BG, fg=TEXT, font=(EMOJI_FONT, 11))
        self.stats.pack(pady=(10, 6))

        self.bar = tk.Canvas(r, width=580, height=10, bg=BG, highlightthickness=0)
        self.bar.pack()

        # seats
        seat_row = tk.Frame(r, bg=BG)
        seat_row.pack(pady=(24, 4))
        self.seat_canvases = []
        for i in range(NUM_SEATS):
            c = tk.Canvas(seat_row, width=SEAT_W, height=SEAT_H, bg=BG,
                          highlightthickness=0, cursor="hand2")
            c.grid(row=0, column=i, padx=5)
            c.bind("<Button-1>", lambda e, i=i: self.on_seat_click(i))
            c.bind("<Enter>", lambda e, i=i: self._set_hover(i))
            c.bind("<Leave>", lambda e, i=i: self._set_hover(None))
            self.seat_canvases.append(c)

        # guest tray
        tk.Label(r, text="GUESTS", bg=BG, fg=MUTED,
                 font=(UI_FONT, 9, "bold")).pack(pady=(16, 4))
        tray = tk.Frame(r, bg=BG)
        tray.pack()
        self.tray_labels = {}
        for g in GUESTS:
            lbl = tk.Label(tray, text=f"{AVATARS[g]} {g}", font=(EMOJI_FONT, 11),
                           padx=12, pady=7, cursor="hand2")
            lbl.pack(side="left", padx=4)
            lbl.bind("<Button-1>", lambda e, g=g: self.on_guest_click(g))
            self.tray_labels[g] = lbl

        # demands
        tk.Label(r, text="DEMANDS", bg=BG, fg=MUTED,
                 font=(UI_FONT, 9, "bold")).pack(pady=(20, 6))
        self.demands_frame = tk.Frame(r, bg=BG)
        self.demands_frame.pack(fill="x", padx=50)

        # buttons
        btns = tk.Frame(r, bg=BG)
        btns.pack(pady=(18, 6))
        self.submit_btn = self._button(btns, "Submit Seating", self.on_submit, GREEN, "#0d2b1f")
        self.hint_btn = self._button(btns, "Hint  (−30)", self.on_hint, ACCENT, "#ffffff")
        self.reset_btn = self._button(btns, "Reset", self.on_reset, CARD_ON, TEXT)
        self.quit_btn = self._button(btns, "Quit", self.on_quit, CARD_ON, RED)

        self.feedback = tk.Label(r, text="Pick a guest, then pick a seat.", bg=BG,
                                 fg=MUTED, font=(EMOJI_FONT, 11))
        self.feedback.pack(pady=(6, 0))

        tk.Label(r, text="F11 fullscreen   ·   Esc exit fullscreen",
                 bg=BG, fg=LINE, font=(UI_FONT, 8)).pack(pady=(10, 14))

    def _layout_content(self, event=None):
        """Center the content; show a scrollbar only when it doesn't fit."""
        cv = self.scroll_canvas
        cw, ch = cv.winfo_width(), cv.winfo_height()
        mh = self.main.winfo_reqheight()
        if mh > ch + 1:
            if not self.vscroll.winfo_ismapped():
                self.vscroll.pack(side="right", fill="y", before=cv)
            y = 0
        else:
            if self.vscroll.winfo_ismapped():
                self.vscroll.pack_forget()
            cv.yview_moveto(0)
            y = max(0, (ch - mh) // 2)
        cv.coords(self.main_window, cw // 2, y)
        cv.configure(scrollregion=(0, 0, cw, max(mh, ch)))

    def _on_wheel(self, event):
        if not self.vscroll.winfo_ismapped():
            return
        if event.num == 4:
            step = -2
        elif event.num == 5:
            step = 2
        else:
            step = -2 if event.delta > 0 else 2
        self.scroll_canvas.yview_scroll(step, "units")

    def _button(self, parent, text, cmd, bg, fg):
        b = tk.Label(parent, text=text, bg=bg, fg=fg, font=(UI_FONT, 10, "bold"),
                     padx=16, pady=9, cursor="hand2")
        b.pack(side="left", padx=5)
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.configure(bg=self._lighten(bg)))
        b.bind("<Leave>", lambda e: b.configure(bg=bg))
        return b

    @staticmethod
    def _lighten(hex_color):
        h = hex_color.lstrip("#")
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
        r, g, b = (min(255, int(v + (255 - v) * 0.18)) for v in (r, g, b))
        return f"#{r:02x}{g:02x}{b:02x}"

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    def refresh(self):
        statuses = check_partial_constraints(self.constraints, self.seats)
        sat = sum(1 for _, s in statuses if s == "satisfied")
        self.progress_target = sat / len(statuses) if statuses else 0

        self.stats.configure(
            text=f"🏅 Level {self.level}      ⭐ {self.total_score}      "
                 f"🏆 Best {self.high_score} ({self.high_holder})")

        for i in range(NUM_SEATS):
            self.draw_seat(i)
        self.draw_tray()
        self.draw_demands(statuses)

    def draw_seat(self, i):
        c = self.seat_canvases[i]
        c.delete("all")
        guest = self.seats[i]

        if self.err_flash and guest:
            outline, fill, dash = RED, CARD_ON, None
        elif self.flash == i:
            outline, fill, dash = GOLD, "#3a3270", None
        elif guest:
            outline, fill, dash = GOLD, CARD_ON, None
        elif self.hover == i and self.selected:
            outline, fill, dash = ACCENT, CARD, None
        else:
            outline, fill, dash = LINE, CARD, (4, 4)

        round_rect(c, 3, 3, SEAT_W - 3, SEAT_H - 3, 18, fill=fill,
                   outline=outline, width=2, dash=dash)
        c.create_text(SEAT_W / 2, 20, text=f"SEAT {i + 1}", fill=MUTED,
                      font=(UI_FONT, 8, "bold"))
        if guest:
            c.create_text(SEAT_W / 2, 66, text=AVATARS[guest], font=(EMOJI_FONT, 30))
            c.create_text(SEAT_W / 2, 107, text=guest, fill=TEXT,
                          font=(UI_FONT, 11, "bold"))
        else:
            c.create_text(SEAT_W / 2, 70, text="+", fill=LINE, font=(UI_FONT, 30))

    def draw_tray(self):
        placed = set(g for g in self.seats if g)
        for g, lbl in self.tray_labels.items():
            if g in placed:
                lbl.configure(bg=BG, fg=LINE)
            elif g == self.selected:
                lbl.configure(bg=GOLD, fg="#2b2100")
            else:
                lbl.configure(bg=CARD, fg=TEXT)

    def draw_demands(self, statuses):
        for w in self.demands_frame.winfo_children():
            w.destroy()
        for n, (c, state) in enumerate(statuses, 1):
            color, label = STATE[state]
            row = tk.Frame(self.demands_frame, bg=CARD)
            row.pack(fill="x", pady=3)
            tk.Frame(row, bg=color, width=4).pack(side="left", fill="y")
            tk.Label(row, text=f"{c.icon}  {c.describe()}", bg=CARD, fg=TEXT,
                     font=(EMOJI_FONT, 10), anchor="w", padx=10, pady=7
                     ).pack(side="left", fill="x", expand=True)
            tk.Label(row, text=label, bg=CARD, fg=color,
                     font=(UI_FONT, 9, "bold"), padx=12).pack(side="right")

    def _animate_progress(self):
        diff = self.progress_target - self.progress_now
        if abs(diff) > 0.004:
            self.progress_now += diff * 0.18
        else:
            self.progress_now = self.progress_target
        self.bar.delete("all")
        round_rect(self.bar, 0, 0, 580, 10, 5, fill=CARD, outline="")
        w = max(0, 580 * self.progress_now)
        if w > 10:
            round_rect(self.bar, 0, 0, w, 10, 5, fill=GOLD, outline="")
        self.root.after(16, self._animate_progress)

    def say(self, text, color=MUTED):
        self.feedback.configure(text=text, fg=color)

    # ------------------------------------------------------------------
    # Interaction
    # ------------------------------------------------------------------
    def _set_hover(self, i):
        self.hover = i
        for k in range(NUM_SEATS):
            self.draw_seat(k)

    def on_guest_click(self, guest):
        if self.locked or guest in self.seats:
            return
        self.selected = None if self.selected == guest else guest
        self.say(f"{guest} selected — choose a seat." if self.selected
                 else "Pick a guest, then pick a seat.")
        self.draw_tray()
        for k in range(NUM_SEATS):
            self.draw_seat(k)

    def on_seat_click(self, i):
        if self.locked:
            return
        if self.seats[i]:
            self.say(f"{self.seats[i]} returned to the tray.")
            self.seats[i] = None
        elif self.selected:
            self.seats[i] = self.selected
            self.selected = None
            self.say("Seated.", GOLD)
            self._pop(i)
        else:
            self.say("Pick a guest first.", AMBER)
        self.refresh()

    def _pop(self, i):
        self.flash = i
        self.root.after(220, self._end_pop)

    def _end_pop(self):
        self.flash = None
        for k in range(NUM_SEATS):
            self.draw_seat(k)

    def on_reset(self):
        if self.locked:
            return
        self.seats = [None] * NUM_SEATS
        self.selected = None
        self.say("Table reset.")
        self.refresh()

    def on_hint(self):
        if self.locked:
            return
        if is_solved(self.constraints, self.seats):
            self.say("Your seating already satisfies every demand — press Submit!", GREEN)
            return
        if self.hints_used >= MAX_HINTS:
            self.say("No more hints!", AMBER)
            return
        idx = first_wrong_seat(self.seats, self.solution)
        if idx is None:
            self.say("Every seat already matches — no hint needed.", GREEN)
            return
        guest = self.solution[idx]
        # free the guest from any other seat, and bump whoever sits in the target seat
        for k in range(NUM_SEATS):
            if self.seats[k] == guest:
                self.seats[k] = None
        self.seats[idx] = guest
        self.hints_used += 1
        self.selected = None
        self.say(f"💡 {guest} belongs in Seat {idx + 1}.", ACCENT)
        self._pop(idx)
        self.refresh()

    def on_submit(self):
        if self.locked:
            return
        if any(s is None for s in self.seats):
            self.say("The table isn't full — seat all 5 guests.", AMBER)
            return

        if is_solved(self.constraints, self.seats):
            elapsed = int(time.time() - self.start_time)
            gained = max(50, 200 - elapsed - self.hints_used * 30)
            self.total_score += gained
            self.locked = True
            self.say(f"🎉 Level {self.level} complete in {elapsed}s   (+{gained})", GREEN)
            self.refresh()
            self.victory_fx()
            self.root.after(1700, self.next_level)
        else:
            self.say("❌ Disaster! Some demands are violated.", RED)
            self.err_flash = True
            self.refresh()
            self.root.after(450, self._end_err)

    def _end_err(self):
        self.err_flash = False
        self.refresh()

    def next_level(self):
        self.level += 1
        self.hints_used = 0
        self.seats = [None] * NUM_SEATS
        self.selected = None
        self.constraints, self.solution = generate_puzzle(self.level)
        self.start_time = time.time()
        self.locked = False
        self.say(f"Level {self.level} — new guests, new demands.")
        self.refresh()

    def on_quit(self):
        if self._closing:
            return
        self._closing = True
        if self.total_score > self.high_score:
            name = simpledialog.askstring(
                "New high score!", f"{self.total_score} points — enter your name:",
                parent=self.root)
            holder = (name or "").strip() or "Anonymous"
            save_high_score(self.total_score, holder)
            self.high_score, self.high_holder = self.total_score, holder
        messagebox.showinfo(
            "Game Over",
            f"👑 You finished at Level {self.level} with {self.total_score} Prestige points.")
        self.root.destroy()

    # ------------------------------------------------------------------
    # Victory effects: chime + confetti overlay
    # ------------------------------------------------------------------
    def victory_fx(self):
        self._chime()
        try:
            self._confetti()
        except tk.TclError:
            pass  # transparent overlay unsupported on this platform; skip

    def _chime(self):
        """Victory sound: winsound on Windows, afplay on macOS, terminal bell elsewhere."""
        try:
            if sys.platform.startswith("win"):
                import winsound

                def play():
                    for freq, dur in ((523, 110), (659, 110), (784, 110), (1046, 320)):
                        winsound.Beep(freq, dur)

                threading.Thread(target=play, daemon=True).start()
            elif sys.platform == "darwin":
                subprocess.Popen(["afplay", "/System/Library/Sounds/Glass.aiff"])
            else:
                self.root.bell()
        except Exception:
            pass

    def _confetti(self):
        r = self.root
        r.update_idletasks()
        key = "#010101"
        top = tk.Toplevel(r)
        top.overrideredirect(True)
        try:
            top.attributes("-topmost", True)
            top.attributes("-transparentcolor", key)
        except tk.TclError:
            top.destroy()
            return
        w, h = r.winfo_width(), r.winfo_height()
        top.geometry(f"{w}x{h}+{r.winfo_rootx()}+{r.winfo_rooty()}")
        cv = tk.Canvas(top, width=w, height=h, bg=key, highlightthickness=0)
        cv.pack()

        colors = [GOLD, "#ff69b4", "#00e5ff", GREEN, "#ff7a45", ACCENT]
        parts = []
        for _ in range(90):
            x = random.uniform(0, w)
            y = random.uniform(-h * 0.6, 0)
            s = random.uniform(5, 10)
            item = cv.create_oval(x, y, x + s, y + s, fill=random.choice(colors), outline="")
            parts.append([item, random.uniform(-1.5, 1.5), random.uniform(4, 9)])

        t0 = time.time()

        def step():
            if time.time() - t0 > 2.2:
                top.destroy()
                return
            for p in parts:
                cv.move(p[0], p[1], p[2])
                p[2] += 0.12
            top.after(16, step)

        step()


if __name__ == "__main__":
    root = tk.Tk()
    RoyalBanquetApp(root)
    root.mainloop()
