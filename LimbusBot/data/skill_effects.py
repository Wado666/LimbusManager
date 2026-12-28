"""data/skill_effects.py

Bảng hiệu ứng skill kiểu thẻ Limbus. Thêm skill mới = thêm dòng dữ liệu, KHÔNG sửa battle.py.
Cú pháp: {"when": mốc, "if": điều kiện|None, "do": hành động, "amount"/"per"/"max"...}
Mốc: on_use, on_hit, heads_hit, clash_win, clash_lose (đã nối); on_crit, on_evade, on_kill, skill_end (chưa nối).
Điều kiện: {"self_poise_gte": N} | {"target_status_gte": ("bleed", N)} | {"coin": N} (xu thứ N, từ 1)
           | {"coin_cracked": False} ([On Hit without Cracking]) | {"coin_heads": True}
Hành động: coin_power | base_power | final_power | gain_poise | gain_status | inflict_status
Nguồn cho "per": "target_burn_bleed", "self_poise", hoặc tên status.

Chỉ nhập hiệu ứng đã khớp NHIỀU nguồn (Prydwen, wiki.gg, limbusdeck, gacha-data.com).
⚠️ KHÔNG nhập Poise cho Ryōshū ở đây: models.gain_poise() đã cộng Poise riêng (bảng từng xu).
⚠️ KHÔNG nhập Rodion: core/rodion.py (dots_coin_power, Fuck Off!, Disposal...) đã xử lý kit của cô.
"""

_POWER_PER_BB = {"when": "on_use", "if": None, "do": "final_power",
                 "per": ("target_burn_bleed", 6), "max": 2}
_COIN_POISE6 = {"when": "on_use", "if": {"self_poise_gte": 6}, "do": "coin_power", "amount": 1}

