"""
The Royal Banquet — Frontend
=============================
An interactive, minimalist-but-eye-catching GUI built with ipywidgets.
Run this inside a Jupyter / JupyterLab / Google Colab notebook:

    from royal_banquet_frontend import launch_game
    launch_game()

All game logic (puzzle generation, constraint checking, scoring) lives in
royal_banquet_backend.py — this file only renders and reacts.
"""

import time

import ipywidgets as widgets
from IPython.display import display, clear_output, Javascript

from royal_banquet_backend import (
    GUESTS,
    NUM_SEATS,
    EMPTY,
    MAX_HINTS,
    AVATARS,
    load_high_score,
    save_high_score,
    generate_puzzle,
    check_partial_constraints,
    first_wrong_seat,
    is_solved,
)

STATE_STYLE = {
    "satisfied": ("#e9f9ee", "#1f9254", "✓ Satisfied"),
    "pending": ("#fff8e6", "#b9820a", "… Pending"),
    "violated": ("#fdeaea", "#c0392b", "✗ Violated"),
}


# ---------------------------------------------------------------------------
# Small HTML render helpers (kept separate so the GUI class stays readable)
# ---------------------------------------------------------------------------

def render_header(level, score, high_score, high_holder, satisfied_ratio):
    pct = int(round(satisfied_ratio * 100))
    return f"""
    <style>
    .rb-header {{
        background: linear-gradient(135deg,#2c2a4a,#4a3f6b); color:#fff;
        border-radius:16px; padding:16px 22px; margin-bottom:6px;
        box-shadow:0 4px 16px rgba(0,0,0,0.18); font-family:system-ui,sans-serif;
    }}
    .rb-header h2 {{ margin:0 0 10px 0; font-size:19px; letter-spacing:0.3px; }}
    .rb-stats {{ display:flex; gap:22px; font-size:13px; opacity:0.92; margin-bottom:10px; }}
    .rb-bar-track {{ background:rgba(255,255,255,0.16); border-radius:8px; height:8px; overflow:hidden; }}
    .rb-bar-fill {{
        background:linear-gradient(90deg,#ffd700,#ff9d00); height:100%;
        width:{pct}%; transition: width 0.45s ease;
    }}
    </style>
    <div class="rb-header">
        <h2>👑 The Royal Banquet — Master of Ceremonies</h2>
        <div class="rb-stats">
            <span>🏅 Level {level}</span>
            <span>⭐ Score: {score}</span>
            <span>🏆 Best: {high_score} ({high_holder})</span>
        </div>
        <div class="rb-bar-track"><div class="rb-bar-fill"></div></div>
    </div>
    """


def render_table(assignment):
    seats_html = []
    for i in range(NUM_SEATS):
        guest = assignment[i]
        if guest:
            seats_html.append(f"""
            <div class="seat filled">
                <div class="avatar">{AVATARS.get(guest, "🧑")}</div>
                <div class="seat-num">Seat {i + 1}</div>
                <div class="guest-name">{guest}</div>
            </div>""")
        else:
            seats_html.append(f"""
            <div class="seat empty">
                <div class="avatar">✨</div>
                <div class="seat-num">Seat {i + 1}</div>
                <div class="guest-name">—</div>
            </div>""")

    return f"""
    <style>
    .banquet-table {{
        display:flex; gap:12px; padding:18px; justify-content:center; flex-wrap:wrap;
        background: linear-gradient(135deg,#fdfaf3,#f3e9d2);
        border-radius:18px; border:1px solid #e3d5b8;
        box-shadow: 0 4px 14px rgba(0,0,0,0.08); font-family:system-ui,sans-serif;
    }}
    .seat {{
        width:86px; text-align:center; padding:12px 4px; border-radius:14px;
        background:#fff; transition: all 0.25s ease;
        box-shadow: 0 2px 6px rgba(0,0,0,0.06); border: 2px solid transparent;
    }}
    .seat.filled {{ border-color:#d4af37; transform: translateY(-3px); }}
    .seat.empty {{ opacity:0.55; border:2px dashed #ccc; }}
    .avatar {{ font-size:26px; margin-bottom:4px; }}
    .seat-num {{ font-size:10.5px; color:#999; letter-spacing:0.5px; text-transform:uppercase; }}
    .guest-name {{ font-weight:600; font-size:12.5px; color:#4a3b22; margin-top:2px; }}
    </style>
    <div class="banquet-table">{''.join(seats_html)}</div>
    """


