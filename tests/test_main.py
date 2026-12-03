import os
import sys
from datetime import datetime

# 한 칸 위 폴더(프로젝트 폴더)에서 main.py, repository.py를 찾게 한다
PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT)

import pytest
from main import prepare
from page_tinker.message import Message
from repository.repository import Repository
from service.road_api import RoadApi

DATA = os.path.join(PROJECT, "data")
DN = os.path.join(DATA, "dummy_node.csv")
DL = os.path.join(DATA, "dummy_link.csv")

# 가짜 병원 응답: 교차로 5번(경북대병원앞) 위, 교차로 2번(반월당) 위, 서울(대구 밖)
API_ROWS = [("A0001", "경북대병원", 35.8700, 128.6050, None, "대구 중구 동덕로 130", "053-200-5114", 3),
            ("A0002", "계명대동산병원", 35.8650, 128.5930, None, "대구 중구 달성로 56", "053-250-7114", 0),
            ("A0009", "서울병원", 37.5600, 126.9700, None, "서울", "02-000-0000", 5)]


class FakeRoadApi:
    #⭐ __init__: 가짜 RoadApi에 더미 여부 · 파일 깨짐 · 속도 성공 여부를 넣는 함수
    def __init__(self, road_dummy=False, broken=False, speed_ok=True):
        self.road_dummy, self.broken, self.speed_ok = road_dummy, broken, speed_ok

    #⭐ load_node_link: 더미 CSV로 교차로·도로를 읽어 돌려주는 가짜 함수 (broken이면 OSError)
    def load_node_link(self):
        if self.broken:
            raise OSError("도로망 CSV도 더미 CSV도 없음")
        nodes, links, _ = RoadApi(DN, DL, DN, DL).load_node_link()
        return nodes, links, self.road_dummy

    #⭐ load_speeds: 정해 둔 속도를 돌려주는 가짜 함수 (speed_ok가 False면 실패)
    def load_speeds(self):
        if self.speed_ok:
            return [(101, 30.0), (105, 40.0)], datetime(2026, 11, 18, 9, 0), False
        return [], None, True


class FakeHospitalApi:
    #⭐ __init__: 가짜 HospitalApi에 돌려줄 병원 줄과 더미 여부를 넣는 함수
    def __init__(self, rows, is_dummy):
        self.rows, self.is_dummy = rows, is_dummy

    #⭐ load_hospitals: 정해 둔 (병원 줄, 더미 여부)를 돌려주는 가짜 함수
    def load_hospitals(self):
        return self.rows, self.is_dummy


#⭐ repo: 테스트마다 임시 DB로 Repository를 만들고 끝나면 닫는 함수
@pytest.fixture
def repo(tmp_path):
    r = Repository(str(tmp_path / "t.db"))
    yield r
    r.close()


# ================================================================ 정상 시작
#⭐ test_start_normal: API가 다 되면 안내 문구 없이 준비되고, 병원 · 속도가 저장된다
def test_start_normal(repo):
    parts, messages = prepare(repo, FakeRoadApi(), FakeHospitalApi(API_ROWS, False))
    assert parts is not None and messages == []
    assert set(parts) == {"repo", "crossroad", "road", "hospital_search", "save", "past_route",
                          "road_api", "hospital_api"}       # road_api · hospital_api는 60초 갱신용
    assert len(repo.get_hospitals()) == 3
    assert len(repo.get_latest_speeds()) == 2


#⭐ test_hospital_gets_nearest_crossroad: 병원에 가장 가까운 교차로가 붙고, 대구 밖 병원은 None이라 경로 계산에서 빠진다
def test_hospital_gets_nearest_crossroad(repo):
    prepare(repo, FakeRoadApi(), FakeHospitalApi(API_ROWS, False))
    nodes = {h[0]: h[4] for h in repo.get_hospitals()}
    assert nodes == {"A0001": 5, "A0002": 2, "A0009": None}
    assert sorted(h[0] for h in repo.get_hospitals_for_sort()) == ["A0001", "A0002"]


