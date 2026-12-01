"""활동 그래프 SVG의 오각형(레이더) 눈금을 1·3·5·10·20+로 다시 그린다.

github-profile-3d-contrib 액션은 레이더 눈금을 1·10·100·1K·10K 로그 척도로
고정해 두었고 설정으로 바꿀 수 없다. 기여 수가 작으면 다각형이 중심에 몰리므로,
생성된 SVG에서 다각형 좌표와 눈금 라벨만 새 척도로 고쳐 쓴다.
점선 링·축·글자 위치 등 나머지 요소는 그대로 둔다.

사용법: python3 scripts/rescale_radar.py assets/activity-light.svg assets/activity-dark.svg
"""

import math
import re
import sys
from pathlib import Path

# 각 링(안쪽부터 1~5번째)에 대응하는 값. 링 사이는 직선으로 보간한다.
TICKS = (1, 3, 5, 10, 20)
# 링 라벨. 마지막 눈금 이상은 최외곽 링에 고정되므로 "+"를 붙인다.
NEW_LABELS = ("1", "3", "5", "10", "20+")
# 액션이 생성하는 원래 라벨. 이미 변환된 파일을 다시 처리해도 결과가 같도록 둘 다 허용한다.
OLD_LABELS = ("1", "10", "100", "1K", "10K")

# 눈금 라벨 <text>. 액션 출력 형식에 맞춘 패턴이라 액션을 업데이트하면 다시 확인해야 한다.
LABEL_RE = re.compile(
    r'(<text style="font-size: [\d.]+px;" text-anchor="start" dominant-baseline="auto" '
    r'x="[\d.]+" y="(-[\d.]+)" class="fill-weak">)([^<]*)(</text>)'
)
# 축 이름 아래 <title>에 실제 기여 수가 들어 있다 (Commit, Issue, PullReq, Review, Repo 순).
AXIS_VALUE_RE = re.compile(r'<g class="axis">.*?<title>(\d+)</title></text></g>')
RADAR_RE = re.compile(r'(<polygon class="radar" points=")([^"]*)(")')


def to_level(value: int) -> float:
    """기여 수를 링 단위(0.8~5)로 바꾼다."""
    # 0은 원래 액션과 같이 첫 링 안쪽(0.8)에 두어 다각형이 한 점으로 뭉치지 않게 한다.
    if value < TICKS[0]:
        return 0.8
    if value >= TICKS[-1]:
        return float(len(TICKS))
    for i in range(len(TICKS) - 1):
        low, high = TICKS[i], TICKS[i + 1]
        if value < high:
            return i + 1 + (value - low) / (high - low)
    raise AssertionError("도달할 수 없는 분기")


def fmt(number: float) -> str:
    """액션의 toFixed처럼 소수 둘째 자리로 반올림하고 불필요한 0과 -0을 없앤다."""
    rounded = round(number, 2) + 0.0
    return f"{rounded:.2f}".rstrip("0").rstrip(".")


def rescale(svg: str) -> str:
    labels = LABEL_RE.findall(svg)
    texts = tuple(match[2] for match in labels)
    if len(labels) != 5 or texts not in (OLD_LABELS, NEW_LABELS):
        raise SystemExit(f"레이더 눈금 라벨을 찾지 못했습니다: {texts}")
    values = [int(v) for v in AXIS_VALUE_RE.findall(svg)]
    if len(values) != 5 or len(RADAR_RE.findall(svg)) != 1:
        raise SystemExit("레이더 축 값 5개 또는 다각형 1개를 찾지 못했습니다.")

    # 가장 바깥 라벨의 y 좌표가 최외곽 링의 반지름이다.
    radius = -float(labels[-1][1])
    levels = len(TICKS)
    points = []
    for i, value in enumerate(values):
        # 액션과 같은 방식으로 12시 방향부터 시계 방향으로 축을 배치한다.
        angle = i / len(values) * 2 * math.pi
        r = radius * to_level(value) / levels
        points.append(f"{fmt(r * math.sin(angle))},{fmt(-r * math.cos(angle))}")

    svg = RADAR_RE.sub(lambda m: m.group(1) + " ".join(points) + m.group(3), svg)
    new_label = iter(NEW_LABELS)
    return LABEL_RE.sub(lambda m: m.group(1) + next(new_label) + m.group(4), svg)


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("사용법: rescale_radar.py <svg 파일>...")
    for name in sys.argv[1:]:
        path = Path(name)
        # 줄바꿈 등 원본 바이트를 바꾸지 않도록 newline=""로 읽고 쓴다.
        original = path.read_text(encoding="utf-8", newline="")
        path.write_text(rescale(original), encoding="utf-8", newline="")
        print(f"레이더 눈금을 다시 그렸습니다: {path}")


if __name__ == "__main__":
    main()
