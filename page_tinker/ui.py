"""Ui - 지도 화면과 메뉴 화면 (UI/UX 설계서 3.3 ~ 3.13). 오은찬 담당.
main.open_map()이 Ui(root, parts).show()로 띄운다.
지도 화면 = 위 줄(☰ · 병원 검색) + [메뉴 칸 | 지도 칸(지도 + 병원 정보 띠)]"""
import json
import math
import os
import threading
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import tkintermapview
from PIL import Image, ImageDraw, ImageFont, ImageTk

from page_tinker.message import Message
from page_tinker.past_route_ui import PastRouteUi
from page_tinker.style import COLOR, DISPLAY_NAME, FONT, IMAGE_DIR
from shortest_road import ShortestRoad

# 대구 경계선 파일 (crossroad.py가 쓰는 파일과 같음, 3.10)
BOUNDARY_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "data", "daegu_boundary.json")
DAEGU_CENTER = (35.8714, 128.6014)      # 처음 지도 가운데 (3.3)

# 병원 색 맵핑 표 (3.6). 표에 없는 병원(가상 병원 등)은 DEFAULT_ROUTE_COLOR
HCOLOR = {
    "(재)미리내천주성삼성직수도회천주성삼병원": "#ECD4DF",
    "MS재건병원": "#8E24AA",
    "강남종합병원": "#00ACC1",
    "경북대학교병원": "#E53935",
    "계명대학교대구동산병원": "#F4B6CC",
    "계명대학교동산병원": "#1E88E5",
    "곽병원": "#3949AB",
    "나사렛종합병원": "#FFE14D",
    "대구가톨릭대학교병원": "#C3B1E1",
    "대구가톨릭대학교칠곡가톨릭병원": "#90CAF9",
    "대구굿모닝병원": "#5E35B1",
    "대구예스병원": "#FFB300",
    "대구의료원": "#558B2F",
    "대구파티마병원": "#C0CA33",
    "더블유병원": "#AD1457",
    "더필종합병원": "#6A1B9A",
    "드림종합병원": "#6D4C41",
    "삼일병원": "#880E4F",
    "새동산병원": "#00838F",
    "영남대학교병원": "#0D47A1",
    "의료법인구의료재단구병원": "#D81B60",
    "의료법인백천의료재단바로본병원": "#9E9D24",
    "칠곡경북대학교병원": "#4E342E",
    "한국보훈복지의료공단대구보훈병원": "#F06292",
    "행복한병원": "#26A69A",
}
DEFAULT_ROUTE_COLOR = "#E86C25"
# 선택한 병원 경로의 교통 상황 색 (D-29). 기준은 서울시 간선도로 소통 색 기준 (정체 15km/h 이하, 서행 15~25, 원활 25 이상)
JAM_KMH = 15
SLOW_KMH = 25
TRAFFIC_COLOR = {"good": "#43A047", "slow": "#FB8C00", "jam": "#E53935", "none": "#9E9E9E"}
TRAFFIC_ON_BG = "#534AB7"               # 교통모드 버튼 켜짐 색 (보라)
TRAFFIC_ON_PRESS = "#3C3489"
SQUARE = 100                            # 메뉴 아래 정사각형 버튼 한 변 (px)
LABEL_ZOOM = 16                         # 고른 경로: 이 확대 단계 이상이면 간선마다 「○초」, 아래면 선 위에 전체 시간 하나 (D-29)
try:
    LABEL_FONT = ImageFont.truetype("malgun.ttf", 13)    # 윈도우 맑은 고딕 (한글 「초」)
except OSError:
    LABEL_FONT = ImageFont.load_default()
REFRESH_MS = 60_000                     # 도로 속도 · 병상 API를 다시 받는 간격 (60초, D-22)

# 메뉴 병원 목록 (3.9)
COLUMNS = ("name", "eta", "beds", "dist", "count")
HEADINGS = {"name": "병원명", "eta": "도착 시간 ▲", "beds": "병상 수", "dist": "거리", "count": "교차로 수"}
COL_W = {"name": 186, "eta": 72, "beds": 44, "dist": 56, "count": 58}
LIST_ROWS = 7                           # 한 화면에 보이는 줄 수 (7 × 27px = 189px)
MENU_WIDTH = 460                        # 메뉴 칸을 열 때 폭 (3.9)
NAME_MIN_TEXT = "00. 가나다라마바"        # 병원명 열이 이 글자보다 좁아져야 할 때만 오른쪽 열을 숨긴다


