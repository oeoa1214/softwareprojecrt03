"""PastRouteManager - 과거 경로의 조회 · 병원명 확인 · 추천 목록 · 삭제를 처리한다 (오은찬 담당, FR-04, 설계서 3.14 ~ 3.16).
화면(PastRouteUi)은 DB를 직접 쓰지 않고 이 클래스의 search · suggest · count · delete 네 메소드만 부른다."""


class PastRouteManager:
    def __init__(self, repo, hospital_search):
        """repo = main에서 만든 Repository (DB 연결을 같이 쓴다)
        hospital_search = main에서 만든 HospitalSearch (지도 화면 병원 검색과 같은 객체. 병원명 확인 · 추천 목록에 쓴다)"""
        self.__repo = repo
        self.__search = hospital_search

    def search(self, id_text="", name_text="", year="", month="", day=""):
        """과거 경로 화면의 칸(식별 번호, 병원명, 저장 날짜의 연 · 월 · 일)에 입력한 글자로 찾는다 (설계서 3.15).
        넣는 값은 칸 글자 그대로(str). 빈칸 · 안내 글자 상태인 칸은 ""이고, ""인 칸은 조건에서 뺀다. 모두 ""이면 전체 기록.
        반환: (rows, notice)
          rows = [(route_id, calculated_at, hospital_name, beds, eta_minutes, distance_m, node_count), ...] 최근 저장이 위
          notice = None (문제없음) · ("guess", 정식 이름) (줄임말) · "invalid" (틀리거나 없는 이름)
        숫자 칸은 화면이 숫자만 받으므로 따로 안내 문구가 없다 (예전 EX-08 · 09 · 10 문구는 설계서에서 빠짐)."""
        # 1. 병원명 확인 (설계서 3.15: 정식 이름 → 줄임말 → 없는 이름)
        hospital_name = None
        if (name_text or "").replace(" ", "") != "":
            row = self.__search.search(name_text)
            if row is None:
                alias = self.__search.find_alias(name_text)
                if alias is not None:
                    return [], ("guess", alias)      # 「(정식 이름)이라고 쓰려던 건가요?」, 목록은 빔
                return [], "invalid"                 # 「음, 이 병원은 유효하지 않은 것 같네요.」, 목록은 빔
            hospital_name = row[1]                   # 띄어 쓴 입력도 정식 이름으로 바꿔서 찾는다

        # 2. 숫자 칸: 빈칸이면 None(조건 없음), 숫자면 int
        numbers = []
        for text in (id_text, year, month, day):
            text = (text or "").strip()
            if text == "":
                numbers.append(None)
            elif text.isdecimal():
                numbers.append(int(text))
            else:
                return [], None                      # 화면이 막지만, 숫자가 아닌 글자가 오면 맞는 기록 없음
        route_id, y, m, d = numbers

        # 3. 조회: None인 조건은 Repository가 SQL에서 뺀다
        rows = self.__repo.search_routes(route_id=route_id, hospital_name=hospital_name,
                                         year=y, month=m, day=d)
        return rows, None

    def suggest(self, name_text):
        """병원명 칸 추천 목록 (설계서 3.15 = 3.8과 같음). HospitalSearch.suggest를 그대로 돌려준다
        반환: 이름 목록 (띄어쓰기를 뺀 3글자 미만이면 [], 최대 10개)"""
        return self.__search.suggest(name_text)

    def count(self):
        """DB에 남은 기록 수 (설계서 3.14: 0이면 화면이 빈 목록 안내를 띄운다)"""
        return len(self.__repo.search_routes())

    def delete(self, route_id):
        """고른 행의 식별 번호로 기록을 지운다 (설계서 3.16).
        반환: 지웠으면 True (화면이 그 행을 지운다), 못 지웠으면 False (화면이 DELETE_FAIL 경고창)"""
        return self.__repo.delete_route(route_id)
