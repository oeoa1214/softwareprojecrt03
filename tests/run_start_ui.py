import os
import sys
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from page_tinker.message import Message
from page_tinker.start_ui import StartUi

root = tk.Tk()
root.geometry("960x650")
root.resizable(False, False)
Message.root = root
start = StartUi(root, on_start=lambda: print("지도 화면 열기"))
start.show()


#⭐ ready: 준비가 끝나면 메인 화면 클릭을 받기 시작하는 함수
def ready():
    print("클릭 받기 시작")
    start.enable_click()


root.after(2000, ready)   # 데이터 준비가 2초 걸린다고 치고
root.mainloop()
