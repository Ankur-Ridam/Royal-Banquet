# 👑 The Royal Banquet

A **Constraint Satisfaction Problem (CSP)** puzzle game written in Python.
You are the Master of Ceremonies: seat five royal guests at a table so that
every guest's personal demand is satisfied.

![Screenshot](docs/screenshot.png)

## How it works as a CSP

| CSP element | In the game |
|---|---|
| Variables | The 5 seats |
| Domain | Arthur, Beatrice, Charles, Diana, Edward |
| Constraints | Adjacent, SeatEnds, SeatOrder, ExactSeat + all-different |

Puzzles are generated backwards from a hidden solution, so they are always
solvable. Higher levels give more clues. Live feedback marks each demand
**Satisfied**, **Pending** or **Violated**.

## Project structure

| File | Purpose |
|---|---|
| `royal_banquet_backend.py` | Game logic: constraints, puzzle generator, validation, high scores |
| `royal_banquet_desktop.py` | Desktop app (tkinter) |
| `royal_banquet_frontend.py` | Notebook app (ipywidgets) |
| `build_app.py` | Builds a double-clickable app with PyInstaller |
| `docs/Royal_Banquet_Project_Report.pdf` | Full project report |

## Run it

**Desktop (no installs needed):**
```bash
python royal_banquet_desktop.py
```

**Jupyter / Colab:**
```bash
pip install ipywidgets
```
```python
from royal_banquet_frontend import launch_game
launch_game()
```

**Build a double-clickable app:**
```bash
pip install pyinstaller
python build_app.py     # result appears in the dist/ folder
```

## How to play
Click a guest, then click a seat. Satisfy every demand, then press **Submit**.
Faster solutions score more (`max(50, 200 - seconds - 30 × hints)`).
Hints cost 30 points each.

## License
MIT
