class Save:
    #⭐ __init__: repo = main에서 만든 Repository (DB 연결을 같이 쓴다)
    def __init__(self, repo):
        self.__repo = repo

    #⭐ save_route: 경로 저장 버튼을 누르면 사고 지점과 선택한 병원 경로를 저장한다
    def save_route(self, acc_lat, acc_lon, acc_node_id, results, selected_hpid, route_nodes):
        selected = None
        # 추천 목록(results)에서 사용자가 고른 병원(selected_hpid)의 줄을 찾는다
        for row in results:
            if row[0] == selected_hpid:
                selected = row
                break
        # 병원을 안 골랐거나 목록에 없는 번호이면 -1
        if selected is None:
            return -1
        # sort_hospitals 결과 한 줄을 변수 6개로 풀어 쓴다 (튜플 언패킹)
        hpid, name, beds, eta_min, distance_m, node_count = selected
        # 맨 앞 병원을 골랐고, 그 병원에 병상이 있을 때만 추천 (병상 있는 병원이 없으면 추천도 없음)
        first_beds = results[0][2]
        is_recommended = (results[0][0] == hpid) and first_beds is not None and first_beds > 0
        # DB에는 사고 지점, 경로 결과, 지나는 교차로 표 3개가 한 번에 저장된다 (Repository가 처리)
        route_id = self.__repo.save_route(acc_lat, acc_lon, acc_node_id, hpid, eta_min, distance_m,
                                          node_count, beds, is_recommended, route_nodes)
        # Repository는 저장에 실패하면 None을 준다. 이때 -2
        if route_id is None:
            return -2
        return route_id