class Ui:
    def __init__(self, root, parts):
        """root = Tk 창, parts = main.prepare가 만든 객체 묶음 (3.3)"""
        self.root = root
        self.repo = parts["repo"]
        self.crossroad = parts["crossroad"]
        self.road = parts["road"]                    # 가장 최근 그래프 (D-22: 갱신되면 바뀜)
        self.hospital_search = parts["hospital_search"]
        self.save = parts["save"]
        self.past_route = parts["past_route"]
        self.road_api = parts.get("road_api")            # 60초 갱신에 쓴다 (D-22)
        self.hospital_api = parts.get("hospital_api")
        self.refresh_result = None   # 스레드가 받아 온 API 결과
        self.refreshing = False

        # ---- 상태 ----
        self.hospitals = {}          # {hpid: (hpid, name, lat, lon, node_id, addr, tel, beds)}
        self.node_pos = {}           # {node_id: (lat, lon)}
        self.markers = {}            # {hpid: marker}
        self.icons = {}              # {이름: PhotoImage}
        self.outline = []            # 대구 바깥 경계선 [(lat, lon), ...]
        self.waiting_accident = False
        self.accident = None         # (lat, lon, node)
        self.cross_marker = None
        self.result_road = None      # 사고 지점을 받을 때 쓴 그래프 (D-22: 결과 고정)
        self.results = []            # sort_hospitals 결과
        self.result_ids = set()      # results에 든 hpid (테두리 병원)
        self.best = None
        self.selected = None
        self.route_nodes = []
        self.paths = []
        self.routes = []             # 그린 경로 [(hpid, 좌표 목록, 병원 색, 교차로 목록), ...] 그리는 순서 (마지막이 맨 위)
        self.label_marks = []        # 경로에 찍은 「○초」 마커 (고른 경로 간선마다 · 경로 전체 시간, D-29)
        self.label_images = {}       # {"15초": PhotoImage} 변수로 잡아 두지 않으면 그림이 사라진다
        self.label_zoom = None       # 칸을 마지막으로 찍은 확대 단계 (단계가 바뀌면 다시 찍는다)
        self.traffic_on = True       # 교통모드 (처음엔 켜짐). 켜지면 그린 경로 전부 교통 상황 색 (D-29)
        self.search_hpid = None
        self.strip_hpid = None
        self.strip_open = False
        self.menu_open = False
        self.boundary = None
        self.shade = None
        self.last_saved = None
        self.saved_label = None
        self.hover_row = ""
        self.col_w = dict(COL_W)     # 열 폭. measure_columns가 실제 글꼴로 다시 잰다
        self.name_min = 120          # 병원명 열 최소 폭. measure_columns가 다시 잰다

    # ================================================================ 3.3 지도 화면
    def show(self):
        """위 줄 · 메뉴 칸(처음엔 넣지 않음) · 지도 · 병원 정보 띠를 만들고 병원 심볼을 찍는다"""
        self.load_icons()
        self.hospitals = {row[0]: row for row in self.repo.get_hospitals()}
        self.node_pos = {node_id: (lat, lon) for node_id, name, lat, lon in self.repo.get_nodes()}
        self.outline = self.make_outline()
        self.apply_style()

        self.map_screen = tk.Frame(self.root, bg="white")
        self.map_screen.pack(fill="both", expand=True)
        self.build_top_bar()

        # 메뉴 칸 | 지도 칸 (3.9 폭 조절 경계선)
        # 마우스 모양은 Tk 기본값을 쓴다 (sashcursor를 따로 정하지 않음)
        self.panes = tk.PanedWindow(self.map_screen, orient="horizontal", sashwidth=4, bd=0,
                                    bg=COLOR["line"], sashrelief="flat")
        self.panes.pack(fill="both", expand=True)
        self.menu_frame = tk.Frame(self.panes, bg="white", width=MENU_WIDTH)
        self.menu_frame.pack_propagate(False)
        self.build_menu()
        self.map_frame = tk.Frame(self.panes, bg="white")
        self.panes.add(self.map_frame, minsize=496)

        # 지도 칸: 띠를 먼저 아래에 붙이고, 지도가 남은 칸을 채운다
        self.build_strip()
        self.map = tkintermapview.TkinterMapView(self.map_frame, corner_radius=0)
        self.map.pack(fill="both", expand=True)
        self.map.set_position(*DAEGU_CENTER)
        self.map.set_zoom(11)
        self.map.add_left_click_map_command(self.on_map_click)   # 한 번만 걸어 둔다 (3.3 · 3.5)
        self.root.after(300, self.check_zoom)                     # 확대하면 「○초」 칸을 보인다 (D-29)

        # 대구 경계선과 경계 밖 점 무늬는 지도 화면에서 늘 보인다 (D-26)
        # self.draw_outline()
        self.show_boundary()

        # 지도 위에 띄우는 안내 (3.10) · 저장 알림 자리 (3.11)
        self.guide = tk.Label(self.map_frame, text=Message.CLICK_ACCIDENT, bg="white",
                              fg=COLOR["text_sub"], font=FONT["m"], padx=18, pady=9,
                              highlightthickness=1, highlightbackground=COLOR["border"])

        # 병원 심볼 25곳 (처음부터 모두, 병상 있으면 빨강 · 없으면 회색)
        for hpid, row in self.hospitals.items():
            self.markers[hpid] = self.map.set_marker(row[2], row[3], icon=self.normal_icon(hpid),
                                                     icon_anchor="s", data=hpid,
                                                     command=self.on_hospital_click)
        self.show_empty_list()
        # 60초마다 도로 속도 · 병상을 다시 받는다 (D-22)
        if self.road_api is not None and self.hospital_api is not None:
            self.root.after(REFRESH_MS, self.start_refresh)

    # ================================================================ D-22 60초 갱신
    def start_refresh(self):
        """API 부르기는 스레드에서 한다 (받는 데 몇 초 걸려도 화면이 멈추지 않게). DB 저장 · 화면 변경은 받은 뒤 화면 쪽에서"""
        if self.refreshing:
            return
        self.refreshing = True
        self.refresh_result = None
        threading.Thread(target=self.fetch_api, daemon=True).start()
        self.root.after(200, self.check_refresh)

    def fetch_api(self):
        """(스레드) 도로 속도 API와 병원 API를 부른다. DB와 화면은 건드리지 않는다"""
        speeds = self.road_api.load_speeds()             # (speeds, collected_at, is_dummy)
        hospitals = self.hospital_api.load_hospitals()   # (rows, is_dummy)
        self.refresh_result = (speeds, hospitals)

    def check_refresh(self):
        """0.2초마다 스레드가 끝났는지 보고, 끝났으면 결과를 반영하고 60초 뒤 다음 갱신을 예약한다"""
        if self.refresh_result is None:
            self.root.after(200, self.check_refresh)
            return
        try:
            self.apply_refresh(*self.refresh_result)
        except Exception as e:                          # 갱신이 실패해도 프로그램은 계속 쓴다
            print("[60초 갱신] 반영 실패:", type(e).__name__, e)
        self.refreshing = False
        self.root.after(REFRESH_MS, self.start_refresh)

    def apply_refresh(self, speeds_result, hospitals_result):
        """받은 속도는 저장하고 새 그래프를 만든다 (다음 사고 지점 클릭부터 씀).
        받은 병상은 저장하고 병원 정보를 바꾼다. 지금 화면의 경로 · 목록은 다음 클릭까지 그대로 둔다 (D-22)"""
        speeds, collected_at, speed_dummy = speeds_result
        rows, hospital_dummy = hospitals_result
        new_speeds = 0
        if not speed_dummy:
            new_speeds = self.repo.save_speeds(speeds, collected_at)   # 같은 시각이면 0 (D-25)
            if new_speeds > 0:
                self.road = ShortestRoad(self.repo.get_links(), self.repo.get_latest_speeds())
        if not hospital_dummy:
            # main.attach_nodes와 같은 일: 병원마다 가장 가까운 교차로 번호를 붙인다
            attached = []
            for hpid, name, lat, lon, node_id, addr, tel, beds in rows:
                node = self.crossroad.find_crossroad(lat, lon)
                attached.append((hpid, name, lat, lon, None if node in (-1, -2) else node, addr, tel, beds))
            self.repo.save_hospitals(attached)
            self.hospitals = {row[0]: row for row in self.repo.get_hospitals()}
            # 사고 지점 · 검색 표시가 없을 때만 심볼 색(병상 있음 빨강 / 없음 회색)을 바로 바꾼다
            if self.accident is None and self.search_hpid is None:
                self.reset_icons()
        print(f"[60초 갱신] 속도 {'실패' if speed_dummy else f'{new_speeds}개 새로 저장 ({collected_at})'}, "
              f"병원 {'실패' if hospital_dummy else f'{len(rows)}곳 병상 갱신'}")

    def load_icons(self):
        """심볼 · 크로스헤어 · ☰ · X 그림을 PhotoImage로 읽어 둔다 (변수로 잡아 두지 않으면 사라짐)"""
        for name in ("red", "gray", "red_b", "gray_b", "red_sp", "gray_sp", "cross", "menu", "close",
                     "find", "save", "past", "traffic"):
            self.icons[name] = tk.PhotoImage(file=os.path.join(IMAGE_DIR, f"icon_{name}.png"))

    def has_bed(self, hpid):
        beds = self.hospitals[hpid][7]
        return beds is not None and beds > 0

    def normal_icon(self, hpid):
        """병상이 1 이상이면 빨강, 0 이하이거나 없으면 회색"""
        return self.icons["red"] if self.has_bed(hpid) else self.icons["gray"]

    def border_icon(self, hpid):
        return self.icons["red_b"] if self.has_bed(hpid) else self.icons["gray_b"]

    def sparkle_icon(self, hpid):
        return self.icons["red_sp"] if self.has_bed(hpid) else self.icons["gray_sp"]

    def apply_style(self):
        """ttk 목록 · 스크롤 막대 모양 (3.8 · 3.9)"""
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", font=FONT["m"], rowheight=27, background="white",
                        fieldbackground="white", foreground="black", borderwidth=0)
        style.configure("Treeview.Heading", background=COLOR["surface"], foreground=COLOR["text_sub"],
                        font=FONT["s_bold"], relief="flat", bordercolor=COLOR["border"])
        style.map("Treeview", background=[("selected", COLOR["select"])],
                  foreground=[("selected", "black")])
        style.configure("Suggest.Treeview", rowheight=44, font=FONT["m"], background="white",
                        fieldbackground="white", bordercolor=COLOR["border"], borderwidth=1)
        style.configure("Vertical.TScrollbar", troughcolor=COLOR["track"], background=COLOR["border"],
                        bordercolor=COLOR["track"], arrowsize=0, width=12)

    def build_top_bar(self):
        """위 줄: ☰ → 검색창(검색 버튼 포함) → 검색 문구 자리 (3.3)"""
        top = tk.Frame(self.map_screen, bg=COLOR["primary"], height=76)
        top.pack(side="top", fill="x")
        top.pack_propagate(False)
        self.top_bar = top

        tk.Button(top, image=self.icons["menu"], bg=COLOR["primary"],
                  activebackground=COLOR["primary_press"], relief="flat", bd=0,
                  highlightthickness=0, width=64, height=76,
                  command=self.open_menu).pack(side="left")

        self.search_box = tk.Frame(top, bg="white", width=430, height=48)
        self.search_box.pack(side="left", pady=14)
        self.search_box.pack_propagate(False)
        btn_holder = tk.Frame(self.search_box, width=76, height=36)
        btn_holder.pack(side="right", padx=6, pady=6)
        btn_holder.pack_propagate(False)
        tk.Button(btn_holder, text="검색", bg=COLOR["dark"], fg="white",
                  activebackground=COLOR["dark_press"], activeforeground="white",
                  relief="flat", bd=0, font=FONT["l_bold"],
                  command=self.search_hospital).pack(fill="both", expand=True)
        self.search_entry = tk.Entry(self.search_box, bg="white", relief="flat", bd=0,
                                     highlightthickness=0, font=FONT["l"], fg=COLOR["placeholder"])
        self.search_entry.pack(side="left", fill="x", expand=True, padx=(14, 0))
        self.search_entry.insert(0, Message.SEARCH_HINT)
        self.search_entry.bind("<FocusIn>", self.on_focus_in)
        self.search_entry.bind("<KeyRelease>", self.update_suggest)

        # 검색 문구 자리 (3.8)
        msg = tk.Frame(top, bg=COLOR["primary"])
        msg.pack(side="left", padx=(18, 0))
        self.msg_name = tk.Label(msg, bg=COLOR["primary"], fg="white", font=FONT["m_link"], text="")
        self.msg_name.pack(side="left")
        self.msg_text = tk.Label(msg, bg=COLOR["primary"], fg="white", font=FONT["m"], text="",
                                 justify="left")
        self.msg_text.pack(side="left")
        self.msg_name.bind("<Button-1>", self.on_guess_click)

        # 추천 목록 (3.8): 띄울 때 검색창 바로 아래에 place
        self.suggest_tree = ttk.Treeview(self.map_screen, columns=("name",), show="",
                                         style="Suggest.Treeview", selectmode="none")
        self.suggest_tree.column("name", width=430, stretch=False)
        self.suggest_tree.tag_configure("hover", background=COLOR["hover"])
        self.suggest_tree.bind("<Motion>", self.on_suggest_motion)
        self.suggest_tree.bind("<Button-1>", self.on_suggest_click)

    def on_focus_in(self, event):
        """검색창을 누르면 안내 글자를 지우고 글자색을 검정으로"""
        if str(self.search_entry.cget("fg")) == COLOR["placeholder"]:
            self.search_entry.delete(0, "end")
            self.search_entry.config(fg="black")

    # ================================================================ 3.4 메뉴 열기 · 3.13 메뉴 닫기
    def open_menu(self):
        """☰: 메뉴 칸을 지도 칸 왼쪽에 넣는다 (이미 열려 있으면 아무 일도 없음)"""
        if self.menu_open:
            return
        # 경계선을 끌어 줄였다가 닫았어도, 다시 열 때는 늘 460px로 연다
        self.menu_frame.config(width=MENU_WIDTH)
        self.panes.add(self.menu_frame, before=self.map_frame, minsize=300, width=MENU_WIDTH)
        self.menu_open = True

    def close_menu(self):
        """X: 메뉴 칸만 뺀다. 경로 선 · 선택 · 목록 · 띠는 그대로 둔다"""
        if self.waiting_accident:
            self.stop_waiting()
        if self.menu_open:
            self.panes.forget(self.menu_frame)
            self.menu_open = False

    # ================================================================ 3.9 메뉴 화면
    def build_menu(self):
        """메뉴 칸 안: 맨 위 줄(병원 목록 · X) → 목록 → (빈 칸) → 정사각형 버튼 네 개 (D-29)"""
        mf = self.menu_frame
        self.menu_title = tk.Frame(mf, bg="white", height=40)
        self.menu_title.pack(fill="x", padx=16, pady=(8, 0))
        self.menu_title.pack_propagate(False)
        tk.Label(self.menu_title, text="병원 목록", bg="white", fg=COLOR["text_sub"],
                 font=FONT["l_bold"]).pack(side="left")
        tk.Button(self.menu_title, image=self.icons["close"], bg="white",
                  activebackground=COLOR["white_press"], relief="flat", bd=0, highlightthickness=0,
                  width=40, height=40, command=self.close_menu).pack(side="right")

        # 정사각형 버튼 네 개를 한 줄로 (D-29). 아래에 붙여야 목록이 길어져도 밀려나지 않는다
        row = tk.Frame(mf, bg="white")
        row.pack(side="bottom", fill="x", padx=16, pady=(0, 16))
        self.find_btn = self.square_button(row, "find", "사고 지점", COLOR["primary"], "white",
                                           COLOR["primary_press"], self.find_accident)
        self.save_btn = self.square_button(row, "save", "저장하기", COLOR["dark"], "white",
                                           COLOR["dark_press"], self.save_route_click)
        self.past_btn = self.square_button(row, "past", "과거 경로", "white", COLOR["text_sub"],
                                           COLOR["white_press"], self.open_past_routes, border=True)
        self.traffic_btn = self.square_button(row, "traffic", "교통모드", TRAFFIC_ON_BG, "white",
                                              TRAFFIC_ON_PRESS, self.toggle_traffic, border=True)

        # 병원 목록 + 스크롤 막대
        self.list_frame = tk.Frame(mf, bg="white")
        self.tree = ttk.Treeview(self.list_frame, columns=COLUMNS, show="headings",
                                 height=LIST_ROWS, selectmode="browse")
        self.scroll = ttk.Scrollbar(self.list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.scroll.set)
        for col in COLUMNS:
            anchor = "w" if col == "name" else "center"
            self.tree.heading(col, text=HEADINGS[col], anchor=anchor)
            self.tree.column(col, width=COL_W[col], stretch=False, anchor=anchor)
        self.tree.tag_configure("full", foreground=COLOR["disabled"])
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_list_select)

        self.empty_label = tk.Label(mf, text=Message.EMPTY_HOSPITALS, bg="white", fg=COLOR["text_hint"],
                                    font=FONT["m"], wraplength=380, justify="center")
        self.measure_columns()
        mf.bind("<Configure>", self.fit_columns)

    def square_button(self, parent, icon, text, bg, fg, press, command, border=False):
        """메뉴 아래 정사각형 버튼 하나: SQUARE x SQUARE 칸 안에 아이콘 + 아래 이름 (D-29)"""
        holder = tk.Frame(parent, width=SQUARE, height=SQUARE, bg="white")
        holder.pack(side="left", padx=(0, 8))
        holder.pack_propagate(False)
        button = tk.Button(holder, image=self.icons[icon], text=text, compound="top",
                           bg=bg, fg=fg, activebackground=press, activeforeground=fg,
                           relief="flat", bd=0, font=FONT["s_bold"], command=command,
                           highlightthickness=1 if border else 0,
                           highlightbackground=COLOR["border"], highlightcolor=COLOR["border"])
        button.pack(fill="both", expand=True)
        return button

    def toggle_traffic(self):
        """교통모드 버튼: 켜짐(보라) ↔ 꺼짐(흰색)을 바꾸고 경로를 다시 그린다 (D-29)"""
        self.traffic_on = not self.traffic_on
        if self.traffic_on:
            self.traffic_btn.config(bg=TRAFFIC_ON_BG, fg="white", activebackground=TRAFFIC_ON_PRESS,
                                    activeforeground="white")
        else:
            self.traffic_btn.config(bg="white", fg=COLOR["text_sub"], activebackground=COLOR["white_press"],
                                    activeforeground=COLOR["text_sub"])
        self.redraw_routes()

    def measure_columns(self):
        """열 폭을 실제 글꼴로 잰다. 컴퓨터에 Pretendard가 없어 다른 글꼴로 바뀌어도 숫자 · 제목이 잘리지 않게 한다"""
        body = tkfont.Font(font=FONT["m"])          # 목록 글자
        head = tkfont.Font(font=FONT["s_bold"])     # 열 제목 글자
        pad = 10                                    # 좌우 여백 5px씩
        samples = {"eta": ["999분"], "beds": ["999"], "dist": ["99.9km"], "count": ["9999"]}
        for col in COLUMNS[1:]:
            widest = max([body.measure(t) for t in samples[col]] + [head.measure(HEADINGS[col])])
            self.col_w[col] = widest + pad
            self.tree.column(col, width=self.col_w[col], minwidth=20, stretch=False)
        # 병원명 열은 남는 폭을 다 쓴다. 이 폭보다 좁아져야 할 때만 오른쪽 열을 숨긴다
        self.name_min = body.measure(NAME_MIN_TEXT) + pad
        self.tree.column("name", minwidth=20, stretch=False)

    def fit_columns(self, event=None):
        """메뉴 칸 폭이 바뀔 때마다: 숫자 열(도착 시간 · 병상 수 · 거리 · 교차로 수)을 먼저 넣고,
        병원명 열이 name_min보다 좁아지면 교차로 수 → 거리 → 병상 수 순서로 숨긴다.
        병원명 열은 남는 폭 전부를 써서 표가 메뉴 칸 폭에 딱 맞는다 (긴 이름은 끝이 잘릴 수 있고, 아래 띠에는 전체 이름이 나온다)"""
        width = event.width if event is not None else self.menu_frame.winfo_width()
        usable = width - 44                 # 좌우 여백 32px + 스크롤 막대 12px
        shown, rest = ["name"], 0
        for col in COLUMNS[1:]:
            # 도착 시간은 늘 남긴다
            if col == "eta" or rest + self.col_w[col] + self.name_min <= usable:
                shown.append(col)
                rest += self.col_w[col]
            else:
                break
        self.tree["displaycolumns"] = shown
        self.tree.column("name", width=max(60, usable - rest))
        # 병원명 칸 폭이 바뀌었으니 이름을 다시 맞춘다 (글자 중간이 잘리지 않게 「…」로 줄임)
        for hpid in self.tree.get_children():
            if hpid in getattr(self, "full_names", {}):
                self.tree.set(hpid, "name", self.fit_name(self.full_names[hpid]))

    def fit_name(self, text):
        """병원명 칸에 다 들어가면 그대로, 안 들어가면 뒤를 줄이고 「…」를 붙인다.
        목록 표(Treeview)는 넘치는 글자를 픽셀 단위로 잘라서 「원」이 「운」처럼 보이므로 직접 줄인다"""
        body = tkfont.Font(font=FONT["m"])
        room = int(self.tree.column("name", "width")) - 10      # 칸 안 좌우 여백
        if body.measure(text) <= room:
            return text
        while len(text) > 1 and body.measure(text + "…") > room:
            text = text[:-1]
        return text + "…"

    def fill_hospital_list(self, results):
        """목록을 비우고 results 순서대로 다시 채운다. 병상 0 이하는 연한 회색"""
        self.tree.delete(*self.tree.get_children())
        if not results:
            self.show_empty_list()
            return
        self.full_names = {}
        for i, (hpid, name, beds, eta_min, distance_m, node_count) in enumerate(results, start=1):
            self.full_names[hpid] = f"{i}. {DISPLAY_NAME.get(name, name)}"
            values = (self.fit_name(self.full_names[hpid]), f"{round(eta_min)}분",
                      "-" if beds is None else beds, f"{distance_m / 1000:.1f}km", node_count)
            tags = () if (beds is not None and beds > 0) else ("full",)
            self.tree.insert("", "end", iid=hpid, values=values, tags=tags)
        self.empty_label.pack_forget()
        self.list_frame.pack(after=self.menu_title, fill="x", padx=16, pady=(8, 0))
        if len(results) > LIST_ROWS:
            self.scroll.pack(side="right", fill="y", before=self.tree)
        else:
            self.scroll.pack_forget()

    def show_empty_list(self):
        """목록을 숨기고 빈 목록 안내를 보인다"""
        self.tree.delete(*self.tree.get_children())
        self.list_frame.pack_forget()
        self.empty_label.pack(after=self.menu_title, padx=16, pady=(24, 0))

    def on_list_select(self, event):
        """목록 줄을 고르면 심볼을 누른 것과 똑같이 선택하고, 사고 지점과 그 병원이 보이게 옮긴다"""
        selection = self.tree.selection()
        if not selection:
            return                          # 선택을 지울 때도 불린다
        hpid = selection[0]
        if hpid == self.selected:
            return                          # 심볼 클릭이 줄을 고를 때 다시 불림 → 두 번 그리지 않음
        self.select_hospital(hpid)
        self.move_camera(hpid)

    # ================================================================ 3.5 사고 지점 클릭
    def on_map_click(self, coords):
        """지도 클릭. 사고 지점 찾기를 누르고 기다리는 중일 때만 사고 지점으로 받는다"""
        if not self.waiting_accident:
            return
        lat, lon = coords
        node = self.crossroad.find_crossroad(lat, lon)
        if node == -1:
            Message.show_alert(*Message.OUTSIDE_DAEGU)       # EX-04, 기다림은 그대로
            return
        if node == -2:
            Message.show_alert(*Message.TOO_FAR)             # EX-05, 기다림은 그대로
            return

        self.stop_waiting()
        self.clear_selection()              # 새 사고 지점을 계산하기 전에 앞 경로 선 · 시간 칸을 모두 지운다
        if self.cross_marker is not None:
            self.cross_marker.delete()
        self.cross_marker = self.map.set_marker(lat, lon, icon=self.icons["cross"], icon_anchor="center")
        self.accident = (lat, lon, node)

        # 지금까지 받은 최신 그래프로 계산하고, 그 그래프를 결과와 함께 고정한다 (D-22)
        road = self.road
        road.dijkstra(node)
        self.results = road.sort_hospitals(self.repo.get_hospitals_for_sort())
        self.result_road = road
        self.result_ids = {row[0] for row in self.results}

        # 테두리 · 반짝임
        self.reset_icons()
        for row in self.results:
            if row[0] in self.markers:
                self.markers[row[0]].change_icon(self.border_icon(row[0]))
        self.best = next((r[0] for r in self.results if r[2] is not None and r[2] > 0), None)
        if self.best is not None and self.best in self.markers:
            self.markers[self.best].change_icon(self.icons["red_sp"])

        self.fill_hospital_list(self.results)
        if self.best is None:
            Message.show_alert(*Message.NO_BED)              # EX-14, 카메라는 그대로
        else:
            self.move_camera(self.best)

    def reset_icons(self):
        """테두리 · 반짝임 심볼을 모두 보통 심볼로 되돌린다"""
        for hpid, marker in self.markers.items():
            marker.change_icon(self.normal_icon(hpid))

    def move_camera(self, hpid):
        """사고 지점을 가운데에 두고 그 병원까지 보이게 옮긴다 (차를 10% 늘린 네모)"""
        if self.accident is None or hpid not in self.hospitals:
            return
        a_lat, a_lon = self.accident[0], self.accident[1]
        h_lat, h_lon = self.hospitals[hpid][2], self.hospitals[hpid][3]
        d_lat = abs(h_lat - a_lat) * 1.1
        d_lon = abs(h_lon - a_lon) * 1.1
        if d_lat < 0.0001 and d_lon < 0.0001:
            self.map.set_position(a_lat, a_lon)
            self.map.set_zoom(15)
            return
        self.map.fit_bounding_box((a_lat + d_lat, a_lon - d_lon), (a_lat - d_lat, a_lon + d_lon))

    # ================================================================ 3.6 병원 선택
    def on_hospital_click(self, marker):
        """심볼을 누르면 marker.data(hpid)로 select_hospital. 이미 고른 병원을 또 누르면 고르기 취소 (D-29)"""
        if self.accident is not None and marker.data == self.selected:
            self.deselect()
            return
        self.select_hospital(marker.data)

    def deselect(self):
        """고르기 취소: 경로 선은 남기고 고른 병원만 없앤다 → 모든 경로에 전체 시간 「○초」 한 칸 (D-29)"""
        self.selected = None
        self.route_nodes = []
        self.tree.selection_remove(self.tree.selection())
        self.redraw_routes()

    def select_hospital(self, hpid):
        """병원 정보를 띠에 기억하고, 사고 지점 뒤 테두리 병원이면 선택 병원으로 정해 경로를 그린다"""
        if hpid not in self.hospitals:
            return
        if self.accident is not None and hpid in self.result_ids and hpid != self.selected:
            self.selected = hpid
            self.draw_route(hpid)
            if self.tree.exists(hpid):
                self.tree.selection_set(hpid)
                self.tree.see(hpid)
        self.set_strip(hpid)

    def draw_route(self, hpid):
        """사고 교차로 → 병원 교차로 경로를 그린다. 고른 병원 경로가 늘 맨 위에 온다 (겹치면 덮음)"""
        node = self.hospitals[hpid][4]
        self.route_nodes = self.result_road.make_route(node) if node is not None else []
        coords = [self.node_pos[n] for n in self.route_nodes if n in self.node_pos]
        if len(coords) < 2:
            self.redraw_routes()            # 선은 없지만 앞에서 고른 경로의 간선 칸은 전체 시간 칸으로 바꾼다
            return                          # 사고 교차로 = 병원 교차로면 선 없음 (TE-29)
        # 클릭한 사고 지점 → 사고 교차로, 병원 교차로 → 병원 위치를 이어서 선이 양 끝에 붙게 한다
        # (계산은 교차로끼리만 하고, 그리는 선만 양 끝을 잇는다. 사고 지점은 300m 안, 병원은 189m 안이라 짧은 직선)
        coords = [self.accident[:2]] + coords + [self.hospitals[hpid][2:4]]
        # 이미 그린 병원을 다시 고르면 선을 또 그리지 않고, 그 경로를 맨 위로 올린다
        self.routes = [r for r in self.routes if r[0] != hpid]
        color = HCOLOR.get(self.hospitals[hpid][1], DEFAULT_ROUTE_COLOR)
        self.routes.append((hpid, coords, color, list(self.route_nodes)))
        self.redraw_routes()

    def traffic_color(self, a, b):
        """구간 a -> b의 교통 상황 색. API 속도가 없으면 회색(정보 없음) (D-29)"""
        time_s, speed, has_api = self.result_road.edge_info(a, b)
        if not has_api or speed is None:
            return TRAFFIC_COLOR["none"]
        if speed <= JAM_KMH:
            return TRAFFIC_COLOR["jam"]
        if speed < SLOW_KMH:
            return TRAFFIC_COLOR["slow"]
        return TRAFFIC_COLOR["good"]

    def redraw_routes(self):
        """경로를 순서대로 다시 그린다. 경로마다 테두리 선(9px) 위에 안쪽 선(5px), 나중 것이 위 (D-29)
        - 교통모드 꺼짐: 안쪽 선 = 병원 색 한 줄
        - 교통모드 켜짐: 안쪽 선 = 구간마다 교통 상황 색 (그린 경로 전부). 같은 색이 이어지면 한 선으로 묶는다
        - 경로 선을 누르면 그 병원을 고른 것과 같다 (고른 경로를 또 누르면 고르기 취소)"""
        for path in self.paths:
            path.delete()
        self.paths = []
        for hpid, coords, color, nodes in self.routes:
            self.paths.append(self.route_path(coords, COLOR["route_outline"], 9, hpid))
            if not self.traffic_on:
                self.paths.append(self.route_path(coords, color, 5, hpid))
                continue
            # coords = [사고 지점] + 교차로 좌표들 + [병원 위치]. 양 끝 짧은 직선은 도로가 아니라 회색
            self.paths.append(self.route_path(coords[:2], TRAFFIC_COLOR["none"], 5, hpid))
            self.paths.append(self.route_path(coords[-2:], TRAFFIC_COLOR["none"], 5, hpid))
            group = [coords[1]]
            group_color = None
            for i in range(len(nodes) - 1):
                seg_color = self.traffic_color(nodes[i], nodes[i + 1])
                if group_color is not None and seg_color != group_color:
                    self.paths.append(self.route_path(group, group_color, 5, hpid))
                    group = [coords[i + 1]]
                group_color = seg_color
                group.append(coords[i + 2])
            if group_color is not None and len(group) >= 2:
                self.paths.append(self.route_path(group, group_color, 5, hpid))
        self.update_labels()

    def route_path(self, coords, color, width, hpid):
        """경로 선 하나. 선을 누르면 그 병원을 고른다 (TkinterMapView 버전에 command가 없으면 누르기만 빠진다)"""
        try:
            return self.map.set_path(coords, color=color, width=width,
                                     command=lambda path, h=hpid: self.on_route_click(h))
        except TypeError:
            return self.map.set_path(coords, color=color, width=width)

    def on_route_click(self, hpid):
        """경로 선을 누르면 목록 줄 · 병원 심볼을 누른 것과 똑같이 고른다. 고른 경로를 또 누르면 고르기 취소 (D-29)"""
        if hpid == self.selected:
            self.deselect()
        else:
            self.select_hospital(hpid)

    # ================================================================ D-29 구간 「○초」 칸
    def check_zoom(self):
        """0.3초마다 확대 단계를 보고, 단계가 바뀌면 「○초」 칸을 다시 찍는다 (확대할수록 칸이 촘촘해진다)"""
        zoom = math.floor(self.map.zoom)
        if zoom != self.label_zoom:
            self.label_zoom = zoom
            self.update_labels()
        self.root.after(300, self.check_zoom)

    def label_image(self, text):
        """둥근 흰 칸 안에 text를 쓴 그림. 같은 글자는 한 번만 만든다"""
        if text not in self.label_images:
            left, top, right, bottom = LABEL_FONT.getbbox(text)
            w, h = right - left + 16, bottom - top + 10
            img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill="white", outline="#5A5A5A")
            draw.text((8 - left, 5 - top), text, font=LABEL_FONT, fill="#2C2C2A")
            self.label_images[text] = ImageTk.PhotoImage(img)
        return self.label_images[text]

    def clear_labels(self):
        """시간 칸을 모두 지운다. 하나를 지우다 오류가 나도 나머지는 계속 지우고, 목록은 늘 비운다.
        마커 delete가 그림을 남기는 경우를 막으려고 지도 마커 목록에서 빼고 칸 그림(canvas 그림)도 직접 지운다"""
        marks, self.label_marks = self.label_marks, []
        for mark in marks:
            items = [getattr(mark, name, None) for name in ("canvas_icon", "canvas_text", "canvas_image")]
            try:
                mark.delete()
            except Exception as e:
                print("[시간 칸 지우기] 마커 delete 실패:", type(e).__name__, e)
            marker_list = getattr(self.map, "canvas_marker_list", None)
            if marker_list is not None and mark in marker_list:
                marker_list.remove(mark)
            for item in items:
                if item is not None:
                    self.map.canvas.delete(item)

    def update_labels(self):
        """그린 경로에 「○초」(가중치 = 통행 시간) 칸을 찍는다. 교통모드일 때만 (D-29, 11/29 17:28 결정)
        - 고른 경로 + 확대 LABEL_ZOOM 이상: 간선 하나마다 그 간선 시간 「○초」
        - 그 밖 (고른 경로를 축소해서 볼 때, 고르지 않은 경로): 선 위에 전체 시간 「○초」 하나 (경로 길이의 가운데)"""
        self.clear_labels()
        if not self.traffic_on:
            return
        zoom = math.floor(self.map.zoom)
        for hpid, coords, color, route_nodes in self.routes:
            nodes = [n for n in route_nodes if n in self.node_pos]
            if len(nodes) < 2:
                continue
            # 간선마다 (길이 m, 시간 초, 가운데 점)
            segs = []
            for a, b in zip(nodes, nodes[1:]):
                (lat1, lon1), (lat2, lon2) = self.node_pos[a], self.node_pos[b]
                dy = (lat2 - lat1) * 111320
                dx = (lon2 - lon1) * 111320 * math.cos(math.radians(lat1))
                segs.append((math.hypot(dx, dy), self.result_road.edge_info(a, b)[0],
                             ((lat1 + lat2) / 2, (lon1 + lon2) / 2)))
            if hpid == self.selected and zoom >= LABEL_ZOOM:
                for length, time_s, mid in segs:
                    self.put_label(mid, time_s)
            else:
                total_len = sum(g[0] for g in segs)
                acc, pos = 0, segs[-1][2]
                for length, _, mid in segs:
                    acc += length
                    if acc >= total_len / 2:
                        pos = mid
                        break
                self.put_label(pos, sum(g[1] for g in segs))

    def put_label(self, pos, seconds):
        """pos(위도, 경도)에 「○초」 칸 하나"""
        mark = self.map.set_marker(pos[0], pos[1], icon=self.label_image(f"{round(seconds)}초"),
                                   icon_anchor="center")
        self.label_marks.append(mark)

    def clear_selection(self):
        """경로 선을 지우고 선택을 푼다 (EX-06)"""
        self.clear_labels()
        for path in self.paths:
            path.delete()
        self.paths = []
        self.routes = []
        self.selected = None
        self.route_nodes = []
        self.tree.selection_remove(self.tree.selection())

    # ================================================================ 3.7 병원 정보 띠
    def build_strip(self):
        """지도 아래 띠: 여기줄(누르면 펼침 · 접힘) + 정보 칸 (처음엔 접힘)"""
        self.strip = tk.Frame(self.map_frame, bg=COLOR["surface"])
        self.strip.pack(side="bottom", fill="x")
        tk.Frame(self.strip, bg=COLOR["line"], height=1).pack(side="top", fill="x")
        self.here_holder = tk.Frame(self.strip, bg=COLOR["surface"], height=51)
        self.here_holder.pack(side="top", fill="x")
        self.here_holder.pack_propagate(False)
        self.here_label = tk.Label(self.here_holder, text=Message.STRIP_SHOW, bg=COLOR["surface"],
                                   fg=COLOR["text_hint"], font=FONT["s"], cursor="hand2")
        self.here_label.pack(fill="both", expand=True)
        self.here_label.bind("<Button-1>", self.toggle_strip)

        self.info_frame = tk.Frame(self.strip, bg=COLOR["surface"])
        self.info_name = tk.Label(self.info_frame, bg=COLOR["surface"], fg="black", font=FONT["xl"],
                                  anchor="w")
        self.info_name.pack(fill="x", padx=24, pady=(4, 6))
        self.info_lines = []
        for _ in range(3):
            label = tk.Label(self.info_frame, bg=COLOR["surface"], fg=COLOR["text_sub"], font=FONT["m"],
                             anchor="w")
            label.pack(fill="x", padx=24)
            self.info_lines.append(label)
        tk.Frame(self.info_frame, bg=COLOR["surface"], height=14).pack(fill="x")
        self.no_hospital_label = tk.Label(self.strip, text=Message.STRIP_NO_HOSPITAL, bg=COLOR["surface"],
                                          fg=COLOR["text_hint"], font=FONT["m"], pady=20)

    def set_strip(self, hpid):
        """띠의 정보 글자만 바꾸고 기억한다 (펼치지는 않음)"""
        hpid_, name, lat, lon, node, addr, tel, beds = self.hospitals[hpid]
        beds_text = "-" if beds is None else beds
        row = next((r for r in self.results if r[0] == hpid), None) if self.accident else None
        if row is not None:
            first = f"도착 시간 {round(row[3])}분  ·  병상 수 {beds_text}  ·  거리 {row[4] / 1000:.1f}km"
        else:
            first = f"병상 수 {beds_text}"
        self.info_name.config(text=name)
        self.info_lines[0].config(text=first)
        self.info_lines[1].config(text=f"전화번호 {tel or '-'}")
        self.info_lines[2].config(text=f"주소 {addr or '-'}")
        self.strip_hpid = hpid
        if self.strip_open:                 # 안내만 펼쳐져 있었으면 정보로 바꿔 보인다
            self.no_hospital_label.pack_forget()
            self.info_frame.pack(fill="x")

    def toggle_strip(self, event=None):
        if self.strip_open:
            self.close_strip()
        else:
            self.open_strip()

    def open_strip(self):
        """기억한 병원 정보(없으면 안내)를 펼친다"""
        if self.strip_hpid is None:
            self.info_frame.pack_forget()
            self.no_hospital_label.pack(fill="x")
        else:
            self.no_hospital_label.pack_forget()
            self.info_frame.pack(fill="x")
        self.here_holder.config(height=33)
        self.here_label.config(text=Message.STRIP_HIDE)
        self.strip_open = True

    def close_strip(self):
        """정보 칸을 숨긴다. 글자는 지우지 않는다"""
        self.info_frame.pack_forget()
        self.no_hospital_label.pack_forget()
        self.here_holder.config(height=51)
        self.here_label.config(text=Message.STRIP_SHOW)
        self.strip_open = False

    # ================================================================ 3.8 병원 검색
    def search_hospital(self):
        """검색 버튼: 정확한 이름 → 줄임말 → 틀리거나 없는 이름"""
        text = self.search_entry.get()
        if str(self.search_entry.cget("fg")) == COLOR["placeholder"] or text.strip() == "":
            return
        self.suggest_tree.place_forget()
        self.clear_msg()
        row = self.hospital_search.search(text)
        if row is None:
            alias = self.hospital_search.find_alias(text)
            if alias is not None:
                self.show_guess(alias)
            else:
                self.show_invalid()
            return

        hpid = row[0]
        self.clear_accident()               # 검색에 성공하면 사고 지점 기능을 끈다
        if self.search_hpid is not None and self.search_hpid in self.markers:
            self.markers[self.search_hpid].change_icon(self.normal_icon(self.search_hpid))
        if hpid in self.markers:
            self.markers[hpid].change_icon(self.sparkle_icon(hpid))
        self.search_hpid = hpid
        self.set_strip(hpid)
        self.open_strip()
        self.map.set_position(row[2], row[3])
        self.map.set_zoom(15)

    def clear_accident(self):
        """사고 지점 기능 끄기: 기다림 · 크로스헤어 · 경로 선 · 테두리 · 반짝임 · 목록"""
        if self.waiting_accident:
            self.stop_waiting()
        if self.cross_marker is not None:
            self.cross_marker.delete()
            self.cross_marker = None
        self.clear_labels()
        for path in self.paths:
            path.delete()
        self.paths = []
        self.routes = []
        self.reset_icons()
        self.accident = None
        self.results = []
        self.result_ids = set()
        self.best = None
        self.selected = None
        self.route_nodes = []
        self.show_empty_list()

    def update_suggest(self, event):
        """검색창 글자를 칠 때마다 추천 목록을 띄우거나 숨기고, 앞 검색 문구를 지운다"""
        self.clear_msg()
        if str(self.search_entry.cget("fg")) == COLOR["placeholder"]:
            names = []
        else:
            names = self.hospital_search.suggest(self.search_entry.get())
        self.suggest_tree.delete(*self.suggest_tree.get_children())
        self.hover_row = ""
        if not names:
            self.suggest_tree.place_forget()
            return
        for i, name in enumerate(names):
            self.suggest_tree.insert("", "end", iid=str(i), values=(name,))
        self.suggest_tree.configure(height=len(names))
        self.suggest_tree.place(in_=self.search_box, x=0, rely=1.0, y=2)
        self.suggest_tree.lift()

    def on_suggest_motion(self, event):
        """마우스가 올라간 줄에만 hover 색"""
        row = self.suggest_tree.identify_row(event.y)
        if row == self.hover_row:
            return
        if self.hover_row and self.suggest_tree.exists(self.hover_row):
            self.suggest_tree.item(self.hover_row, tags=())
        if row:
            self.suggest_tree.item(row, tags=("hover",))
        self.hover_row = row

    def on_suggest_click(self, event):
        """누른 줄의 이름을 검색창에 넣고 목록을 숨긴다"""
        row = self.suggest_tree.identify_row(event.y)
        if not row:
            return
        name = self.suggest_tree.item(row, "values")[0]
        self.fill_entry(name)
        self.suggest_tree.place_forget()

    def fill_entry(self, name):
        self.search_entry.delete(0, "end")
        self.search_entry.config(fg="black")
        self.search_entry.insert(0, name)

    def show_guess(self, name):
        """「(정식 이름)이라고 쓰려던 건가요?」 — 이름을 누르면 검색창에 채운다"""
        self.msg_name.config(text=name, cursor="hand2")
        self.msg_text.config(text=Message.GUESS_TAIL, font=FONT["m"])

    def show_invalid(self):
        """「음, 이 병원은 …」 두 줄"""
        self.msg_name.config(text="", cursor="")
        self.msg_text.config(text="\n".join(Message.INVALID_NAME), font=FONT["s"])

    def clear_msg(self):
        self.msg_name.config(text="", cursor="")
        self.msg_text.config(text="")

    def on_guess_click(self, event):
        name = self.msg_name.cget("text")
        if name:
            self.fill_entry(name)
            self.clear_msg()

    def clear_search(self):
        """검색 반짝임 · 검색창 글자 · 검색 문구 · 추천 목록을 지운다 (띠는 그대로)"""
        if self.search_hpid is not None and self.search_hpid in self.markers:
            self.markers[self.search_hpid].change_icon(self.normal_icon(self.search_hpid))
        self.search_hpid = None
        self.root.focus_set()               # 검색창에서 커서를 빼야 다시 누를 때 안내 글자가 지워진다
        self.search_entry.delete(0, "end")
        self.search_entry.config(fg=COLOR["placeholder"])
        self.search_entry.insert(0, Message.SEARCH_HINT)
        self.clear_msg()
        self.suggest_tree.place_forget()

    # ================================================================ 3.10 사고 지점 찾기
    def find_accident(self):
        """사고 지점 찾기 버튼: 지도 클릭을 기다리기 시작한다"""
        if self.waiting_accident:
            return
        self.clear_search()
        self.clear_selection()              # EX-06
        self.waiting_accident = True
        self.show_boundary()
        self.guide.place(relx=0.5, y=12, anchor="n")
        self.guide.lift()
        self.find_btn.config(bg=COLOR["primary_press"])
        self.map.canvas.config(cursor="crosshair")

    def stop_waiting(self):
        """기다림을 끝내고 안내 · 버튼 색 · 마우스 모양을 되돌린다 (경계선 · 점 무늬는 늘 보이므로 그대로 둔다, D-26)"""
        self.waiting_accident = False
        self.guide.place_forget()
        self.find_btn.config(bg=COLOR["primary"])
        self.map.canvas.config(cursor="")

    def make_outline(self):
        """행정동 142개 테두리에서 한 번만 나오는 변(바깥 변)만 이어 대구 바깥 경계선을 만든다"""
        try:
            with open(BOUNDARY_PATH, encoding="utf-8") as f:
                rings = json.load(f)["rings"]
        except (OSError, ValueError, KeyError):
            return []
        count = {}
        for ring in rings:
            points = [(round(p[0], 6), round(p[1], 6)) for p in ring]
            if points[0] != points[-1]:
                points.append(points[0])
            for a, b in zip(points, points[1:]):
                if a != b:
                    edge = frozenset((a, b))
                    count[edge] = count.get(edge, 0) + 1
        neighbors = {}
        for edge, n in count.items():
            if n == 1:
                a, b = tuple(edge)
                neighbors.setdefault(a, []).append(b)
                neighbors.setdefault(b, []).append(a)
        # 가장 긴 고리 하나를 따라간다 (대구는 한 줄로 이어짐: 바깥 변 2,049개)
        best, seen = [], set()
        for start in neighbors:
            if start in seen:
                continue
            loop, prev, cur = [start], None, start
            seen.add(start)
            while True:
                nxt = [p for p in neighbors[cur] if p != prev]
                if not nxt or nxt[0] == start or nxt[0] in seen:
                    break
                prev, cur = cur, nxt[0]
                loop.append(cur)
                seen.add(cur)
            if len(loop) > len(best):
                best = loop
        return best

    @staticmethod
    def signed_area(points):
        return sum(a[1] * b[0] - b[1] * a[0] for a, b in zip(points, points[1:] + points[:1])) / 2

    def draw_outline(self):
        """대구 경계선(빨강 3px)을 그린다. show()에서 한 번 부르고 지우지 않는다 (D-26)"""
        if len(self.outline) < 3:
            print("대구 경계선 좌표가 없어 경계선을 그리지 못함:", BOUNDARY_PATH)
            return
        self.boundary = self.map.set_polygon(self.outline, outline_color=COLOR["boundary"],
                                             fill_color="", border_width=3)

    def show_boundary(self):
        """경계 밖 점 무늬를 한 번 그리고, 경계선을 그 위로 올린다 (이미 그렸으면 다시 그리지 않음)"""
        if len(self.outline) < 3 or self.shade is not None:
            return
        # 도넛 모양: 바깥 큰 네모 → 경계선 한 바퀴(반대 방향) → 다시 네모
        rect = [(37.5, 127.0), (37.5, 130.5), (34.5, 130.5), (34.5, 127.0)]
        ring = list(self.outline)
        if (self.signed_area(rect) > 0) == (self.signed_area(ring) > 0):
            ring.reverse()
        donut = rect + [rect[0]] + ring + [ring[0], rect[0]]
        self.shade = self.map.set_polygon(donut, fill_color=COLOR["shade"], outline_color="",
                                          border_width=0)
        item = getattr(self.shade, "canvas_polygon", None)
        if item is not None:
            self.map.canvas.itemconfig(item, stipple="gray50")
        if self.boundary is not None and getattr(self.boundary, "canvas_polygon", None) is not None:
            self.map.canvas.tag_raise(self.boundary.canvas_polygon)

    # ================================================================ 3.11 경로 저장
    def save_route_click(self):
        """경로 저장하기 버튼"""
        if self.waiting_accident:
            self.stop_waiting()
        if self.accident is None:
            Message.show_alert(*Message.NO_ACCIDENT)          # EX-13
            return
        key = (self.accident, self.selected)
        if self.selected is not None and key == self.last_saved:
            Message.show_toast(Message.ALREADY_SAVED, self.save_btn, gray=True)
            return
        lat, lon, node = self.accident
        result = self.save.save_route(lat, lon, node, self.results, self.selected, self.route_nodes)
        if result >= 1:
            self.last_saved = key
            self.show_saved()
        elif result == -1:
            Message.show_alert(*Message.NO_SELECT)            # EX-11
        else:
            Message.show_alert(*Message.SAVE_FAIL)            # EX-12

    def show_saved(self):
        """「경로가 저장되었습니다.」를 지도 위쪽 가운데에 2초"""
        if self.saved_label is not None and self.saved_label.winfo_exists():
            self.saved_label.destroy()
        label = tk.Label(self.map_frame, text=Message.SAVED, bg=COLOR["dark"], fg="white",
                         font=FONT["m"], padx=18, pady=9)
        label.place(relx=0.5, y=12, anchor="n")
        label.lift()
        self.saved_label = label
        self.root.after(2000, lambda: label.destroy() if label.winfo_exists() else None)

    # ================================================================ 3.12 과거 경로 열기 · 3.17 돌아오기
    def open_past_routes(self):
        """과거 경로 보기 버튼: 지도 화면을 숨기고 과거 경로 화면을 띄운다"""
        if self.waiting_accident:
            self.stop_waiting()
        self.clear_selection()
        self.reset_icons()
        self.search_hpid = None
        self.suggest_tree.place_forget()
        self.map_screen.pack_forget()
        PastRouteUi(self.root, self.past_route, on_back=self.back_from_past).show()

    def back_from_past(self):
        """숨겨 둔 지도 화면을 그대로 다시 띄운다"""
        self.map_screen.pack(fill="both", expand=True)