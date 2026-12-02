"""main - 프로그램 시작 흐름 (계획서 3.4.2 핵심 프로세스 흐름도 60쪽, README 4.1). 오은찬 담당."""
# csv: 아래 except에서 csv.Error를 잡으려고 가져온다
import csv
# sys: sys.exit(1)로 프로그램을 오류 종료할 때 쓴다
import sys
# time: 시작 준비에 몇 초 걸렸는지 잰다 (기준 5초 이내)
import time
# tkinter: 960×650 창 하나를 만든다. 모든 화면이 이 창 안에서 바뀐다
import tkinter as tk

# 아래 import들은 모두 우리 프로젝트의 클래스 파일이다. main.py가 이들을 만들어 서로 연결한다
from repository import Repository
from road_api import RoadApi
from hospital_api import HospitalApi
from crossroad import Crossroad
from shortest_road import ShortestRoad
from hospital_search import HospitalSearch
from save import Save
from past_route_manager import PastRouteManager
# 화면: 안내 문구 · 경고창(Message), 메인 화면(StartUi), 지도 화면(Ui)
from page_tinker.message import Message
from page_tinker.start_ui import StartUi
from page_tinker.ui import Ui

#🌙병원을 교차로로 이동하는 함수 
def attach_nodes(rows, crossroad):
    #⭐rows: api에서 가져온 병원 전체 데이터 🌠(hpid, name, lat, lon, node_id, addr, tel, beds)
    result = []
    # 병원은 지도에는 진짜 위치로 두고, 경로 계산용으로만 가장 가까운 교차로 번호를 붙인다
    for hpid, name, lat, lon, node_id, addr, tel, beds in rows:
        # 사고 지점 찾기에 쓰는 같은 메소드를 병원 위치에도 쓴다
        node = crossroad.find_crossroad(lat, lon)
        # -1(대구 밖) 또는 -2(300m 밖)이면 None으로 두어 경로 계산에서 뺀다
        result.append((hpid, name, lat, lon, None if node in (-1, -2) else node, addr, tel, beds))
    #⭐ result: 교차로 번호를 붙이고 DB에 저장함   
    return result #🌠(병원ID, 이름, 위도, 경도, 교차로ID, 주소, 전화번호, 병상수)

