import os
import sys
import tkinter as tk
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from page_tinker.message import Message
from page_tinker.past_route_ui import PastRouteUi


class FakeManager:
    #⭐ __init__: 가짜 PastRouteManager에 화면 확인용 기록과 삭제 성공 여부를 넣는 함수
    def __init__(self, rows, delete_ok=True):
        self.rows = rows
        self.delete_ok = delete_ok           # False로 만들면 DB 삭제 실패 확인

    #⭐ search: 화면 확인용으로 정해 둔 검색 결과를 돌려주는 함수
    def search(self, id_text, name_text, year, month, day):
        if name_text == "경북대병원":
            return [], ("guess", "경북대학교병원")
        if name_text == "서울대병원":
            return [], "invalid"
        rows = self.rows
        if id_text:
            rows = [r for r in rows if r[0] == int(id_text)]
        if name_text:
            rows = [r for r in rows if r[2] == name_text]
        if year:
            rows = [r for r in rows if r[1].year == int(year)]
        if month:
            rows = [r for r in rows if r[1].month == int(month)]
        if day:
            rows = [r for r in rows if r[1].day == int(day)]
        return rows, None

    #⭐ suggest: 3글자 이상이면 정해 둔 추천 병원 이름을 돌려주는 함수
    def suggest(self, name_text):
        if len(name_text.replace(" ", "")) < 3:
            return []
        return ["대구가톨릭대학교병원", "대구가톨릭대학교칠곡가톨릭병원"]

    #⭐ count: 가짜 기록 개수를 돌려주는 함수
    def count(self):
        return len(self.rows)

    #⭐ delete: 가짜 기록에서 route_id 줄을 지우고 성공 여부를 돌려주는 함수
    def delete(self, route_id):
        if self.delete_ok:
            self.rows = [r for r in self.rows if r[0] != route_id]
        return self.delete_ok


ROWS = [
    (3, datetime(2026, 11, 20, 14, 5), "경북대학교병원", 4, 6.2, 3100.0, 5),
    (2, datetime(2026, 11, 19, 9, 30), "영남대학교병원", 2, 8.7, 4800.0, 7),
    (1, datetime(2026, 11, 18, 21, 10), "(재)미리내천주성삼성직수도회천주성삼병원", 0, 5.1, 2600.0, 4),
]

root = tk.Tk()
root.geometry("960x650")
root.resizable(False, False)
Message.root = root
PastRouteUi(root, FakeManager(ROWS), on_back=lambda: print("on_back")).show()
root.mainloop()
