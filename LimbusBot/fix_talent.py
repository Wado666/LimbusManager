import json
p = "data/save_state.json"
d = json.load(open(p, encoding="utf-8"))
rec = d["player_sword_path"]["766320077833502773"]
print("before:", rec["talent"])
rec["talent"] = "quai_kiet"
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("after:", rec["talent"])