#⭐ test_restart_does_not_duplicate: 프로그램을 다시 켜도 도로망 · 병원이 두 번 들어가지 않는다
def test_restart_does_not_duplicate(repo):
    prepare(repo, FakeRoadApi(), FakeHospitalApi(API_ROWS, False))
    prepare(repo, FakeRoadApi(), FakeHospitalApi(API_ROWS, False))
    assert len(repo.get_nodes()) == 5
    assert len(repo.get_hospitals()) == 3


# ================================================================ 도로망
#⭐ test_EX03_road_dummy: 도로망 CSV를 못 읽어 더미를 쓰면 문구를 띄우고 계속 실행한다
def test_EX03_road_dummy(repo):
    parts, messages = prepare(repo, FakeRoadApi(road_dummy=True), FakeHospitalApi(API_ROWS, False))
    assert parts is not None and messages == [Message.ROAD_DUMMY]


#⭐ test_no_road_exits: 도로망 CSV도 더미 CSV도 없으면 안내 후 종료
def test_no_road_exits(repo):
    assert prepare(repo, FakeRoadApi(broken=True), FakeHospitalApi(API_ROWS, False)) == (None, [Message.NO_ROAD])


# ================================================================ 병원
#⭐ test_EX01_api_fail_uses_saved_hospitals: 병원 API가 실패해도 지난번에 저장한 병원이 있으면 그걸 쓴다
def test_EX01_api_fail_uses_saved_hospitals(repo):
    prepare(repo, FakeRoadApi(), FakeHospitalApi(API_ROWS, False))
    parts, messages = prepare(repo, FakeRoadApi(), FakeHospitalApi([], True))
    assert parts is not None and messages == [Message.HOSPITAL_SAVED]
    assert len(repo.get_hospitals()) == 3


#⭐ test_EX01_api_fail_uses_dummy: 병원 API가 실패하고 저장된 병원이 없으면 더미 병원을 저장해서 쓴다
def test_EX01_api_fail_uses_dummy(repo):
    parts, messages = prepare(repo, FakeRoadApi(), FakeHospitalApi(API_ROWS[:1], True))
    assert parts is not None and messages == [Message.HOSPITAL_DUMMY]
    assert [h[0] for h in repo.get_hospitals()] == ["A0001"]


#⭐ test_no_hospital_exits: 병원 API 실패 + 저장된 병원 없음 + 더미도 없음이면 안내 후 종료
def test_no_hospital_exits(repo):
    parts, messages = prepare(repo, FakeRoadApi(), FakeHospitalApi([], True))
    assert parts is None
    assert messages == [Message.NO_HOSPITAL]


# ================================================================ 속도
#⭐ test_EX02_speed_fail: 속도 API가 실패하면 문구를 띄우고 계속 실행한다 (저장된 속도가 없으면 제한 속도로 계산)
def test_EX02_speed_fail(repo):
    parts, messages = prepare(repo, FakeRoadApi(speed_ok=False), FakeHospitalApi(API_ROWS, False))
    assert parts is not None and messages == [Message.SPEED_DUMMY]
    assert repo.get_latest_speeds() == []


#⭐ test_EX02_speed_fail_uses_saved: 속도 API가 실패해도 저장된 속도가 있으면 「마지막으로 저장한 속도」 문구
def test_EX02_speed_fail_uses_saved(repo):
    prepare(repo, FakeRoadApi(), FakeHospitalApi(API_ROWS, False))
    parts, messages = prepare(repo, FakeRoadApi(speed_ok=False), FakeHospitalApi(API_ROWS, False))
    assert parts is not None and messages == [Message.SPEED_SAVED]


# ================================================================ 계산 부분
#⭐ test_TE29_same_crossroad_0m: 사고 교차로가 병원 교차로(5번)면 그 병원이 거리 0m, 도착 0분, 교차로 1개로 목록 맨 앞
def test_TE29_same_crossroad_0m(repo):
    parts, _ = prepare(repo, FakeRoadApi(), FakeHospitalApi(API_ROWS, False))
    road = parts["road"]
    road.dijkstra(5)
    first = road.sort_hospitals(repo.get_hospitals_for_sort())[0]
    hpid, name, beds, eta_min, distance_m, node_count = first
    assert (hpid, eta_min, distance_m, node_count) == ("A0001", 0, 0, 1)
    assert road.make_route(5) == [5]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
