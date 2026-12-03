import csv, time
# 맨 위 폴더에서 py tools/파일이름.py로 실행해도 service 폴더를 찾도록 프로젝트 폴더를 경로에 넣는다
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from service.crossroad import Crossroad

# 교차로 목록 읽기 (node.csv)
nodes = []
with open("data/node.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        nodes.append((int(r["node_id"]), float(r["lat"]), float(r["lon"])))

c = Crossroad(nodes)

#⭐ measure: 같은 위치로 find_crossroad를 times번 불러 한 번 평균 시간을 출력하는 함수
def measure(lat, lon, times=50):
    start = time.perf_counter()          # 시작 시각
    for _ in range(times):
        result = c.find_crossroad(lat, lon)
    end = time.perf_counter()            # 끝 시각
    avg = (end - start) / times          # 한 번 평균(초)
    print(f"({lat}, {lon}) 결과 {result}, 평균 {avg:.5f}초")

measure(35.871, 128.601)   # 대구시청
measure(35.815, 128.585)   # 앞산 쪽 산속 (-2)
