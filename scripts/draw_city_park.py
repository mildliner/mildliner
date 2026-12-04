"""활동 그래프의 3D 격자를 "한가운데 센트럴 파크가 있는 도시"로 꾸민다.

github-profile-3d-contrib 액션의 3D 기여 그래프는 하루를 칸 하나로 그린다.
기여가 있는 칸(N=1~4)은 높이가 기여량을 나타내는 막대이고, 기여가 없는 칸(N=0)은 납작한 판이다.
이 스크립트는 생성된 SVG에서 칸만 다시 꾸민다.

- 기여가 있는 칸: 같은 파랑 단계색을 유지한 채 빌딩으로 보이게 한다.
  모든 빌딩 높이에 같은 배율(BUILDING_SCALE)을 곱하고, 옆면에 창문 줄과 옥상 상자를 그린다.
  칸의 위치, 기여 단계, 높이 순서는 바꾸지 않는다.
- 기여가 없는 칸: 잔디 판으로 바꾸고 나무·덤불·꽃·풀을 드문드문 얹는다.
  공원 중심부(PARK_CORE) 둘레는 나무와 꽃을 더 많이 심는다.

장식은 칸 좌표 문자열을 hashlib로 해시해 정한다. 파이썬 내장 hash()는 실행마다 값이 달라서 쓰지 않는다.
그래서 같은 기여 데이터면 30분마다 다시 만들어도 결과가 같고, 변경이 없으면 커밋이 생략된다.

그림은 도시와 공원만 남긴다. 전체 배경 사각형, 레이더 그래프, 하단 통계 글자와 아이콘, 기간 글자,
언어 원형 그래프(있으면)는 모두 지우고 배경을 투명하게 둔다. 그러면 GitHub 페이지 배경 위에
도시가 떠 있는 모습이 되어 상자에 갇혀 보이지 않는다. 그림 둘레의 빈 공간은 경계 상자를 계산해
viewBox, width, height를 다시 정하는 방식으로 잘라 낸다. 지울 요소는 구조를 확인한 뒤에만 지우며,
예상과 다른 구조면 실패한다.

사용법: python3 scripts/draw_city_park.py assets/activity-light.svg assets/activity-dark.svg
"""

import hashlib
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# 이미 꾸민 파일을 알아보는 표식. 같은 파일을 다시 넣으면 바꾸지 않는다.
MARKER = 'id="city-park-defs"'

# 한 주는 7칸(요일 0~6)이다. 액션은 위치를 날짜로 정하므로 첫 주와 마지막 주는 7칸보다 적을 수 있고,
# 기간에 따라 54주(최대 7*54칸)까지 늘 수 있다. 칸 수가 이 범위를 벗어나면 출력 형식이 바뀐 것이다.
DAYS_PER_WEEK = 7
MIN_CELLS = 350
MAX_CELLS = DAYS_PER_WEEK * 54
# 좌표를 칸 단위로 반올림할 때 허용하는 오차. 액션이 소수 둘째 자리로 반올림한 값의 오차보다 충분히 크다.
GRID_TOLERANCE = 0.05

# 칸 사이 간격(x는 20, 주·요일이 하나 늘 때 y는 약 11.547). 칸 위치를 주/요일로 되돌리는 데 쓴다.
STEP_X = 20.0
STEP_Y = 11.547
# 칸 한 변(18)과 세로 배율(1.15). 옆면 높이 h는 화면에서 h*1.15만큼 내려간다.
VSCALE = 1.15

# 빌딩 높이 배율. 막대가 너무 납작해 빌딩처럼 안 보이므로 모든 빌딩에 같은 배율을 곱한다.
# 가장 높은 빌딩(약 49 → 약 107)이 잘리지 않도록 크롭 경계 상자가 높이를 그대로 따른다.
BUILDING_SCALE = 2.2

# 창문 줄 간격(칸 좌표 단위)과 한 줄의 창문 수. 한 면의 너비 18을 3등분한다.
WINDOW_PITCH = 6
WINDOW_COLS = 3
# 불 켜진 창문 비율.
LIT_RATE = 0.16

