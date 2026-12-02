"""성능 테스트: 최소 힙 다익스트라(ShortestRoad) vs 기본 다익스트라(힙 없이 매번 dist 전체를 훑어 최솟값 찾기)
main.py와 같은 방법으로 traffic.db에서 도로 · 속도 · 병원을 꺼내고,
사고 지점 클릭 때 ui.py가 하는 일(find_crossroad → dijkstra → sort_hospitals)을 그대로 돌린다.
확인: ① 두 방식의 병원 순위(순서 · 도착 시간 · 거리)가 같은가  ② 최소 힙 다익스트라는 계획서 2.4 목표 3초 안에 끝나는가
실행 (프로그램을 끈 뒤, traffic.db를 같이 못 연다):
    py -m pytest tests/test_dijkstra_performance.py -s     ← 통과 여부 + 표
    py tests/test_dijkstra_performance.py                  ← 표 + 그래프(tests/dijkstra_compare.png)"""
import os
import random
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # 프로젝트 폴더
sys.path.insert(0, ROOT)
from repository import Repository
from crossroad import Crossroad
from shortest_road import ShortestRoad

N_RUN = 10                                    # 사고 지점을 바꿔 가며 10번
LIMIT = 3                                     # 계획서 2.4 성능 목표: 사고 지점 클릭 후 3초 이내


class BasicShortestRoad(ShortestRoad):
    """ShortestRoad와 그래프 · 병원 정렬 · 경로는 같고, dijkstra만 힙 없이 매번 전체를 훑어 최솟값을 찾는 기본 방식으로 바꾼 것"""

    def dijkstra(self, start):
        graph = self._ShortestRoad__graph     # ShortestRoad가 만든 그래프를 그대로 쓴다
        dist = {start: 0}
        prev = {start: None}
        prev_len = {}
        done = set()
        while True:
            # 힙 대신: 아직 확정 안 된 교차로를 전부 훑어서 시간이 가장 짧은 것을 찾는다
            k, d = None, float("inf")
            for node, t in dist.items():
                if node not in done and t < d:
                    k, d = node, t
            if k is None:                     # 더 꺼낼 교차로가 없으면 끝
                break
            done.add(k)
            # 여기부터는 ShortestRoad.dijkstra와 똑같다
            for u, time_s, length_m in graph.get(k, []):
                nd = d + time_s
                if u not in dist or nd < dist[u]:
                    dist[u] = nd
                    prev[u] = k
                    prev_len[u] = length_m
        # sort_hospitals, make_route가 쓰도록 결과를 똑같이 저장한다
        self._ShortestRoad__dist = dist
        self._ShortestRoad__prev = prev
        self._ShortestRoad__prev_len = prev_len
        self._ShortestRoad__start = start
        return dist


def run_compare():
    """두 방식을 같은 사고 지점에서 N_RUN번 돌려 시간과 결과를 모은다"""
    # main.py와 같은 방법으로 DB에서 꺼낸다
    repo = Repository(os.path.join(ROOT, "traffic.db"))
    points = repo.get_crossroad_points()          # 교차로 (번호, 위도, 경도)
    links = repo.get_links()                      # 도로 구간
    speeds = repo.get_latest_speeds()             # 가장 최근 도로 속도
    hospitals = repo.get_hospitals_for_sort()     # 병원 (hpid, 이름, 교차로, 병상)
    repo.close()

    crossroad = Crossroad(points)
    heap_road = ShortestRoad(links, speeds)           # 최소 힙 다익스트라
    basic_road = BasicShortestRoad(links, speeds)   # 기본 다익스트라
    print(f"\n교차로 {len(points)}개, 도로 {len(links)}개, 속도 {len(speeds)}개, 병원 {len(hospitals)}개")

    # 사고 지점 클릭 흉내: 교차로 위치를 골라 find_crossroad부터 똑같이 돌린다
    random.seed(1)
    clicks = random.sample(points, N_RUN)
    heap_times, basic_times, same_list = [], [], []
    print(f"{'번호':>4} {'사고 교차로':>12} {'갈 수 있는 교차로':>10} {'최소 힙(초)':>10} {'기본(초)':>10} {'병원 순위 같음':>8}")
    for i, (_, lat, lon) in enumerate(clicks, 1):
        node = crossroad.find_crossroad(lat, lon)

        t = time.perf_counter()
        dist = heap_road.dijkstra(node)
        rows_heap = heap_road.sort_hospitals(hospitals)
        heap_times.append(time.perf_counter() - t)

        t = time.perf_counter()
        basic_road.dijkstra(node)
        rows_basic = basic_road.sort_hospitals(hospitals)
        basic_times.append(time.perf_counter() - t)

        same_list.append(rows_heap == rows_basic)   # 병원 순서 · 도착 시간 · 거리까지 같은지
        print(f"{i:>4} {node:>12} {len(dist):>10} {heap_times[-1]:>10.3f} {basic_times[-1]:>10.3f} {str(same_list[-1]):>8}")

    heap_avg = sum(heap_times) / N_RUN
    basic_avg = sum(basic_times) / N_RUN
    print(f"평균  최소 힙 {heap_avg:.3f}초  /  기본 {basic_avg:.3f}초  ->  약 {basic_avg / heap_avg:.0f}배")
    return heap_times, basic_times, same_list


def test_heap_dijkstra_same_result_and_within_3s():
    heap_times, basic_times, same_list = run_compare()
    assert all(same_list)                         # 두 방식의 병원 순위가 전부 같다
    assert max(heap_times) < LIMIT                # 최소 힙 다익스트라는 10번 모두 3초 안에 끝난다


def draw_graph(heap_times, basic_times):
    """사고 지점 번호별 시간을 선 2개로 그려 tests/dijkstra_compare.png로 저장 (matplotlib 필요)"""
    import matplotlib
    matplotlib.use("Agg")                         # 창을 띄우지 않고 그림 파일로만 저장
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter
    plt.rcParams["font.family"] = "Malgun Gothic" # 윈도우 한글 글꼴
    plt.rcParams["axes.unicode_minus"] = False

    x = list(range(1, len(heap_times) + 1))
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(x, heap_times, "o-", color="#2b7bba", label="최소 힙 다익스트라")
    ax.plot(x, basic_times, "o-", color="#808080", label="기본 다익스트라")
    ax.set_yscale("log")                          # 0.1초와 60초를 한 그림에 보이게
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))   # 0.1 · 1 · 10 · 100
    ax.set_ylim(min(heap_times) / 2, max(basic_times) * 3)
    ax.set_xticks(x)
    ax.set_xlabel("사고 지점 번호")
    ax.set_ylabel("시간 (초)")
    ax.set_title("사고 지점별 다익스트라 계산 시간")
    ax.legend(loc="center right")                # 선과 안 겹치게 가운데 오른쪽
    fig.tight_layout()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dijkstra_compare.png")
    fig.savefig(out, dpi=150)
    print(f"{out} 저장")


if __name__ == "__main__":
    heap_times, basic_times, _ = run_compare()
    draw_graph(heap_times, basic_times)