SKILL_EFFECTS: dict[str, dict[str, list[dict]]] = {
    "ryoshu blade": {
        # Tripleslash (Base 3, +3, 3 xu): [On Use] 6+ Poise -> Coin Power +1; Final Power +1 / 6 (Burn+Bleed), max 2.
        "Tripleslash": [_COIN_POISE6, _POWER_PER_BB],
        # Echoshear (Base 4, +4, 3 xu): như trên; Coin 2 và 3 [On Hit] Inflict 2 Burn. (Coin 1 Poise: bot tự cộng.)
        "Tripleslash - Echoshear": [
            _COIN_POISE6, _POWER_PER_BB,
            {"when": "on_hit", "if": {"coin": 2}, "do": "inflict_status", "status": "burn", "amount": 2},
            {"when": "on_hit", "if": {"coin": 3}, "do": "inflict_status", "status": "burn", "amount": 2},
        ],
        # Rend Space (Base 10, +12, 1 xu): [On Use] Final Power +1 / 4 Poise trên bản thân, tối đa 5.
        "Rend Space": [
            {"when": "on_use", "if": None, "do": "final_power", "per": ("self_poise", 4), "max": 5},
        ],
        # String Connection (Base 14, +3, 2 xu): Coin 1 [On Hit] Inflict 5 Burn + 2 Bleed.
        "Rend Space - String Connection": [
            {"when": "on_hit", "if": {"coin": 1}, "do": "inflict_status", "status": "burn", "amount": 5},
            {"when": "on_hit", "if": {"coin": 1}, "do": "inflict_status", "status": "bleed", "amount": 2},
        ],
    },
    # --- butler (Wuthering Heights Chief Butler Outis) --- Prydwen/wiki.gg. "sink" = status Sink của bot
    # (bot chỉ có 1 số, không tách Potency/Count nên "Sinking Count" cũng cộng vào số này).
    "butler": {
        "Knocking": [
            {"when": "on_use", "if": {"target_status_gte": ("sink", 5)}, "do": "coin_power", "amount": 1},
        ],
        "Dusting": [
            {"when": "on_use", "if": {"target_status_gte": ("sink", 5)}, "do": "coin_power", "amount": 1},
            {"when": "clash_win", "if": None, "do": "inflict_status", "status": "sink", "amount": 2},
        ],
        "As Mistress Commands": [
            {"when": "on_use", "if": {"target_status_gte": ("sink", 7)}, "do": "coin_power", "amount": 1},
            {"when": "clash_win", "if": None, "do": "inflict_status", "status": "sink", "amount": 3},
        ],
    },
    # --- contempt awe (N Corp. E.G.O::Contempt, Awe Ryōshū) --- Prydwen. Bỏ qua "Clash Power +1 nếu có Gaze/Contempt"
    # (bot chưa có Gaze/Contempt).
    "contempt awe": {
        "Be Awed": [
            {"when": "on_use", "if": None, "do": "coin_power", "per": ("target_bleed_tremor", 6), "max": 2},
        ],
        "Cascading Gaze of Awe Underneath Contempt": [
            {"when": "on_use", "if": None, "do": "coin_power", "per": ("self_poise", 5), "max": 2},
        ],
    },
    # --- ardor blossom (LCE E.G.O::Ardor Blossom Star Faust) --- wiki.gg/Prydwen/Cogitopedia. Bot chỉ có 1 số Burn
    # (không tách Potency/Count) nên "+Burn Count" cộng chung vào "burn". Bỏ qua: +% sát thương theo Burn/HP, Atk Weight theo HP.
    "ardor blossom": {
        "Ignition": [
            {"when": "on_use", "if": None, "do": "gain_status", "status": "burn", "amount": 7},
            {"when": "on_use", "if": None, "do": "coin_power", "per": ("self_target_burn", 10), "max": 2},
            {"when": "on_hit", "if": {"coin": 1}, "do": "inflict_status", "status": "burn", "amount": 1},
            {"when": "on_hit", "if": {"coin": 1}, "do": "gain_status", "status": "burn", "amount": 2},
            {"when": "on_hit", "if": {"coin": 2}, "do": "inflict_status", "status": "burn", "amount": 1},
            {"when": "on_hit", "if": {"coin": 2}, "do": "gain_status", "status": "burn", "amount": 2},
        ],
        "E.G.O - A.B.S. Activation": [
            {"when": "on_use", "if": None, "do": "gain_status", "status": "burn", "amount": 4},
            {"when": "on_use", "if": None, "do": "coin_power", "per": ("self_target_burn", 4), "max": 2},
            {"when": "on_hit", "if": {"coin": 1}, "do": "inflict_status", "status": "burn", "amount": 1},
            {"when": "on_hit", "if": {"coin": 2}, "do": "inflict_status", "status": "burn", "amount": 1},
            {"when": "on_hit", "if": {"coin": 3, "coin_cracked": False}, "do": "inflict_status", "status": "burn", "amount": 3},
            {"when": "on_hit", "if": {"coin": 3, "target_status_gte": ("burn", 15)}, "do": "inflict_status", "status": "burn", "amount": 2},
        ],
        "Drawn by Flame": [
            {"when": "on_hit", "if": {"coin": 1}, "do": "inflict_status", "status": "burn", "amount": 3},
            {"when": "on_hit", "if": {"coin": 2}, "do": "inflict_status", "status": "burn", "amount": 3},
        ],
    },
    # --- heishou pack adept --- (nhập ở lượt trước; bản upload của bạn bị thiếu nên đưa lại cho khỏi mất)
    "heishou pack mao branch adept - faust": {
        "Clearing the Path, My Lord.": [
            {"when": "on_use", "if": {"target_status_gte": ("rupture", 4)}, "do": "coin_power", "amount": 1},
            {"when": "on_hit", "if": {"coin": 2}, "do": "inflict_status", "status": "rupture", "amount": 1},
        ],
        "Blinkstep": [
            {"when": "on_use", "if": {"target_status_gte": ("rupture", 4)}, "do": "coin_power", "amount": 1},
            {"when": "on_hit", "if": {"coin": 1}, "do": "inflict_status", "status": "rupture", "amount": 1},
        ],
        "Traceless to Sight and Sound Alike.": [
            {"when": "on_hit", "if": {"coin": 2}, "do": "inflict_status", "status": "rupture", "amount": 1},
            {"when": "on_hit", "if": {"coin": 3}, "do": "inflict_status", "status": "rupture", "amount": 3},
        ],
        "It Shall be Done.": [
            {"when": "on_hit", "if": {"coin": 1}, "do": "inflict_status", "status": "rupture", "amount": 1},
            {"when": "on_hit", "if": {"coin": 2}, "do": "inflict_status", "status": "rupture", "amount": 1},
        ],
    },
}


def get_skill_effects(id_key: str, skill_name: str) -> list[dict]:
    return SKILL_EFFECTS.get(id_key, {}).get(skill_name, [])


# Vũ khí ngẫu nhiên THEO TỪNG XU (kiểu Rien trên thẻ): mỗi xu bốc 1 vũ khí theo "weights"; trùng Attack Type
# của skill -> +match, lệch -> +mismatch (cộng vào dynamic của riêng xu đó), kháng cự tra theo vũ khí của xu.
# Chỉ nhập khi có số thẻ ĐÃ XÁC MINH. Ví dụ cú pháp (số minh hoạ, KHÔNG phải số thật):
#   "the index nursefather - rien": {
#       "<Tên Skill>": {"weights": {"slash": 1, "pierce": 2, "blunt": 2}, "match": 0.4, "mismatch": -0.2},
#   },
WEAPON_ROULETTE: dict[str, dict[str, dict]] = {}


def get_weapon_roulette(id_key: str, skill_name: str) -> dict | None:
    return WEAPON_ROULETTE.get(id_key, {}).get(skill_name)