# 공원 중심부 타원. (주 중심, 요일 중심, 주 반지름, 요일 반지름)이고 격자 좌표계에 고정한다.
# 안쪽은 나무와 꽃을 더 많이 심는다.
PARK_CORE = (20.0, 3.0, 18.0, 4.5)

# 크롭 여백(px). 빌딩 꼭대기, 안테나, 나무 끝, 격자 끝에서 이만큼 띄운다.
CROP_PAD = 10
# 칸 한 변이 화면에서 차지하는 너비(윗면 마름모의 너비)와 윗면 마름모 높이의 절반.
CELL_WIDTH = 36
CELL_HALF_HEIGHT = 10.39
# 잔디 윗면은 같은 색 테두리(2.2px)를 두르므로 경계를 이만큼 더 넓힌다.
PARK_STROKE_PAD = 1.5
# 장식 도형이 바닥 기준점 위로 솟는 높이. build_defs의 도형 크기와 함께 고쳐야 한다.
DECO_HEIGHT = {"ta": 20.5, "tb": 15, "tc": 22, "bu": 6.2, "tu": 5, "fl": 3.5}
# 높은 빌딩 안테나가 윗면 중심에서 위로 솟는 높이(선 굵기 포함).
ANTENNA_HEIGHT = 12

# 레이더·통계·원형 그래프 그룹에 들어 있을 수 있는 요소. 이 밖의 요소가 보이면 형식이 바뀐 것이다.
REMOVABLE_TAGS = {"g", "line", "text", "title", "polygon", "path", "circle", "ellipse", "rect"}
# 전체를 덮는 배경 사각형(액션이 맨 앞에 그린다). 격자 그룹 바로 앞에 있어야 한다.
BG_RECT_RE = re.compile(r'<rect x="0" y="0" width="\d+" height="\d+" class="fill-bg"></rect>$')
# 루트 svg의 크기 속성. 크롭하면서 다시 쓴다.
SVG_SIZE_RE = re.compile(r'^(<svg\b[^>]*?) width="\d+" height="\d+" viewBox="[\d. ]+"')

# 칸 한 개 구조. 액션 출력 형식에 맞춘 패턴이라 액션을 업데이트하면 다시 확인해야 한다.
TOP_RE = (
    r'<rect stroke="none" x="0" y="0" width="18" height="18" '
    r'transform="skewY\(-30\) skewX\(40\.89\) scale\(1 1\.15\)" class="cont-top-(\d)"></rect>'
)
LEFT_RE = (
    r'<rect stroke="none" x="0" y="0" width="18" height="([\d.]+)" '
    r'transform="skewY\(30\) scale\(1 1\.15\)" class="cont-left-(\d)"></rect>'
)
RIGHT_RE = (
    r'<rect stroke="none" x="0" y="0" width="18" height="([\d.]+)" '
    r'transform="translate\(18 10\.39\) skewY\(-30\) scale\(1 1\.15\)" class="cont-right-(\d)"></rect>'
)
CELL_RE = re.compile(
    r'<g transform="translate\(([\d.]+) ([\d.]+)\)">' + TOP_RE + LEFT_RE + RIGHT_RE + "</g>"
)
BG_RE = re.compile(r"\.fill-bg \{ fill: #([0-9a-fA-F]{6}); \}")

# 칸 안 도형에 쓰는 변환. 액션이 그린 면과 같은 변환이라야 입체감이 맞는다.
TOP_T = "skewY(-30) skewX(40.89) scale(1 1.15)"
LEFT_T = "skewY(30) scale(1 1.15)"
RIGHT_T = "translate(18 10.39) skewY(-30) scale(1 1.15)"

