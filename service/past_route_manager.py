class PastRouteManager:
    #⭐ __init__: repo = main에서 만든 Repository (DB 연결을 같이 쓴다)
    def __init__(self, repo, hospital_search):
        self.__repo = repo
        self.__search = hospital_search

    #⭐ search: 과거 경로 화면의 칸(식별 번호, 병원명, 저장 날짜의 연 · 월 · 일)에 입력한 글자로 찾는다
    def search(self, id_text="", name_text="", year="", month="", day=""):
        # 1. 병원명 확인 (정식 이름 → 줄임말 → 없는 이름)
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

    #⭐ suggest: 병원명 칸 추천 목록 (= 3.8과 같음). HospitalSearch.suggest를 그대로 돌려준다
    def suggest(self, name_text):
        return self.__search.suggest(name_text)

    #⭐ count: DB에 남은 기록 수 (0이면 화면이 빈 목록 안내를 띄운다)
    def count(self):
        return len(self.__repo.search_routes())

    #⭐ delete: 고른 행의 식별 번호로 기록을 지운다
    def delete(self, route_id):
        return self.__repo.delete_route(route_id)
