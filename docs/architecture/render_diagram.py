"""Renders the technical-design (C4-style) diagram to PNG with matplotlib.

Run:  python docs/architecture/render_diagram.py
Output: docs/architecture/technical_design.png

Coordinates use the same system as technical_design.drawio (y grows downward),
so the axis is inverted to match.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Rectangle

OUT = Path(__file__).resolve().parent / "technical_design.png"

MODULE_FILL = "#1565C0"
MODULE_EDGE = "#0D3D7A"
ACCESS_FILL = "#0D47A1"
ACCESS_EDGE = "#062E6B"
DB_FILL = "#2E78C7"
DB_EDGE = "#1B5694"
PERSON_FILL = "#08427B"
EDGE_COLOR = "#4D4D4D"

# id: (x, y, w, h, filename, subtitle, description)
BOXES = {
    "main": (180, 432, 150, 92, "main.py", "[точка входа]", "Запускает\nприложение"),
    "app": (380, 423, 200, 110, "gui/app.py", "[интерфейс, PySide6]",
            "Главное окно:\nнастройка и запуск"),
    "config": (700, 150, 235, 108, "gui/configuration_service.py", "[сервис конфигурации]",
               "CRUD и проверка\nструктуры системы"),
    "runner": (700, 430, 225, 108, "gui/simulation_runner.py", "[оркестратор прогона]",
               "Запуск движка,\nсбор отчётов"),
    "loadcfg": (990, 288, 210, 96, "db/load_config.py", "[загрузка конфигурации]",
                "Структура системы\nиз БД"),
    "engine": (990, 430, 210, 108, "simulation/", "[имитационный движок]",
               "SimulationEngine\n(events/, domain/, utils/)"),
    "dynamics": (1260, 466, 200, 100, "db/dynamics.py", "[запись динамики]",
                 "Сообщения и события,\nочистка прогона"),
    "analytics": (990, 626, 210, 104, "analytics/", "[аналитика и отчёты]",
                  "Метрики, графики,\nвыгрузка в CSV"),
}

ACCESS = (1500, 318, 210, 244, "db/database.py\n+ db/models.py", "[слой доступа к данным]",
          "SQLAlchemy:\nengine, сессии,\nORM-модели\n\n(подключение —\nsettings.py / .env)")

# edges: (points[], label, label_xy, dashed)
EDGES = [
    ([(130, 470), (180, 470)], "Взаимодействует\nс приложением", (155, 440), False),
    ([(330, 477), (380, 477)], "Создаёт\nглавное окно", (355, 446), False),
    ([(580, 447), (640, 447), (640, 204), (700, 204)],
     "Просмотр и\nредактирование структуры", (650, 184), False),
    ([(580, 490), (700, 490)], "Запуск\nмоделирования", (640, 462), False),
    ([(812, 430), (812, 258)], "Проверка\nструктуры", (852, 344), True),
    ([(925, 453), (955, 453), (955, 348), (990, 348)],
     "Параметры\nпрогона из БД", (955, 410), False),
    ([(925, 488), (990, 488)], "Запуск имитации", (958, 472), False),
    ([(812, 538), (812, 678), (990, 678)],
     "Построение\nотчётов и графиков", (892, 660), False),
    ([(1200, 490), (1232, 490), (1232, 516), (1260, 516)],
     "Сообщения\nи события", (1232, 452), False),
    ([(935, 204), (1470, 204), (1470, 350), (1500, 350)],
     "Чтение / запись\nконфигурации", (1215, 186), False),
    ([(1200, 336), (1470, 336), (1470, 392), (1500, 392)],
     "Чтение\nконфигурации", (1345, 320), False),
    ([(1460, 516), (1482, 516), (1482, 470), (1500, 470)],
     "Запись\nдинамики", (1466, 548), False),
    ([(1200, 678), (1470, 678), (1470, 528), (1500, 528)],
     "Чтение\nрезультатов", (1335, 662), False),
    ([(1710, 452), (1775, 452)], "Запросы на\nчтение/запись", (1742, 420), False),
]


def _title_fontsize(filename):
    longest = max(len(line) for line in filename.split("\n"))
    return 11.5 if longest <= 20 else 10.0


def draw_box(ax, x, y, w, h, filename, subtitle, desc, fill, edge):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0,rounding_size=10",
        linewidth=1.4, edgecolor=edge, facecolor=fill, zorder=4, mutation_aspect=1))
    cx = x + w / 2
    ax.text(cx, y + 16, filename, ha="center", va="top", color="white",
            fontsize=_title_fontsize(filename), fontweight="bold", zorder=5)
    ax.text(cx, y + 35, subtitle, ha="center", va="top", color="#CFE0F4",
            fontsize=8.6, fontstyle="italic", zorder=5)
    ax.text(cx, y + 54, desc, ha="center", va="top", color="white",
            fontsize=8.8, linespacing=1.1, zorder=5)


def draw_access(ax, x, y, w, h, filename, subtitle, desc):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0,rounding_size=8",
        linewidth=1.4, edgecolor=ACCESS_EDGE, facecolor=ACCESS_FILL, zorder=4))
    cx = x + w / 2
    ax.text(cx, y + 18, filename, ha="center", va="top", color="white",
            fontsize=10.5, fontweight="bold", linespacing=1.15, zorder=5)
    ax.text(cx, y + 62, subtitle, ha="center", va="top", color="#CFE0F4",
            fontsize=8.6, fontstyle="italic", zorder=5)
    ax.text(cx, y + 84, desc, ha="center", va="top", color="white",
            fontsize=8.8, linespacing=1.25, zorder=5)


def draw_edge(ax, points, label, label_xy, dashed):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    ax.plot(xs, ys, color=EDGE_COLOR, lw=1.4, zorder=3,
            solid_capstyle="round", linestyle="--" if dashed else "-")
    ax.add_patch(FancyArrowPatch(points[-2], points[-1], arrowstyle="-|>",
                 mutation_scale=14, color=EDGE_COLOR, lw=1.4, zorder=3))
    ax.text(label_xy[0], label_xy[1], label, ha="center", va="center",
            fontsize=8.2, color="#1A1A1A", linespacing=1.05, zorder=6,
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.92))


def draw_person(ax, x, y, w, h):
    cx = x + w / 2
    head_cy = y + 26
    ax.add_patch(Circle((cx, head_cy), 20, facecolor=PERSON_FILL, edgecolor=PERSON_FILL, zorder=4))
    ax.add_patch(FancyBboxPatch((cx - 32, head_cy + 18), 64, 58,
                 boxstyle="round,pad=0,rounding_size=18",
                 facecolor=PERSON_FILL, edgecolor=PERSON_FILL, zorder=4))
    ax.text(cx, y + h + 4, "Пользователь", ha="center", va="top",
            fontsize=11, fontweight="bold", color="#1A1A1A", zorder=5)
    ax.text(cx, y + h + 22, "[аналитик]", ha="center", va="top",
            fontsize=9, color="#444444", zorder=5)


def draw_cylinder(ax, x, y, w, h, lines):
    eh = 34
    cx = x + w / 2
    top_cy, bot_cy = y + eh / 2, y + h - eh / 2
    ax.add_patch(Ellipse((cx, bot_cy), w, eh, facecolor=DB_FILL, edgecolor=DB_EDGE, zorder=3))
    ax.add_patch(Rectangle((x, top_cy), w, h - eh, facecolor=DB_FILL, edgecolor="none", zorder=3))
    ax.plot([x, x], [top_cy, bot_cy], color=DB_EDGE, lw=1.4, zorder=4)
    ax.plot([x + w, x + w], [top_cy, bot_cy], color=DB_EDGE, lw=1.4, zorder=4)
    ax.add_patch(Ellipse((cx, top_cy), w, eh, facecolor=DB_FILL, edgecolor=DB_EDGE, zorder=4))
    ax.text(cx, top_cy + 24, lines, ha="center", va="top", color="white",
            fontsize=9, fontweight="bold", linespacing=1.25, zorder=5)


def main():
    fig, ax = plt.subplots(figsize=(20, 10), dpi=160)
    ax.set_xlim(-10, 1995)
    ax.set_ylim(960, -10)  # inverted: y grows downward
    ax.axis("off")

    ax.text(150, 30, "Технический проект (основы)", ha="left", va="center",
            fontsize=27, fontweight="bold", color="#1A1A1A")

    ax.add_patch(FancyBboxPatch((150, 90), 1575, 820,
                 boxstyle="round,pad=0,rounding_size=16",
                 linewidth=1.4, edgecolor="#7A7A7A", facecolor="none", zorder=1))
    ax.text(165, 900, "[ Подсистема имитационного моделирования информационного обеспечения ]",
            ha="left", va="bottom", fontsize=12, fontstyle="italic", color="#505050", zorder=2)

    draw_person(ax, 30, 400, 100, 130)
    for x, y, w, h, fn, st, ds in BOXES.values():
        draw_box(ax, x, y, w, h, fn, st, ds, MODULE_FILL, MODULE_EDGE)
    draw_access(ax, *ACCESS)
    draw_cylinder(ax, 1775, 372, 188, 162,
                  "База данных\n[PostgreSQL]\n\nКонфигурация и динамика\n(messages,\nmessage_events …)")

    for pts, label, lxy, dashed in EDGES:
        draw_edge(ax, pts, label, lxy, dashed)

    fig.savefig(OUT, bbox_inches="tight", facecolor="white", pad_inches=0.2)
    print(f"saved: {OUT}")


if __name__ == "__main__":
    main()