def render_demands(statuses):
    if not statuses:
        return "<i style='color:#888;'>No demands yet.</i>"
    rows = []
    for i, (c, state) in enumerate(statuses, 1):
        bg, fg, label = STATE_STYLE[state]
        rows.append(f"""
        <div style="display:flex; justify-content:space-between; align-items:center;
            padding:8px 12px; margin-bottom:6px; border-radius:10px; background:{bg};
            font-family:system-ui,sans-serif;">
            <span style="color:#333; font-size:13.5px;">{i}. {c.describe()}</span>
            <span style="color:{fg}; font-weight:700; font-size:12px; white-space:nowrap;">{label}</span>
        </div>""")
    return "".join(rows)


VICTORY_JS = """
(function () {
    try {
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        const tone = (freq, start, dur) => {
            const osc = ctx.createOscillator(), gain = ctx.createGain();
            osc.connect(gain); gain.connect(ctx.destination);
            osc.type = 'sine';
            osc.frequency.setValueAtTime(freq, start);
            gain.gain.setValueAtTime(0.15, start);
            gain.gain.exponentialRampToValueAtTime(0.01, start + dur);
            osc.start(start); osc.stop(start + dur);
        };
        const t = ctx.currentTime;
        tone(523.25, t, 0.15); tone(659.25, t + 0.1, 0.15);
        tone(783.99, t + 0.2, 0.15); tone(1046.5, t + 0.3, 0.4);
    } catch (e) { console.log("Web Audio failed:", e); }

    const end = Date.now() + 1800;
    const colors = ['#ffd700', '#ff69b4', '#00ffff', '#32cd32', '#ff4500'];
    const timer = setInterval(function () {
        if (Date.now() > end) return clearInterval(timer);
        const c = document.createElement('div');
        c.style.cssText = `position:fixed; width:10px; height:10px; top:-5%;
            left:${Math.random() * 100}vw; background:${colors[Math.floor(Math.random() * colors.length)]};
            border-radius:50%; z-index:9999; pointer-events:none;
            transition: transform ${Math.random() * 2 + 1}s ease-out;`;
        document.body.appendChild(c);
        setTimeout(() => { c.style.transform = `translateY(110vh) rotate(${Math.random() * 360}deg)`; }, 50);
        setTimeout(() => c.remove(), 3500);
    }, 40);
})();
"""


# ---------------------------------------------------------------------------
# Main GUI
# ---------------------------------------------------------------------------

