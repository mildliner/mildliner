"""활동 그래프의 3D 격자를 "떠 있는 섬 위의 도시와 계절이 흐르는 공원"으로 꾸민다.

github-profile-3d-contrib 액션의 3D 기여 그래프는 하루를 칸 하나로 그린다.
기여가 있는 칸(N=1~4)은 높이가 기여량을 나타내는 막대이고, 기여가 없는 칸(N=0)은 납작한 판이다.
이 스크립트는 생성된 SVG에서 칸만 다시 꾸민다.

- 기여가 있는 칸: 같은 파랑 단계색을 유지한 채 빌딩으로 보이게 한다.
  모든 빌딩 높이에 같은 배율(BUILDING_SCALE)을 곱하고, 옆면에 창문 줄과 옥상 상자를 그린다.
  칸의 위치, 기여 단계, 높이 순서는 바꾸지 않는다.
  기여가 가장 큰 날의 빌딩은 계단식 꼭대기와 첨탑을 얹은 랜드마크가 된다(높이·위치·색 단계는 그대로).
- 기여가 없는 칸: 빌딩이 모인 곳은 도로·광장, 나머지는 공원이다. 공원은 칸의 날짜에 맞는 계절(봄 벚꽃,
  여름 초록, 가을 단풍, 겨울 눈)로 그리고 나무·덤불·꽃·풀을 드문드문 얹는다. 고정한 산책로가 공원 칸을 지난다.
- 마지막 칸(가장 최근 날짜)은 오늘이다. 기여가 없으면 공사장, 있으면 빌딩 옥상의 파랑 깃발로 표시한다.
- 격자 전체는 흙과 바위 단면을 두른 작은 섬 위에 얹혀 공중에 뜬 모형처럼 보인다.
- 빌딩은 왼쪽 위에서 온 빛 때문에 오른쪽 아래로 그림자를 드리운다.

그리는 순서(뒤 레이어부터): 섬 받침 → 지면(모든 칸의 타일, 도로·산책로 표시) → 그림자 → 물체(빌딩·나무 등).
타일은 납작해서 지면을 먼저 다 그려도 깊이가 깨지지 않고, 그림자는 타일 위·물체 아래에 놓인다.

장식은 칸 좌표나 날짜 문자열을 hashlib로 해시해 정한다. 파이썬 내장 hash()는 실행마다 값이 달라서 쓰지 않는다.
그래서 같은 기여 데이터면 30분마다 다시 만들어도 결과가 같고, 변경이 없으면 커밋이 생략된다.

움직임은 SVG 안의 CSS keyframes만 쓴다(SMIL, script 없음). 나무 수관이 살짝 흔들리고, 다크 버전은
창문 일부가 천천히 켜졌다 꺼지며, 공사장 크레인 팔이 천천히 흔들린다. 지연 시간은 모두 양수라서
애니메이션이 시작되기 전(0초)의 정적인 모습이 기본 그림이다. prefers-reduced-motion에서는 모두 꺼진다.

그림은 도시와 섬만 남긴다. 전체 배경 사각형, 레이더 그래프, 하단 통계 글자와 아이콘, 기간 글자,
언어 원형 그래프(있으면)는 모두 지우고 배경을 투명하게 둔다. 그러면 GitHub 페이지 배경 위에
섬이 떠 있는 모습이 되어 상자에 갇혀 보이지 않는다. 그림 둘레의 빈 공간은 경계 상자를 계산해
viewBox, width, height를 다시 정하는 방식으로 잘라 낸다. 지울 요소는 구조를 확인한 뒤에만 지우며,
예상과 다른 구조면 실패한다. 칸의 날짜는 지우기 전에 기간 글자(예: 2025-11-30 / 2026-12-04)에서 읽는다.

사용법: python3 scripts/draw_city_park.py assets/activity-light.svg assets/activity-dark.svg
"""

import hashlib
import math
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, timedelta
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
# 화면에서 +주 방향(오른쪽 아래)과 +요일 방향(왼쪽 아래)의 단위 벡터 성분.
COS30 = math.sqrt(3) / 2

# 빌딩 높이 배율. 막대가 너무 납작해 빌딩처럼 안 보이므로 모든 빌딩에 같은 배율을 곱한다.
# 가장 높은 빌딩(약 49 → 약 107)이 잘리지 않도록 크롭 경계 상자가 높이를 그대로 따른다.
BUILDING_SCALE = 2.2

# 창문 줄 간격(칸 좌표 단위)과 한 줄의 창문 수. 한 면의 너비 18을 3등분한다.
WINDOW_PITCH = 6
WINDOW_COLS = 3
# 불 켜진 창문 비율.
LIT_RATE = 0.16
# 다크 버전에서 천천히 켜졌다 꺼지는 창문 비율(켜진 창문을 뺀 나머지 중)과 지연 묶음 수.
BLINK_RATE = 0.07
BLINK_GROUPS = 6

# 공원 중심부 타원. (주 중심, 요일 중심, 주 반지름, 요일 반지름)이고 격자 좌표계에 고정한다.
# 안쪽은 나무와 꽃을 더 많이 심는다.
PARK_CORE = (20.0, 3.0, 18.0, 4.5)

# 크롭 여백(px). 빌딩 꼭대기, 안테나, 나무 끝, 섬 아래 끝에서 이만큼 띄운다.
CROP_PAD = 10
# 칸 한 변이 화면에서 차지하는 너비(윗면 마름모의 너비)와 윗면 마름모 높이의 절반.
CELL_WIDTH = 36
CELL_HALF_HEIGHT = 10.39
# 타일 윗면은 같은 색 테두리(2.2px)를 두르므로 경계를 이만큼 더 넓힌다.
TILE_STROKE_PAD = 1.5
# 장식 도형이 바닥 기준점 위로 솟는 높이. build_defs의 도형 크기와 함께 고쳐야 한다.
DECO_HEIGHT = {
    "ta": 25.5, "tb": 15.5, "tc": 22, "tr": 23, "tg": 24.5, "tp": 26,  # 나무(tp는 크고 작은 두 그루)
    "bu": 6.5, "fy": 11, "az": 8.5, "hy": 9, "sf": 15, "lb": 6,  # 덤불과 키 큰 꽃
    "fb": 6, "fl": 3.5, "tu": 5, "lf": 2, "pt": 1.5,  # 꽃밭, 꽃무리, 풀, 낙엽, 꽃잎
    "lm": 14, "bn": 7,  # 가로등, 벤치
}
# 높은 빌딩 안테나가 윗면 중심에서 위로 솟는 높이(선 굵기 포함).
ANTENNA_HEIGHT = 12
# 공사장 크레인이 바닥 위로 솟는 높이(마스트 + 지브 위 삼각 지지대). 흔들림 여유를 포함한다.
CRANE_HEIGHT = 46

# 섬 받침. 흙·바위 단면 두께의 범위(px), 맨 위 잔디 테두리 두께, 흙층이 차지하는 비율 범위.
ISLAND_THICK = (22, 30)
ISLAND_RIM = (3.0, 5.4)
ISLAND_SOIL = (0.34, 0.5)

# 빌딩 그림자. 빛은 왼쪽 위에서 오므로 그림자는 +주 방향(화면 오른쪽 아래)으로 드리운다.
# 길이(px) = min(SHADOW_MAX, 빌딩 높이(px) * SHADOW_RATIO). 지면보다 조금 위(타일 윗면)에 그린다.
SHADOW_MAX = 54
SHADOW_RATIO = 0.5
SHADOW_LIFT = 2.0

# 계절. 한국 기준 월로 나눈다. 인덱스 0=봄(3~5월), 1=여름(6~8월), 2=가을(9~11월), 3=겨울(12~2월).
SEASON_BY_MONTH = {3: 0, 4: 0, 5: 0, 6: 1, 7: 1, 8: 1, 9: 2, 10: 2, 11: 2, 12: 3, 1: 3, 2: 3}
SEASON_START_MONTHS = (3, 6, 9, 12)
# 계절 경계(3·6·9·12월 1일) 앞뒤로 이웃 계절 색을 섞는 폭(일). 경계에서 확률이 0.5이고 멀어질수록 줄어든다.
BLEND_DAYS = 12
WINTER = 3

# 도로. 기여 0 칸의 상하좌우 이웃 중 빌딩이 이 수 이상이면 도로·광장이 된다.
# 한 번 더, 빌딩 이웃이 1개 이상이고 도로 이웃이 2개 이상인 칸을 도로로 이어 붙인다.
ROAD_MIN_BUILDINGS = 2
# 직선 도로 칸 중 횡단보도를 그리는 비율, 도로 칸 중 택시를 두는 비율과 택시 최대 수.
CROSSWALK_RATE = 0.22
TAXI_RATE = 0.35
MAX_TAXIS = 6

# 산책로 경로. (주, 요일) 꺾은선이고 데이터와 무관하게 격자 좌표에 고정한다.
# 꼭짓점 사이는 상하좌우 이웃 칸을 따라 계단식으로 잇고, 칸 안에서는 곡선으로 부드럽게 그린다.
# 빌딩·도로·오늘 칸을 지나는 구간은 그리지 않는다.
PATH_ROUTES = (
    # 중앙 산책로: 서쪽 끝에서 동쪽으로 굽이치며 공원 중심부를 가로지른다.
    ((0, 3), (4, 2), (8, 4), (12, 3), (15, 4), (19, 5), (24, 6), (29, 5)),
    # 남북 지선: 중앙 산책로와 만나 아래위로 갈라진다.
    ((8, 0), (9, 2), (8, 4), (9, 6)),
    # 동쪽 끝의 짧은 산책로.
    ((36, 6), (40, 5), (44, 6)),
)
# 산책로 칸 중 가로등·벤치를 두는 비율.
LAMP_RATE = 0.1
BENCH_RATE = 0.07

# 레이더·통계·원형 그래프 그룹에 들어 있을 수 있는 요소. 이 밖의 요소가 보이면 형식이 바뀐 것이다.
REMOVABLE_TAGS = {"g", "line", "text", "title", "polygon", "path", "circle", "ellipse", "rect"}
# 전체를 덮는 배경 사각형(액션이 맨 앞에 그린다). 격자 그룹 바로 앞에 있어야 한다.
BG_RECT_RE = re.compile(r'<rect x="0" y="0" width="\d+" height="\d+" class="fill-bg"></rect>$')
# 루트 svg의 크기 속성. 크롭하면서 다시 쓴다.
SVG_SIZE_RE = re.compile(r'^(<svg\b[^>]*?) width="\d+" height="\d+" viewBox="[\d. ]+"')
# 기간 글자(예: 2025-11-30 / 2026-12-04). 칸의 날짜를 정하려고 지우기 전에 읽는다.
PERIOD_RE = re.compile(r"<text\b[^>]*>(\d{4}-\d{2}-\d{2}) / (\d{4}-\d{2}-\d{2})</text>")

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

# 빌딩 안 도형에 쓰는 변환. 액션이 그린 면과 같은 변환이라야 입체감이 맞는다.
TOP_T = "skewY(-30) skewX(40.89) scale(1 1.15)"
LEFT_T = "skewY(30) scale(1 1.15)"
RIGHT_T = "translate(18 10.39) skewY(-30) scale(1 1.15)"

# 지면 타일 종류. 이름 → (CSS 글자, 두께). 윗면 클래스는 g+글자, 왼쪽·오른쪽 옆면은 글자+l / 글자+r이다.
# 잔디 타일은 계절마다 g{계절}{명암}, l{계절}, r{계절} 클래스를 쓴다.
TILE_KINDS = {"road": ("a", 1.0), "plaza": ("p", 1.4), "dirt": ("d", 2.0), "pave": ("b", 0.8)}
GRASS_THICK = 2.6
# 검증에서 타일 윗면을 알아보는 클래스(잔디 g00~g32, 도로 ga, 광장 gp, 공사장 흙 gd, 빌딩 바닥 포장 gb).
TILE_TOP_RE = re.compile(r"^g(\d\d|[apdb])$")

# 장식 도형 이름은 앞 두 글자로 종류를 나눈다. 큰 나무(수관이 흔들리고 뒤 칸을 가린다)와 덤불·키 큰 꽃.
TALL_DECO = ("ta", "tb", "tc", "tr", "tg", "tp")
BUSHY_DECO = ("bu", "fy", "az", "hy", "sf", "lb")

