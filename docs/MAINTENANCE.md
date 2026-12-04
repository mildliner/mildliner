2026-11-17 사용자 승인에 따라 연구자 프로필을 공개한다. 대표 연구와 공동 저자 상세, 프로젝트 5개의 현재 구조는 README와 이 문서의 확인 원칙에 맞춰 유지한다.

# 프로필 유지보수 안내

이 문서는 공개 프로필 콘텐츠, 활동 그래프, 자동 업데이트의 유지 방법을 기록한다. 승인된 연구·프로젝트의 구조나 항목은 근거 확인 없이 변경하지 않는다.

## 연구와 프로젝트 문구

- README의 연구·프로젝트 항목은 확인된 제목, 기여, 발표 상태를 기준으로 고친다. 사용자 제공 역할과 공동 논문에 적힌 기여는 서로 다른 정보로 기록한다.
- 연구는 대표 9건을 본문에 두고, 저자 순서가 확인된 공동 저자 연구는 저널·국제 학회·국내 학회별 접기 영역에 구분한다. 새 항목을 더할 때는 연구실 공식 목록과 가능한 공식 출판사·학회 원문에서 제목, 전체 저자 순서, 발표처, 연도와 상태를 대조한다. 불확실한 항목을 대표 연구로 옮기거나 완료 상태로 추정하지 않는다.
- 프로젝트는 AlimExpress, Invisible Hand, Redirect, cs-on-the-go, Sophie의 5개다. 본인 역할과 팀 전체 서비스·산출물을 분리해 적고, 비공개 저장소의 세부사항을 쓰지 않는다. 확인된 공개 이미지 4개는 `assets/projects/`에 보관한다. 이미지를 바꾸면 실제 공개 원본과 프로젝트 연관성을 확인하고, 출처를 [ASSETS.md](ASSETS.md)에 기록한다. Redirect는 확인된 공개 이미지가 없어 텍스트로 유지한다.
- WISA는 Poster, EBISION은 Oral로 표기한다. CISC-W26은 공식 안내상 2026년 10월 28~30일 개최되었다. D2는 연구실 목록에 Oral로 올라 있지만, 개별 논문의 실제 발표 여부는 사용자 확인 중이다. 행사 개최 사실만으로 Presented라고 쓰지 않는다. J2 상태는 별도 확인 전 Accepted로 유지한다.
- MobiSec 2026 항목은 `Poster · Accepted`로 유지한다. 논문 상태가 다른 기록을 하나의 게재 편수로 합치지 않는다.
- I2의 EBISION 2025 논문은 학회 개최 연도(2025), Springer의 온라인 공개일(2026년 8월 2일), 최종 인용 연도(2027)를 구분한다. 권 786, 111–125쪽이다. Springer 페이지와 Crossref 메타데이터를 2026년 11월 16일 확인했다: [공식 Springer 챕터](https://link.springer.com/chapter/10.1007/978-3-032-26616-3_8), [Crossref 메타데이터](https://api.crossref.org/works/10.1007/978-3-032-26616-3_8).
- IEEE·IEICE 등 주최기관의 상태나 개인 역할을 추측하지 않는다. 외부 참고 자료와 본인의 과거 실적을 분명히 구분한다.
- 개인 검토 노트와 민감 정보는 공개 문서에 쓰지 않는다. 필요한 로컬 메모는 저장소의 `.local/` 아래에만 둔다.

## 그래프 모양과 색상

`assets/activity-settings.json`은 공식 액션의 `Settings[]` 형식이다. 각 항목의 `type`은 그래프 종류, `fileName`은 생성 파일명이다. `backgroundColor`는 배경, `foregroundColor`와 `strongColor`·`weakColor`는 텍스트 계열, `radarColor`와 `contribColors`는 그래프 강조색과 기여 단계 색상이다. `growingAnimation: false`는 애니메이션을 끈다. 배열에는 라이트 출력과 다크 출력이 각각 한 설정으로 들어 있다.

오각형(레이더) 그래프의 눈금은 액션 안에 1·10·100·1K·10K 로그 척도로 고정되어 있다. 이 척도에서는 기여 수가 작으면 다각형이 중심에 몰린다. 워크플로는 생성 직후 `scripts/rescale_radar.py`로 다각형 좌표와 눈금 라벨을 1·3·5·10·20+ 척도로 다시 쓴다. 눈금 사이는 직선으로 보간하고 20 이상은 최외곽에 고정한다. 0은 원래처럼 첫 링 안쪽에 둔다. 각 축의 실제 값은 축 이름의 툴팁(`<title>`)에 그대로 남는다. 눈금을 바꾸려면 스크립트의 `TICKS`와 `NEW_LABELS`를 함께 고친다.

전체 그래프에는 왼쪽 아래에 언어 원형 그래프가 함께 그려진다. 이 그래프만 끄는 설정은 액션에 없다. 워크플로는 `scripts/remove_language_pie.py`로 생성된 SVG에서 원형 그래프 그룹을 지운다. 다른 요소의 위치는 그대로이므로 그 자리는 빈 공간으로 남는다.

3D 격자는 생성 직후 `scripts/draw_city_park.py`로 "한가운데 센트럴 파크가 있는 도시"로 꾸민다. 이 단계는 레이더·원형 그래프 후처리 뒤, 커밋 앞에 실행하며 격자 칸만 건드린다. 격자 밖 배경, 레이더 그래프, 글자, 원형 그래프를 지운 빈 공간은 그대로다.

- 기여가 있는 칸(N=1~4)은 빌딩이다. 면 색은 액션의 파랑 단계색(`cont-*-N`)을 그대로 쓰고, 옆면에 창문 줄(높이에 비례)과 일부 불 켜진 창, 윗면에 옥상 상자(단계 3 이상은 안테나)를 그린다. 칸 위치, 기여 단계, 높이 순서는 그대로이고 모든 빌딩 높이에 같은 배율(`BUILDING_SCALE`, 현재 2.2)만 곱한다. 배율을 키울 때는 높은 빌딩이 위쪽 레이더 그래프와 글자를 가리지 않는지 확인한다.
- 기여가 없는 칸(N=0)은 잔디 판이다. 나무, 덤불, 꽃무리, 풀을 드문드문 얹는다. 격자 좌표(주·요일)에 고정한 공원 중심부 타원(`PARK_CORE`) 안에는 나무와 꽃이 더 많다.
- 장식은 칸 좌표 문자열을 `hashlib`로 해시해 정한다. 같은 기여 데이터면 매번 같은 결과가 나오므로 변경이 없을 때 커밋이 생략된다. 파이썬 내장 `hash()`는 실행마다 값이 바뀌어 쓰지 않는다.
- 색상은 SVG의 `.fill-bg`로 라이트·다크 테마를 판별해 테마별 팔레트를 쓴다. 초록 잔디와 작은 꽃색은 이 그래프에만 허용된 파랑 한 가지 규칙의 예외다. 반복 도형은 `<defs>`와 내부 `<use href="#...">`로 줄이며 외부 참조, script, `foreignObject`, `on*` 속성은 쓰지 않는다.
- 스크립트는 `<defs id="city-park-defs">` 표식으로 이미 꾸민 파일을 알아보고 다시 넣으면 바꾸지 않는다. (주, 요일)은 칸 순번이 아니라 좌표로 구하므로 첫 주가 7칸보다 적거나 54주가 되어도 같은 칸은 같은 공원 중심부 판정을 받는다. 칸 구조나 좌표가 격자와 맞지 않거나, 같은 (주, 요일)이 겹치거나, 칸이 350개 미만 378개 초과면 `SystemExit`로 실패하며, 처리 결과는 XML로 다시 파싱해 확인한다.

색상을 바꿀 때는 빌딩 면의 파랑 한 가지 계열을 유지하고, 라이트·다크 배경 모두에서 텍스트 대비가 충분한지 확인한다. 이 설정은 한 그래프의 테마 변형 두 개만 생성한다. PNG나 별도 통계 카드를 추가하지 않는다.

README에는 확인을 마친 기존 라이트·다크 SVG를 테마별 `picture`로 표시한다. 그래프 이미지를 새로 만들거나 통계 카드·다른 테마 변형을 추가하지 않는다. SVG는 승인된 workflow만 관리하며, 본문 그래프 구조와 원본 기여 데이터의 의미를 임의로 바꾸지 않는다.

## 자동화 실행과 확인

워크플로는 매시 17분과 47분(UTC, KST도 분은 동일)에 30분 간격으로 예약되며 하루 48회 실행을 계획한다. 정각의 혼잡은 피하지만 GitHub 예약 실행은 부하에 따라 지연되거나 누락될 수 있다. 원본 기여 집계와 이미지 캐시에도 지연이 있을 수 있으므로 30분 이내 반영을 보장하지 않는다. 공개 저장소의 표준 `ubuntu-latest` GitHub 호스팅 러너 사용은 무료다. 출력이 이전 SVG와 같으면 새 커밋을 생략한다. 공개 저장소에서 60일 동안 저장소 활동이 없으면 예약 워크플로가 자동 비활성화될 수 있다. 수동 실행 명령은 다음과 같다.

```sh
# 프로필 저장소에서 그래프 업데이트 워크플로를 수동으로 시작한다.
gh workflow run profile-3d.yml --repo mildliner/mildliner
```

실행 목록과 최신 실행을 확인한다.

```sh
# 최근 그래프 업데이트 실행의 상태를 확인한다.
gh run list --workflow profile-3d.yml --repo mildliner/mildliner --limit 5
```

특정 실행의 실패 로그를 확인한다.

```sh
# 지정한 실행 ID의 실패 단계 로그를 확인한다.
gh run view <run-id> --repo mildliner/mildliner --log-failed
```

생성 단계는 `assets/activity-light.svg`와 `assets/activity-dark.svg`만 검사하고 옮긴다. 변경이 없으면 커밋을 생략한다. 변경이 있으면 해당 두 경로만 stage하고 봇 계정으로 커밋한다. 같은 브랜치의 최신 원격 커밋 위에 rebase한 뒤 일반 push를 수행하므로 강제 덮어쓰기를 하지 않는다. 충돌이나 보호 규칙으로 실패하면 해당 실행 로그를 보고 수동 검토한다. 워크플로가 자기 자신을 변경하지 않으며, 반복 실행 루프를 만들지 않는다.

기본 `GITHUB_TOKEN`만 사용하고 개인 토큰을 저장하지 않는다. 토큰 권한은 그래프 파일을 커밋하기 위한 `contents: write`뿐이다.

## 액션 버전 갱신

액션 버전을 바꾸기 전 공식 저장소의 릴리스와 태그가 가리키는 커밋을 확인한다. 태그 문자열만 쓰지 말고 릴리스 버전 주석과 전체 커밋 SHA를 함께 고정한다. 액션의 입력, 출력 파일 경로, Node 런타임 변경사항을 공식 문서에서 확인하고 이 문서의 설명도 함께 갱신한다. `scripts/rescale_radar.py`, `scripts/remove_language_pie.py`, `scripts/draw_city_park.py`는 액션의 SVG 출력 형식에 맞춘 패턴을 쓴다. 액션을 갱신한 뒤 수동 실행으로 세 후처리 단계가 통과하는지 확인한다.

- [프로필 그래프 액션 릴리스](https://github.com/yoshi389111/github-profile-3d-contrib/releases)
- [프로필 그래프 액션 공식 사용법](https://github.com/yoshi389111/github-profile-3d-contrib)
- [actions/checkout 릴리스](https://github.com/actions/checkout/releases)
- [GitHub 예약 워크플로 안내](https://docs.github.com/actions/using-workflows/events-that-trigger-workflows#schedule)
- [GitHub Actions 요금 및 사용량](https://docs.github.com/en/actions/concepts/billing-and-usage)
- [GitHub 공개 저장소 비활성 워크플로 정책](https://docs.github.com/actions/using-workflows/disabling-and-enabling-a-workflow#disabling-a-workflow)

현재 워크플로는 `actions/checkout` v7.0.1 (`3d3c42e5aac5ba805825da76410c181273ba90b1`)과 `github-profile-3d-contrib` v0.9.3 (`7d95e7d4cdc028dd1e1cbd957d65f35efb12ae39`)를 사용한다.