class RoyalBanquetGUI:
    def __init__(self):
        self.level = 1
        self.total_score = 0
        self.start_time = time.time()
        self.hints_used = 0

        self.high_score, self.high_score_holder = load_high_score()
        self.constraints, self.solution = generate_puzzle(self.level)

        self.header_widget = widgets.HTML()
        self.table_widget = widgets.HTML()
        self.demands_widget = widgets.HTML()
        self.fx_output = widgets.Output(layout=widgets.Layout(height="0px", overflow="hidden"))

        self.seat_dropdowns = [
            widgets.Dropdown(
                options=[EMPTY] + GUESTS,
                value=EMPTY,
                description=f"Seat {i + 1}:",
                style={"description_width": "55px"},
                layout=widgets.Layout(width="170px"),
            )
            for i in range(NUM_SEATS)
        ]
        for dd in self.seat_dropdowns:
            dd.observe(self._on_seating_changed, names="value")

        self.submit_btn = widgets.Button(description="Submit Seating", button_style="success", icon="check")
        self.hint_btn = widgets.Button(description="Get Hint", button_style="info", icon="lightbulb-o")
        self.reset_btn = widgets.Button(description="Reset Table", button_style="warning", icon="refresh")
        self.quit_btn = widgets.Button(description="Quit Game", button_style="danger", icon="times")

        self.submit_btn.on_click(self._on_submit)
        self.hint_btn.on_click(self._on_hint)
        self.reset_btn.on_click(self._on_reset)
        self.quit_btn.on_click(self._on_quit)

        self.feedback_output = widgets.Output()

        controls_row = widgets.HBox(self.seat_dropdowns, layout=widgets.Layout(flex_flow="row wrap", gap="4px"))
        buttons_row = widgets.HBox([self.submit_btn, self.hint_btn, self.reset_btn, self.quit_btn])

        self.layout = widgets.VBox([
            self.header_widget,
            self.fx_output,
            self.table_widget,
            widgets.HTML("<h4 style='margin:14px 0 4px;font-family:system-ui,sans-serif;'>👉 Demands</h4>"),
            self.demands_widget,
            widgets.HTML("<h4 style='margin:14px 0 4px;font-family:system-ui,sans-serif;'>🍽️ Arrange Seating</h4>"),
            controls_row,
            widgets.HTML("<br>"),
            buttons_row,
            self.feedback_output,
        ])

        self._refresh_all()

    # -- state helpers ------------------------------------------------

    def _assignment(self):
        return [dd.value if dd.value != EMPTY else None for dd in self.seat_dropdowns]

    def _refresh_all(self):
        assignment = self._assignment()
        statuses = check_partial_constraints(self.constraints, assignment)
        satisfied = sum(1 for _, s in statuses if s == "satisfied")
        ratio = satisfied / len(statuses) if statuses else 0

        self.header_widget.value = render_header(
            self.level, self.total_score, self.high_score, self.high_score_holder, ratio
        )
        self.table_widget.value = render_table(assignment)
        self.demands_widget.value = render_demands(statuses)

    def _trigger_victory_fx(self):
        # Fresh Javascript output each time, so it executes on every victory.
        with self.fx_output:
            clear_output()
            display(Javascript(VICTORY_JS))

    # -- event handlers -------------------------------------------------

    def _on_seating_changed(self, change):
        if change["type"] != "change" or change["name"] != "value":
            return
        new_val = change["new"]
        if new_val != EMPTY:
            duplicates = sum(1 for dd in self.seat_dropdowns if dd.value == new_val)
            if duplicates > 1:
                with self.feedback_output:
                    clear_output()
                    print(f"⚠️ {new_val} is already seated somewhere else!")
                change["owner"].value = EMPTY
                return
        self._refresh_all()

    def _on_submit(self, btn):
        assignment = self._assignment()
        with self.feedback_output:
            clear_output()
            if any(g is None for g in assignment):
                print("❌ The table is not full! Seat all 5 guests first.")
                return

            if is_solved(self.constraints, assignment):
                elapsed = int(time.time() - self.start_time)
                level_score = max(50, 200 - elapsed - (self.hints_used * 30))
                self.total_score += level_score

                print(f"🎉 SUCCESS! Level {self.level} completed in {elapsed}s (+{level_score} pts)")
                self._trigger_victory_fx()

                self.level += 1
                self.hints_used = 0
                self.constraints, self.solution = generate_puzzle(self.level)
                self.start_time = time.time()

                for dd in self.seat_dropdowns:
                    dd.value = EMPTY
                self._refresh_all()
            else:
                print("❌ DISASTER! Some demands are violated — rearrange the seats.")

    def _on_hint(self, btn):
        with self.feedback_output:
            clear_output()
            assignment = self._assignment()
            if is_solved(self.constraints, assignment):
                print("✅ Your seating already satisfies every demand — press Submit!")
                return
            if self.hints_used >= MAX_HINTS:
                print("No more hints can be given!")
                return

            idx = first_wrong_seat(assignment, self.solution)
            if idx is None:
                print("✅ Every seat already matches the reference seating — no hint needed.")
                return

            guest = self.solution[idx]
            for dd in self.seat_dropdowns:          # free the guest from any other seat first
                if dd.value == guest:
                    dd.value = EMPTY
            self.seat_dropdowns[idx].value = guest
            self.hints_used += 1
            print(f"💡 Hint used (−30): {guest} belongs at Seat {idx + 1}")

    def _on_reset(self, btn):
        for dd in self.seat_dropdowns:
            dd.value = EMPTY
        with self.feedback_output:
            clear_output()
            print("Table reset.")

    def _on_quit(self, btn):
        with self.feedback_output:
            clear_output()
            print(f"👑 Game Over! Finished at Level {self.level} with {self.total_score} Prestige points.")

            for dd in self.seat_dropdowns:
                dd.disabled = True
            for btn_ in (self.submit_btn, self.hint_btn, self.reset_btn, self.quit_btn):
                btn_.disabled = True

            if self.total_score > self.high_score:
                print("\n🎉 NEW HIGH SCORE!")
                name_box = widgets.Text(placeholder="Enter your name...")
                save_btn = widgets.Button(description="Save Highscore", button_style="success")

                def _on_save(b):
                    player_name = name_box.value.strip() or "Anonymous"
                    save_high_score(self.total_score, player_name)
                    with self.feedback_output:
                        print(f"Saved {self.total_score} points for {player_name}!")
                    name_box.disabled = True
                    save_btn.disabled = True

                save_btn.on_click(_on_save)
                display(widgets.HBox([name_box, save_btn]))


def launch_game():
    """Create and display a fresh Royal Banquet game."""
    gui = RoyalBanquetGUI()
    display(gui.layout)
    return gui


if __name__ == "__main__":
    print("This game renders as interactive widgets — run it inside a Jupyter/JupyterLab/Colab notebook:")
    print("    from royal_banquet_frontend import launch_game")
    print("    launch_game()")