# 계절별 공원 장식 표. 공원 칸마다 해시 난수 r이 속한 구간의 장식 하나를 고른다.
# 각 항목은 (구간 폭, 후보 도형 이름 목록, 공원 중심부에서 폭을 키울지)다. 폭의 합이 그 계절의 장식 비율이다.
# 봄: 벚꽃나무, 개나리·진달래 덤불, 튤립·들꽃 꽃밭, 떨어진 꽃잎이 중심이라 알록달록하다(약 60%).
# 여름: 진초록 활엽수·두 그루 숲·침엽수·덤불 위주이고 수국·해바라기는 소량이다(약 83%).
# 가을: 단풍·은행나무와 두 그루 숲, 낙엽 쌓인 덤불이 많고 모든 칸 바닥에 낙엽이 깔려 울긋불긋하다(약 80%).
# 겨울: 예전처럼 차분하게 나무·덤불·눈 둔덕만 둔다(표 합계 약 28%, 중심부 1.5배 가중).
DECO_TABLE = (
    (
        (0.13, ("tr",), True),
        (0.04, ("ta",), True),
        (0.03, ("tb",), True),
        (0.02, ("tc",), True),
        (0.08, ("fy",), False),
        (0.07, ("az",), False),
        (0.13, ("fb", "fb", "fl0", "fl1", "fl2", "fl3", "fl4", "fl5"), True),
        (0.05, ("pt",), False),
        (0.05, ("tu",), False),
    ),
    (
        (0.22, ("tp",), False),
        (0.28, ("ta",), False),
        (0.08, ("tb",), False),
        (0.08, ("tc",), False),
        (0.10, ("bu",), False),
        (0.04, ("hy",), False),
        (0.02, ("sf",), False),
        (0.01, ("fl0", "fl1", "fl2", "fl4"), False),
    ),
    (
        (0.18, ("tp",), False),
        (0.24, ("ta",), False),
        (0.22, ("tg",), False),
        (0.04, ("tb",), False),
        (0.02, ("tc",), False),
        (0.07, ("lb",), False),
        (0.03, ("lf",), False),
    ),
    (
        (0.12, ("ta", "tb", "tc", "tc"), True),
        (0.07, ("bu",), True),
        (0.09, ("tu",), True),
    ),
)
# 공원 중심부에서 폭을 키우는 배율(계절별). 여름·가을은 표 자체가 약 80%라 중심부 가중을 두지 않는다.
CORE_BOOST = (1.3, 1.0, 1.0, 1.5)
# 산책로 앞이나 빌딩 앞에서 큰 나무(봄·겨울은 덤불까지) 대신 두는 낮은 장식(계절별).
FLAT_ALT = (("fb",), ("bu", "bu", "tu"), ("lb", "lb", "lf"), ("tu",))
# 빌딩 앞 칸 규칙. 봄·겨울은 빌딩 앞 이웃 세 칸에서 큰 나무와 덤불을 모두 낮은 장식으로 바꾼다.
# 여름·가을은 숲이 빽빽해야 하므로 빌딩 정면을 실제로 가리는 화면 아래 왼쪽·오른쪽 이웃 두 칸에서
# 큰 나무만 낮은 장식으로 바꾸고 덤불은 그대로 둔다.
FRONT_ONLY_SEASONS = (1, 2)
# 변형 색 묶음을 팔레트의 어느 목록에서 고르는지, 팔레트와 무관하게 정한 변형 수.
VARIANT_KEYS = {"ta": "canopy", "tb": "canopy", "tp": "canopy", "tr": "cherry", "tg": "ginkgo", "bu": "bush", "hy": "hydrangea"}
FIXED_VARIANTS = {"fb": 3, "pt": 2, "lf": 3, "gl": 3}

# 테마별 팔레트. 빌딩 면은 액션의 파랑 단계색(cont-*-N)을 그대로 쓰고, 나머지 색만 따로 둔다.
# seasons: 봄·여름·가을·겨울 순서. 각 계절의 잔디(3명암), 옆면(왼쪽·오른쪽), 수관(밑색·중간색·밝은색 묶음 목록),
# 침엽수 2색, 덤불 2색, 풀 색, 낙엽 색을 둔다. 겨울은 수관 대신 눈 색(snow)을 쓴다.
PALETTES = {
    "light": {
        "seasons": (
            {  # 봄: 맑은 연두 잔디, 벚꽃나무, 개나리·진달래 덤불, 튤립·들꽃 꽃밭
                "grass": ("#c9ee9c", "#bfe890", "#d4f2ab"),
                "side": ("#a6d27a", "#90bd66"),
                "canopy": (
                    ("#f4a3c0", "#f9c3d6", "#fde5ee"),
                    ("#ee94b6", "#f6b3cb", "#fbd5e2"),
                    ("#7fcb5c", "#9ade72", "#b8ec8f"),
                ),
                # 벚꽃나무: (밑색, 중간색, 밝은색, 땅에 떨어진 꽃잎색)
                "cherry": (
                    ("#f08fb2", "#f7b3cb", "#fddbe7", "#ffc9dc"),
                    ("#e9799f", "#f3a2bf", "#fbcddc", "#ffffff"),
                    ("#f4b0c8", "#fad0de", "#fff0f5", "#ffdfe9"),
                ),
                "conifer": ("#3f8f55", "#5aaa6e"),
                "bush": (("#84cc5e", "#a2de7c"),),
                "tuft": "#78c050",
                # 개나리: (가지색, 덤불 바탕, 꽃색). 진달래·철쭉: (잎색, 덤불 바탕, 밝은 꽃, 꽃 점)
                "forsythia": ("#8a6a2a", "#f2c200", "#ffe14a"),
                "azalea": ("#4d9a4a", "#d6338a", "#ef6aaa", "#ffc2dc"),
                # 꽃밭 튤립 색 다섯 가지.
                "tulips": ("#e8453c", "#f6c93a", "#8e5bc8", "#ffffff", "#f08fb0"),
            },
            {  # 여름: 채도 높은 생생한 초록, 풍성한 진초록 활엽수, 수국과 해바라기 소량
                "grass": ("#6cc04c", "#5cb344", "#7ccf58"),
                "side": ("#48a03a", "#3b8a31"),
                "canopy": (
                    ("#2b7e3c", "#3f9a4a", "#6cc266"),
                    ("#2f8a3a", "#47a84d", "#79cf6c"),
                    ("#24703a", "#38904a", "#5bb860"),
                    ("#3f9a30", "#62bb44", "#9ae26a"),
                ),
                "conifer": ("#2a7048", "#3d8c5c"),
                "bush": (("#3f9d45", "#5bba58"), ("#4aa84a", "#6ccc5f")),
                "tuft": "#3c9a3a",
                "hydrangea": (("#6e8ff0", "#97b0f6", "#c4d2fb"), ("#9b78dc", "#b99be8", "#d7c6f3")),
                # 해바라기: (꽃잎, 꽃 가운데, 줄기)
                "sunflower": ("#f6c515", "#8a5a1c", "#4f9a3c"),
            },
            {  # 가을: 황록~황갈색 잔디, 단풍나무와 은행나무, 낙엽 쌓인 덤불
                "grass": ("#d0d272", "#c5cc64", "#d8ca6a"),
                "side": ("#aaa850", "#939040"),
                "canopy": (
                    ("#d94a2a", "#ee6a38", "#f8975a"),
                    ("#bf2f26", "#d94a32", "#ee7552"),
                    ("#e87a1e", "#f6a02e", "#fbc65c"),
                    ("#a8221f", "#c93a2c", "#e5624a"),
                    ("#f0561e", "#fa7a30", "#ffa662"),
                ),
                "ginkgo": (
                    ("#f2c014", "#ffd93a", "#fff08a"),
                    ("#e8b30c", "#fbd02a", "#ffe978"),
                    ("#e6a800", "#f5c21c", "#ffe066"),
                ),
                "conifer": ("#4f8050", "#65966a"),
                "bush": (("#c9702a", "#e08c3a"),),
                "tuft": "#b9ad58",
                # 낙엽 쌓인 덤불: (바탕 갈색, 주황, 빨강). 낙엽 점: (빨강, 노랑, 주황)
                "leafpile": ("#a8602c", "#d98332", "#c9452a"),
                "litter": ("#d9402a", "#f6c21a", "#ee8326", "#b5301f"),
            },
            {  # 겨울: 눈 덮인 잔디(흰색에 아주 옅은 하늘빛), 잎 없는 나무, 눈 얹힌 침엽수
                "grass": ("#edf3fa", "#e3ecf6", "#f2f7fc"),
                "side": ("#c9d8e8", "#b4c6da"),
                "canopy": (),
                "conifer": ("#3f7556", "#4f8a68"),
                "bush": (("#dfe9f4", "#fbfdff"),),
                "tuft": "#f8fbff",
                "snow": ("#f7fafd", "#dfe9f4"),
            },
        ),
        # 꽃무리 여섯 색: 분홍, 노랑, 흰색, 산호, 보라, 빨강.
        "flowers": ("#f08fb0", "#f6d55c", "#ffffff", "#f2886b", "#a97be0", "#e8453c"),
        "trunk": "#8a6a4a",
        "tree_shadow": ("#1f3b2a", 0.14),
        "bld_shadow": ("#1c2b3c", 0.26),
        "window": ("#1b3a5c", 0.36),
        "lit": ("#fff2bd", 1),
        "roof": ("#183b63", 0.2),
        "antenna": "#4a5a70",
        "roof_snow": ("#f4f8fc", 0.92),
        "blink": False,
        # 지면 타일: (윗면, 왼쪽 옆면, 오른쪽 옆면)
        "tiles": {
            "road": ("#b4bcc6", "#9aa3ad", "#858e98"),
            "plaza": ("#e1e5ea", "#c9cfd6", "#b3bac2"),
            "dirt": ("#cfae82", "#ae8a5c", "#94724a"),
            "pave": ("#dfe3e8", "#c8ced5", "#b2b9c1"),
        },
        "lane": "#f7f9fb",
        "zebra": "#ffffff",
        "path": ("#d9c9a3", "#f1e7cc"),
        "taxi": ("#f6cd43", "#e0b021", "#c3950f", "#fbe9a3", "#3b4350", "#2d343f"),
        "crane": ("#f2c230", "#3c424b"),
        "fence": ("#c5ccd5", "#8d97a3"),
        "lamp": ("#6b7684", "#ffe9a8", 0.0),
        "bench": ("#a98259", "#8a6743", "#6f5233"),
        "island": {
            "top": "#a9d68c",
            "soil": ("#b58c64", "#99714b"),
            "rock": ("#aaa49c", "#8b857d"),
            "strata": ("#7a6f64", 0.45),
        },
    },
    "dark": {
        "seasons": (
            {  # 봄(밤)
                "grass": ("#2b5232", "#2f5a37", "#264a2d"),
                "side": ("#1f3b25", "#18301e"),
                "canopy": (
                    ("#8a4f6a", "#a8688a", "#c488a6"),
                    ("#7e4662", "#9a5f7e", "#b87d9a"),
                    ("#3e7a4a", "#4f9159", "#63a86c"),
                ),
                "cherry": (
                    ("#9c5676", "#bf7a9b", "#dca3bb", "#e8b4c8"),
                    ("#8e4a6c", "#b36f92", "#d49ab3", "#f0d0dc"),
                    ("#a86484", "#c98aa5", "#e3b3c6", "#e6c4d2"),
                ),
                "conifer": ("#245238", "#2e6445"),
                "bush": (("#3c7a4a", "#4e9159"),),
                "tuft": "#3f7c4c",
                "forsythia": ("#6a5420", "#b89410", "#d9b82e"),
                "azalea": ("#2c6a3a", "#a2306c", "#c24f8a", "#e08ab4"),
                "tulips": ("#c04a44", "#c9a43a", "#8a64b8", "#d9dfe6", "#c97595"),
            },
            {  # 여름(밤)
                "grass": ("#1f4d2b", "#235632", "#1b4326"),
                "side": ("#173b21", "#122f1a"),
                "canopy": (
                    ("#1e5a2e", "#2c7040", "#46925a"),
                    ("#216434", "#317a45", "#4f9d62"),
                    ("#194f29", "#276a3a", "#3f8a52"),
                    ("#2a6a2a", "#3c8238", "#5aa64e"),
                ),
                "conifer": ("#1f5a3a", "#2b7048"),
                "bush": (("#2a7a38", "#3e9449"), ("#307f3c", "#47a050")),
                "tuft": "#2f7a3c",
                "hydrangea": (("#5068b8", "#6e86d0", "#8fa4e0"), ("#6e55a8", "#8a72c0", "#a891d4")),
                "sunflower": ("#d6a812", "#5a3a14", "#3c7a30"),
            },
            {  # 가을(밤)
                "grass": ("#4b5a2c", "#56562e", "#4f4d28"),
                "side": ("#35381d", "#2a2c16"),
                "canopy": (
                    ("#9a3a22", "#b8502c", "#d27a4a"),
                    ("#85302a", "#a3453a", "#c06a58"),
                    ("#b86a1c", "#d08a28", "#e2aa52"),
                    ("#74241f", "#923630", "#b05a4a"),
                    ("#b4481a", "#d0642a", "#e6905a"),
                ),
                "ginkgo": (
                    ("#b89412", "#d9b420", "#ecd470"),
                    ("#a88410", "#c9a31c", "#e0c460"),
                    ("#a67a08", "#c49a18", "#dcbc58"),
                ),
                "conifer": ("#2f5a40", "#3b6c4d"),
                "bush": (("#7a5a2a", "#8c6a34"),),
                "tuft": "#6e6a32",
                "leafpile": ("#6b4020", "#a5622a", "#8a3a22"),
                "litter": ("#a8402e", "#c9a020", "#b8682a", "#8a3022"),
            },
            {  # 겨울(밤): 눈이 푸르스름한 회색으로 보인다
                "grass": ("#46546a", "#4c5b72", "#415065"),
                "side": ("#364257", "#2c364a"),
                "canopy": (),
                "conifer": ("#244a38", "#2e5c46"),
                "bush": (("#5f6e87", "#7c8ca6"),),
                "tuft": "#7c8ca6",
                "snow": ("#9fb0c8", "#6f7f98"),
            },
        ),
        "flowers": ("#c97595", "#d3b55a", "#d9dfe6", "#cc7a62", "#9a7ac8", "#c4524a"),
        "trunk": "#5e4a38",
        "tree_shadow": ("#000000", 0.3),
        "bld_shadow": ("#000000", 0.5),
        "window": ("#0a1624", 0.5),
        "lit": ("#f3d675", 0.88),
        "roof": ("#06101c", 0.28),
        "antenna": "#8b949e",
        "roof_snow": ("#8fa3bd", 0.8),
        "blink": True,
        "tiles": {
            "road": ("#262c35", "#1c2129", "#151a21"),
            "plaza": ("#323a46", "#262d37", "#1d232c"),
            "dirt": ("#5a4632", "#46372a", "#382b20"),
            "pave": ("#232a35", "#1a2029", "#141921"),
        },
        "lane": "#6a7380",
        "zebra": "#8a94a3",
        "path": ("#3a3426", "#5d533d"),
        "taxi": ("#d9ac2c", "#b98a17", "#997110", "#e6cf80", "#1a1f27", "#12161c"),
        "crane": ("#c9a02a", "#4a525e"),
        "fence": ("#59626f", "#3f4753"),
        "lamp": ("#6b7684", "#f3d675", 0.28),
        "bench": ("#7a5c3e", "#614730", "#4c3724"),
        "island": {
            "top": "#1d3b2b",
            "soil": ("#4d3b2c", "#3b2d21"),
            "rock": ("#454851", "#363840"),
            "strata": ("#23252b", 0.5),
        },
    },
}

