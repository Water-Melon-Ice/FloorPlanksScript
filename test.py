
import matplotlib.pyplot as plt
from collections import Counter
from matplotlib.widgets import TextBox
from shapely.geometry import Polygon, box

# ==========================
# USER SETTINGS (ALL IN CM)
# ==========================

# Room polygon (define corners in cm)
# Example: simple room with a notch
room_points = [
    (0, 0),
    (820, 0),
    (820, 590),
    (450, 590),
    (450, 270),
    (0, 270)
]

# Plank dimensions (cm)
plank_length = 420
plank_width = 11.6

# Orientation: "horizontal" or "vertical"
orientation = "horizontal"
initial_row_offset = 0.0


# ==========================
# BUILD ROOM POLYGON
# ==========================
room = Polygon(room_points)

minx, miny, maxx, maxy = room.bounds


def polygon_parts(geom):
    if geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    if geom.geom_type == "MultiPolygon":
        return list(geom.geoms)
    if hasattr(geom, "geoms"):
        parts = []
        for g in geom.geoms:
            parts.extend(polygon_parts(g))
        return parts
    return []

def generate(orientation=orientation, row_offset=0.0, alternate_starts=False):
    planks = []

    # ==========================
    # GENERATE PLANK GRID
    # ==========================
    if orientation == "horizontal":
        y = miny
        row_index = 0
        while y < maxy:
            start_offset = (row_index * row_offset) % plank_length
            reverse = alternate_starts and row_index % 2 == 1
            if reverse:
                x = maxx + plank_length - start_offset
                while x > minx:
                    plank = box(x - plank_length, y, x, y + plank_width)
                    clipped = plank.intersection(room)
                    planks.extend(polygon_parts(clipped))
                    x -= plank_length
            else:
                x = minx - plank_length + start_offset
                while x < maxx:
                    plank = box(x, y, x + plank_length, y + plank_width)
                    clipped = plank.intersection(room)
                    planks.extend(polygon_parts(clipped))
                    x += plank_length
            y += plank_width
            row_index += 1

    elif orientation == "vertical":
        x = minx
        col_index = 0
        while x < maxx:
            start_offset = (col_index * row_offset) % plank_length
            reverse = alternate_starts and col_index % 2 == 1
            if reverse:
                y = maxy + plank_length - start_offset
                while y > miny:
                    plank = box(x, y - plank_length, x + plank_width, y)
                    clipped = plank.intersection(room)
                    planks.extend(polygon_parts(clipped))
                    y -= plank_length
            else:
                y = miny - plank_length + start_offset
                while y < maxy:
                    plank = box(x, y, x + plank_width, y + plank_length)
                    clipped = plank.intersection(room)
                    planks.extend(polygon_parts(clipped))
                    y += plank_length
            x += plank_width
            col_index += 1
    return planks

planks = generate("horizontal", initial_row_offset)
planks2 = generate("vertical", initial_row_offset)


def total_length(planks, orientation):
    total = 0
    for plank in planks:
        for geom in polygon_parts(plank):
            minx, miny, maxx, maxy = geom.bounds
            total += (maxx - minx) if orientation == "horizontal" else (maxy - miny)
    return total


def parts_list(planks, orientation):
    counts = Counter()
    for plank in planks:
        for geom in polygon_parts(plank):
            minx, miny, maxx, maxy = geom.bounds
            length = (maxx - minx) if orientation == "horizontal" else (maxy - miny)
            counts[round(length, 1)] += 1
    return counts


def plan_cuts_with_reuse(required_parts):
    required_lengths = []
    for length, count in required_parts.items():
        required_lengths.extend([length] * count)
    required_lengths.sort(reverse=True)

    available_offcuts = []
    new_cut_parts = Counter()
    cut_off_parts = Counter()
    reused_parts = Counter()

    for needed in required_lengths:
        source_index = None
        source_length = None

        for idx, offcut in enumerate(available_offcuts):
            if offcut >= needed:
                if source_length is None or offcut < source_length:
                    source_index = idx
                    source_length = offcut

        if source_index is not None:
            available_offcuts.pop(source_index)
            reused_parts[needed] += 1
        else:
            source_length = float(plank_length)
            new_cut_parts[needed] += 1

        leftover = round(source_length - needed, 1)
        if leftover > 0:
            available_offcuts.append(leftover)
            cut_off_parts[leftover] += 1

    remaining_offcuts = Counter(available_offcuts)
    return new_cut_parts, cut_off_parts, remaining_offcuts, reused_parts


