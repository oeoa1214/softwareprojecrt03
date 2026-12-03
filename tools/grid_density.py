import csv
import matplotlib.pyplot as plt
# 맨 위 폴더에서 py tools/파일이름.py로 실행해도 service 폴더를 찾도록 프로젝트 폴더를 경로에 넣는다
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from service.crossroad import Crossroad

plt.rcParams["font.family"] = "Malgun Gothic"     # 윈도우 한글 글꼴
plt.rcParams["axes.unicode_minus"] = False

nodes = []
with open("data/node.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f):
        nodes.append((int(r["node_id"]), float(r["lat"]), float(r["lon"])))

c = Crossroad(nodes)
grid = c._Crossroad__grid                         # (행, 열) → 그 칸의 교차로 목록

rows = [key[0] for key in grid]
cols = [key[1] for key in grid]
min_row, max_row = min(rows), max(rows)
min_col, max_col = min(cols), max(cols)

# 칸마다 교차로 수를 2차원 표로 만든다 (빈 칸은 0)
table = [[0] * (max_col - min_col + 1) for _ in range(max_row - min_row + 1)]
for (row, col), node_list in grid.items():
    table[row - min_row][col - min_col] = len(node_list)

counts = [len(node_list) for node_list in grid.values()]

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

# 왼쪽: 지도 모양 밀도 그림 (행이 클수록 북쪽이라 origin="lower")
image = ax1.imshow(table, origin="lower", cmap="YlOrRd", interpolation="nearest")
fig.colorbar(image, ax=ax1, label="칸 하나의 교차로 수")
ax1.set_title(f"칸별 교차로 수 (교차로 {len(nodes):,}개, 교차로 있는 칸 {len(grid):,}개)")
ax1.set_xlabel("열 (경도 방향, 오른쪽 = 동쪽)")
ax1.set_ylabel("행 (위도 방향, 위 = 북쪽)")

# 오른쪽: 칸 하나에 교차로가 몇 개인 칸이 몇 개 있는지
ax2.hist(counts, bins=range(1, max(counts) + 2), color="tab:orange", edgecolor="black")
ax2.axvline(len(nodes) / len(grid), color="blue", linestyle="--",
            label=f"평균 {len(nodes) / len(grid):.2f}개")
ax2.set_title("칸 하나의 교차로 수 분포")
ax2.set_xlabel("칸 하나의 교차로 수")
ax2.set_ylabel("칸 수")
ax2.legend()

plt.tight_layout()
plt.savefig("grid_density.png", dpi=150)
plt.show()