# 라이트·다크 팔레트는 계절마다 같은 종류와 같은 수의 변형을 가져야 두 테마의 장식 배치가 같다.
for _key in set(VARIANT_KEYS.values()):
    assert [len(x.get(_key, ())) for x in PALETTES["light"]["seasons"]] == [
        len(x.get(_key, ())) for x in PALETTES["dark"]["seasons"]
    ], _key
for _season in range(4):
    assert set(PALETTES["light"]["seasons"][_season]) == set(PALETTES["dark"]["seasons"][_season]), _season

# 산책로 등에서 쓰는 화면 방향 벡터. 이웃 칸 중심까지의 화면 이동량이다.
NEIGHBOR_STEPS = {
    (1, 0): (STEP_X, STEP_Y),
    (-1, 0): (-STEP_X, -STEP_Y),
    (0, 1): (-STEP_X, STEP_Y),
    (0, -1): (STEP_X, -STEP_Y),
}


def num(value: float) -> str:
    """SVG 숫자를 소수 둘째 자리까지 쓰고 끝의 0을 지운다."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def n1(value: float) -> str:
    """꾸밈 도형의 좌표는 소수 첫째 자리면 충분하다. 파일 크기를 줄이려고 짧게 쓴다."""
    text = f"{value:.1f}".rstrip("0").rstrip(".")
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


# ---------------------------------------------------------------------------
# 날짜와 계절
# ---------------------------------------------------------------------------


def parse_period(svg: str) -> tuple[date, date]:
    """기간 글자(시작 / 끝)를 읽는다. 글자를 지우기 전에 불러야 하며, 형식이 다르면 실패한다."""
    found = PERIOD_RE.findall(svg)
    if len(found) != 1:
        raise SystemExit(f"기간 글자를 정확히 하나 찾아야 하는데 {len(found)}개입니다. 액션 출력 형식을 확인하세요.")
    try:
        start, end = date.fromisoformat(found[0][0]), date.fromisoformat(found[0][1])
    except ValueError:
        raise SystemExit("기간 글자의 날짜 형식이 예상과 다릅니다. 액션 출력 형식을 확인하세요.")
    if end < start:
        raise SystemExit("기간 글자의 끝 날짜가 시작 날짜보다 빠릅니다. 액션 출력 형식을 확인하세요.")
    return start, end


def season_of(day: date) -> int:
    """날짜의 계절(0 봄, 1 여름, 2 가을, 3 겨울). 계절 경계 앞뒤 BLEND_DAYS일은 날짜 해시로 이웃 계절을 섞는다.

    경계에서 이웃 계절이 될 확률이 0.5이고 멀어질수록 0으로 줄어, 계절 띠가 자연스럽게 이어진다.
    해시는 날짜 문자열만 쓰므로 같은 날짜면 칸 위치와 상관없이 같은 계절이 나온다.
    """
    base = SEASON_BY_MONTH[day.month]
    for month in SEASON_START_MONTHS:
        gap = (day - date(day.year, month, 1)).days
        if abs(gap) <= BLEND_DAYS:
            chance = 0.5 * (1 - abs(gap) / BLEND_DAYS)
            if rnd(day.isoformat(), "", "season") < chance:
                # 경계 전이면 다음 계절, 경계 뒤면 지난 계절의 색이 섞인다.
                return (base + 1) % 4 if gap < 0 else (base - 1) % 4
    return base


# ---------------------------------------------------------------------------
# 격자와 칸 정보
# ---------------------------------------------------------------------------


@dataclass
class Cell:
    """격자 칸 하나. x, y는 액션이 쓴 translate 문자열이고, 장식 해시의 입력이기도 하다."""

    x: str
    y: str
    level: int  # 기여 단계 0~4
    height: float  # 액션이 준 옆면 높이(배율 곱하기 전)
    week: int
    day: int
    day_date: date
    season: int
    gx: float  # 지면에서 본 칸 가운데 x
    gy: float  # 지면에서 본 칸 가운데 y(옆면 아래 끝)
    kind: str = "park"  # building, today, road, park, path

    @property
    def pos(self) -> tuple[int, int]:
        return self.week, self.day


class Bounds:
    """그림 전체의 경계 상자. 그린 도형의 끝점을 모아 크롭에 쓴다."""

    def __init__(self) -> None:
        self.min_x = self.min_y = float("inf")
        self.max_x = self.max_y = float("-inf")

    def add(self, x: float, y: float) -> None:
        self.min_x, self.max_x = min(self.min_x, x), max(self.max_x, x)
        self.min_y, self.max_y = min(self.min_y, y), max(self.max_y, y)


def lat_point(origin: tuple[float, float], week: float, day: float) -> tuple[float, float]:
    """격자 좌표(주, 요일; 소수 가능)를 지면 위 화면 좌표로 바꾼다. origin은 (0주, 0요일) 칸 가운데다."""
    return origin[0] + (week - day) * STEP_X, origin[1] + (week + day) * STEP_Y


def locate_cells(matches: list) -> tuple[list[tuple[int, int]], tuple[float, float]]:
    """칸 순번이 아니라 좌표로 (주, 요일)과 (0주, 0요일) 칸 가운데를 구한다.

    액션은 첫 날짜가 속한 주를 0주로 삼고 x = 기준 + (주 - 요일) * 20, 바닥 y = 기준 + (주 + 요일) * STEP_Y로 놓는다.
    그래서 첫 주가 7칸보다 적거나 54주가 되어도 같은 칸은 같은 (주, 요일)이 된다.
    """
    first = matches[0]
    first_x = float(first.group(1))
    # 위치 기준은 첫 칸의 바닥(윗면 y + 옆면 높이)이다. 칸 높이가 달라도 바닥은 격자 위에 놓인다.
    first_ground = float(first.group(2)) + VSCALE * float(first.group(4))
    relative = []
    for index, cell in enumerate(matches):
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
    week0, day0 = positions[0]
    origin = (
        float(first.group(1)) + 18 - (week0 - day0) * STEP_X,
        first_ground - (week0 + day0) * STEP_Y,
    )
    return positions, origin


def week0_sunday(start: date) -> date:
    """시작 날짜가 속한 주의 일요일. 0주 0요일 칸의 날짜다."""
    return start - timedelta(days=(start.weekday() + 1) % 7)


def build_cells(matches: list, positions: list, start: date, end: date) -> list[Cell]:
    """칸마다 날짜와 계절을 붙인다. 칸 날짜 = 0주 일요일 + 7 * 주 + 요일이다."""
    sunday = week0_sunday(start)
    cells = []
    for match, (week, day) in zip(matches, positions):
        day_date = sunday + timedelta(days=DAYS_PER_WEEK * week + day)
        height = float(match.group(4))
        x, y = match.group(1), match.group(2)
        cells.append(
            Cell(
                x=x,
                y=y,
                level=int(match.group(3)),
                height=height,
                week=week,
                day=day,
                day_date=day_date,
                season=season_of(day_date),
                gx=float(x) + 18,
                gy=float(y) + VSCALE * height,
            )
        )
    # 날짜는 칸 순서대로 늘어나야 하고, 마지막 칸이 기간 글자의 끝 날짜여야 한다. 아니면 요일 기준이 다른 것이다.
    if any(a.day_date >= b.day_date for a, b in zip(cells, cells[1:])):
        raise SystemExit("칸 날짜가 순서대로 늘어나지 않습니다. 액션 출력 형식을 확인하세요.")
    if cells[-1].day_date != end:
        raise SystemExit(
            f"마지막 칸 날짜({cells[-1].day_date})가 기간 글자의 끝 날짜({end})와 다릅니다. 액션 출력 형식을 확인하세요."
        )
    return cells


def count_neighbors(pos: tuple[int, int], members) -> int:
    """상하좌우 이웃 중 members에 속한 칸 수."""
    return sum((pos[0] + dw, pos[1] + dd) in members for dw, dd in NEIGHBOR_STEPS)


def route_cells(waypoints) -> list[tuple[int, int]]:
    """꼭짓점을 상하좌우 이웃 칸으로 이은 계단식 칸 목록. 두 꼭짓점 사이는 주·요일 이동을 고르게 섞는다."""
    cells = [waypoints[0]]
    for (w0, d0), (w1, d1) in zip(waypoints, waypoints[1:]):
        dw, dd = w1 - w0, d1 - d0
        steps_w, steps_d = abs(dw), abs(dd)
        done_w = done_d = 0
        week, day = w0, d0
        while done_w < steps_w or done_d < steps_d:
            # 진행률이 더 낮은 축으로 한 칸 간다.
            if done_d >= steps_d or (done_w < steps_w and done_w * steps_d <= done_d * steps_w):
                week += 1 if dw > 0 else -1
                done_w += 1
            else:
                day += 1 if dd > 0 else -1
                done_d += 1
            cells.append((week, day))
    return cells


def classify(cells: list[Cell]) -> tuple[dict, dict]:
    """칸 종류를 정한다. 우선순위는 빌딩 > 오늘 > 도로 > 산책로 > 공원이다.

    돌려주는 값은 ((주, 요일) → 칸) 표와, 산책로가 지나는 칸의 집합 표다.
    """
    by_pos = {cell.pos: cell for cell in cells}
    today = cells[-1]
    buildings = {pos for pos, cell in by_pos.items() if cell.level > 0}
    for pos in buildings:
        by_pos[pos].kind = "building"
    today.kind = "today" if today.level == 0 else "building"

    free = [pos for pos, cell in by_pos.items() if cell.level == 0 and cell is not today]
    roads = {pos for pos in free if count_neighbors(pos, buildings) >= ROAD_MIN_BUILDINGS}
    # 빌딩 옆에서 도로 둘을 잇는 칸을 도로로 더해 끊어진 도로를 이어 붙인다.
    roads |= {
        pos
        for pos in free
        if pos not in roads and count_neighbors(pos, buildings) >= 1 and count_neighbors(pos, roads) >= 2
    }
    for pos in roads:
        by_pos[pos].kind = "road"
    return by_pos, {"roads": roads}


def build_path_runs(by_pos: dict) -> list[dict]:
    """산책로 경로 중 그릴 수 있는 연속 구간을 모은다. 빌딩·도로·오늘·빈 칸에서는 구간이 끊긴다.

    구간마다 칸 목록(cells)과, 시작·끝이 끊긴 곳이면 이어지던 이웃 방향(start_dir, end_dir)을 돌려준다.
    경로가 실제로 시작·끝나는 곳은 None이다.
    """
    runs = []
    for waypoints in PATH_ROUTES:
        route = route_cells(waypoints)
        current = None
        for index, pos in enumerate(route):
            cell = by_pos.get(pos)
            if cell is not None and cell.kind == "park":
                if current is None:
                    previous = route[index - 1] if index else None
                    current = {
                        "cells": [],
                        "start_dir": None if previous is None else (previous[0] - pos[0], previous[1] - pos[1]),
                    }
                current["cells"].append(cell)
            elif current is not None:
                current["end_dir"] = (pos[0] - current["cells"][-1].week, pos[1] - current["cells"][-1].day)
                runs.append(current)
                current = None
        if current is not None:
            current["end_dir"] = None
            runs.append(current)
    # 한 칸짜리 구간은 양쪽이 모두 끊겨 있을 때만 그린다(경로 중간의 짧은 토막).
    kept = [
        run
        for run in runs
        if len(run["cells"]) >= 2 or (run["start_dir"] is not None and run["end_dir"] is not None)
    ]
    for run in kept:
        for cell in run["cells"]:
            cell.kind = "path"
    return kept


# ---------------------------------------------------------------------------
# CSS와 반복 도형 정의
# ---------------------------------------------------------------------------


def build_css(p: dict) -> str:
    """꾸밈에 쓰는 CSS. 원래 style 블록 끝에 덧붙인다. 애니메이션은 keyframes만 쓴다."""
    rules = []
    for s, season in enumerate(p["seasons"]):
        for k, color in enumerate(season["grass"]):
            # 윗면에 같은 색 테두리를 둘러 칸 사이 틈을 메우면 잔디밭이 한 덩어리로 보인다.
            rules.append(f".g{s}{k} {{ fill: {color}; stroke: {color}; stroke-width: 2.2px; }}")
        rules.append(f".l{s} {{ fill: {season['side'][0]}; }}")
        rules.append(f".r{s} {{ fill: {season['side'][1]}; }}")
    for name, (letter, _) in TILE_KINDS.items():
        top, left, right = p["tiles"][name]
        rules.append(f".g{letter} {{ fill: {top}; stroke: {top}; stroke-width: 2.2px; }}")
        rules.append(f".{letter}l {{ fill: {left}; }}")
        rules.append(f".{letter}r {{ fill: {right}; }}")
    rules.append(f".sh {{ fill: {p['tree_shadow'][0]}; fill-opacity: {p['tree_shadow'][1]}; }}")
    rules.append(f".bs {{ fill: {p['bld_shadow'][0]}; }}")
    rules.append(f".lt {{ fill: {p['lit'][0]}; fill-opacity: {p['lit'][1]}; }}")
    rules.append(f".rf {{ fill: {p['roof'][0]}; fill-opacity: {p['roof'][1]}; }}")
    rules.append(f".sn {{ fill: {p['roof_snow'][0]}; fill-opacity: {p['roof_snow'][1]}; }}")
    rules.append(f".an {{ fill: none; stroke: {p['antenna']}; stroke-width: 1.2px; }}")
    # 산책로: 바깥 테두리와 안쪽 길 두 겹.
    edge, inner = p["path"]
    rules.append(f".pe {{ fill: none; stroke: {edge}; stroke-width: 5.8px; stroke-linecap: round; }}")
    rules.append(f".pf {{ fill: none; stroke: {inner}; stroke-width: 4px; stroke-linecap: round; }}")
    # 도로 차선과 횡단보도.
    rules.append(f".rm {{ fill: none; stroke: {p['lane']}; stroke-width: 1px; stroke-dasharray: 2.6 2.6; }}")
    rules.append(f".rz {{ fill: none; stroke: {p['zebra']}; stroke-width: 1.5px; }}")
    # 택시: 몸통(윗면·왼쪽·오른쪽)과 운전석(윗면·왼쪽·오른쪽).
    for name, color in zip(("ty0", "ty1", "ty2", "ty3", "ty4", "ty5"), p["taxi"]):
        rules.append(f".{name} {{ fill: {color}; }}")
    # 공사장: 크레인 노랑·어두운 부품, 펜스.
    rules.append(f".cy {{ fill: none; stroke: {p['crane'][0]}; stroke-width: 1.1px; stroke-linejoin: round; }}")
    rules.append(f".cf {{ fill: {p['crane'][0]}; }}")
    rules.append(f".cd {{ fill: {p['crane'][1]}; stroke: none; }}")
    rules.append(f".cs {{ fill: none; stroke: {p['crane'][1]}; stroke-width: 0.7px; }}")
    rules.append(f".cb0 {{ fill: {p['fence'][0]}; }}")
    rules.append(f".cb1 {{ fill: {p['fence'][1]}; }}")
    rules.append(f".cb2 {{ fill: {p['crane'][1]}; fill-opacity: 0.55; }}")
    rules.append(f".fr {{ fill: none; stroke: {p['fence'][0]}; stroke-width: 1px; }}")
    rules.append(f".fp {{ fill: none; stroke: {p['fence'][1]}; stroke-width: 1px; }}")
    rules.append(f".ft {{ fill: none; stroke: {p['crane'][0]}; stroke-width: 1.1px; stroke-dasharray: 3 2; }}")
    # 섬 받침: 흙, 바위, 결, 윗면.
    island = p["island"]
    rules.append(f".it {{ fill: {island['top']}; }}")
    rules.append(f".sl {{ fill: {island['soil'][0]}; }}")
    rules.append(f".sr {{ fill: {island['soil'][1]}; }}")
    rules.append(f".kl {{ fill: {island['rock'][0]}; }}")
    rules.append(f".kr {{ fill: {island['rock'][1]}; }}")
    rules.append(
        f".st {{ fill: none; stroke: {island['strata'][0]}; stroke-opacity: {island['strata'][1]}; "
        "stroke-width: 1px; stroke-linecap: round; }"
    )
    # 움직임. 모든 지연은 양수라서 시작 전(0초)에는 정적인 기본 모습이 보인다.
    rules.append("@keyframes sway { 0%, 100% { transform: rotate(0deg); } 30% { transform: rotate(1.5deg); } 70% { transform: rotate(-1.5deg); } }")
    rules.append(".sw { animation: sway 7s ease-in-out infinite; }")
    rules.append("@keyframes glow { 0%, 100% { opacity: 0; } 50% { opacity: 1; } }")
    rules.append(f".bw {{ fill: {p['lit'][0]}; opacity: 0; animation: glow 9s ease-in-out infinite; }}")
    for group in range(BLINK_GROUPS):
        rules.append(f".bw{group} {{ animation-delay: {num(1.5 * (group + 1))}s; }}")
    rules.append("@keyframes swing { 0%, 100% { transform: rotate(0deg); } 50% { transform: rotate(-7deg); } }")
    rules.append(".cr { animation: swing 16s ease-in-out 2s infinite; }")
    rules.append("@media (prefers-reduced-motion: reduce) { .sw, .bw, .cr { animation: none; } }")
    return "\n".join(rules)


def prism_paths(cx: float, cy: float, a: float, b: float, h: float) -> tuple[str, str, str]:
    """화면에서 바닥 중심이 (cx, cy)인 직육면체의 윗면·왼쪽 면·오른쪽 면 path d를 돌려준다.

    a는 +주 방향 반 길이, b는 +요일 방향 반 길이(px), h는 높이(px)다. 칸 한 변(18)의 반은 a=b=10.39다.
    """

    def point(sa: int, sb: int, up: float = 0.0) -> str:
        return f"{n1(cx + (sa * a - sb * b) * COS30)} {n1(cy + (sa * a + sb * b) * 0.5 - up)}"

    top = f"M{point(-1, -1, h)}L{point(1, -1, h)}L{point(1, 1, h)}L{point(-1, 1, h)}z"
    left = f"M{point(-1, 1)}L{point(1, 1)}L{point(1, 1, h)}L{point(-1, 1, h)}z"
    right = f"M{point(1, 1)}L{point(1, -1)}L{point(1, -1, h)}L{point(1, 1, h)}z"
    return top, left, right


def prism(cx: float, cy: float, a: float, b: float, h: float, classes: tuple[str, str, str]) -> str:
    """prism_paths의 세 면을 지정한 클래스(윗면, 왼쪽, 오른쪽)로 그린다. 왼쪽·오른쪽을 먼저 그려 윗면이 위에 온다."""
    top, left, right = prism_paths(cx, cy, a, b, h)
    return (
        f'<path class="{classes[1]}" d="{left}"/>'
        f'<path class="{classes[2]}" d="{right}"/>'
        f'<path class="{classes[0]}" d="{top}"/>'
    )


def hex_mix(color: str, other: str, ratio: float) -> str:
    """두 #rrggbb 색을 ratio(0~1)만큼 섞는다. 수관의 어두운 안쪽과 반짝이는 하이라이트 색을 만들 때 쓴다."""
    a = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * ratio):02x}" for x, y in zip(a, b))


