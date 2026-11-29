"""선형 탐색 vs 그리드: 교차로 수(100 · 1,000 · 10,000 · 100,000)에 따른 클릭 1번 시간 비교 그래프
실행: py graph_compare.py   (matplotlib 필요: py -m pip install matplotlib)
결과: 화면에 표가 찍히고, 같은 폴더에 graph_compare.png가 생긴다"""
import math
import random
import time

import matplotlib
matplotlib.use("Agg")                         # 창을 띄우지 않고 그림 파일로만 저장
import matplotlib.pyplot as plt

CELL_LAT = 0.0028                             # 칸 세로 약 311m (crossroad.py와 같은 값)
CELL_LON = 0.0034                             # 칸 가로 약 307m
LAT0, LAT1 = 35.60, 36.02                     # 대구를 감싸는 네모 (위도)
LON0, LON1 = 128.35, 128.78                   # 대구를 감싸는 네모 (경도)
COUNTS = [100, 1000, 10000, 100000]           # 비교할 교차로 수
N_CLICK = 100                                 # 교차로 수마다 클릭 100번 평균


def distance(lat1, lon1, lat2, lon2):
    """하버사인 거리(m) - crossroad.py의 __distance와 같은 식"""
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def cell(lat, lon):
    """칸 번호 (행, 열) - crossroad.py의 __cell과 같은 식"""
    return (int(lat // CELL_LAT), int(lon // CELL_LON))


def linear_search(nodes, lat, lon):
    """수정 전: 모든 교차로와 거리를 잰다"""
    best_id, best_dist = None, None
    for node_id, n_lat, n_lon in nodes:
        d = distance(lat, lon, n_lat, n_lon)
        if best_dist is None or d < best_dist:
            best_id, best_dist = node_id, d
    return best_id


def make_grid(nodes):
    """수정 후 준비: 교차로를 칸 번호별로 담는다"""
    grid = {}
    for node_id, n_lat, n_lon in nodes:
        grid.setdefault(cell(n_lat, n_lon), []).append((node_id, n_lat, n_lon))
    return grid


def grid_search(grid, lat, lon):
    """수정 후: 사고 지점 칸과 둘레 8칸의 교차로만 잰다"""
    best_id, best_dist = None, None
    row, col = cell(lat, lon)
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            for node_id, n_lat, n_lon in grid.get((row + dr, col + dc), []):
                d = distance(lat, lon, n_lat, n_lon)
                if best_dist is None or d < best_dist:
                    best_id, best_dist = node_id, d
    return best_id


def average_ms(search, data, clicks):
    """클릭들을 한 번씩 넣고, 클릭 1번 평균 시간(ms)"""
    start = time.perf_counter()
    for lat, lon in clicks:
        search(data, lat, lon)
    return (time.perf_counter() - start) / len(clicks) * 1000


random.seed(1)
linear_ms, grid_ms = [], []
print("교차로 수 | 선형 탐색(ms) | 그리드(ms) | 몇 배")
for n in COUNTS:
    # 대구 네모 안에 교차로 n개를 무작위로 뿌린다
    nodes = [(i, random.uniform(LAT0, LAT1), random.uniform(LON0, LON1)) for i in range(n)]
    grid = make_grid(nodes)
    clicks = [(random.uniform(LAT0, LAT1), random.uniform(LON0, LON1)) for _ in range(N_CLICK)]
    lm = average_ms(linear_search, nodes, clicks)
    gm = average_ms(grid_search, grid, clicks)
    linear_ms.append(lm)
    grid_ms.append(gm)
    print(f"{n:>9,} | {lm:>13.3f} | {gm:>10.4f} | {lm / gm:>6.0f}")

# 그래프: 가로 · 세로 모두 로그 눈금
from matplotlib.ticker import FuncFormatter

plt.rcParams["font.family"] = "Malgun Gothic"         # Windows 맑은 고딕만 쓴다
plt.rcParams["axes.unicode_minus"] = False
plt.figure(figsize=(7, 4.5))
plt.plot(COUNTS, linear_ms, "o-", label="선형 탐색 (수정 전)")
plt.plot(COUNTS, grid_ms, "s-", label="그리드 (수정 후)")
plt.xscale("log")
plt.yscale("log")
# 눈금을 10⁻¹ 같은 지수 대신 0.1, 1, 10, 1,000처럼 보통 숫자로 쓴다 (− 기호 경고도 없어짐)
plt.gca().xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
plt.gca().yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
plt.xlabel("교차로 수")
plt.ylabel("가장 가까운 교차로 찾기 1번 시간 (ms")
plt.title("교차로 수에 따른 검색 시간")
plt.grid(True, which="both", alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig("graph_compare.png", dpi=150)
print("graph_compare.png 저장")