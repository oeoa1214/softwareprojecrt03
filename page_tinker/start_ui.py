import os
import tkinter as tk

from page_tinker.style import COLOR, FONT, IMAGE_DIR
from page_tinker.message import Message


class StartUi:
    #⭐ __init__: 메인 화면 생성자 (root = main.py가 만든 Tk 창)
    def __init__(self, root, on_start):
        self.root = root
        self.on_start = on_start
        self.canvas = None      # 메인 화면. go_map에서 destroy()
        self.bg_image = None    # 주황 바탕 그림. 변수로 잡아 두지 않으면 그림이 사라진다

    #⭐ show: Canvas(960x650)에 주황 바탕 그림 · 작품명 · 시작 안내 · 데이터 출처를 그린다
    def show(self):
        self.canvas = tk.Canvas(self.root, width=960, height=650, highlightthickness=0)
        self.canvas.pack(fill="both")
        self.bg_image = tk.PhotoImage(file=os.path.join(IMAGE_DIR, "start_bg.png"))
        self.canvas.create_image(0, 0, anchor="nw", image=self.bg_image)
        # 글자는 모두 Message 상수를 쓴다. 기본 anchor="center"라 (x, y)가 글자 가운데다
        self.canvas.create_text(480, 290, text=Message.TITLE, fill=COLOR["white"], font=FONT["2xl"])
        self.canvas.create_text(480, 345, text=Message.START, fill=COLOR["white"], font=FONT["m"])
        self.canvas.create_text(480, 626, text=Message.SOURCE, fill=COLOR["white"], font=FONT["xs"])

    #⭐ enable_click: 창 전체 클릭을 받기 시작한다. root에 걸었으므로 작품명 · 안내 글자 위를 눌러도 불린다
    def enable_click(self):
        self.root.bind("<Button-1>", self.go_map)

    #⭐ go_map: 지도 화면으로 한 번만 넘어가는 함수 (클릭을 먼저 떼서 클릭이 두 번 오지 않게 함)
    def go_map(self, event):
        self.root.unbind("<Button-1>")
        self.canvas.destroy()
        self.on_start()