# 나무 밑 땅에 흩어진 낙엽·꽃잎 자리(바닥 중심 기준)와 꽃밭 튤립 자리.
LEAF_SPOTS = ((-6.5, 1.6), (5.8, 0.9), (-3.0, 2.6), (3.4, 2.3), (8.0, 2.4), (-8.5, 0.6), (0.4, 1.6), (-1.5, 3.0), (7.2, -0.6))
TULIP_SPOTS = ((-6, 0.4), (-3.2, -1.0), (-0.2, 0.8), (2.8, -0.6), (5.8, 0.6), (-1.6, -2.2), (3.8, -2.4))


def scatter(colors, count: int = 6, rx: float = 1.5, ry: float = 0.75, offset: int = 0) -> str:
    """땅에 떨어진 낙엽·꽃잎 점. 색은 colors를 돌려 쓰고 offset으로 변형마다 순서를 바꾼다."""
    out = []
    for i, (x, y) in enumerate(LEAF_SPOTS[:count]):
        out.append(
            f'<ellipse cx="{num(x)}" cy="{num(y)}" rx="{num(rx)}" ry="{num(ry)}" '
            f'fill="{colors[(i + offset) % len(colors)]}" transform="rotate({25 + 47 * i} {num(x)} {num(y)})"/>'
        )
    return "".join(out)


