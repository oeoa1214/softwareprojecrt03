import csv

# 맨 위 폴더에서 py tools/파일이름.py로 실행해도 service 폴더를 찾도록 프로젝트 폴더를 경로에 넣는다
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from service.hospital_api import HospitalApi

with open("data/hospital_list_response.xml", "rb") as f:
    list_xml = f.read()
with open("data/hospital_beds_response.xml", "rb") as f:
    beds_xml = f.read()

rows = HospitalApi().make_hospitals(list_xml, beds_xml)
with open("data/dummy_hospital.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["hpid", "name", "lat", "lon", "addr", "tel", "beds"])
    for hpid, name, lat, lon, node_id, addr, tel, beds in rows:
        w.writerow([hpid, name, lat, lon, addr, tel, "" if beds is None else beds])
print("data/dummy_hospital.csv 저장:", len(rows), "곳 (병상 정보 있는 곳", sum(r[7] is not None for r in rows), "곳)")
