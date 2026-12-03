import os
import sys
from datetime import datetime

# 한 칸 위 폴더(프로젝트 폴더)에서 past_route_manager.py, repository.py를 찾게 한다
PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT)

import pytest
from service.past_route_manager import PastRouteManager
from service.hospital_search import HospitalSearch
from repository.repository import Repository
from service.road_api import RoadApi

DATA = os.path.join(PROJECT, "data")

# 가짜 병원 (dummy_node.csv의 교차로 5번 · 2번 · 3번 근처)
H1 = ("A0001", "경북대병원", 35.8700, 128.6050, 5, "대구 중구 동덕로 130", "053-200-5114", 3)
H2 = ("A0002", "계명대동산병원", 35.8650, 128.5930, 2, "대구 중구 달성로 56", "053-250-7114", 0)
H3 = ("A0003", "영남대학교병원", 35.8700, 128.5800, 3, "대구 남구 현충로 170", "053-623-8001", 2)  # 줄임말 확인용 (기록 없음)


#⭐ setup: 더미 도로 + 가짜 병원 3곳 + 저장된 경로 3개
@pytest.fixture
def setup(tmp_path):
    repo = Repository(str(tmp_path / "t.db"))
    dummy_node = os.path.join(DATA, "dummy_node.csv")
    dummy_link = os.path.join(DATA, "dummy_link.csv")
    nodes, links, _ = RoadApi(dummy_node, dummy_link, dummy_node, dummy_link).load_node_link()
    repo.save_road(nodes, links)
    repo.save_hospitals([H1, H2, H3])
    id1 = repo.save_route(35.8691, 128.5941, 1, "A0001", 1.09, 1090.0, 2, 3, True, [1, 5],
                          saved_at=datetime(2026, 11, 9, 10, 0))
    id2 = repo.save_route(35.8691, 128.5941, 1, "A0002", 0.54, 450.0, 2, 0, False, [1, 2],
                          saved_at=datetime(2026, 11, 10, 15, 30))
    id3 = repo.save_route(35.8691, 128.5941, 1, "A0001", 1.09, 1090.0, 2, 3, True, [1, 5],
                          saved_at=datetime(2026, 10, 30, 9, 0))
    yield PastRouteManager(repo, HospitalSearch(repo)), id1, id2, id3
    repo.close()


#⭐ ids: 기록 줄 리스트에서 route_id만 뽑는 함수
def ids(rows):
    return [r[0] for r in rows]


# ================================================================ 화면 열기
#⭐ test_TE16_all_when_empty_latest_first: 칸이 다 비어 있으면 전체 기록, 최근 저장이 위
def test_TE16_all_when_empty_latest_first(setup):
    m, id1, id2, id3 = setup
    rows, notice = m.search("", "", "", "", "")
    assert (ids(rows), notice) == ([id2, id1, id3], None)


#⭐ test_3_14_count: count는 DB에 남은 기록 수 (0이면 빈 목록 안내)
def test_3_14_count(setup):
    m, id1, id2, id3 = setup
    assert m.count() == 3


# ================================================================ 검색 성공
#⭐ test_TE26_by_each_box: 식별 번호 · 병원명 · 연 · 월 · 일 칸마다 맞는 기록만 나온다
def test_TE26_by_each_box(setup):
    m, id1, id2, id3 = setup
    assert ids(m.search(str(id2), "", "", "", "")[0]) == [id2]                # 식별 번호
    assert ids(m.search("", "경북대병원", "", "", "")[0]) == [id1, id3]       # 병원명
    assert ids(m.search("", "", "2026", "11", "10")[0]) == [id2]             # 연 · 월 · 일
    assert ids(m.search("", "", "2026", "11", "")[0]) == [id2, id1]          # 일 빈칸
    assert ids(m.search("", "", "", "10", "")[0]) == [id3]                   # 월만


#⭐ test_TE26_mixed: 섞어서 검색하면 친 칸의 조건에 모두 맞는 기록만
def test_TE26_mixed(setup):
    m, id1, id2, id3 = setup
    assert ids(m.search("", "경북대병원", "2026", "11", "")[0]) == [id1]
    assert ids(m.search(str(id1), "계명대동산병원", "", "", "")[0]) == []


#⭐ test_spaces_and_leading_zero: 앞뒤 빈칸은 지우고 001 · 05처럼 0이 붙어도 숫자로 읽는다. 병원명은 띄어 써도 찾는다
def test_spaces_and_leading_zero(setup):
    m, id1, id2, id3 = setup
    assert ids(m.search(" 00" + str(id1) + " ", "", "", "", "")[0]) == [id1]
    assert ids(m.search("", "", "2026", "011", "09")[0]) == [id1]
    assert ids(m.search("", "계명대 동산병원", "", "", "")[0]) == [id2]


#⭐ test_3_15_no_record: 형식은 맞는데 맞는 기록이 없으면 빈 목록, 문구 없음 (빈 목록 안내도 count로 안 뜸)
def test_3_15_no_record(setup):
    m, id1, id2, id3 = setup
    assert m.search("", "", "2026", "11", "11") == ([], None)
    assert m.search("999", "", "", "", "") == ([], None)
    assert m.search("", "영남대학교병원", "", "", "") == ([], None)       # 있는 병원이지만 기록 없음


# ================================================================ 병원명 확인
#⭐ test_TE20_invalid_name: 틀리거나 없는 이름이면 "invalid", 목록 빔
def test_TE20_invalid_name(setup):
    m, id1, id2, id3 = setup
    assert m.search("", "서울대병원", "", "", "") == ([], "invalid")


#⭐ test_3_15_alias_guess: 줄임말이면 ("guess", 정식 이름), 목록 빔
def test_3_15_alias_guess(setup):
    m, id1, id2, id3 = setup
    assert m.search("", "영남대병원", "", "", "") == ([], ("guess", "영남대학교병원"))


#⭐ test_3_15_suggest: 추천 목록은 HospitalSearch.suggest와 같다
def test_3_15_suggest(setup):
    m, id1, id2, id3 = setup
    assert m.suggest("계명대") == ["계명대동산병원"]
    assert m.suggest("계명") == []


# ================================================================ 삭제
#⭐ test_TE27_delete: 삭제하면 그 기록만 지워지고 count가 줄어든다. 없는 번호는 False
def test_TE27_delete(setup):
    m, id1, id2, id3 = setup
    assert m.delete(id1) is True
    assert ids(m.search("", "", "", "", "")[0]) == [id2, id3]
    assert m.count() == 2
    assert m.delete(id1) is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