def build_defs(p: dict, clip_d: str) -> str:
    """반복해서 쓰는 도형(계절별 나무·덤불·꽃·풀·낙엽, 가로등, 벤치, 창문 무늬)과 섬 클립. 칸 안에서 <use>로 가져다 쓴다.

    계절마다 종류가 다르다. id는 종류 두 글자 + 계절 번호(+ 변형 번호)다. 바닥 중심이 (0, 0)이다.
    """
    pitch = WINDOW_PITCH
    col_w = 18 / WINDOW_COLS
    window_w = col_w - 3
    window_h = pitch - 2.8
    trunk = p["trunk"]
    dark_trunk = hex_mix(trunk, "#000000", 0.3)
    parts = [
        f"<defs {MARKER}>",
        # 그림자를 섬 윗면 안으로 자르는 클립.
        f'<clipPath id="isl"><path d="{clip_d}"/></clipPath>',
        # 창문 무늬. 옆면 사각형의 변환 안에서 채워지므로 면과 같은 기울기로 보인다.
        f'<pattern id="bldwin" width="{num(col_w)}" height="{pitch}" patternUnits="userSpaceOnUse">'
        f'<rect x="1.5" y="1.5" width="{num(window_w)}" height="{num(window_h)}" '
        f'fill="{p["window"][0]}" fill-opacity="{p["window"][1]}"/></pattern>',
    ]

    def leaf_body(base: str, mid: str, light: str) -> str:
        """풍성한 활엽수 본체(줄기와 수관): 어두운 안쪽, 밑색, 중간색, 밝은색, 반짝이는 하이라이트 겹."""
        shade = hex_mix(base, "#000000", 0.2)
        spark = hex_mix(light, "#ffffff", 0.4)
        return (
            f'<rect x="-1.3" y="-7" width="2.6" height="7.5" fill="{trunk}"/>'
            f'<circle cx="2" cy="-9.6" r="5.2" fill="{shade}"/>'
            f'<circle cx="0" cy="-13" r="8" fill="{base}"/>'
            f'<circle cx="-2.6" cy="-15.2" r="5.4" fill="{mid}"/>'
            f'<circle cx="3.2" cy="-12.4" r="3.6" fill="{light}"/>'
            f'<circle cx="-4.2" cy="-17.4" r="2.2" fill="{spark}"/>'
        )

    def small_body(base: str, light: str) -> str:
        """둥근 작은 나무 본체."""
        return (
            f'<rect x="-1" y="-5" width="2" height="5.5" fill="{trunk}"/>'
            f'<circle cx="0" cy="-9.5" r="5.5" fill="{base}"/>'
            f'<circle cx="1.6" cy="-11" r="3" fill="{light}"/>'
        )

    def ginkgo_body(base: str, mid: str, light: str) -> str:
        """은행나무 본체: 위가 뾰족한 타원 수관 세 겹."""
        return (
            f'<rect x="-1.1" y="-7" width="2.2" height="7.6" fill="{trunk}"/>'
            f'<path d="M0-23.5Q8.4-15 7.6-8.4Q0-5.6-7.6-8.4Q-8.4-15 0-23.5Z" fill="{base}"/>'
            f'<path d="M-1.4-20.5Q5-14.5 4.4-9Q-1-7.4-4.2-9Q-4.8-14-1.4-20.5Z" fill="{mid}"/>'
            f'<path d="M-2.2-18Q1.5-14 0.4-10.5Q-3-10-3.6-12.5Q-3.6-15-2.2-18Z" fill="{light}"/>'
        )

    def broadleaf(tid: str, base: str, mid: str, light: str, litter=(), big: bool = False) -> str:
        """활엽수 한 그루. 그림자와 땅의 낙엽을 함께 그리고, big이면 1.18배 크게 그린다."""
        return (
            f'<g id="{tid}">'
            + ('<g transform="scale(1.18)">' if big else "")
            + '<ellipse cx="0" cy="0.5" rx="7.8" ry="3.4" class="sh"/>'
            + (scatter(litter, 6) if litter else "")
            + leaf_body(base, mid, light)
            + ("</g>" if big else "")
            + "</g>"
        )

    def small_tree(tid: str, base: str, light: str, litter=()) -> str:
        """둥근 작은 나무 한 그루. 그림자와 땅의 낙엽을 함께 그린다."""
        return (
            f'<g id="{tid}"><ellipse cx="0" cy="0.5" rx="6" ry="2.8" class="sh"/>'
            + (scatter(litter, 4) if litter else "")
            + small_body(base, light)
            + "</g>"
        )

    def pair(tid: str, big_body: str, small_body: str) -> str:
        """크고 작은 나무 두 그루를 한 칸에 둔 숲 도형. 큰 나무가 뒤(위)에, 작은 나무가 앞(아래)에 선다."""
        return (
            f'<g id="{tid}"><ellipse cx="0" cy="0.5" rx="12" ry="4.2" class="sh"/>'
            f'<g transform="translate(-4.6 -1.4) scale(1.08)">{big_body}</g>'
            f'<g transform="translate(7 2.2) scale(0.74)">{small_body}</g></g>'
        )

    for s, season in enumerate(p["seasons"]):
        # 활엽수(ta)와 둥근 작은 나무(tb). 수관 색 묶음마다 하나씩 만든다. 가을 단풍은 밑에 같은 색 낙엽이 깔린다.
        for v, (base, mid, light) in enumerate(season["canopy"]):
            litter = (base, mid, light) if s == 2 else ()
            parts.append(broadleaf(f"ta{s}{v}", base, mid, light, litter, big=(s == 1)))
            parts.append(small_tree(f"tb{s}{v}", base, light, litter))
        # 두 그루 숲(tp): 여름은 활엽수 위에 작은 나무를, 가을은 단풍과 은행을 짝지어 한 칸에 빽빽하게 세운다.
        # 변형 번호가 짝수면 단풍·활엽수가 크고, 홀수면 은행·작은 나무가 크다. 땅에는 낙엽을 깐다.
        if s in FRONT_ONLY_SEASONS:
            canopies = season["canopy"]
            ginkgos = season.get("ginkgo", ())
            for v, (base, mid, light) in enumerate(canopies):
                leaf = leaf_body(base, mid, light)
                if ginkgos:
                    other = ginkgo_body(*ginkgos[v % len(ginkgos)])
                    big, small = (leaf, other) if v % 2 == 0 else (other, leaf)
                    ground = scatter(season["litter"], 7, 1.7, 0.85, v)
                else:
                    # 여름: 다음 변형의 색으로 작은 나무를 만들어 두 그루의 초록 톤이 서로 다르게 한다.
                    n0, _, n2 = canopies[(v + 1) % len(canopies)]
                    big, small, ground = leaf, small_body(n0, n2), ""
                parts.append(pair(f"tp{s}{v}", ground + big, small))
        # 봄 벚꽃나무(tr): 분홍 수관이 여러 겹이고 꽃잎이 땅에 떨어져 있다.
        for v, (base, mid, light, petal) in enumerate(season.get("cherry", ())):
            parts.append(
                f'<g id="tr{s}{v}"><ellipse cx="0" cy="0.6" rx="9.5" ry="3.8" class="sh"/>'
                + scatter((petal, "#ffffff", light), 7, 1.3, 0.7, v)
                + f'<path d="M0 .5V-8M0-6L-3-10.5M0-6.5L3.2-10" fill="none" stroke="{dark_trunk}" stroke-width="2" stroke-linecap="round"/>'
                f'<circle cx="0" cy="-13.2" r="9" fill="{base}"/>'
                f'<circle cx="-6.2" cy="-11.4" r="5.6" fill="{mid}"/>'
                f'<circle cx="6.4" cy="-11.8" r="5.8" fill="{mid}"/>'
                f'<circle cx="-3" cy="-17.4" r="5.4" fill="{light}"/>'
                f'<circle cx="3.6" cy="-17" r="4.4" fill="{mid}"/>'
                f'<circle cx="0.4" cy="-19.6" r="3.2" fill="{light}"/>'
                f'<g fill="{petal}"><circle cx="-7" cy="-15" r="1.2"/><circle cx="7.2" cy="-15.6" r="1.2"/>'
                f'<circle cx="-1.6" cy="-9.6" r="1.1"/><circle cx="4.4" cy="-8.8" r="1.1"/><circle cx="1.8" cy="-21.4" r="1"/></g></g>'
            )
        # 가을 은행나무(tg): 샛노랑 타원 수관과 땅 위의 노란 은행잎.
        for v, (base, mid, light) in enumerate(season.get("ginkgo", ())):
            parts.append(
                f'<g id="tg{s}{v}"><ellipse cx="0" cy="0.5" rx="7" ry="3" class="sh"/>'
                + scatter((base, mid, light), 5, 1.7, 0.85, v)
                + ginkgo_body(base, mid, light)
                + "</g>"
            )
        # 침엽수. 겨울에는 가지마다 눈이 얹힌다.
        conifer = season["conifer"]
        cap = ""
        if s == WINTER:
            snow = season["snow"][0]
            cap = f'<path d="M0-22L-3.4-15.6H3.4Z" fill="{snow}"/><path d="M0-16L-4.2-9.6H4.2Z" fill="{snow}"/>'
            # 잎 없는 나무: 줄기와 가지, 가지 끝에 눈 점.
            bare = (
                f'<path d="M0 .5V-9M0-6.5L-4.5-11.5M0-8.5L4-13M0-9L-1-16M-4.5-11.5L-6.5-13.5M4-13L6.5-14.5" '
                f'fill="none" stroke="{trunk}" stroke-width="1.3" stroke-linecap="round"/>'
                f'<g fill="{snow}"><circle cx="-1" cy="-16.3" r="1.2"/><circle cx="-6.6" cy="-13.7" r="1"/>'
                f'<circle cx="6.6" cy="-14.8" r="1"/><circle cx="4" cy="-13.4" r="1.1"/></g>'
            )
            parts.append(f'<g id="ta{s}"><ellipse cx="0" cy="0.5" rx="6.5" ry="3" class="sh"/>{bare}</g>')
            parts.append(f'<g id="tb{s}"><ellipse cx="0" cy="0.5" rx="5.5" ry="2.6" class="sh"/>{bare}</g>')
        parts.append(
            f'<g id="tc{s}"><ellipse cx="0" cy="0.5" rx="6" ry="2.8" class="sh"/>'
            f'<rect x="-1" y="-4" width="2" height="4.5" fill="{trunk}"/>'
            f'<path d="M0-22L-6.5-8H6.5Z" fill="{conifer[0]}"/>'
            f'<path d="M0-16L-7.5-3.5H7.5Z" fill="{conifer[1]}"/>{cap}</g>'
        )
        # 덤불. 겨울에는 눈을 덮은 둔덕이다.
        twigs = ""
        if s == WINTER:
            twigs = f'<path d="M-2-5L-3-7.5M1.5-5.6L2.4-8" fill="none" stroke="{trunk}" stroke-width="0.8"/>'
        for v, (b0, b1) in enumerate(season["bush"]):
            parts.append(
                f'<g id="bu{s}{v}"><ellipse cx="0" cy="0.4" rx="6" ry="2.4" class="sh"/>'
                f'<ellipse cx="0" cy="-2.6" rx="5.6" ry="3.6" fill="{b0}"/>'
                f'<ellipse cx="-1.4" cy="-3.6" rx="3" ry="2" fill="{b1}"/>{twigs}</g>'
            )
        # 풀 한 포기. 겨울에는 눈이 쌓인 작은 둔덕이다.
        if s == WINTER:
            parts.append(
                f'<g id="tu{s}"><ellipse cx="0" cy="-0.6" rx="4.2" ry="1.7" fill="{season["snow"][1]}"/>'
                f'<ellipse cx="-0.6" cy="-1.3" rx="2.8" ry="1.1" fill="{season["tuft"]}"/></g>'
            )
        else:
            parts.append(
                f'<path id="tu{s}" d="M-4 0L-3-4L-1.6 0L-0.5-5L0.8 0L2-3.5L3.2 0" fill="none" '
                f'stroke="{season["tuft"]}" stroke-width="1" stroke-linecap="round"/>'
            )
        # 봄 개나리: 진노랑 덤불에 가지가 휘어 나오고 가지 끝마다 노란 꽃이 핀다.
        if "forsythia" in season:
            stem, mass, bloom = season["forsythia"]
            blooms = ((-4.5, -8.6), (-1.5, -10.4), (2, -10.2), (4.8, -8), (-6, -5.2), (0, -7.2), (5.8, -4.8), (-2.8, -4.4), (2.8, -4.8), (-7.6, -9.8), (7.4, -9.6))
            dots = "".join(f'<circle cx="{num(x)}" cy="{num(y)}" r="1.2" fill="{bloom}"/>' for x, y in blooms)
            parts.append(
                f'<g id="fy{s}"><ellipse cx="0" cy="0.4" rx="6.6" ry="2.5" class="sh"/>'
                f'<ellipse cx="0" cy="-6.2" rx="6.4" ry="4.8" fill="{mass}"/>'
                f'<path d="M-1-3Q-5-7-7.6-10M0-3Q-1-8-1.5-10.6M1-3Q2-8 2-10.4M2-3Q6-6 7.6-9.8" fill="none" stroke="{stem}" stroke-width="0.9" stroke-linecap="round"/>'
                f"{dots}</g>"
            )
        # 봄 진달래·철쭉: 자홍·진분홍 꽃이 덮인 덤불.
        if "azalea" in season:
            leaf, mass, high, dot = season["azalea"]
            dots = "".join(
                f'<circle cx="{num(x)}" cy="{num(y)}" r="0.95" fill="{dot}"/>'
                for x, y in ((-3.6, -4.6), (-1, -7), (2.2, -6.4), (4, -4), (0.4, -3.4), (-4.6, -2.8), (3, -2.4))
            )
            parts.append(
                f'<g id="az{s}"><ellipse cx="0" cy="0.4" rx="6.4" ry="2.5" class="sh"/>'
                f'<ellipse cx="0" cy="-2.2" rx="6.4" ry="3.2" fill="{leaf}"/>'
                f'<ellipse cx="0" cy="-4.3" rx="5.8" ry="3.9" fill="{mass}"/>'
                f'<ellipse cx="-1.6" cy="-5.3" rx="3.4" ry="2.1" fill="{high}"/>{dots}</g>'
            )
        # 봄 꽃밭: 튤립 일곱 송이. 변형마다 색 순서가 달라 꽃밭이 서로 다르게 보인다.
        if "tulips" in season:
            colors = season["tulips"]
            for v in range(FIXED_VARIANTS["fb"]):
                stems = "".join(f"M{num(x)} {num(y)}v-2.8" for x, y in TULIP_SPOTS)
                heads = "".join(
                    f'<ellipse cx="{num(x)}" cy="{num(y - 3.6)}" rx="1.4" ry="1.9" fill="{colors[(i * 2 + v) % len(colors)]}"/>'
                    for i, (x, y) in enumerate(TULIP_SPOTS)
                )
                parts.append(
                    f'<g id="fb{s}{v}"><ellipse cx="0" cy="0.4" rx="8" ry="3" class="sh"/>'
                    f'<path d="{stems}" fill="none" stroke="{season["tuft"]}" stroke-width="0.8"/>{heads}</g>'
                )
            # 잔디에 떨어진 벚꽃잎.
            petal = season["cherry"][0]
            for v in range(FIXED_VARIANTS["pt"]):
                parts.append(f'<g id="pt{s}{v}">{scatter((petal[3], "#ffffff", petal[2]), 8, 1.2, 0.65, v)}</g>')
        # 여름 수국(파랑·보라)과 해바라기.
        for v, (a, b, c) in enumerate(season.get("hydrangea", ())):
            leaf = hex_mix(season["bush"][0][0], "#000000", 0.2)
            parts.append(
                f'<g id="hy{s}{v}"><ellipse cx="0" cy="0.4" rx="6" ry="2.4" class="sh"/>'
                f'<ellipse cx="0" cy="-1.8" rx="6" ry="3" fill="{leaf}"/>'
                f'<circle cx="-3.4" cy="-3.8" r="2.9" fill="{a}"/><circle cx="3.3" cy="-3.8" r="2.9" fill="{a}"/>'
                f'<circle cx="0" cy="-5.8" r="3.2" fill="{b}"/><circle cx="-1.2" cy="-3.1" r="2.6" fill="{b}"/>'
                f'<circle cx="1.8" cy="-2.6" r="2.4" fill="{c}"/><circle cx="-0.2" cy="-7.4" r="1.6" fill="{c}"/></g>'
            )
        if "sunflower" in season:
            petal, center, stem = season["sunflower"]
            parts.append(
                f'<g id="sf{s}"><ellipse cx="0" cy="0.4" rx="3.2" ry="1.4" class="sh"/>'
                f'<path d="M0 0V-9.5" fill="none" stroke="{stem}" stroke-width="1.2"/>'
                f'<ellipse cx="-2.3" cy="-3.6" rx="2.3" ry="1" fill="{stem}" transform="rotate(-30 -2.3 -3.6)"/>'
                f'<ellipse cx="2.3" cy="-5.2" rx="2.3" ry="1" fill="{stem}" transform="rotate(30 2.3 -5.2)"/>'
                f'<circle cx="0" cy="-11" r="3.9" fill="{petal}"/><circle cx="0" cy="-11" r="1.9" fill="{center}"/></g>'
            )
        # 가을 낙엽 쌓인 덤불과 잔디 위 낙엽 점.
        if "leafpile" in season:
            base, orange, red = season["leafpile"]
            leaves = ((-3.2, -3.2, orange), (0, -4.6, red), (3, -3.2, orange), (-1.5, -2, red), (2, -1.6, orange), (4.6, -1.6, red), (-4.6, -1.6, red))
            dots = "".join(
                f'<ellipse cx="{num(x)}" cy="{num(y)}" rx="1.7" ry="0.9" fill="{c}" transform="rotate({30 + 40 * i} {num(x)} {num(y)})"/>'
                for i, (x, y, c) in enumerate(leaves)
            )
            parts.append(
                f'<g id="lb{s}"><ellipse cx="0" cy="0.4" rx="6.6" ry="2.6" class="sh"/>'
                f'<ellipse cx="0" cy="-2" rx="6.3" ry="3.4" fill="{base}"/>{dots}</g>'
            )
        if "litter" in season:
            for v in range(FIXED_VARIANTS["lf"]):
                parts.append(f'<g id="lf{s}{v}">{scatter(season["litter"], 8, 1.6, 0.95, v)}</g>')
    # 가을 공원 칸 바닥을 덮는 낙엽(gl). 칸 윗면 마름모 안에 낙엽 점 16개를 흩뿌린 변형 세 개다.
    # 위치는 해시로 정해 같은 코드면 항상 같다. 색은 가을 낙엽 색(빨강·노랑·주황·진홍)을 돌려 쓴다.
    litter = p["seasons"][2]["litter"]
    for v in range(FIXED_VARIANTS["gl"]):
        dots = []
        for i in range(16):
            a, b = rnd(f"gl{v}", str(i), "a"), rnd(f"gl{v}", str(i), "b")
            x, y = (a - b) * 16.5, (a + b - 1) * 9
            dots.append(
                f'<ellipse cx="{num(x)}" cy="{num(y)}" rx="1.7" ry="0.85" fill="{litter[(i + v) % len(litter)]}" '
                f'transform="rotate({int(rnd(f"gl{v}", str(i), "r") * 180)} {num(x)} {num(y)})"/>'
            )
        parts.append(f'<g id="gl{v}">{"".join(dots)}</g>')
    # 꽃무리. 색마다 점 다섯 개를 흩뿌린 모양이다.
    spots = ((-5, -1.4), (-1.8, 1.2), (1.8, -1.8), (4.8, 0.8), (0.2, -0.3))
    for i, color in enumerate(p["flowers"]):
        dots = "".join(f'<circle cx="{num(x)}" cy="{num(y)}" r="1.6" fill="{color}"/>' for x, y in spots)
        parts.append(f'<g id="fl{i}">{dots}</g>')
    # 가로등: 기둥과 등. 다크 버전은 등 둘레에 은은한 빛무리를 둔다.
    pole, light, halo = p["lamp"]
    glow = f'<circle cx="0" cy="-11" r="5" fill="{light}" fill-opacity="{halo}"/>' if halo else ""
    parts.append(
        f'<g id="lm"><ellipse cx="0" cy="0.4" rx="2.4" ry="1.1" class="sh"/>{glow}'
        f'<path d="M0 0V-10" fill="none" stroke="{pole}" stroke-width="1.1"/>'
        f'<circle cx="0" cy="-11" r="1.6" fill="{light}"/></g>'
    )
    # 벤치: 등받이와 앉는 판. +주 방향으로 길다.
    seat_top, seat_left, seat_right = p["bench"]
    back = prism_paths(-0.9, -0.5, 4.6, 0.5, 3.4)
    seat = prism_paths(0, 0, 4.6, 1.6, 1.7)
    parts.append(
        '<g id="bn"><ellipse cx="0" cy="0.8" rx="5.2" ry="2.2" class="sh"/>'
        f'<path d="{back[1]}" fill="{seat_left}"/><path d="{back[2]}" fill="{seat_right}"/>'
        f'<path d="{seat[1]}" fill="{seat_left}"/><path d="{seat[2]}" fill="{seat_right}"/>'
        f'<path d="{seat[0]}" fill="{seat_top}"/></g>'
    )
    parts.append("</defs>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# 섬 받침
# ---------------------------------------------------------------------------


def face_thickness(face: str, index: int, last: int) -> float:
    """섬 단면의 두께(px). 모서리(앞 꼭짓점)는 두 면이 같은 값을 쓰도록 같은 해시를 쓴다."""
    key = "C" if (face == "L" and index == last) or (face == "R" and index == 0) else f"{face}{index}"
    low, high = ISLAND_THICK
    return low + (high - low) * rnd("isl", key, "t")


def render_island(origin, max_week: int, sunday: date, p: dict, bounds: Bounds) -> tuple[str, str]:
    """격자 바닥 평행사변형의 앞 두 면에 잔디 테두리·흙·바위 단면을 붙인 섬 받침을 그린다.

    (그림, 윗면 path d)를 돌려준다. 윗면 d는 그림자를 섬 안으로 자르는 클립에도 쓴다.
    """
    last_day = DAYS_PER_WEEK - 1
    corner_a = lat_point(origin, -0.5, -0.5)
    corner_b = lat_point(origin, max_week + 0.5, -0.5)
    corner_c = lat_point(origin, max_week + 0.5, last_day + 0.5)
    corner_d = lat_point(origin, -0.5, last_day + 0.5)
    top_d = "M" + "L".join(f"{n1(x)} {n1(y)}" for x, y in (corner_a, corner_b, corner_c, corner_d)) + "z"
    # 꼭짓점의 타일 테두리(2.2px, 뾰족한 모서리는 더 길게 삐져나온다)까지 경계에 넣는다.
    for x, y in (corner_a, corner_b, corner_c, corner_d):
        bounds.add(x - TILE_STROKE_PAD * 2, y - TILE_STROKE_PAD * 2)
        bounds.add(x + TILE_STROKE_PAD * 2, y + TILE_STROKE_PAD * 2)
    parts = [f'<path class="it" d="{top_d}"/>']
    seasons = p["seasons"]

    def face(name: str, count: int, top_at, slope: float, rim_season) -> None:
        """한 면을 그린다. count는 칸 수, top_at(i)는 i번째 칸 경계의 윗변 좌표, slope는 윗변 기울기(dy/dx)다."""
        last = count
        # 칸 경계마다 한 점, 칸 가운데에도 한 점을 더해 아래 가장자리가 살짝 울퉁불퉁하게 한다.
        tops, thick = [], []
        for i in range(count + 1):
            tops.append(top_at(i))
            thick.append(face_thickness(name, i, last))
            if i < count:
                mid_x = (top_at(i)[0] + top_at(i + 1)[0]) / 2
                mid_y = (top_at(i)[1] + top_at(i + 1)[1]) / 2
                tops.append((mid_x, mid_y))
                low, high = ISLAND_THICK
                average = (face_thickness(name, i, last) + face_thickness(name, i + 1, last)) / 2
                thick.append(min(high, max(low, average + (rnd("isl", f"{name}{i}", "m") - 0.5) * 7)))
        bottoms = [(x, y + t) for (x, y), t in zip(tops, thick)]
        # 흙과 바위의 경계는 위쪽에서 일정 비율 아래의 들쭉날쭉한 선이다.
        splits = []
        for i, ((x, y), t) in enumerate(zip(tops, thick)):
            ratio = ISLAND_SOIL[0] + (ISLAND_SOIL[1] - ISLAND_SOIL[0]) * rnd("isl", f"{name}{i}", "s")
            splits.append((x, y + t * ratio))
        for x, y in bottoms:
            bounds.add(x, y + 1)
        soil, rock, strata = ("sl", "kl", "L") if name == "L" else ("sr", "kr", "R")
        outline = (
            f"M{n1(tops[0][0])} {n1(tops[0][1])}L{n1(tops[-1][0])} {n1(tops[-1][1])}"
            + "".join(f"L{n1(x)} {n1(y)}" for x, y in reversed(bottoms))
            + "z"
        )
        parts.append(f'<path class="{soil}" d="{outline}"/>')
        rock_d = (
            f"M{n1(splits[0][0])} {n1(splits[0][1])}"
            + "".join(f"L{n1(x)} {n1(y)}" for x, y in splits[1:])
            + "".join(f"L{n1(x)} {n1(y)}" for x, y in reversed(bottoms))
            + "z"
        )
        parts.append(f'<path class="{rock}" d="{rock_d}"/>')
        # 바위 결: 칸마다 확률적으로 면의 기울기를 따라가는 짧은 선을 긋는다.
        strokes = []
        for i in range(count):
            if rnd("isl", f"{name}{i}", "strata") < 0.6:
                x0, y0 = tops[2 * i]
                t = thick[2 * i]
                offset = 3 + 10 * rnd("isl", f"{name}{i}", "sx")
                depth = t * (0.6 + 0.25 * rnd("isl", f"{name}{i}", "sd"))
                length = 7 + 8 * rnd("isl", f"{name}{i}", "sl")
                sx = x0 + offset
                sy = y0 + offset * slope + depth
                strokes.append(f"M{n1(sx)} {n1(sy)}l{n1(length)} {n1(length * slope)}")
        if strokes:
            parts.append(f'<path class="st" d="{"".join(strokes)}"/>')
        # 맨 위 잔디 테두리: 칸마다 한 조각이고 계절 색(타일 옆면 색)을 따른다. 아래 끝은 풀잎처럼 톱니 모양이다.
        for i in range(count):
            s = rim_season(i)
            x0, y0 = tops[2 * i]
            xm, ym = tops[2 * i + 1]
            x1, y1 = tops[2 * i + 2]
            r0, rm, r1 = (
                ISLAND_RIM[0] + (ISLAND_RIM[1] - ISLAND_RIM[0]) * rnd("isl", f"{name}{k}", "r") for k in (i, f"{i}m", i + 1)
            )
            rim_class = f"l{s}" if name == "L" else f"r{s}"
            parts.append(
                f'<path class="{rim_class}" d="M{n1(x0)} {n1(y0)}L{n1(x1)} {n1(y1)}'
                f'l0 {n1(r1)}L{n1(xm)} {n1(ym + rm)}L{n1(x0)} {n1(y0 + r0)}z"/>'
            )

    def left_season(i: int) -> int:
        return season_of(sunday + timedelta(days=DAYS_PER_WEEK * i + last_day))

    def right_season(j: int) -> int:
        return season_of(sunday + timedelta(days=DAYS_PER_WEEK * max_week + last_day - j))

    # 왼쪽 앞면: 요일 6의 칸 줄(주가 늘어나는 방향, 오른쪽 아래로 내려간다).
    face("L", max_week + 1, lambda i: lat_point(origin, i - 0.5, last_day + 0.5), STEP_Y / STEP_X, left_season)
    # 오른쪽 앞면: 마지막 주의 칸 줄(요일이 줄어드는 방향, 오른쪽 위로 올라간다).
    face(
        "R",
        DAYS_PER_WEEK,
        lambda j: lat_point(origin, max_week + 0.5, last_day + 0.5 - j),
        -STEP_Y / STEP_X,
        right_season,
    )
    return "".join(parts), top_d


# ---------------------------------------------------------------------------
# 지면 타일, 도로·산책로 표시
# ---------------------------------------------------------------------------


def tile_svg(cx: float, gy: float, thick: float, top: str, left: str, right: str) -> str:
    """지면 타일 하나. 바닥(옆면 아래 끝) 가운데가 (cx, gy)이고, 윗면은 thick*1.15만큼 위에 있다.

    윗면 마름모와 두 옆면을 path 세 개로 그린다. 윗면은 같은 색 테두리를 둘러 칸 사이 틈을 메운다.
    """
    side = VSCALE * thick
    top_y = gy - side
    x0 = cx - 18
    hh = CELL_HALF_HEIGHT
    return (
        f'<path class="{top}" d="M{n1(x0)} {n1(top_y)}l18-{hh} 18 {hh}-18 {hh}z"/>'
        f'<path class="{left}" d="M{n1(x0)} {n1(top_y)}l18 {hh}v{n1(side)}l-18-{hh}z"/>'
        f'<path class="{right}" d="M{n1(cx)} {n1(top_y + hh)}l18-{hh}v{n1(side)}l-18 {hh}z"/>'
    )


def road_marks(cell: Cell, roads: set) -> tuple[str, int, int]:
    """도로 칸의 차선. (차선 path d, 직선 도로면 축 번호 아니면 -1, 택시 방향 축 번호 아니면 -1)을 돌려준다.

    차선은 이웃 도로 칸 방향으로 칸 가운데에서 가장자리까지 점선으로 긋는다. 이웃이 없으면 광장이라 표시가 없다.
    직선(이웃 도로가 서로 반대 방향 둘)이면 축 번호(0=주 방향, 1=요일 방향)를 돌려준다.
    """
    y = cell.gy - VSCALE * TILE_KINDS["road"][1]
    neighbors = [step for step in NEIGHBOR_STEPS if (cell.week + step[0], cell.day + step[1]) in roads]
    lane = ""
    for step in neighbors:
        sx, sy = NEIGHBOR_STEPS[step]
        lane += f"M{n1(cell.gx)} {n1(y)}l{n1(sx / 2)} {n1(sy / 2)}"
    axis = -1
    if len(neighbors) == 2 and neighbors[0][0] == -neighbors[1][0] and neighbors[0][1] == -neighbors[1][1]:
        axis = 0 if neighbors[0][0] else 1
    # 택시는 도로가 이어진 방향(첫 이웃 도로 쪽 축)으로 세운다. 이웃 도로가 없는 광장에는 두지 않는다.
    taxi_axis = (0 if neighbors[0][0] else 1) if neighbors else -1
    return lane, axis, taxi_axis


def zebra_d(cell: Cell, axis: int) -> str:
    """횡단보도: 길 방향으로 짧은 줄무늬를 길을 가로질러 나란히 긋는다."""
    y = cell.gy - VSCALE * TILE_KINDS["road"][1]
    along = (COS30, 0.5) if axis == 0 else (-COS30, 0.5)
    across = (-COS30, 0.5) if axis == 0 else (COS30, 0.5)
    d = ""
    for offset in (-7.2, -2.4, 2.4, 7.2):
        sx = cell.gx + across[0] * offset - along[0] * 3
        sy = y + across[1] * offset - along[1] * 3
        d += f"M{n1(sx)} {n1(sy)}l{n1(along[0] * 6)} {n1(along[1] * 6)}"
    return d


def path_run_d(run: dict) -> str:
    """산책로 구간의 곡선. 칸 중심을 조절점으로 칸 경계 중점을 잇는 2차 곡선이라 꺾임이 부드럽다."""
    cells = run["cells"]
    surface = VSCALE * GRASS_THICK
    centers = [(c.gx, c.gy - surface) for c in cells]

    def toward(center, direction):
        # 끊긴 쪽은 칸 경계까지 가지 않고 65%만 간다. 끝이 둥글어서 이웃 타일 위로 번지지 않는다.
        sx, sy = NEIGHBOR_STEPS[direction]
        return center[0] + sx * 0.325, center[1] + sy * 0.325

    start = centers[0] if run["start_dir"] is None else toward(centers[0], run["start_dir"])
    end = centers[-1] if run["end_dir"] is None else toward(centers[-1], run["end_dir"])
    d = f"M{n1(start[0])} {n1(start[1])}"
    for i, center in enumerate(centers):
        if i < len(centers) - 1:
            nxt = ((center[0] + centers[i + 1][0]) / 2, (center[1] + centers[i + 1][1]) / 2)
        else:
            nxt = end
        d += f"Q{n1(center[0])} {n1(center[1])} {n1(nxt[0])} {n1(nxt[1])}"
    return d


# ---------------------------------------------------------------------------
# 물체: 빌딩, 랜드마크, 오늘 표시, 공원 장식, 택시
# ---------------------------------------------------------------------------


def pick_decoration(cell: Cell, in_core: bool, tall_ok: bool, low_cells: tuple) -> str:
    """칸마다 고정된 장식 하나의 <defs> id를 고른다. 없으면 빈 문자열.

    장식 종류와 비율은 계절의 DECO_TABLE을 따르고, in_core(공원 중심부)면 표에서 표시한 항목의 폭을 키운다.
    tall_ok가 거짓(산책로 바로 앞 칸)이면 큰 나무를 빼고 낮은 장식으로 바꾼다.
    low_cells는 (빌딩 앞 세 칸, 빌딩 정면을 가리는 두 칸) 집합이다. 봄·겨울은 앞 세 칸에서 큰 나무와 덤불을,
    여름·가을(FRONT_ONLY_SEASONS)은 앞 두 칸에서 큰 나무만 낮은 장식으로 바꿔 길과 빌딩 창문이 가려지지 않게 한다.
    """
    x, y, season = cell.x, cell.y, cell.season
    narrow = season in FRONT_ONLY_SEASONS
    low_only = cell.pos in low_cells[1 if narrow else 0]
    low_kinds = TALL_DECO if narrow else TALL_DECO + BUSHY_DECO
    r = rnd(x, y, "kind")
    bound = 0.0
    for width, choices, core in DECO_TABLE[season]:
        bound += width * (CORE_BOOST[season] if in_core and core else 1.0)
        if r < bound:
            kind = choices[int(rnd(x, y, "variant") * len(choices)) % len(choices)]
            if (kind[:2] in TALL_DECO and not tall_ok) or (low_only and kind[:2] in low_kinds):
                flat = FLAT_ALT[season]
                kind = flat[int(rnd(x, y, "flat") * len(flat)) % len(flat)]
            return resolve_deco_id(kind, cell)
    return ""


def variant_count(kind: str, season: int) -> int:
    """종류·계절별 색 변형 수. 팔레트 목록 길이이거나, 팔레트와 무관한 고정 수다."""
    key = VARIANT_KEYS.get(kind[:2])
    if key:
        return len(PALETTES["light"]["seasons"][season].get(key, ()))
    return FIXED_VARIANTS.get(kind[:2], 0)


def resolve_deco_id(kind: str, cell: Cell) -> str:
    """도형 이름을 계절별 <defs> id로 바꾼다. 색 변형은 칸 해시로 고른다. 꽃무리(fl0~)는 계절과 무관한 id다."""
    if kind.startswith("fl"):
        return kind
    count = variant_count(kind, cell.season)
    if count == 0:
        return f"{kind}{cell.season}"
    return f"{kind}{cell.season}{int(rnd(cell.x, cell.y, 'tint') * count) % count}"


def render_building(cell: Cell, p: dict, landmark: bool, flag: bool) -> tuple[str, float, float, float]:
    """기여 있는 칸을 빌딩으로 그린다. 높이만 배율을 곱하고 바닥 위치는 그대로 둔다.

    landmark면 꼭대기에 계단식 마천루 장식을, flag면 가장 높은 곳에 파랑 깃발을 더한다.
    (그림, 위쪽 끝 y, 아래쪽 끝 y, 그림자 계산용 전체 높이 px)를 돌려준다.
    """
    x, y, level = cell.x, cell.y, cell.level
    new_height = round(cell.height * BUILDING_SCALE, 2)
    # 윗면 y는 바닥 y에서 옆면 높이만큼 위에 있다. 배율에 맞춰 윗면을 같이 올린다.
    ground = cell.gy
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
    col_w = 18 / WINDOW_COLS
    for transform, face in ((LEFT_T, "l"), (RIGHT_T, "r")):
        parts.append(
            f'<rect x="0" y="0" width="18" height="{window_h}" transform="{transform}" fill="url(#bldwin)"></rect>'
        )
        # 일부 창문은 불이 켜진 모양으로 둔다. 어느 창문인지는 칸 좌표 해시로 정한다.
        lit, blink = [], {}
        for row in range(rows):
            for col in range(WINDOW_COLS):
                window = f"M{num(col * col_w + 1.5)} {num(row * WINDOW_PITCH + 1.5)}h{num(col_w - 3)}v{num(WINDOW_PITCH - 2.8)}h-{num(col_w - 3)}z"
                if rnd(x, y, f"lit{face}{row}{col}") < LIT_RATE:
                    lit.append(window)
                elif p["blink"] and rnd(x, y, f"bw{face}{row}{col}") < BLINK_RATE:
                    # 다크 버전: 켜지지 않은 창문 일부가 천천히 켜졌다 꺼진다. 지연이 다른 묶음 여섯 개로 나눈다.
                    group = int(rnd(x, y, f"bg{face}{row}{col}") * BLINK_GROUPS) % BLINK_GROUPS
                    blink.setdefault(group, []).append(window)
        if lit:
            parts.append(f'<path d="{"".join(lit)}" transform="{transform}" class="lt"></path>')
        for group in sorted(blink):
            parts.append(f'<path d="{"".join(blink[group])}" transform="{transform}" class="bw bw{group}"></path>')
    # 겨울 빌딩 옥상에는 눈을 얇게 얹는다.
    if cell.season == WINTER:
        parts.append('<path d="M2.4 0L18-9.2 33.6 0 18 9.2z" class="sn"></path>')
    top_y = new_y - CELL_HALF_HEIGHT
    height_px = VSCALE * new_height
    anchor = 0.0  # 옥상 중심에서 깃발 기둥이 시작할 높이
    if landmark:
        crown, crown_height = crown_svg(level)
        parts.append(crown)
        anchor = crown_height
        top_y = new_y - crown_height - CELL_HALF_HEIGHT
        height_px += crown_height
    else:
        # 옥상 상자. 윗면과 같은 변환 안에서 안쪽에 작은 사각형을 그린다.
        parts.append(f'<rect x="5" y="5" width="8" height="8" transform="{TOP_T}" class="rf"></rect>')
        # 높은 빌딩(기여 단계 3 이상)에는 안테나를 세운다.
        if level >= 3:
            parts.append('<path d="M18 0V-11" class="an"></path>')
            top_y = new_y - ANTENNA_HEIGHT
            anchor = 11
    if flag:
        # 오늘 기여가 있는 빌딩: 막 올라가는 느낌으로 옥상에 파랑 깃발을 꽂는다. 깃발은 빌딩 파랑 단계 4색을 쓴다.
        parts.append(
            f'<path d="M18 {n1(-anchor)}V{n1(-anchor - 15)}" class="an"></path>'
            f'<path d="M18 {n1(-anchor - 15)}l9 3-9 3z" class="cont-top-4"></path>'
        )
        top_y = min(top_y, new_y - anchor - 16)
    parts.append("</g>")
    return "".join(parts), top_y, ground + CELL_HALF_HEIGHT, height_px


def crown_svg(level: int) -> tuple[str, float]:
    """랜드마크 꼭대기: 계단식으로 좁아지는 상자 셋과 첨탑. 옥상 중심 (18, 0) 기준이고 (그림, 높이)를 돌려준다.

    특정 건물을 본뜨지 않은 일반적인 마천루 모양이다. 면 색은 빌딩의 파랑 단계색을 그대로 쓴다.
    """
    classes = (f"cont-top-{level}", f"cont-left-{level}", f"cont-right-{level}")
    steps = ((0.7, 12.0), (0.48, 10.0), (0.3, 8.0))
    out = []
    height = 0.0
    for scale, step_h in steps:
        half = CELL_HALF_HEIGHT * scale
        out.append(prism(18, -height, half, half, step_h, classes))
        height += step_h
    spire = 15.0
    out.append(f'<path d="M18 {n1(-height)}V{n1(-height - spire)}" class="an"></path>')
    return "".join(out), height + spire


def render_construction(cell: Cell, p: dict, bounds: Bounds) -> str:
    """오늘 기여가 0인 칸의 공사장 물체: 자재 상자, 공사 펜스, 흔들리는 타워 크레인. (바닥 타일은 따로 그린다.)"""
    surface = cell.gy - VSCALE * TILE_KINDS["dirt"][1]

    def at(dw: float, dd: float) -> tuple[float, float]:
        # 칸 가운데에서 격자 좌표 (dw, dd) 칸만큼 떨어진 윗면 위의 점.
        return cell.gx + (dw - dd) * STEP_X, surface + (dw + dd) * STEP_Y

    out = []
    # 타워 크레인은 칸 안쪽(뒤쪽)에 세운다. 마스트 아래 받침, 마스트 두 줄과 가새.
    mx, my = at(-0.12, -0.2)
    mast_h = 34.0
    out.append(prism(mx, my, 3.2, 3.2, 2.2, ("ty0", "ty1", "ty2")))
    zig = "".join(f"M{n1(mx - 1.3)} {n1(my - 2 - 4 * i)}L{n1(mx + 1.3)} {n1(my - 4 - 4 * i)}" for i in range(8))
    out.append(
        f'<path class="cy" d="M{n1(mx - 1.3)} {n1(my - 2)}V{n1(my - mast_h)}M{n1(mx + 1.3)} {n1(my - 2)}V{n1(my - mast_h)}"/>'
        f'<path class="cs" d="{zig}"/>'
    )
    # 지브(수평 팔)는 마스트 꼭대기를 기준으로 천천히 흔들린다. 중심을 원점으로 그린 뒤 위치만 옮긴다.
    px, py = mx, my - mast_h
    forward, back = (COS30 * 26, 0.5 * 26), (-COS30 * 9, -0.5 * 9)
    hook = (COS30 * 19, 0.5 * 19)
    out.append(
        f'<g transform="translate({n1(px)} {n1(py)})"><g class="cr">'
        f'<path class="cy" d="M{n1(back[0])} {n1(back[1])}L{n1(forward[0])} {n1(forward[1])}'
        f'M0-8L{n1(back[0])} {n1(back[1])}M0-8L{n1(forward[0])} {n1(forward[1])}M0 0V-8"/>'
        f'<path class="cs" d="M{n1(hook[0])} {n1(hook[1])}v12"/>'
        f'<path class="cd" d="M{n1(hook[0] - 1.4)} {n1(hook[1] + 12)}h2.8v2.4h-2.8z"/>'
        f'{prism(back[0], back[1] + 1.6, 2.4, 1.8, 3.2, ("cd", "cd", "cd"))}'
        "</g></g>"
    )
    for point in (back, forward):
        bounds.add(px + point[0] - 6, py + point[1] - 12)
        bounds.add(px + point[0] + 6, py + point[1] + 18)
    bounds.add(px, py - 10)
    # 자재 상자 둘.
    ax, ay = at(0.18, -0.18)
    out.append(prism(ax, ay, 3.4, 2.4, 3.2, ("ty0", "ty1", "ty2")))
    bx, by = at(-0.2, 0.2)
    out.append(prism(bx, by, 2.8, 2.8, 2.4, ("cb0", "cb1", "cb2")))
    # 공사 펜스: 앞쪽 두 가장자리(왼쪽 앞, 오른쪽 앞)를 따라 기둥과 가로대를 둔다.
    edge_left = [at(-0.4 + 0.2 * i, 0.4) for i in range(5)]
    edge_right = [at(0.4, 0.4 - 0.2 * i) for i in range(5)]
    for edge in (edge_left, edge_right):
        posts = "".join(f"M{n1(px_)} {n1(py_)}v-6" for px_, py_ in edge)
        rails = "".join(
            f"M{n1(edge[0][0])} {n1(edge[0][1] - lift)}L{n1(edge[-1][0])} {n1(edge[-1][1] - lift)}" for lift in (2.2,)
        )
        tape = f"M{n1(edge[0][0])} {n1(edge[0][1] - 5.4)}L{n1(edge[-1][0])} {n1(edge[-1][1] - 5.4)}"
        out.append(f'<path class="fp" d="{posts}"/><path class="fr" d="{rails}"/><path class="ft" d="{tape}"/>')
    return "".join(out)


def render_taxi(cell: Cell, axis: int) -> str:
    """직선 도로 위의 작은 택시(아이소메트릭 상자 두 개). 길 방향에 맞추고 차선 한쪽으로 살짝 치우친다."""
    y = cell.gy - VSCALE * TILE_KINDS["road"][1]
    side = 1 if rnd(cell.x, cell.y, "lane") < 0.5 else -1
    # axis 0은 +주 방향 길이라 길이가 주 방향(a)이고, 폭 방향(요일)으로 치우친다.
    if axis == 0:
        cx, cy = cell.gx + (-COS30) * 2.6 * side, y + 0.5 * 2.6 * side
        length, width = 4.6, 2.4
        body = prism(cx, cy, length, width, 2.4, ("ty0", "ty1", "ty2"))
        cabin = prism(cx, cy, 2.4, width - 0.3, 4.2, ("ty3", "ty4", "ty5"))
    else:
        cx, cy = cell.gx + COS30 * 2.6 * side, y + 0.5 * 2.6 * side
        length, width = 2.4, 4.6
        body = prism(cx, cy, length, width, 2.4, ("ty0", "ty1", "ty2"))
        cabin = prism(cx, cy, length - 0.3, 2.4, 4.2, ("ty3", "ty4", "ty5"))
    # 운전석은 몸통 위에 얹는다. 몸통 윗면(높이 2.4) 위로 1.8만 더 솟도록 아래 몸통이 가린 부분은 같은 위치에서 겹쳐도 된다.
    return body + cabin


def shadow_d(cell: Cell, height_px: float) -> str:
    """빌딩 그림자 평행사변형. 밑면 마름모를 +주 방향으로 길이 L만큼 끌어 만든 띠다. 길이는 높이에 비례하고 상한이 있다."""
    length = min(SHADOW_MAX, height_px * SHADOW_RATIO)
    sx, sy = COS30 * length, 0.5 * length
    cx, cy = cell.gx, cell.gy - SHADOW_LIFT
    hh = CELL_HALF_HEIGHT
    points = ((cx - 18, cy), (cx, cy - hh), (cx + 18 + sx, cy + sy), (cx + sx, cy + hh + sy))
    return "M" + "L".join(f"{n1(x)} {n1(y)}" for x, y in points) + "z"


# ---------------------------------------------------------------------------
# 구조 확인
# ---------------------------------------------------------------------------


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


# ---------------------------------------------------------------------------
# 전체 조립
# ---------------------------------------------------------------------------


def draw(svg: str) -> str:
    if MARKER in svg:
        # 이미 꾸민 파일을 다시 처리한 경우다. 결과가 같도록 그대로 둔다.
        return svg

    theme = detect_theme(svg)
    palette = PALETTES[theme]

    matches = list(CELL_RE.finditer(svg))
    cell_count = len(matches)
    # 칸 클래스 개수와 구조 정규식으로 찾은 칸 수가 다르면 출력 형식이 바뀐 것이다.
    if svg.count('class="cont-top-') != cell_count:
        raise SystemExit("3D 격자 칸 구조가 예상과 다릅니다. 액션 출력 형식을 확인하세요.")
    if not MIN_CELLS <= cell_count <= MAX_CELLS:
        raise SystemExit(f"3D 격자 칸이 {cell_count}개입니다. {MIN_CELLS}~{MAX_CELLS}개여야 합니다.")

    positions, origin = locate_cells(matches)
    # 기간 글자는 지우기 전에 읽는다. 칸 날짜와 계절이 여기서 나온다.
    start, end = parse_period(svg)
    cells = build_cells(matches, positions, start, end)
    # 격자 그룹 밖의 요소를 지우기 전에 구조를 확인한다.
    head, tail = check_layout(svg, matches)

    by_pos, groups = classify(cells)
    roads = groups["roads"]
    runs = build_path_runs(by_pos)
    today = cells[-1]
    buildings = [cell for cell in cells if cell.kind == "building"]
    # 랜드마크: 옆면 높이가 가장 큰 빌딩. 같으면 가장 최근 날짜.
    landmark = max(buildings, key=lambda c: (c.height, c.day_date)) if buildings else None
    max_week = max(cell.week for cell in cells)
    sunday = week0_sunday(start)

    # 큰 나무를 피할 칸: 산책로 바로 앞(화면 아래) 칸과 빌딩 앞 칸.
    # 빌딩 앞 칸은 화면 아래 왼쪽·오른쪽 이웃 두 칸(정면을 가림)과, 거기에 바로 아래 칸을 더한 세 칸 두 가지다.
    no_tall = _path_blockers(runs)
    front_two = {(b.week + dw, b.day + dd) for b in buildings for dw, dd in ((1, 0), (0, 1))}
    front_three = front_two | {(b.week + 1, b.day + 1) for b in buildings}
    low_cells = (front_three, front_two)
    bounds = Bounds()
    island_svg, clip_d = render_island(origin, max_week, sunday, palette, bounds)

    # 1단계: 지면. 모든 칸의 타일을 뒤→앞 순서로 그리고, 그 위에 도로 표시와 산책로를 얹는다.
    ground = []
    filler_count = 0
    # 주→요일 순서로 훑는다. 기간 밖이라 칸이 없는 자리(첫 주 앞쪽, 마지막 주 뒤쪽)도 섬 윗면이 비어 보이지 않게
    # 그날 계절의 맨 잔디 타일로 채운다. 칸이 아니므로 장식이나 그림자는 없다.
    for week in range(max_week + 1):
        for day in range(DAYS_PER_WEEK):
            cell = by_pos.get((week, day))
            if cell is None:
                gx, gy = lat_point(origin, week, day)
                s = season_of(sunday + timedelta(days=DAYS_PER_WEEK * week + day))
                shade = int(rnd(str(week), str(day), "shade") * 3)
                ground.append(tile_svg(gx, gy, GRASS_THICK, f"g{s}{shade}", f"l{s}", f"r{s}"))
                filler_count += 1
            elif cell.kind == "building":
                letter = TILE_KINDS["pave"][0]
                ground.append(tile_svg(cell.gx, cell.gy, TILE_KINDS["pave"][1], f"g{letter}", f"{letter}l", f"{letter}r"))
            elif cell.kind == "today":
                letter = TILE_KINDS["dirt"][0]
                ground.append(tile_svg(cell.gx, cell.gy, TILE_KINDS["dirt"][1], f"g{letter}", f"{letter}l", f"{letter}r"))
            elif cell.kind == "road":
                name = "plaza" if count_neighbors(cell.pos, roads) == 0 else "road"
                letter, thick = TILE_KINDS[name]
                ground.append(tile_svg(cell.gx, cell.gy, thick, f"g{letter}", f"{letter}l", f"{letter}r"))
            else:
                shade = int(rnd(cell.x, cell.y, "shade") * 3)
                s = cell.season
                ground.append(tile_svg(cell.gx, cell.gy, GRASS_THICK, f"g{s}{shade}", f"l{s}", f"r{s}"))
                if s == 2 and cell.kind == "park":
                    # 가을 공원 칸 바닥은 낙엽이 덮고 있다. 산책로 칸은 길이 깨끗해야 하므로 제외한다.
                    gl = int(rnd(cell.x, cell.y, "ground") * FIXED_VARIANTS["gl"]) % FIXED_VARIANTS["gl"]
                    ground.append(f'<use href="#gl{gl}" x="{n1(cell.gx)}" y="{n1(cell.gy - VSCALE * GRASS_THICK)}"/>')
    lane_d, zebra_all, taxi_at = "", "", {}
    for cell in cells:
        if cell.kind != "road":
            continue
        lane, axis, taxi_axis = road_marks(cell, roads)
        lane_d += lane
        if axis >= 0 and rnd(cell.x, cell.y, "zebra") < CROSSWALK_RATE:
            zebra_all += zebra_d(cell, axis)
        elif taxi_axis >= 0 and rnd(cell.x, cell.y, "taxi") < TAXI_RATE and len(taxi_at) < MAX_TAXIS:
            # 택시는 칸 순서대로 최대 MAX_TAXIS대까지만 둔다.
            taxi_at[cell.pos] = taxi_axis
    if lane_d:
        ground.append(f'<path class="rm" d="{lane_d}"/>')
    if zebra_all:
        ground.append(f'<path class="rz" d="{zebra_all}"/>')
    for run in runs:
        d = path_run_d(run)
        ground.append(f'<path class="pe" d="{d}"/><path class="pf" d="{d}"/>')

    # 2단계: 그림자. 모든 빌딩의 그림자를 한 그룹에 모아 겹쳐도 진해지지 않게 하고, 섬 윗면 안으로 자른다.
    # 빌딩을 먼저 그려 높이를 알아야 하므로 3단계 그림을 만들면서 그림자 경로를 모은다.
    objects, shadows = [], []
    for cell in cells:
        if cell.kind == "building":
            piece, top_y, bottom_y, height_px = render_building(
                cell, palette, cell is landmark, cell is today
            )
            objects.append(piece)
            shadows.append(shadow_d(cell, height_px))
            bounds.add(cell.gx - 18 - TILE_STROKE_PAD, top_y)
            bounds.add(cell.gx + 18 + TILE_STROKE_PAD, bottom_y)
        elif cell.kind == "today":
            objects.append(render_construction(cell, palette, bounds))
        else:
            if cell.kind == "road":
                if cell.pos in taxi_at:
                    objects.append(render_taxi(cell, taxi_at[cell.pos]))
                continue
            piece = render_park_object(cell, no_tall, low_cells, bounds)
            if piece:
                objects.append(piece)
    shadow_group = (
        f'<g class="bs" opacity="{palette["bld_shadow"][1]}" clip-path="url(#isl)">'
        f'<path d="{"".join(shadows)}"/></g>'
        if shadows
        else ""
    )

    # 배경 사각형, 레이더, 통계, 원형 그래프는 버리고 루트·style·격자 그룹만 이어 붙인다.
    result = head + island_svg + "".join(ground) + shadow_group + "".join(objects) + "</g></svg>" + tail

    # 경계 상자에 여백을 더해 정수로 맞춘다. 같은 입력이면 항상 같은 값이다.
    view_x = math.floor(bounds.min_x - CROP_PAD)
    view_y = math.floor(bounds.min_y - CROP_PAD)
    view_w = math.ceil(bounds.max_x + CROP_PAD) - view_x
    view_h = math.ceil(bounds.max_y + CROP_PAD) - view_y
    result, replaced = SVG_SIZE_RE.subn(
        lambda m: f'{m.group(1)} width="{view_w}" height="{view_h}" viewBox="{view_x} {view_y} {view_w} {view_h}"',
        result,
        count=1,
    )
    if replaced != 1:
        raise SystemExit("루트 svg의 크기 속성을 찾지 못했습니다. 액션 출력 형식을 확인하세요.")

    # 원래 style 블록 끝에 꾸밈 CSS를 덧붙이고, 바로 뒤에 반복 도형 정의를 둔다.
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
        + build_defs(palette, clip_d)
        + result[insert_at:]
    )
    verify(result, cell_count + filler_count, len(buildings))
    return result


