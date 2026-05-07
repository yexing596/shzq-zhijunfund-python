import re
import fileinput

open_id_arr1 = []
open_id_arr2 = []
for line in fileinput.input("/Users/caoyang/Downloads/access.log"):
    if "GET /html/answer.html?id=" in line and "&validateCode" in line and " 200" in line and "29/Jul/2021" in line:
        print(line)
        open_id = re.findall("id=(.*?)\&validateCode", line)[0]
        open_id_arr1.append(open_id)
    if "GET /html/answer.html?id=" in line and "&validateCode" in line and " 200" in line and "30/Jul/2021" in line:
        print(line)
        open_id = re.findall("id=(.*?)\&validateCode", line)[0]
        open_id_arr2.append(open_id)

print(len(list(set(open_id_arr1))))
print(len(list(set(open_id_arr2))))

print(len(list(set(open_id_arr1).intersection(set(open_id_arr2)))))
print(len(list(set(open_id_arr1).difference(set(open_id_arr2)))))