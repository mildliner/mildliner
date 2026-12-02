"""활동 그래프 SVG에서 왼쪽 아래의 언어 원형(파이) 그래프를 지운다.

github-profile-3d-contrib 액션의 전체 그래프(type: normal)는 3D 기여 그래프,
레이더 그래프, 언어 원형 그래프를 함께 그리며 원형 그래프만 끄는 설정이 없다.
그래서 생성된 SVG에서 원형 그래프 그룹(<g transform="translate(40, 520)">)만 잘라 낸다.
나머지 요소의 위치는 바꾸지 않으므로 원형 그래프 자리는 빈 공간으로 남는다.

사용법: python3 scripts/remove_language_pie.py assets/activity-light.svg assets/activity-dark.svg
"""

import re
import sys
from pathlib import Path

# 액션이 원형 그래프를 놓는 위치(x=40, y=850-260-70). 액션을 업데이트하면 다시 확인해야 한다.
PIE_START = '<g transform="translate(40, 520)">'
# 원형 그래프 조각(<path ... stroke-width="2px"><title>언어 개수</title>)의 흔적.
# 그룹을 못 찾았는데 이 흔적이 남아 있으면 출력 형식이 바뀐 것이므로 실패시킨다.
PIE_SLICE_RE = re.compile(r'class="stroke-bg" stroke-width="2px"><title>')
G_TAG_RE = re.compile(r"<g[\s>]|</g>")


def remove_pie(svg: str) -> str:
    count = svg.count(PIE_START)
    if count == 0:
        if PIE_SLICE_RE.search(svg):
            raise SystemExit("원형 그래프 그룹 위치가 예상과 다릅니다. 액션 출력 형식을 확인하세요.")
        # 이미 지운 파일을 다시 처리한 경우다. 결과가 같도록 그대로 둔다.
        return svg
    if count != 1:
        raise SystemExit(f"원형 그래프 그룹이 {count}개 있습니다. 출력 형식을 확인하세요.")

    start = svg.index(PIE_START)
    # 안쪽에 <g>가 중첩되어 있으므로 여는/닫는 태그 수를 세어 짝이 맞는 </g>를 찾는다.
    depth = 0
    for tag in G_TAG_RE.finditer(svg, start):
        depth += -1 if tag.group() == "</g>" else 1
        if depth == 0:
            return svg[:start] + svg[tag.end():]
    raise SystemExit("원형 그래프 그룹의 닫는 태그를 찾지 못했습니다.")


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("사용법: remove_language_pie.py <svg 파일>...")
    for name in sys.argv[1:]:
        path = Path(name)
        # 줄바꿈 등 원본 바이트를 바꾸지 않도록 newline=""로 읽고 쓴다.
        original = path.read_text(encoding="utf-8", newline="")
        path.write_text(remove_pie(original), encoding="utf-8", newline="")
        print(f"언어 원형 그래프를 지웠습니다: {path}")


if __name__ == "__main__":
    main()