def _path_blockers(runs: list) -> set:
    """산책로 칸의 바로 앞(화면 아래, +주+요일) 칸 집합. 이 칸의 큰 나무는 길을 가리므로 덤불로 바꾼다."""
    return {(cell.week + 1, cell.day + 1) for run in runs for cell in run["cells"]}


def render_park_object(cell: Cell, no_tall: set, low_cells: tuple, bounds: Bounds) -> str:
    """공원·산책로 칸에 얹는 물체(나무·덤불·꽃·풀, 산책로의 가로등·벤치)를 그리고 경계 상자를 갱신한다."""
    surface = cell.gy - VSCALE * GRASS_THICK
    if cell.kind == "path":
        # 산책로 칸에는 나무를 심지 않는다. 가로등과 벤치만 드물게 둔다.
        roll = rnd(cell.x, cell.y, "furniture")
        if roll < LAMP_RATE:
            kind = "lm"
        elif roll < LAMP_RATE + BENCH_RATE:
            kind = "bn"
        else:
            return ""
        side = 1 if rnd(cell.x, cell.y, "side") < 0.5 else -1
        x = cell.gx + side * 8.5
        y = surface + side * 3.2 + (0.0 if kind == "lm" else 1.0)
        bounds.add(x, y - DECO_HEIGHT[kind])
        return f'<use href="#{kind}" x="{n1(x)}" y="{n1(y)}"/>'
    # 공원 중심부는 나무와 꽃을 더 많이 심는다.
    deco = pick_decoration(
        cell, in_ellipse(cell.week, cell.day, PARK_CORE), cell.pos not in no_tall, low_cells
    )
    if not deco:
        return ""
    cx = cell.gx + (rnd(cell.x, cell.y, "dx") - 0.5) * 10
    cy = surface + (rnd(cell.x, cell.y, "dy") - 0.5) * 4.5
    bounds.add(cx, cy - DECO_HEIGHT[deco[:2]])
    if deco[:2] in TALL_DECO:
        # 나무는 수관이 바람에 살짝 흔들린다. 기준점이 나무 바닥이 되도록 이동 변환을 바깥 그룹에 둔다.
        delay = num(7 * rnd(cell.x, cell.y, "sway"))
        return (
            f'<g transform="translate({n1(cx)} {n1(cy)})">'
            f'<use href="#{deco}" class="sw" style="animation-delay:{delay}s"/></g>'
        )
    return f'<use href="#{deco}" x="{n1(cx)}" y="{n1(cy)}"/>'


