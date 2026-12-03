# heapq: 가장 작은 값을 빨리 꺼내는 '최소 힙'. 다익스트라에서 지금까지 가장 빠른 교차로를 꺼낼 때 쓴다
#🌠 heapq는 최소 힙 자료구조: 부모의 값 <= 자식의 값
#🌠 heapq는 넣기 · 꺼내기 시간 복잡도 O(log N)


import heapq


class ShortestRoad:
    #🌠 속도 제한: 1~150km/h, 비정상적인 속도 데이터를 걸러내기 위해서
    MIN_SPEED = 1
    MAX_SPEED = 150

    #⭐ __init__: 도로 리스트와 속도로 인접 리스트 graph를 만드는 생성자
    def __init__(self, links, speeds):

        #🪐 인접 리스트 (방향 그래프: f_node -> t_node 한쪽 방향) self.__graph
        #⭐ self.__graph: 교차로마다 '갈 수 있는 다음 교차로, 걸리는 시간(초), 길이(m)'를 모아 둔 딕셔너리
        self.__graph = {}  #🌠 예: {"A" : [("B", 10, 100), ("C", 20, 200)], "B": [("C", 5, 50)], "C": []}
        #⭐ self.__dist: 사고 지점부터 대구 모든 갈 수 있는 교차로의 누적 시간을 저장하는 딕셔너리
        self.__dist = {}  #🌠 예: {"A":0, "B": 10, "C": 20} 자기 자신도 저장
        #⭐ self.__prev: 바로 이전 교차로를 저장하는 딕셔너리
        self.__prev = {}  #🌠 예: {"A": None, "B": "A", "C": "B"}  A->B->C
        #⭐ self.__prev_len: 이전 구간의 길이를 저장하는 딕셔너리
        self.__prev_len = {}  #🌠 예: {"B": 100, "C": 50}  A->B 길이 100m, B->C 길이 50m
        #⭐ self.__start: 다익스트라를 시작한 교차로
        self.__start = None
        # API 속도가 있는 구간 (출발 교차로, 도착 교차로). 경로 색에서 「정보 없음」을 가를 때 쓴다
        self.__api_edge = set()

        # 속도 리스트를 {도로 번호: 속도} 딕셔너리로 바꾸면 도로마다 바로 찾을 수 있다
        speed_by_link = {link_id: spd for link_id, spd in speeds}
        # 도로 구간 하나씩 본다. f_node(출발) -> t_node(도착) 방향이 있다
        for link_id, f_node, t_node, length_m, max_spd in links:
            # 속도 API 값이 없으면 제한 속도(max_spd)를 쓴다.
            speed = speed_by_link.get(link_id, max_spd)
            if speed is None or not (self.MIN_SPEED <= speed <= self.MAX_SPEED):
                continue       # 속도가 1~150km/h 밖인 도로는 graph에 넣지 않는다.
            # 도로의 가중치 = 이 도로를 지나는 데 걸리는 시간(초). 거리가 아니라 시간으로 계산한다
            time_s = self.passway_time(length_m, speed)
            # setdefault: f_node 키가 없으면 빈 리스트를 만들고, 있으면 그대로 쓴 뒤 도로 하나를 추가한다
            self.__graph.setdefault(f_node, []).append((t_node, time_s, length_m))
            if link_id in speed_by_link:
                self.__api_edge.add((f_node, t_node))
            # 도착 교차로도 키를 만들어 둔다. 나가는 도로가 없는 막다른 교차로도 graph에 있어야 오류가 안 난다
            self.__graph.setdefault(t_node, [])

    #⭐ passway_time: 도로 한 구간의 길이와 통행 속도를 이용해서 해당 구간을 통과하는 데 걸리는 시간(가중치)을 계산하는 함수
    def passway_time(self, length, speed):
        return length / (speed * 1000 / 3600)

    #⭐ dijkstra: dist 딕셔너리 {교차로: 최소 시간(초)} 반환
    def dijkstra(self, start):
        # dist: 사고 교차로에서 각 교차로까지 지금까지 찾은 최소 시간(초). 출발점은 0초
        dist = {start: 0}
        # prev: 그 최소 시간으로 올 때 바로 앞 교차로. 나중에 경로를 거꾸로 따라가는 데 쓴다
        prev = {start: None}
        # prev_len: 바로 앞 교차로에서 오는 도로의 길이(m). 병원까지 총 거리를 구할 때 더한다
        prev_len = {}
        # heap: (걸린 시간, 교차로) 튜플. heappop은 시간이 가장 작은 튜플을 꺼낸다
        heap = [(0, start)]
        # done: 이미 최소 시간이 확정된 교차로. 같은 교차로를 두 번 처리하지 않는다
        done = set()
        while heap:
            # 아직 처리하지 않은 교차로 중 시간이 가장 짧은 것을 꺼낸다
            d, k = heapq.heappop(heap)
            # 같은 교차로가 heap에 여러 번 들어 있을 수 있어서, 이미 확정된 것은 건너뛴다
            if k in done:
                continue
            done.add(k)
            # k에서 갈 수 있는 이웃 교차로 u를 하나씩 본다 (나가는 도로가 없으면 빈 리스트)
            for u, time_s, length_m in self.__graph.get(k, []):
                # k를 거쳐 u로 가는 새 후보 시간
                nd = d + time_s
                # u를 처음 보거나 기존보다 더 빠르면 기록을 새로 쓰고 heap에 넣는다. 이것이 다익스트라의 핵심이다
                if u not in dist or nd < dist[u]:
                    dist[u] = nd
                    prev[u] = k
                    prev_len[u] = length_m
                    heapq.heappush(heap, (nd, u))
        # 결과를 객체에 저장해 둔다. sort_hospitals, make_route가 나중에 쓴다
        self.__dist, self.__prev, self.__prev_len, self.__start = dist, prev, prev_len, start
        return dist
    #⭐ sort_hospitals: 병원마다 도착 시간 · 거리 · 교차로 수를 담아서 정렬하는 함수
    def sort_hospitals(self, hospitals):
        # dijkstra를 먼저 부르지 않았으면 계산 결과가 없으므로 오류를 낸다
        if self.__start is None:
            #🌠 raise는 throw와 비슷한 역할 (예외 던지기)
            raise ValueError("dijkstra를 먼저 불러야 합니다")
        #⭐ rows: 병원 정보 + 다익스트라 계산 결과인 예상 도착 시간 + 경로 길이 정보를 담는 임시 리스트
        rows = []
        for hpid, name, node_id, beds in hospitals:
            if node_id not in self.__dist:
                continue       # 갈 수 없는 병원은 목록에서 뺀다.
            # 사고 교차로에서 병원 교차로까지 지나는 교차로 순서
            route = self.make_route(node_id)
            # 초를 분으로 바꾼다
            eta_min = self.__dist[node_id] / 60
            # 첫 교차로(사고 지점)는 오는 도로가 없으므로 route[1:]부터 도로 길이를 더한다. 사고 교차로=병원 교차로면 0m
            distance_m = sum(self.__prev_len[n] for n in route[1:])
            rows.append((hpid, name, beds, eta_min, distance_m, len(route)))
        # 병상이 있으면 0, 없거나 모르면(None) 1. 이 값으로 정렬하면 병상 있는 병원이 앞에 온다
        #🌠 lambda는 이름 없는 한 줄 함수 만들기
        no_bed = lambda r: 0 if (r[2] is not None and r[2] > 0) else 1
        # 1순위는 병상 유무, 2순위는 도착 시간(분) 오름차순, 3순위는 거리 오름차순
        rows.sort(key=lambda r: (no_bed(r), r[3], r[4]))
        return rows

    #⭐ make_route: prev를 거슬러 올라가 사고 교차로 → 병원 교차로 경로를 만드는 함수
    def make_route(self, hospital_node):
        #🌠 not in: 왼쪽이 오른쪽 안에 없으면 True
        if hospital_node not in self.__dist:
            return []
        route = []
        node = hospital_node
        # prev를 따라 거슬러 올라간다. 출발점의 prev는 None이라 거기서 멈춘다
        while node is not None:
            route.append(node)
            node = self.__prev[node]
        # 병원에서 사고 지점 방향으로 모았으므로 뒤집어서 '사고 -> 병원' 순서로 만든다
        route.reverse()
        return route

    #⭐ edge_info: 경로의 한 구간 a → b의 (통행 시간(초), 속도(km/h), API 속도가 있는지) 반환
    def edge_info(self, a, b):
        # 다익스트라가 b에 a를 거쳐 왔으므로, 두 누적 시간의 차가 이 구간의 가중치(통행 시간)다
        if a not in self.__dist or b not in self.__dist:
            return 0, None, False          # 지금 사고 지점에서 계산하지 않은 교차로면 0초 · 정보 없음 (오류 방지)
        time_s = self.__dist[b] - self.__dist[a]
        length_m = self.__prev_len[b]
        # 속도(km/h) = 길이(m) ÷ 시간(초) × 3.6
        speed = length_m / time_s * 3.6 if time_s > 0 else None
        return time_s, speed, (a, b) in self.__api_edge