#🌙 프로그램 시작 시 필요한 데이터를 수집·가공·저장하고, 그리드와 다익스트라를 사용할 수 있도록 객체를 준비하는 함수
def prepare(repo, road_api, hospital_api):
    #⭐ message 경고 문구 튜플을 넣는 리스트
    messages = []

    #도로망 CSV를 못 읽으면 RoadApi가 더미 CSV를 읽는다  더미도 없으면 안내 후 종료
    try:
        #🌠 csv에서 교차로, 간선, 더비 여부를 가져온다.
        nodes, links, road_dummy = road_api.load_node_link()
    except (OSError, ValueError, KeyError, csv.Error):
        return None, [Message.NO_ROAD]
    if road_dummy:
        messages.append(Message.ROAD_DUMMY)

    #⭐ DB에 CSV에서 가져온 교차로 28,441개와 도로 구간 40,914개의 정보 저장
    repo.save_road(nodes, links)
    #⭐DB에서 교차로 전체(번호, 위도, 경도)로 Crossroad 객체 선언-> 🌠생성자 호출
    crossroad = Crossroad(repo.get_crossroad_points())

    #🌠 병원 api에서 병원 정보는 rows에 가고 검사는 hospital_dummy에서한다
    # 병원 API를 부른다. 실패하면 hospital_dummy가 True가 된다
    rows, hospital_dummy = hospital_api.load_hospitals()
    if not hospital_dummy:
        repo.save_hospitals(attach_nodes(rows, crossroad))
    else:
        if repo.get_hospitals():
            messages.append(Message.HOSPITAL_SAVED)                # 지난번에 저장한 병원을 쓴다
        elif rows:
            messages.append(Message.HOSPITAL_DUMMY)                # 더미 병원을 저장해서 쓴다
            repo.save_hospitals(attach_nodes(rows, crossroad))
        else:
            messages.append(Message.NO_HOSPITAL)
            return None, messages
    #🌠 속도 api에서 속도 정보는 speeds에 가고 검사는 speed_dummy에서한다
    # 도로 속도 API를 부른다. 성공하면 DB에 저장한다 (같은 시각 속도가 이미 있으면 save_speeds가 다시 넣지 않는다)
    speeds, collected_at, speed_dummy = road_api.load_speeds()
    if speed_dummy:
        # 저장된 속도가 있으면 그것으로, 없으면 제한 속도(가상 속도)로 계산한다
        messages.append(Message.SPEED_SAVED if repo.get_latest_speeds() else Message.SPEED_DUMMY)
    else:
        repo.save_speeds(speeds, collected_at)

    # DB에서 꺼낸 도로 목록과 가장 최근 속도로 그래프를 만든다. 속도가 없는 도로는 ShortestRoad가 제한 속도를 쓴다
    
    road = ShortestRoad(repo.get_links(), repo.get_latest_speeds())

    # 화면(Ui)이 쓸 객체들을 사전 하나로 묶어 넘긴다
    hospital_search = HospitalSearch(repo)         # 지도 화면 검색과 과거 경로 화면이 같은 객체를 쓴다
    parts = {
        "repo": repo,
        "crossroad": crossroad,                    # FR-01 사고 지점 → 교차로
        "road": road,                              # FR-01 · 02 다익스트라, 병원 정렬, 경로
        "hospital_search": hospital_search,        # FR-05
        "save": Save(repo),                        # FR-03
        "past_route": PastRouteManager(repo, hospital_search),   # FR-04
        "road_api": road_api,                      # D-22 60초마다 도로 속도 다시 받기
        "hospital_api": hospital_api,              # D-22 60초마다 병상 다시 받기
    }
    return parts, messages

#🌙프로그램 전체의 시작부터 종료까지 실행 흐름을 관리하는 함수
def main():
    
    #⭐ root는 Tkinter 프로그램의 기본 창 객체를 저장하는 변수 
    root = tk.Tk()#🌠 기본창
    root.title(Message.TITLE)#🌠 제목
    root.geometry("960x650")#🌠 창크기
    root.resizable(False, False)#🌠 창크기 고정
    Message.root = root          # 경고창 · 2초 안내를 띄울 창

    # 1. 프로그램 시작: traffic.db를 열고 테이블 7개를 만든다 (이미 있으면 그대로 둔다)
    repo = Repository("traffic.db")
    state = {"parts": None}                # load가 만든 parts를 open_map이 쓴다

    def open_map():
        """메인 화면을 누르면 StartUi가 부른다 지도 화면을 연다"""
        Ui(root, state["parts"]).show()

    start = StartUi(root, on_start=open_map)
    start.show()

    def load():
        """2~6. 데이터 준비 → 안내를 경고창으로 하나씩 → 메인 화면 클릭 받기 """
        begin = time.time()
        parts, messages = prepare(repo, RoadApi(), HospitalApi())
        state["parts"] = parts
        print(f"시작 준비 완료: {time.time() - begin:.1f}초 (기준 5초 이내)")

        def show_next(i):
            if i < len(messages):
                first, second = messages[i]
                last = (i == len(messages) - 1)
                # 마지막 안내이고 준비에 실패했으면 「닫기」를 누를 때 프로그램을 끝낸다
                on_close = root.destroy if (last and parts is None) else (lambda: show_next(i + 1))
                Message.show_alert(first, second, on_close=on_close)
            elif parts is not None:
                start.enable_click()       # 안내가 모두 닫히면 메인 화면 클릭을 받기 시작한다

        show_next(0)

    # 화면이 다 그려진 뒤 데이터 준비를 시작한다 (time.sleep을 쓰지 않는다)
    root.after(100, load)
    root.mainloop()
    repo.close()


# 이 파일을 직접 실행(py main.py)할 때만 main()이 돌아간다. 다른 파일이 import할 때는 돌지 않는다
if __name__ == "__main__":
    main()