def verify(svg: str, tile_count: int, building_count: int) -> None:
    """처리 결과를 다시 파싱해 칸 수가 그대로인지, 글자·레이더 같은 남은 요소나 외부 참조가 없는지 확인한다."""
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as error:
        raise SystemExit(f"처리한 SVG를 파싱하지 못했습니다: {error}")
    forbidden = {
        "script", "foreignobject", "iframe", "object", "embed", "image", "text", "polygon", "line",
        # SMIL 애니메이션은 쓰지 않는다. 움직임은 CSS keyframes만 쓴다.
        "animate", "animatetransform", "animatemotion", "set",
    }
    tiles = buildings = 0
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
        cls = element.get("class") or ""
        if name == "path" and TILE_TOP_RE.match(cls):
            tiles += 1
        if name == "rect" and cls.startswith("cont-top-"):
            buildings += 1
    # 격자 자리마다 지면 타일이 하나씩, 빌딩 칸마다 액션의 윗면 사각형이 하나씩 있어야 한다.
    if tiles != tile_count:
        raise SystemExit(f"처리 뒤 타일이 {tiles}개입니다. 격자 자리는 {tile_count}개여야 합니다.")
    if buildings != building_count:
        raise SystemExit(f"처리 뒤 빌딩이 {buildings}개입니다. 원래 {building_count}개여야 합니다.")
    style = "".join(el.text or "" for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "style")
    if "@keyframes" in style and "prefers-reduced-motion" not in style:
        raise SystemExit("애니메이션에 prefers-reduced-motion 규칙이 없습니다.")


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("사용법: draw_city_park.py <svg 파일>...")
    for name in sys.argv[1:]:
        path = Path(name)
        # 줄바꿈 등 원본 바이트를 바꾸지 않도록 newline=""로 읽고 쓴다.
        original = path.read_text(encoding="utf-8", newline="")
        path.write_text(draw(original), encoding="utf-8", newline="")
        print(f"도시와 섬을 그렸습니다: {path}")


if __name__ == "__main__":
    main()