# 테마별 팔레트. 빌딩 면은 액션의 파랑 단계색(cont-*-N)을 그대로 쓰고, 공원 색만 따로 둔다.
PALETTES = {
    "light": {
        "grass": ("#c4e5ae", "#b8dca1", "#cdeabb"),
        "park_l": "#9ac783",
        "park_r": "#80ad6c",
        "shadow": ("#1f3b2a", 0.14),
        "trunk": "#8a6a4a",
        "canopy": ("#5da45a", "#4b8e4c", "#7cbd6f"),
        "conifer": ("#3f8454", "#58a06a"),
        "bush": ("#6db062", "#8cc97c"),
        "flowers": ("#f08fb0", "#f6d55c", "#ffffff", "#f2886b"),
        "tuft": "#5b9b52",
        "window": ("#1b3a5c", 0.36),
        "lit": ("#fff2bd", 1),
        "roof": ("#183b63", 0.2),
        "antenna": "#4a5a70",
    },
    "dark": {
        "grass": ("#1d3b2b", "#214430", "#193526"),
        "park_l": "#16301f",
        "park_r": "#112619",
        "shadow": ("#000000", 0.3),
        "trunk": "#5e4a38",
        "canopy": ("#2f6b3f", "#275a35", "#3d8049"),
        "conifer": ("#265a3c", "#316f4a"),
        "bush": ("#2f6a42", "#3f8153"),
        "flowers": ("#c97595", "#d3b55a", "#d9dfe6", "#cc7a62"),
        "tuft": "#3a7448",
        "window": ("#0a1624", 0.5),
        "lit": ("#f3d675", 0.88),
        "roof": ("#06101c", 0.28),
        "antenna": "#8b949e",
    },
}


