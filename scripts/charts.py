import math

FLOWER_STYLES = {
    "悬疑推理": ("mystery", "#8D4459", "#D592A1"),
    "女性小说": ("women", "#585785", "#ABADD3"),
    "年代小说": ("period", "#893F29", "#D99270"),
    "外国文学": ("world", "#84591F", "#EDC76F"),
}

def duration_text(seconds):
    hours, rem = divmod(seconds, 3600)
    minutes, extra = divmod(rem, 60)
    if hours:
        return f"{hours} 小时 {minutes} 分钟"
    if minutes:
        return f"{minutes} 分 {extra} 秒"
    return f"{extra} 秒"


def heat_level(seconds):
    if seconds == 0:
        return 0
    return 1 + sum(seconds >= limit for limit in (1800, 3600, 7200))


def polar(cx, cy, r, angle):
    return cx + r * math.sin(angle), cy - r * math.cos(angle)


def fpoint(p):
    return f"{p[0]:.2f} {p[1]:.2f}"


def sector(cx, cy, inner, outer, center, half_angle):
    o1, o2 = [polar(cx, cy, outer, center + sign * half_angle) for sign in (-1, 1)]
    i1, i2 = [polar(cx, cy, inner, center + sign * half_angle) for sign in (-1, 1)]
    return f"M {fpoint(o1)} A {outer:.2f} {outer:.2f} 0 0 1 {fpoint(o2)} L {fpoint(i2)} A {inner:.2f} {inner:.2f} 0 0 0 {fpoint(i1)} Z"


def squarify(items, width, height):
    areas = [item["seconds"] * width * height / sum(i["seconds"] for i in items) for item in items]
    pending = list(zip(items, areas))
    x, y, w, h = 0.0, 0.0, float(width), float(height)
    output = []

    def worst(row, side):
        total = sum(row)
        return max(side * side * max(row) / (total * total), total * total / (side * side * min(row)))

    while pending:
        side = min(w, h)
        row = [pending.pop(0)]
        while pending:
            current = [area for _, area in row]
            if worst(current + [pending[0][1]], side) > worst(current, side):
                break
            row.append(pending.pop(0))
        thickness = sum(area for _, area in row) / side
        offset = 0.0
        for item, area in row:
            length = area / thickness
            rectangle = (x, y + offset, thickness, length) if w >= h else (x + offset, y, length, thickness)
            output.append((item, rectangle))
            offset += length
        if w >= h:
            x += thickness
            w -= thickness
        else:
            y += thickness
            h -= thickness
    return output


def flower(category):
    shape, outline, fill = FLOWER_STYLES[category]
    if shape == "mystery":
        petals = "".join(f'<ellipse cx="36" cy="15" rx="4.4" ry="11" transform="rotate({n * 45} 36 28)"/>' for n in range(8))
    elif shape == "women":
        petals = "".join(f'<ellipse cx="36" cy="16" rx="8" ry="11" transform="rotate({n * 72} 36 28)"/>' for n in range(5))
    elif shape == "period":
        petals = "".join(f'<path d="M36 28 C25 26 25 11 36 4 C47 11 47 26 36 28Z" transform="rotate({n * 90} 36 28)"/>' for n in range(4))
    else:
        petals = "".join(f'<path d="M36 28 C26 28 28 15 36 5 C44 15 46 28 36 28Z" transform="rotate({n * 60} 36 28)"/>' for n in range(6))
    return f"""
      <svg viewBox="0 0 72 94" focusable="false" aria-hidden="true">
        <path d="M37 91Q31 65 36 32M34 66Q24 55 14 59Q20 72 34 66M34 75Q44 63 56 65Q47 79 34 75"
          fill="none" stroke="#466B60" stroke-width="2" stroke-linecap="round"/>
        <g fill="{fill}" stroke="{outline}" stroke-width=".9">{petals}</g>
        <circle cx="36" cy="28" r="5.5" fill="{outline}"/>
      </svg>"""
