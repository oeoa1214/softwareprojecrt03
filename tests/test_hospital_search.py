import os
import sys

# 한 칸 위 폴더(프로젝트 폴더)에서 hospital_search.py, repository.py를 찾게 한다
PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT)

import pytest
from service.hospital_search import HospitalSearch
from repository.repository import Repository
from service.road_api import RoadApi

DATA = os.path.join(PROJECT, "data")

# 가짜 병원 (dummy_node.csv의 교차로 5번 · 2번 근처)
H1 = ("A0001", "경북대병원", 35.8700, 128.6050, 5, "대구 중구 동덕로 130", "053-200-5114", 3)
H2 = ("A0002", "계명대동산병원", 35.8650, 128.5930, 2, "대구 중구 달성로 56", "053-250-7114", 0)


#⭐ search: 더미 도로와 가짜 병원 2곳을 넣어 둔 임시 DB로 HospitalSearch를 만든다
@pytest.fixture
def search(tmp_path):
    repo = Repository(str(tmp_path / "t.db"))
    dummy_node = os.path.join(DATA, "dummy_node.csv")
    dummy_link = os.path.join(DATA, "dummy_link.csv")
    nodes, links, _ = RoadApi(dummy_node, dummy_link, dummy_node, dummy_link).load_node_link()
    repo.save_road(nodes, links)
    repo.save_hospitals([H1, H2])
    yield HospitalSearch(repo)
    repo.close()


#⭐ test_TE06_found: 있는 병원 이름을 넣으면 그 병원 정보(위치 · 병상 · 연락처)가 나온다
def test_TE06_found(search):
    assert search.search("경북대병원") == H1


#⭐ test_TE06_not_found: 없는 병원이면 None (화면이 「잘못된 입력입니다 다시 입력해주세요.」)
def test_TE06_not_found(search):
    assert search.search("없는병원") is None


#⭐ test_TE06_empty_input: 아무것도 안 넣거나 빈칸만 넣으면 None
def test_TE06_empty_input(search):
    assert search.search("") is None
    assert search.search("   ") is None
    assert search.search(None) is None


#⭐ test_spaces_around_name_are_removed: 앞뒤에 빈칸이 붙어도 찾는다
def test_spaces_around_name_are_removed(search):
    assert search.search("  계명대동산병원 ") == H2


#⭐ test_part_of_name_is_not_found: 이름 일부만 넣으면 찾지 않는다 (같은 이름의 병원)
def test_part_of_name_is_not_found(search):
    assert search.search("경북대") is None


# ---- 2주차: 띄어쓰기 무시 · 줄임말(find_alias) · 추천 목록(suggest) ----
# 줄임말 표는 실제 병원 이름 기준이라, 실제 이름을 가진 가짜 병원 3곳으로 따로 만든다
R1 = ("B0001", "경북대학교병원", 35.8700, 128.6050, 5, "대구 중구 동덕로 130", "053-200-5114", 3)
R2 = ("B0002", "대구가톨릭대학교병원", 35.8650, 128.5930, 2, "대구 남구 두류공원로 17길 33", "053-650-4114", 1)
R3 = ("B0003", "대구가톨릭대학교칠곡가톨릭병원", 35.8700, 128.5800, 3, "대구 북구 칠곡중앙대로 316", "053-320-2114", 0)


#⭐ real: 실제 이름의 병원 3곳을 넣은 임시 DB로 HospitalSearch를 만든다
@pytest.fixture
def real(tmp_path):
    repo = Repository(str(tmp_path / "r.db"))
    dummy_node = os.path.join(DATA, "dummy_node.csv")
    dummy_link = os.path.join(DATA, "dummy_link.csv")
    nodes, links, _ = RoadApi(dummy_node, dummy_link, dummy_node, dummy_link).load_node_link()
    repo.save_road(nodes, links)
    repo.save_hospitals([R1, R2, R3])
    yield HospitalSearch(repo)
    repo.close()


#⭐ test_3_8_spaces_ignored: 띄어 써도 정식 이름으로 찾는다 ('경북 대학교 병원' → 경북대학교병원)
def test_3_8_spaces_ignored(real):
    assert real.search("경북 대학교 병원") == R1
    assert real.search("경북대학교병원") == R1


#⭐ test_3_8_alias_found: 줄임말이면 정식 이름을 알려 준다 (쓰려던 건가요?). 띄어쓰기도 무시
def test_3_8_alias_found(real):
    assert real.search("경대병원") is None                    # 정확한 이름은 아니므로 search는 None
    assert real.find_alias("경대병원") == "경북대학교병원"
    assert real.find_alias("경북 대병원") == "경북대학교병원"
    assert real.find_alias("칠곡가톨릭병원") == "대구가톨릭대학교칠곡가톨릭병원"


#⭐ test_3_8_alias_not_found: 표에 없는 이름 · DB에 없는 병원의 줄임말 · 빈 입력은 None (음, 이 병원은 …)
def test_3_8_alias_not_found(real):
    assert real.find_alias("서울대병원") is None
    assert real.find_alias("파티마") is None                  # 표에는 있지만 이 DB에 대구파티마병원이 없음
    assert real.find_alias("") is None
    assert real.find_alias(None) is None


#⭐ test_3_8_suggest: 띄어쓰기를 뺀 3글자 이상이면 그 글자가 든 이름을 가나다순으로, 아니면 []
def test_3_8_suggest(real):
    both = ["대구가톨릭대학교병원", "대구가톨릭대학교칠곡가톨릭병원"]
    assert real.suggest("대구가") == both
    assert real.suggest("대 구 가") == both                   # 띄어쓰기를 빼면 3글자
    assert real.suggest("대구") == []                         # 2글자
    assert real.suggest("서울대") == []                       # 든 이름 없음
    assert real.suggest(None) == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