def num(value: float) -> str:
    """SVG 숫자를 소수 둘째 자리까지 쓰고 끝의 0을 지운다."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def rnd(x: str, y: str, salt: str) -> float:
    """칸 좌표 문자열과 용도(salt)로 0 이상 1 미만의 고정 난수를 만든다."""
    digest = hashlib.sha256(f"{x}|{y}|{salt}".encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


def detect_theme(svg: str) -> str:
    """CSS 규칙 .fill-bg의 색 밝기로 라이트·다크 테마를 판별한다. 배경 사각형은 지워도 규칙은 남는다."""
    found = BG_RE.search(svg)
    if not found:
        raise SystemExit("배경색(.fill-bg)을 찾지 못했습니다. 액션 출력 형식을 확인하세요.")
    value = int(found.group(1), 16)
    red, green, blue = value >> 16, (value >> 8) & 255, value & 255
    return "light" if 0.299 * red + 0.587 * green + 0.114 * blue > 128 else "dark"


def in_ellipse(week: int, day: int, ellipse) -> bool:
    """(주, 요일) 칸이 타원 안에 있으면 참."""
    cw, cd, rw, rd = ellipse
    return ((week - cw) / rw) ** 2 + ((day - cd) / rd) ** 2 < 1


def build_css(p: dict) -> str:
    """공원과 빌딩 장식에 쓰는 CSS. 원래 style 블록 끝에 덧붙인다."""
    rules = []
    for i, color in enumerate(p["grass"]):
        # 윗면에 같은 색 테두리를 둘러 칸 사이 틈을 메우면 잔디밭이 한 덩어리로 보인다.
        rules.append(f".pg{i} {{ fill: {color}; stroke: {color}; stroke-width: 2.2px; }}")
    rules.append(f".pl {{ fill: {p['park_l']}; }}")
    rules.append(f".pr {{ fill: {p['park_r']}; }}")
    rules.append(f".sh {{ fill: {p['shadow'][0]}; fill-opacity: {p['shadow'][1]}; }}")
    rules.append(f".tk {{ fill: {p['trunk']}; }}")
    for i, color in enumerate(p["canopy"]):
        rules.append(f".c{i} {{ fill: {color}; }}")
    for i, color in enumerate(p["conifer"]):
        rules.append(f".k{i} {{ fill: {color}; }}")
    for i, color in enumerate(p["bush"]):
        rules.append(f".b{i} {{ fill: {color}; }}")
    for i, color in enumerate(p["flowers"]):
        rules.append(f".f{i} {{ fill: {color}; }}")
    rules.append(f".tf {{ fill: none; stroke: {p['tuft']}; stroke-width: 1px; stroke-linecap: round; }}")
    rules.append(f".lt {{ fill: {p['lit'][0]}; fill-opacity: {p['lit'][1]}; }}")
    rules.append(f".rf {{ fill: {p['roof'][0]}; fill-opacity: {p['roof'][1]}; }}")
    rules.append(f".an {{ fill: none; stroke: {p['antenna']}; stroke-width: 1.2px; }}")
    return "\n".join(rules)


def build_defs(p: dict) -> str:
    """반복해서 쓰는 도형(나무, 덤불, 꽃, 풀, 창문 무늬). 칸 안에서 <use>로 가져다 쓴다."""
    pitch = WINDOW_PITCH
    col_w = 18 / WINDOW_COLS
    window_w = col_w - 3
    window_h = pitch - 2.8
    parts = [
        f'<defs {MARKER}>',
        # 창문 무늬. 옆면 사각형의 변환 안에서 채워지므로 면과 같은 기울기로 보인다.
        f'<pattern id="bldwin" width="{num(col_w)}" height="{pitch}" patternUnits="userSpaceOnUse">'
        f'<rect x="1.5" y="1.5" width="{num(window_w)}" height="{num(window_h)}" '
        f'fill="{p["window"][0]}" fill-opacity="{p["window"][1]}"/></pattern>',
        # 활엽수. 바닥 중심이 (0, 0)이다.
        '<g id="ta"><ellipse cx="0" cy="0.5" rx="7.5" ry="3.4" class="sh"/>'
        '<rect x="-1.2" y="-7" width="2.4" height="7.5" class="tk"/>'
        '<circle cx="0" cy="-13" r="7.5" class="c1"/>'
        '<circle cx="-2" cy="-15" r="5" class="c0"/>'
        '<circle cx="2.6" cy="-11" r="3.2" class="c2"/></g>',
        # 둥근 작은 나무.
        '<g id="tb"><ellipse cx="0" cy="0.5" rx="6" ry="2.8" class="sh"/>'
        '<rect x="-1" y="-5" width="2" height="5.5" class="tk"/>'
        '<circle cx="0" cy="-9.5" r="5.5" class="c0"/>'
        '<circle cx="1.6" cy="-11" r="3" class="c2"/></g>',
        # 침엽수.
        '<g id="tc"><ellipse cx="0" cy="0.5" rx="6" ry="2.8" class="sh"/>'
        '<rect x="-1" y="-4" width="2" height="4.5" class="tk"/>'
        '<path d="M0-22L-6.5-8H6.5Z" class="k0"/>'
        '<path d="M0-16L-7.5-3.5H7.5Z" class="k1"/></g>',
        # 덤불.
        '<g id="bu"><ellipse cx="0" cy="0.4" rx="6" ry="2.4" class="sh"/>'
        '<ellipse cx="0" cy="-2.6" rx="5.6" ry="3.6" class="b0"/>'
        '<ellipse cx="-1.4" cy="-3.6" rx="3" ry="2" class="b1"/></g>',
        # 풀 한 포기.
        '<path id="tu" d="M-4 0L-3-4L-1.6 0L-0.5-5L0.8 0L2-3.5L3.2 0" class="tf"/>',
    ]
    # 꽃무리. 색마다 점 다섯 개를 흩뿌린 모양이다.
    spots = ((-5, -1.4), (-1.8, 1.2), (1.8, -1.8), (4.8, 0.8), (0.2, -0.3))
    for i in range(len(p["flowers"])):
        dots = "".join(f'<circle cx="{num(x)}" cy="{num(y)}" r="1.6" class="f{i}"/>' for x, y in spots)
        parts.append(f'<g id="fl{i}">{dots}</g>')
    parts.append("</defs>")
    return "".join(parts)


def pick_decoration(x: str, y: str, boost: float) -> str:
    """칸마다 고정된 장식 하나를 고른다. boost가 크면 나무와 꽃이 늘어난다."""
    r = rnd(x, y, "kind")
    # (구간 폭, 후보 도형). 앞 구간부터 폭을 누적해 r이 속한 구간을 찾는다.
    kinds = (
        (0.12, ("ta", "ta", "tb", "tc")),  # 나무
        (0.07, ("bu",)),  # 덤불
        (0.10, ("fl0", "fl1", "fl2", "fl3")),  # 꽃무리
        (0.09, ("tu",)),  # 풀
    )
    bound = 0.0
    for width, choices in kinds:
        bound += width * boost
        if r < bound:
            return choices[int(rnd(x, y, "variant") * len(choices)) % len(choices)]
    return ""


def render_park(x: str, y: str, week: int, day: int, p: dict) -> tuple[str, float, float]:
    """기여 0인 칸을 잔디 타일로 그리고 고정된 장식을 얹는다. (그림, 위쪽 끝 y, 아래쪽 끝 y)를 돌려준다."""
    cx = 18 + (rnd(x, y, "dx") - 0.5) * 10
    cy = (rnd(x, y, "dy") - 0.5) * 4.5

    top = f"pg{int(rnd(x, y, 'shade') * 3)}"
    body = (
        f'<rect stroke="none" x="0" y="0" width="18" height="18" transform="{TOP_T}" class="{top}"></rect>'
        f'<rect stroke="none" x="0" y="0" width="18" height="2.6" transform="{LEFT_T}" class="pl"></rect>'
        f'<rect stroke="none" x="0" y="0" width="18" height="2.6" transform="{RIGHT_T}" class="pr"></rect>'
    )
    # 공원 중심부는 나무와 꽃을 더 많이 심는다.
    boost = 1.5 if in_ellipse(week, day, PARK_CORE) else 1.0
    deco = pick_decoration(x, y, boost)
    top_y = float(y) - CELL_HALF_HEIGHT - PARK_STROKE_PAD
    if deco:
        body += f'<use href="#{deco}" x="{num(cx)}" y="{num(cy)}"/>'
        top_y = min(top_y, float(y) + cy - DECO_HEIGHT[deco[:2]])
    bottom_y = float(y) + CELL_HALF_HEIGHT + VSCALE * 2.6 + PARK_STROKE_PAD
    return f'<g transform="translate({x} {y})">{body}</g>', top_y, bottom_y


def render_building(x: str, y: str, level: int, height: float, p: dict) -> tuple[str, float, float]:
    """기여 있는 칸을 빌딩으로 그린다. 높이만 배율을 곱하고 바닥 위치는 그대로 둔다.

    (그림, 위쪽 끝 y, 아래쪽 끝 y)를 돌려준다.
    """
    new_height = round(height * BUILDING_SCALE, 2)
    # 윗면 y는 바닥 y에서 옆면 높이만큼 위에 있다. 배율에 맞춰 윗면을 같이 올린다.
    ground = float(y) + VSCALE * height
    new_y = ground - VSCALE * new_height
    h = num(new_height)
    parts = [
        f'<g transform="translate({x} {num(new_y)})">',
        f'<rect stroke="none" x="0" y="0" width="18" height="18" transform="{TOP_T}" class="cont-top-{level}"></rect>',
        f'<rect stroke="none" x="0" y="0" width="18" height="{h}" transform="{LEFT_T}" class="cont-left-{level}"></rect>',
        f'<rect stroke="none" x="0" y="0" width="18" height="{h}" transform="{RIGHT_T}" class="cont-right-{level}"></rect>',
    ]
    # 창문 줄 수는 높이에 비례한다. 위쪽 여백을 남기고 한 줄 간격(WINDOW_PITCH)씩 채운다.
    rows = max(1, int((new_height - 1.5) // WINDOW_PITCH))
    window_h = rows * WINDOW_PITCH
    for transform, face in ((LEFT_T, "l"), (RIGHT_T, "r")):
        parts.append(
            f'<rect x="0" y="0" width="18" height="{window_h}" transform="{transform}" fill="url(#bldwin)"></rect>'
        )
        # 일부 창문은 불이 켜진 모양으로 둔다. 어느 창문인지는 칸 좌표 해시로 정한다.
        col_w = 18 / WINDOW_COLS
        lit = []
        for row in range(rows):
            for col in range(WINDOW_COLS):
                if rnd(x, y, f"lit{face}{row}{col}") < LIT_RATE:
                    lit.append(f"M{num(col * col_w + 1.5)} {num(row * WINDOW_PITCH + 1.5)}h{num(col_w - 3)}v{num(WINDOW_PITCH - 2.8)}h-{num(col_w - 3)}z")
        if lit:
            parts.append(f'<path d="{"".join(lit)}" transform="{transform}" class="lt"></path>')
    # 옥상 상자. 윗면과 같은 변환 안에서 안쪽에 작은 사각형을 그린다.
    parts.append(f'<rect x="5" y="5" width="8" height="8" transform="{TOP_T}" class="rf"></rect>')
    # 높은 빌딩(기여 단계 3 이상)에는 안테나를 세운다.
    top_y = new_y - CELL_HALF_HEIGHT
    if level >= 3:
        parts.append('<path d="M18 0V-11" class="an"></path>')
        top_y = new_y - ANTENNA_HEIGHT
    parts.append("</g>")
    return "".join(parts), top_y, ground + CELL_HALF_HEIGHT


def check_layout(svg: str, cells: list) -> tuple[str, str]:
    """격자 밖에서 지울 요소가 예상한 것뿐인지 확인한다.

    루트 자식은 style, 전체 배경 사각형, 격자 그룹, 그 뒤의 그룹들(레이더·통계·원형 그래프)이어야 한다.
    칸 그룹은 서로 붙어 있어야 한다. 앞부분(배경 사각형을 뺀 `...<g>`)과 `</svg>` 뒤 문자열을 돌려준다.
    """
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as error:
        raise SystemExit(f"SVG를 파싱하지 못했습니다: {error}")
    children = list(root)
    names = [child.tag.rsplit("}", 1)[-1] for child in children]
    if len(children) < 3 or names[:3] != ["style", "rect", "g"]:
        raise SystemExit("SVG 최상위 구조가 예상과 다릅니다. 액션 출력 형식을 확인하세요.")
    background = children[1]
    if background.get("class") != "fill-bg" or (background.get("x"), background.get("y")) != ("0", "0"):
        raise SystemExit("전체 배경 사각형을 찾지 못했습니다. 액션 출력 형식을 확인하세요.")
    grid = children[2]
    if grid.attrib or len(grid) != len(cells) or any(cell.tag.rsplit("}", 1)[-1] != "g" for cell in grid):
        raise SystemExit("격자 그룹 구조가 예상과 다릅니다. 액션 출력 형식을 확인하세요.")
    for extra in children[3:]:
        for element in extra.iter():
            name = element.tag.rsplit("}", 1)[-1]
            if name not in REMOVABLE_TAGS or (element.get("class") or "").startswith("cont-"):
                raise SystemExit(f"지울 그룹에 예상 밖 요소({name})가 있습니다. 액션 출력 형식을 확인하세요.")
    if names[3:] and set(names[3:]) != {"g"}:
        raise SystemExit("격자 뒤에 그룹이 아닌 요소가 있습니다. 액션 출력 형식을 확인하세요.")

    # 문자열 위치도 확인한다. 배경 사각형 바로 뒤에 격자 그룹 여는 태그가 있고 칸들이 붙어 있어야 한다.
    before_grid = svg[: cells[0].start()]
    if not before_grid.endswith("<g>"):
        raise SystemExit("격자 그룹 시작 위치가 예상과 다릅니다. 액션 출력 형식을 확인하세요.")
    background_match = BG_RECT_RE.search(before_grid[: -len("<g>")])
    if not background_match:
        raise SystemExit("배경 사각형 위치가 예상과 다릅니다. 액션 출력 형식을 확인하세요.")
    for previous, following in zip(cells, cells[1:]):
        if previous.end() != following.start():
            raise SystemExit("칸 사이에 다른 내용이 있습니다. 액션 출력 형식을 확인하세요.")
    if not svg[cells[-1].end():].startswith("</g>") or "</svg>" not in svg:
        raise SystemExit("격자 그룹 끝 위치가 예상과 다릅니다. 액션 출력 형식을 확인하세요.")
    head = before_grid[: background_match.start()] + "<g>"
    tail = svg[svg.rindex("</svg>") + len("</svg>"):]
    return head, tail


def draw(svg: str) -> str:
    if MARKER in svg:
        # 이미 꾸민 파일을 다시 처리한 경우다. 결과가 같도록 그대로 둔다.
        return svg

    theme = detect_theme(svg)
    palette = PALETTES[theme]

    cells = list(CELL_RE.finditer(svg))
    cell_count = len(cells)
    # 칸 클래스 개수와 구조 정규식으로 찾은 칸 수가 다르면 출력 형식이 바뀐 것이다.
    if svg.count('class="cont-top-') != cell_count:
        raise SystemExit("3D 격자 칸 구조가 예상과 다릅니다. 액션 출력 형식을 확인하세요.")
    if not MIN_CELLS <= cell_count <= MAX_CELLS:
        raise SystemExit(f"3D 격자 칸이 {cell_count}개입니다. {MIN_CELLS}~{MAX_CELLS}개여야 합니다.")

    # 칸 순번이 아니라 좌표로 (주, 요일)을 구한다. 액션은 첫 날짜가 속한 주를 0주로 삼고
    # x = 기준 + (주 - 요일) * 20, 바닥 y = 기준 + (주 + 요일) * STEP_Y로 놓는다.
    # 그래서 첫 주가 7칸보다 적거나 54주가 되어도 같은 칸은 같은 (주, 요일)이 된다.
    first = cells[0]
    first_x = float(first.group(1))
    # 위치 기준은 첫 칸의 바닥(윗면 y + 옆면 높이)이다. 칸 높이가 달라도 바닥은 격자 위에 놓인다.
    first_ground = float(first.group(2)) + VSCALE * float(first.group(4))
    relative = []
    for index, cell in enumerate(cells):
        top_level, left_h, left_level, right_h, right_level = (
            int(cell.group(3)),
            cell.group(4),
            int(cell.group(5)),
            cell.group(6),
            int(cell.group(7)),
        )
        # 윗면·왼쪽·오른쪽 단계와 옆면 높이가 서로 같아야 한다.
        if not (top_level == left_level == right_level) or left_h != right_h or top_level > 4:
            raise SystemExit(f"칸 {index}의 면 정보가 서로 다릅니다. 액션 출력 형식을 확인하세요.")
        # a = 주 - 요일, b = 주 + 요일(첫 칸 기준 상대값). 둘 다 정수에 가까워야 한다.
        raw_a = (float(cell.group(1)) - first_x) / STEP_X
        raw_b = (float(cell.group(2)) + VSCALE * float(left_h) - first_ground) / STEP_Y
        a, b = round(raw_a), round(raw_b)
        if abs(raw_a - a) > GRID_TOLERANCE or abs(raw_b - b) > GRID_TOLERANCE or (a + b) % 2:
            raise SystemExit(f"칸 {index}의 위치가 격자와 맞지 않습니다. 액션 출력 형식을 확인하세요.")
        relative.append(((a + b) // 2, (b - a) // 2))
    # 첫 칸이 일요일이 아닐 수 있으므로 요일은 가장 작은 값을 0으로, 주는 가장 이른 주를 0으로 맞춘다.
    min_week = min(week for week, _ in relative)
    min_day = min(day for _, day in relative)
    positions = [(week - min_week, day - min_day) for week, day in relative]
    if len(set(positions)) != len(positions):
        raise SystemExit("같은 (주, 요일)에 칸이 두 개 이상 있습니다. 액션 출력 형식을 확인하세요.")
    if any(not 0 <= day < DAYS_PER_WEEK for _, day in positions):
        raise SystemExit("요일 범위(0~6)를 벗어난 칸이 있습니다. 액션 출력 형식을 확인하세요.")

    # 격자 그룹 밖의 요소를 지우기 전에 구조를 확인한다.
    head, tail = check_layout(svg, cells)

    # 격자 칸을 새로 그리면서 그림 전체의 경계 상자를 모은다. 가로는 칸 너비, 세로는 칸 도형으로 정한다.
    pieces = []
    min_x = min_y = float("inf")
    max_x = max_y = float("-inf")
    for cell, (week, day) in zip(cells, positions):
        x, y = cell.group(1), cell.group(2)
        top_level = int(cell.group(3))
        if top_level == 0:
            piece, top_y, bottom_y = render_park(x, y, week, day, palette)
        else:
            piece, top_y, bottom_y = render_building(x, y, top_level, float(cell.group(4)), palette)
        pieces.append(piece)
        min_x = min(min_x, float(x) - PARK_STROKE_PAD)
        max_x = max(max_x, float(x) + CELL_WIDTH + PARK_STROKE_PAD)
        min_y = min(min_y, top_y)
        max_y = max(max_y, bottom_y)

    # 배경 사각형, 레이더, 통계, 원형 그래프는 버리고 루트·style·격자 그룹만 이어 붙인다.
    result = head + "".join(pieces) + "</g></svg>" + tail

    # 경계 상자에 여백을 더해 정수로 맞춘다. 같은 입력이면 항상 같은 값이다.
    view_x = math.floor(min_x - CROP_PAD)
    view_y = math.floor(min_y - CROP_PAD)
    view_w = math.ceil(max_x + CROP_PAD) - view_x
    view_h = math.ceil(max_y + CROP_PAD) - view_y
    result, replaced = SVG_SIZE_RE.subn(
        lambda m: f'{m.group(1)} width="{view_w}" height="{view_h}" viewBox="{view_x} {view_y} {view_w} {view_h}"',
        result,
        count=1,
    )
    if replaced != 1:
        raise SystemExit("루트 svg의 크기 속성을 찾지 못했습니다. 액션 출력 형식을 확인하세요.")

    # 원래 style 블록 끝에 공원·빌딩 CSS를 덧붙이고, 바로 뒤에 반복 도형 정의를 둔다.
    style_end = result.find("</style>")
    if style_end < 0:
        raise SystemExit("style 블록을 찾지 못했습니다. 액션 출력 형식을 확인하세요.")
    insert_at = style_end + len("</style>")
    # 파일이 CRLF이면 덧붙이는 CSS도 CRLF로 맞춘다. 줄바꿈이 섞이지 않게 하기 위해서다.
    newline = "\r\n" if "\r\n" in svg else "\n"
    result = (
        result[:style_end]
        + newline
        + build_css(palette).replace("\n", newline)
        + result[style_end:insert_at]
        + build_defs(palette)
        + result[insert_at:]
    )
    verify(result, cell_count)
    return result


def verify(svg: str, cell_count: int) -> None:
    """처리 결과를 다시 파싱해 칸 수가 그대로인지, 글자·레이더 같은 남은 요소나 외부 참조가 없는지 확인한다."""
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as error:
        raise SystemExit(f"처리한 SVG를 파싱하지 못했습니다: {error}")
    forbidden = {"script", "foreignobject", "iframe", "object", "embed", "image", "text", "polygon", "line"}
    cells = 0
    for element in root.iter():
        name = element.tag.rsplit("}", 1)[-1].lower()
        if name in forbidden:
            raise SystemExit(f"허용하지 않는 SVG 요소입니다: {name}")
        for key, value in element.attrib.items():
            attr = key.rsplit("}", 1)[-1].lower()
            if attr.startswith("on"):
                raise SystemExit(f"실행 속성입니다: {key}")
            if attr in {"href", "src"} and not value.startswith("#"):
                raise SystemExit(f"외부 참조입니다: {key}={value}")
        if name == "rect" and element.get("class") == "fill-bg":
            raise SystemExit("전체 배경 사각형이 남아 있습니다.")
        if name == "rect" and (element.get("class") or "").startswith(("cont-top-", "pg")):
            cells += 1
    if cells != cell_count:
        raise SystemExit(f"처리 뒤 칸이 {cells}개입니다. 원래 {cell_count}개여야 합니다.")


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("사용법: draw_city_park.py <svg 파일>...")
    for name in sys.argv[1:]:
        path = Path(name)
        # 줄바꿈 등 원본 바이트를 바꾸지 않도록 newline=""로 읽고 쓴다.
        original = path.read_text(encoding="utf-8", newline="")
        path.write_text(draw(original), encoding="utf-8", newline="")
        print(f"도시와 공원을 그렸습니다: {path}")


if __name__ == "__main__":
    main()