def plot_layout(ax, planks, title, orientation):
    x, y = room.exterior.xy
    ax.plot(x, y, linewidth=2, color="black")

    def draw_plank(geom):
        x, y = geom.exterior.xy
        ax.fill(x, y, alpha=0.6, edgecolor="black")

        minx, miny, maxx, maxy = geom.bounds
        length = (maxx - minx) if orientation == "horizontal" else (maxy - miny)
        label_point = geom.representative_point()
        ax.text(
            label_point.x,
            label_point.y,
            f"{length:.0f}",
            ha="center",
            va="center",
            fontsize=8,
            color="black",
            rotation=90 if orientation == "vertical" else 0
        )

    for plank in planks:
        if plank.is_empty:
            continue

        if plank.geom_type == "Polygon":
            draw_plank(plank)
        elif plank.geom_type == "MultiPolygon":
            for geom in plank.geoms:
                draw_plank(geom)

    required_parts = parts_list(planks, orientation)
    new_cut_parts, cut_off_parts, remaining_offcuts, reused_parts = plan_cuts_with_reuse(required_parts)

    part_lines = ["Parts list (new cuts)", "count: length"]
    for length, count in sorted(new_cut_parts.items(), reverse=True):
        part_lines.append(f"{count}: {length:.1f} cm")

    reused_total = sum(reused_parts.values())
    part_lines.append(f"reused parts: {reused_total}")

    cut_lines = ["Cut-off parts", "count: length"]
    if cut_off_parts:
        for length, count in sorted(cut_off_parts.items(), reverse=True):
            cut_lines.append(f"{count}: {length:.1f} cm")
    else:
        cut_lines.append("none")

    remaining_lines = ["Remaining offcuts", "count: length"]
    if remaining_offcuts:
        for length, count in sorted(remaining_offcuts.items(), reverse=True):
            remaining_lines.append(f"{count}: {length:.1f} cm")
    else:
        remaining_lines.append("none")

    wasted_total = sum(length * count for length, count in remaining_offcuts.items())
    remaining_lines.append(f"wasted total: {wasted_total:.1f} cm")

    room_width = maxx - minx
    text_y = maxy
    col1_x = maxx + room_width * 0.03
    col2_x = maxx + room_width * 0.35
    col3_x = maxx + room_width * 0.67

    ax.text(
        col1_x,
        text_y,
        "\n".join(part_lines),
        ha="left",
        va="top",
        fontsize=8,
        bbox={"facecolor": "white", "edgecolor": "black", "alpha": 0.85}
    )

    ax.text(
        col2_x,
        text_y,
        "\n".join(cut_lines),
        ha="left",
        va="top",
        fontsize=8,
        bbox={"facecolor": "white", "edgecolor": "black", "alpha": 0.85}
    )

    ax.text(
        col3_x,
        text_y,
        "\n".join(remaining_lines),
        ha="left",
        va="top",
        fontsize=8,
        bbox={"facecolor": "white", "edgecolor": "black", "alpha": 0.85}
    )

    ax.set_aspect("equal")
    ax.set_xlim(minx, maxx + room_width * 1.02)
    ax.set_title(title)
    ax.set_xlabel("cm")
    ax.set_ylabel("cm")


# ==========================
# PLOT
# ==========================
fig, axes = plt.subplots(2, 2, figsize=(14, 12))
fig.tight_layout(rect=[0, 0.12, 1, 1], h_pad=3.0, w_pad=2.0)


def redraw(row_offset):
    horizontal_planks = generate("horizontal", row_offset)
    vertical_planks = generate("vertical", row_offset)
    horizontal_alternating_planks = generate("horizontal", row_offset, alternate_starts=True)
    vertical_alternating_planks = generate("vertical", row_offset, alternate_starts=True)

    horizontal_total = total_length(horizontal_planks, "horizontal")
    vertical_total = total_length(vertical_planks, "vertical")
    horizontal_alternating_total = total_length(horizontal_alternating_planks, "horizontal")
    vertical_alternating_total = total_length(vertical_alternating_planks, "vertical")

    for ax in axes.flat:
        ax.clear()

    plot_layout(
        axes[0, 0],
        horizontal_planks,
        f"Horizontal Layout (cm) - Total: {horizontal_total:.0f} cm",
        "horizontal"
    )
    plot_layout(
        axes[0, 1],
        vertical_planks,
        f"Vertical Layout (cm) - Total: {vertical_total:.0f} cm",
        "vertical"
    )
    plot_layout(
        axes[1, 0],
        horizontal_alternating_planks,
        f"Horizontal Alternating Left/Right (cm) - Total: {horizontal_alternating_total:.0f} cm",
        "horizontal"
    )
    plot_layout(
        axes[1, 1],
        vertical_alternating_planks,
        f"Vertical Alternating Bottom/Top (cm) - Total: {vertical_alternating_total:.0f} cm",
        "vertical"
    )

    fig.canvas.draw_idle()


input_ax = plt.axes([0.35, 0.03, 0.3, 0.04])
offset_input = TextBox(
    ax=input_ax,
    label="Row Offset (cm) ",
    initial=f"{initial_row_offset:.1f}",
)


def on_offset_submit(text):
    try:
        value = float(text)
    except ValueError:
        offset_input.set_val(f"{initial_row_offset:.1f}")
        return

    #value = max(0.0, min(value, float(plank_length)))
    if text != f"{value:.1f}":
        offset_input.set_val(f"{value:.1f}")
    redraw(value)


offset_input.on_submit(on_offset_submit)

redraw(initial_row_offset)

fig.savefig("floor_layouts.png", dpi=200, bbox_inches="tight")
plt.show()