"""data/rien_kit.py

NGUỒN DUY NHẤT cho kit "The Index Nursefather - Rien" (boss) theo limbuscompany.wiki.gg/wiki/Rien/Enemy.
Thuần dữ liệu, KHÔNG import discord/battle/data.* ở top-level nên identities.py / skill_power.py / damage_kit.py /
coin_kit.py / skill_effects.py import được mà không vòng.

Đọc thẻ: "4 Blunt + 2  [Coin][Coin]" = Base Power 4, Coin Power +2, 2 xu. Mọi skill đều Atk Weight 5
(Furioso Crescendo / Lacrimosa-Crescendo = 7).

HAI BẢNG SKILL CÙNG TÊN (số khác nhau, wiki Rien/Enemy):
  • SKILLS    = Phase 2 (số cũ, giữ nguyên) — `skill(name)` mặc định trả bảng này.
  • SKILLS_P1 = Phase 1 — `skill(name, phase=1)`. Skill chưa khai ở P1 (Furioso-Replica) dùng chung bảng SKILLS.
  `effective_skill(name, phase, unlock)` trả bản đã áp Unlock (đổi xu Unbreakable, [Clash Win] của Unlock III).
  `profile_override(name, phase, unlock)` trả (Base, Coin, loại xu) thật để đè lên SKILL_POWER (khoá theo tên, chỉ có số P2).

ĐÃ NỐI (dungeon_battle.py + core/rien_state.py): Fortuna, Indulgence, Unlock, Final Power Clash Win, vũ khí từng xu theo Fortuna,
Clash Power/Mang của Furioso, skill Phase 1 riêng + hiệu ứng theo Unlock.
ĐÃ NỐI THÊM (từ đoạn Unique Status Effects người dùng dán): 9 vũ khí Oracle Device (WEAPONS bên dưới), Prescript: [Device] I-IV,
Shin (心) - Rien, Karmic Consequence (Defense Level Down/Fragile/Clash Power Down), Rien's Mask / Sizzling Wound, Indulgence (+Sinking).
⚠️ Cách quy đổi (bot chỉ có 1 số mỗi status): "+N Potency and Count" cộng chung = 2N (VD hatchet bản Full Unlock: 2 Poise + 2 Count = 4).
⚠️ "(... Count)" của Poise/Sinking: bot chỉ có 1 số mỗi status -> cộng chung (giống ghi chú skill_effects.py).
"""
from __future__ import annotations

RIEN_KEY = "the index nursefather - rien"
LEVEL = 85            # Level của Rien (wiki Rien/Enemy)
DEFENSE_LEVEL = 88    # Defense Level thân Rien (wiki: Defense 88) — dùng cho chênh Offense/Defense Level khi người chơi đánh Rien
ATK_WEIGHT = 1          # skill thường của Rien: 1 ô (chỉ họ Furioso mới 7, khai riêng atk_weight=7 ở từng skill)
ATK_WEIGHT_FURIOSO = 7

# 🖤 URL embed hiệu ứng. Để "" thì embed vẫn hiện (chỉ chữ), điền URL ảnh/GIF vào là có ảnh ngay.
RIEN_AURA_URL = "https://cdn.discordapp.com/attachments/1517544848918450191/1573659923386990692/Video_Project_119.gif?ex=6b02d082&is=6b017f02&hm=95a63d4d284e2cc82b6b8067b5fba89ce57dfd57cf48b9a2cd00f12e19015ff9&"      # aura đen khi Procuration [Hermes] đủ 9 (lượt tung Furioso), hiện như embed Shin
RIEN_FINALE_URL = "https://cdn.discordapp.com/attachments/1517544848918450191/1550863866844680192/tenor.gif?ex=6b0247c7&is=6b00f647&hm=97e3e1a5a0353a48b624ca60e402c552d396d23cc1203e207e945e1db073c1e8&"    # cảnh 1% HP: Forest for the Flames
RIEN_SHIN_URL = "https://cdn.discordapp.com/attachments/1517544848918450191/1573650816458428497/Video_Project_118.gif?ex=6b02c807&is=6b017687&hm=e92eeee591a66bf94abdbb1dcb83e3317dfcb8d86946e46973fa1d983ae75bb9&"      # Shin (心) - Rien: hiện lúc đổi Phase 1 -> 2 (wiki: nhận ngay nếu chưa có)
RIEN_PRESCRIPT_URL = "https://cdn.discordapp.com/attachments/1517544848918450191/1573712299368124538/awRrBqBFot7MihBT4.gif?ex=6b03014a&is=6b01afca&hm=9f01e6d864736ffca58a3f133bbc8c93c9c7c75dee5d2b22d086857a71bf1b02&"   # URL ảnh/gif hiện trong embed khi người chơi gõ !prescript (để trống = embed không có ảnh)
RIEN_PRESCRIPT_CLEAR_URL = "https://cdn.discordapp.com/attachments/1517544848918450191/1573792925652095167/Video_Project_120.gif?ex=6b034c61&is=6b01fae1&hm=5c92c146934f8ca3f66697d944079ecfc506a89990bcf36798755f0ae022946a&"   # URL ảnh/gif hiện trong embed khi Rien thực thi được Prescript (Undertake Prescript ✅) cuối lượt (để trống = embed không có ảnh)
RIEN_UNMASK_URL = "https://cdn.discordapp.com/attachments/1517544848918450191/1573650014524145715/Video_Project_117.gif?ex=6b02c748&is=6b0175c8&hm=59415a30e413c115d45932eddcf552318cc0e50e204dad93020cd212f0c81212&"    # Phase 1 -> Phase 2: Rien gỡ mặt nạ (Rien's Mask -> Sizzling Wound)

# Trọng số bốc vũ khí MỖI XU (Phase 2). Wiki chỉ ghi "vũ khí cùng Attack Type xuất hiện thường hơn; từ 75 / 150 Fortuna thì
# ít dần" — SỐ cụ thể chưa có nguồn: 2:1:1 (cùng loại = 50%) là ƯỚC LƯỢNG, sửa ở _MATCH_WEIGHT. Phase 1 bốc đều (uniform=True).
_MATCH_WEIGHT = {0: 2.0, 75: 1.0, 150: 0.5}


def weapon_weights(damage_type: str, fortuna: int = 0, uniform: bool = False) -> dict[str, float]:
    if uniform:
        return {t: 1.0 for t in ("slash", "pierce", "blunt")}
    w = _MATCH_WEIGHT[150] if fortuna >= 150 else _MATCH_WEIGHT[75] if fortuna >= 75 else _MATCH_WEIGHT[0]
    return {t: (w if t == damage_type else 1.0) for t in ("slash", "pierce", "blunt")}


# ======================================================================================================
# 🗡️ ORACLE DEVICE [Caduceus] — 9 vũ khí (wiki Rien/Enemy, Unique Status Effects). Mỗi xu bốc 1 vũ khí. Có 2 bản số:
#   Phase 1 = bản thường, Phase 2 (Full Unlock) = bản "(2)" mạnh hơn.
# fx: dmg = +% sát thương CỦA XU đó | poise/sink = nhận Poise / gây Sinking [On Hit without Cracking] (đã cộng cả Count)
#     off_up/def_down = Offense Level Up lên bản thân / Defense Level Down lên mục tiêu (limit = số lần/lượt)
#     stagger = nâng ngưỡng Stagger mục tiêu | frag = loại Fragility gây lên mục tiêu | crit = chắc chắn Crit
#     next_turn = hiệu ứng tính từ lượt SAU (Phase 1: "next turn"); không có = áp ngay (Phase 2: "until next turn").
# ======================================================================================================
WEAPON_KEYS = ["hatchet", "stiletto", "bastard", "rapier", "hammer", "greatsword", "lance", "whip", "scythe"]
WEAPON_TYPE = {"hatchet": "blunt", "stiletto": "pierce", "bastard": "slash", "rapier": "pierce", "hammer": "blunt",
               "greatsword": "slash", "lance": "pierce", "whip": "blunt", "scythe": "slash"}
WEAPONS_BY_TYPE = {t: [k for k in WEAPON_KEYS if WEAPON_TYPE[k] == t] for t in ("slash", "pierce", "blunt")}
# 🗡️ URL ảnh/gif hiện trong embed từng xu khi vũ khí đó được bốc (embed "On Hit" sau Kết Quả Chung Cuộc).
# Để "" = embed vẫn hiện (chỉ chữ, không ảnh). Điền URL ảnh/GIF của từng vũ khí vào đây.
WEAPON_EMBED_URL: dict[str, str] = {
    "hatchet": "", "stiletto": "", "bastard": "", "rapier": "", "hammer": "",
    "greatsword": "", "lance": "", "whip": "", "scythe": "",
}
# Clip/ảnh theo (vũ khí, CẤP SKILL) — khớp tab Weapons trên wiki (Skill 1/2/3 của từng vũ khí).
# Cấp skill = số xu của skill đánh thường: 2 xu -> 1, 3 xu -> 2, 4 xu -> 3. Họ Furioso (9 xu, vũ khí đủ 9 loại) dùng clip cấp 3
# (wiki: Skill 3-2). Skill vũ khí cố định khác (Aim Toward...) không có cấp -> dùng WEAPON_EMBED_URL.
# Discord embed KHÔNG phát được video: điền URL GIF/WebP/ảnh (không phải .webm/.mp4). Để "" = rơi về WEAPON_EMBED_URL, rồi về không ảnh.
WEAPON_CLIP_URL: dict[tuple[str, int], str] = {(w, t): "" for w in WEAPON_KEYS for t in (1, 2, 3)}
# ĐIỀN URL VÀO GIỮA CẶP "" — mỗi hàng 1 vũ khí, 3 ô = Skill 1 | Skill 2 | Skill 3 (khớp tên clip trên wiki).
WEAPON_CLIP_URL.update({
    # Hatchet
    ("hatchet", 1): "https://cdn.discordapp.com/attachments/1517544848918450191/1573821469031399454/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Hatchet_1a.gif?ex=6b0366f6&is=6b021576&hm=eec3e2bab8e63871e9cc1395c2c334336fad515b101a31adfba5d960426f9da3&",
    ("hatchet", 2): "https://cdn.discordapp.com/attachments/1517544848918450191/1573821541010112682/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Hatchet_2a.gif?ex=6b036707&is=6b021587&hm=7c53194efefeec9ee0bb676503ebd40b5b372001909bc7be948696802c420801&",
    ("hatchet", 3): "https://cdn.discordapp.com/attachments/1517544848918450191/1573821597557596180/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Hatchet_3a.gif?ex=6b036715&is=6b021595&hm=fe1e8a36a9ff6a5ec63921c783cf68f698f539e5fb91d06d1e7c436888c0a6d9&",
    # Stiletto
    ("stiletto", 1): "https://cdn.discordapp.com/attachments/1517544848918450191/1573822289764683786/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Stiletto_1a.gif?ex=6b0367ba&is=6b02163a&hm=2e9b4a425decf2236c6ee896bb13044754f54430eb886b2d9403c20c7b69e062&",
    ("stiletto", 2): "https://cdn.discordapp.com/attachments/1517544848918450191/1573822329224433725/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Stiletto_2a.gif?ex=6b0367c3&is=6b021643&hm=6cbc3b6121d5d6576265ac286e4fe582229fcedd113a66832d498df9ad448038&",
    ("stiletto", 3): "https://cdn.discordapp.com/attachments/1517544848918450191/1573822386577342624/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Stiletto_3a.gif?ex=6b0367d1&is=6b021651&hm=feb885eb692932b0a394f23576c1f066644beae329c3dde97761f35dc9eb6016&",
    # Bastard Sword
    ("bastard", 1): "https://cdn.discordapp.com/attachments/1517544848918450191/1573823217838067843/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Bastard_Sword_1a.gif?ex=6b036897&is=6b021717&hm=266178c2b455ab19ed8e26a9dd9f6ac6398a264a7b34294f9cd82cb40ad5cc2b&",
    ("bastard", 2): "https://cdn.discordapp.com/attachments/1517544848918450191/1573823256027341040/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Bastard_Sword_2a.gif?ex=6b0368a0&is=6b021720&hm=3ab9a254c97ffbcba23cf245310548731d9c22d18e78120dde0f0e747e22fd90&",
    ("bastard", 3): "https://cdn.discordapp.com/attachments/1517544848918450191/1573823297169264762/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Bastard_Sword_3a.gif?ex=6b0368aa&is=6b02172a&hm=55321a2b025b27cc340c1706c7013072f0c4710cc9911578bdb612e5e7a2afbe&",
    # Rapier
    ("rapier", 1): "https://cdn.discordapp.com/attachments/1517544848918450191/1573824439110602902/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Rapier_1a.gif?ex=6b0369ba&is=6b02183a&hm=48ad1c610e856ef1a16d1e0209ee240d563aa6c5827833c5ca37390802d935c0&",
    ("rapier", 2): "https://cdn.discordapp.com/attachments/1517544848918450191/1573824486975873114/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Rapier_2a.gif?ex=6b0369c5&is=6b021845&hm=9c02c3663e97fd388fefb06c604b870d793cbdcb9618d83d5f467d1f62d41620&",
    ("rapier", 3): "https://cdn.discordapp.com/attachments/1517544848918450191/1573824549215146104/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Rapier_3a.gif?ex=6b0369d4&is=6b021854&hm=7791f1237c47b252b8e96afffc1ce27d905db33fa8b0945b974c26e23449bcf6&",
    # Hammer
    ("hammer", 1): "https://cdn.discordapp.com/attachments/1517544848918450191/1573825213915725986/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Hammer_1a.gif?ex=6b036a73&is=6b0218f3&hm=c2eb236ef4661733f6b5ac59591ef093e66d137fc01ead3d07ee817fddf69971&",
    ("hammer", 2): "https://cdn.discordapp.com/attachments/1517544848918450191/1573825243422793900/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Hammer_2a.gif?ex=6b036a7a&is=6b0218fa&hm=74f7bc35268b47221f757c6a39a7b588411c3adc9a6aaf5520ef79fd0c8cebfc&",
    ("hammer", 3): "https://cdn.discordapp.com/attachments/1517544848918450191/1573825317951381656/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Hammer_3a.gif?ex=6b036a8c&is=6b02190c&hm=f8c0a84b442548f2d4afc5808ae3e8a17f563c24592285445434449311b3fe8f&",
    # Great Sword
    ("greatsword", 1): "https://cdn.discordapp.com/attachments/1517544848918450191/1573826082925449266/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Great_Sword_1a.gif?ex=6b036b42&is=6b0219c2&hm=857310340fb74fb6102fcdc426e0b8862b563f46178e6e28f085e05eca1d8389&",
    ("greatsword", 2): "https://cdn.discordapp.com/attachments/1517544848918450191/1573826115825303632/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Great_Sword_2a.gif?ex=6b036b4a&is=6b0219ca&hm=48eac7815519b1d12adf486e73b547d5c57bf8d17e9bff3742303cf67190d982&",
    ("greatsword", 3): "https://cdn.discordapp.com/attachments/1517544848918450191/1573826161278984253/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Great_Sword_3a.gif?ex=6b036b55&is=6b0219d5&hm=fe3a5870a1853cd29582427843d176e9632cb265f5f5cc70c31e826423a58da9&",
    # Lance
    ("lance", 1): "https://cdn.discordapp.com/attachments/1517544848918450191/1573826913355694110/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Lance_1a.gif?ex=6b036c08&is=6b021a88&hm=28338f090339ccfb36fedd0cfc29b1fca4a59213e767142bbca39b4bb92e03e0&",
    ("lance", 2): "https://cdn.discordapp.com/attachments/1517544848918450191/1573826940463480992/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Lance_2a.gif?ex=6b036c0e&is=6b021a8e&hm=78257876091298f20d5237ffcb87f0e4affcedffb573f58e57502fcab6e4afd5&",
    ("lance", 3): "https://cdn.discordapp.com/attachments/1517544848918450191/1573826974156062920/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Lance_3a.gif?ex=6b036c16&is=6b021a96&hm=0aa94309652d28f34a04ca52cf24c3f57def89db8a339ea9bf5e3712b5eebaa7&",
    # Whip
    ("whip", 1): "https://cdn.discordapp.com/attachments/1517544848918450191/1573827582414037173/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Whip_1a.gif?ex=6b036ca7&is=6b021b27&hm=c4412964acefd280494581927861199d5a0c64c7576bf1ff2cd177e1432331f0&",
    ("whip", 2): "https://cdn.discordapp.com/attachments/1517544848918450191/1573827613871448145/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Whip_2a.gif?ex=6b036caf&is=6b021b2f&hm=0bcdd479b7a71a8668c94babc1a18effbd6153a2de99b3cb7921ece1ffd8c971&",
    ("whip", 3): "https://cdn.discordapp.com/attachments/1517544848918450191/1573827651418726430/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Whip_3a.gif?ex=6b036cb8&is=6b021b38&hm=3d6f6163d3483902602e62d3b9ff2d5c5a548dcaf8115139c551b3ad455cf74c&",
    # Scythe
    ("scythe", 1): "https://cdn.discordapp.com/attachments/1517544848918450191/1573828352572399756/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Scythe_1a.gif?ex=6b036d5f&is=6b021bdf&hm=3afcbc80aca0774cc0308df1d051e17a9f1e96dd3cc084839c1dcd7f5a174dea&",
    ("scythe", 2): "https://cdn.discordapp.com/attachments/1517544848918450191/1573828388022652928/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Scythe_2a.gif?ex=6b036d68&is=6b021be8&hm=f4568e1e31f5bb95787957eee038bd4b88fc4d4c9ec0af8019a779345f9ef486&",
    ("scythe", 3): "https://cdn.discordapp.com/attachments/1517544848918450191/1573828421497126962/The_House_of_Spiders_The_Index_Nursefather_Yi_Sang_Skill_Scythe_3a.gif?ex=6b036d70&is=6b021bf0&hm=335e2aa8e4f472ab2e8e8d3b77e28470d819d994a9a30024ba3b700b3b0fae0c&",
})
_TIER_BY_COINS = {2: 1, 3: 2, 4: 3}

# Clip hoạt ảnh SKILL (tab Skill Animations trên wiki): URL KHÔNG khai ở đây nữa — nguồn duy nhất là data/assets.py
# (ID_RIEN_ANIM_MASK_1..3_2 / ID_RIEN_ANIM_SIZZLING_1..3_2, gom thành ID_RIEN_SKILL_ANIM_MASK / ID_RIEN_SKILL_ANIM_SIZZLING).
# MASK = Wound-casing Mask (CHƯA Shin), SIZZLING = Sizzling Wound (ĐÃ Shin). "3-2" = họ Furioso (9 xu).


def skill_anim_key(skill_name: str | None, phase: int = 2) -> str | None:
    """"1"/"2"/"3" theo số xu (2/3/4), "3-2" cho họ Furioso (9 xu); None nếu skill không thuộc 4 loại này."""
    try:
        s = skill(skill_name or "", phase)
    except Exception:
        return None
    n = len(s.get("coins") or [])
    if s.get("weapon") == (0, 0):
        return "3-2" if n == 9 else None
    t = _TIER_BY_COINS.get(n)
    return str(t) if t else None


def skill_anim_url(skill_name: str | None, shin: bool = False, phase: int = 2) -> str:
    """URL clip hoạt ảnh của skill: shin=True -> bộ Sizzling Wound, ngược lại bộ Wound-casing Mask."""
    k = skill_anim_key(skill_name, phase)
    if not k:
        return ""
    try:  # import trễ: file này không được import data.* ở top-level (tránh vòng)
        from data import assets
        table = assets.ID_RIEN_SKILL_ANIM_SIZZLING if shin else assets.ID_RIEN_SKILL_ANIM_MASK
        # Clip RIÊNG theo tên skill (Furioso-Replica / [Crescendo] / [Lacrimosa-Crescendo]) ưu tiên hơn clip chung của cấp.
        own = getattr(assets, "ID_RIEN_SKILL_ANIM_BY_NAME", {}).get(ALIASES.get(skill_name or "", skill_name or ""), {})
        url = own.get("sizzling" if shin else "mask", "")
    except Exception:
        return ""
    return url or table.get(k, "") or ""



def skill_tier(skill_name: str | None, phase: int = 2) -> int | None:
    """Cấp 1/2/3 của skill Rien (theo số xu) để chọn clip vũ khí; None nếu không thuộc lưới 3 cấp."""
    try:
        s = skill(skill_name or "", phase)
    except Exception:
        return None
    n = len(s.get("coins") or [])
    if s.get("weapon") == (0, 0):
        return 3 if n == 9 else None   # Furioso: 9 xu
    return _TIER_BY_COINS.get(n)


def weapon_url(key: str | None, skill_name: str | None = None, phase: int = 2) -> str:
    """URL hiện trong embed khi xu bốc vũ khí `key` ở skill `skill_name`: clip (vũ khí, cấp) -> URL chung của vũ khí -> ""."""
    if not key:
        return ""
    t = skill_tier(skill_name, phase)
    return (WEAPON_CLIP_URL.get((key, t)) if t else "") or WEAPON_EMBED_URL.get(key, "") or ""


WEAPON_NAMES = {"hatchet": "Hatchet", "stiletto": "Stiletto", "bastard": "Bastard Sword", "rapier": "Rapier",
                "hammer": "Hammer", "greatsword": "Greatsword", "lance": "Lance", "whip": "Whip", "scythe": "Scythe"}
WEAPON_FX: dict[str, tuple[dict, dict]] = {   # key -> (Phase 1, Phase 2)
    "hatchet":    ({"poise": 2}, {"poise": 4}),
    "stiletto":   ({"sink": 2}, {"sink": 4}),
    "bastard":    ({"dmg": 0.05, "off_up": 1, "limit": 2, "next_turn": True}, {"dmg": 0.075, "off_up": 1, "limit": 2}),
    "rapier":     ({"dmg": 0.05, "def_down": 1, "limit": 2, "next_turn": True}, {"dmg": 0.075, "def_down": 1, "limit": 2}),
    "hammer":     ({"dmg": 0.05, "stagger": 3}, {"dmg": 0.075, "stagger": 5}),
    "greatsword": ({"dmg": 0.10, "frag": "slash", "limit": 2}, {"dmg": 0.15, "frag": "slash", "limit": 2}),
    "lance":      ({"dmg": 0.10, "frag": "pierce", "limit": 2}, {"dmg": 0.15, "frag": "pierce", "limit": 2}),
    "whip":       ({"dmg": 0.10, "frag": "blunt", "limit": 2}, {"dmg": 0.15, "frag": "blunt", "limit": 2}),
    "scythe":     ({"dmg": 0.20, "crit": True}, {"dmg": 0.30, "crit": True}),
}


def weapon_fx(key: str, phase: int = 2) -> dict:
    """Hiệu ứng của vũ khí `key` ở Phase 1 hoặc 2 (Phase 2 = bản Full Unlock)."""
    return dict(WEAPON_FX[key][1 if phase == 2 else 0])


def pick_weapon(weapon_type: str | None, rng=None) -> str:
    """Bốc 1 vũ khí của loại `weapon_type` (3 vũ khí/loại, đều nhau); loại lạ/None -> bốc cả 9."""
    import random as _r
    rng = rng or _r
    pool = WEAPONS_BY_TYPE.get(weapon_type or "", WEAPON_KEYS)
    return rng.choice(pool)


def furioso_weapon_order(rng=None) -> list[str]:
    """Thứ tự vũ khí của 9 lần tung Furioso: đủ 9 loại khác nhau (Prescript: [Device] III = "9 different weapon types")."""
    import random as _r
    rng = rng or _r
    order = list(WEAPON_KEYS)
    rng.shuffle(order)
    return order


def _on_use(poise): return {"when": "on_use", "if": None, "do": "gain_poise", "amount": poise}
def _poise(c, n, nc=False): return {"when": "on_hit", "if": {"coin": c, **({"coin_cracked": False} if nc else {})}, "do": "gain_poise", "amount": n}
def _sink(c, n, nc=False): return {"when": "on_hit", "if": {"coin": c, **({"coin_cracked": False} if nc else {})}, "do": "inflict_status", "status": "sink", "amount": n}


N, U = "normal", "unbreakable"
BASE_VI = {"blunt": "Blunt", "pierce": "Pierce", "slash": "Slash"}

# ======================================================================================================
# PHASE 2 (bảng gốc). key = tên skill. weapon = (cùng loại, lệch loại) cộng vào sát thương.
# clash_win = hiệu ứng [Clash Win]; fortuna_off = mốc Fortuna làm hiệu ứng đó mất.
# ======================================================================================================
# Furioso: 9 lượt tung đều là Unbreakable (xu 2 Reuse 7 lần trên thẻ = 9 lần tung; bot gộp thành 9 xu). Mỗi lượt [On Hit w/o Cracking] Inflict 1 Sinking.
_FURIOSO_FX = {i: [_sink(i, 1, True)] for i in range(2, 10)}
SKILLS: dict[str, dict] = {
    # ---------- 2 xu, Lv 79 ----------
    "Slam Down with Weight, Topple the Body": dict(
        type="blunt", base=4, coin=2, coins=[N, N], level="79 (85-1)", weapon=(0.30, -0.15),
        on_use=[_on_use(2)],   # 1 Poise + 1 Poise Count
        coin_fx={2: [_sink(2, 2), _poise(2, 2)]}),   # wiki: chỉ xu 2 có hiệu ứng
    "Lay Vertical The End, Insert Up to the Wick": dict(
        type="pierce", base=4, coin=2, coins=[N, N], level="79 (85-1)", weapon=(0.30, -0.15),
        on_use=[_on_use(2)],
        coin_fx={1: [_sink(1, 1), _poise(1, 1)], 2: [_sink(2, 1), _poise(2, 1)]}),
    "Lay the Blade on its Side, Slice Like a Severed Breath": dict(
        type="slash", base=4, coin=2, coins=[N, N], level="79 (85-1)", weapon=(0.30, -0.15),
        on_use=[_on_use(2)],
        coin_fx={1: [_sink(1, 1), _poise(1, 1)], 2: [_sink(2, 1), _poise(2, 1)]}),   # coin 2: +Count -> cộng chung
    # ---------- 3 xu (xu 3 Unbreakable), Lv 80 ----------
    "Swing to Fell, Have it Meet the Ground": dict(
        type="blunt", base=4, coin=2, coins=[N, N, U], level="80 (85+0)", weapon=(0.40, -0.20),
        on_use=[_on_use(3)],
        clash_win=dict(do="stagger_threshold", who="self", amount=-15, fortuna_off=75),
        coin_fx={2: [_sink(2, 4)], 3: [_poise(3, 1), _sink(3, 1, True)]}),
    "Aim Toward a Point, Let it Echo Within": dict(
        type="pierce", base=4, coin=2, coins=[N, N, U], level="80 (85+0)", weapon=(0.40, -0.20),
        on_use=[_on_use(3)],
        clash_win=dict(do="inflict_status", status="power_down", amount=2, next_turn=True, fortuna_off=75),
        coin_fx={1: [_sink(1, 3)], 2: [_sink(2, 1)], 3: [_poise(3, 1), _sink(3, 1, True)]}),
    "Carve at a Low Slant, Peel What Remains": dict(
        type="slash", base=4, coin=2, coins=[N, N, U], level="80 (85+0)", weapon=(0.40, -0.20),
        final_power_per_unlock=1,   # Final Power +1 mỗi Unlock Stage (tối đa 3)
        on_use=[_on_use(3)],
        clash_win=dict(do="gain_status", status="power_up", amount=2, next_turn=True, fortuna_off=75),
        coin_fx={1: [_sink(1, 2)], 2: [_sink(2, 2)], 3: [_poise(3, 1), _sink(3, 1, True)]}),
    # ---------- 4 xu (xu 3-4 Unbreakable), Lv 83, Clash bất kể Speed ----------
    "Destroy the Sound, Crush Flat the Thought": dict(
        type="blunt", base=4, coin=2, coins=[N, N, U, U], level="83 (85+3)", weapon=(0.60, -0.30), ignore_speed=True,
        indulgence=True, on_use=[_on_use(5)],   # 3 Poise + 2 Poise Count
        clash_win=dict(do="stagger_threshold", who="target", amount=25, fortuna_off=150),
        coin_fx={1: [_sink(1, 3, True)], 2: [_sink(2, 2, True)], 3: [_poise(3, 2, True)], 4: [_poise(4, 2, True)]}),
    "Stab the Silence's Heart, Penetrate the Memory": dict(
        type="pierce", base=4, coin=2, coins=[N, N, U, U], level="83 (85+3)", weapon=(0.60, -0.30), ignore_speed=True,
        indulgence=True, on_use=[_on_use(5)],
        clash_win=dict(do="gain_status", status="damage_up", amount=2, next_turn=True, fortuna_off=150),
        coin_fx={1: [_sink(1, 3, True)], 2: [_poise(2, 3, True)], 3: [_sink(3, 2, True)], 4: [_poise(4, 2, True)]}),
    "With Tempered Secret, Cut the Form": dict(
        type="slash", base=4, coin=2, coins=[N, N, U, U], level="83 (85+3)", weapon=(0.60, -0.30), ignore_speed=True,
        indulgence=True, on_use=[_on_use(5)],
        clash_win=dict(do="final_power", amount=3, fortuna_off=150),
        coin_fx={1: [_poise(1, 3, True)], 2: [_poise(2, 3, True)], 3: [_sink(3, 2, True)], 4: [_sink(4, 2, True)]}),
    # ---------- Phase 2 ----------
    "Remember This, Sweetheart? Only You Can Clash Against This Move.": dict(
        type="pierce", base=5, coin=5, coins=[U, U, U], level="80 (85+0)", weapon=(0, 0), only_ryoshu_clash=True,
        on_use=[],
        coin_fx={1: [_sink(1, 3, True)], 2: [_sink(2, 2, True)], 3: [_sink(3, 2, True)]}),
    "Furioso-Replica": dict(
        type="slash", base=5, coin=1, coins=[U] * 9, level="84 (85+4)", weapon=(0, 0), atk_weight=7, ignore_speed=True,
        mode="sequential", on_use=[_on_use(6)],   # 3 Poise + 3 Count
        furioso=dict(clash_power=5, fortuna_step=10, mang_final_power=4, mang_damage=0.40, mang_sp_loss=20,
                     win=(3, 1, 1), lose=(4, 9), win_poise=6),   # win = Bleed, Bind, Fragile; lose = Damage Down, Paralyze
        coin_fx=_FURIOSO_FX),
    "Furioso [Crescendo]": dict(
        type="slash", base=5, coin=1, coins=[U] * 9, only_ryoshu_ego_clash=True, level="85 (85+5)", weapon=(0, 0), atk_weight=7, ignore_speed=True,
        mode="sequential", on_use=[_on_use(12)], furioso=dict(clash_power=10, mang_final_power=6, mang_damage=0.70, mang_sp_loss=25, fortuna_step=20, win=(4, 2, 2), lose=(6, 9)),   # 6 Poise + 6 Count
        coin_fx=_FURIOSO_FX),
    "Furioso [Lacrimosa-Crescendo]": dict(
        type="slash", base=5, coin=1, coins=[U] * 9, only_ryoshu_ego_clash=True, level="86 (85+6)", weapon=(0, 0), atk_weight=7, ignore_speed=True,
        mode="sequential", on_use=[_on_use(18)], furioso=dict(clash_power=15, mang_final_power=12, mang_damage=1.00, mang_sp_loss=30, fortuna_step=20, win=(5, 3, 3), lose=(8, 9)),   # 9 + 9
        coin_fx=_FURIOSO_FX),
}
# Furioso (cả 3 bản): 9 xu Unbreakable 5/+1 (thẻ boss: 2 xu, xu 2 Reuse 7 lần = 9 lần tung), Atk Weight 7.
REPLICA = "Furioso-Replica"   # Phase 1 only; thẻ thật: 5/+1, 2 xu Unbreakable, Atk Weight 7

# ======================================================================================================
# PHASE 1 (wiki Rien/Enemy, mục Phase 1). Cùng TÊN skill với Phase 2 nhưng SỐ KHÁC -> bảng riêng SKILLS_P1.
# Khác Phase 2: Base/Coin thấp hơn, 6 skill nền KHÔNG có xu Unbreakable từ đầu (Unlock II mới đổi xu cuối),
# vũ khí cộng/trừ thấp hơn, KHÔNG có Indulgence, bốc vũ khí đều (wiki P1 không ghi "cùng loại xuất hiện thường hơn"),
# và Final Power +1 mỗi Unlock (tối đa 2) cho 6 skill nền.
# Mỗi skill P1 có thêm:
#   unlock2_convert = chỉ số xu (0-based) đổi thành Unbreakable khi Unlock >= II
#   unlock3_win     = hiệu ứng [Clash Win] chỉ có khi Unlock III (cùng dạng `clash_win`)
#   final_power_per_unlock / final_power_max = Final Power theo Unlock
# Unlock I/II/III: Offense Level & Defense Level +1/+2/+3 (UNLOCK_LEVEL_BONUS), hồi 10/20/30 SP cuối Combat (UNLOCK_SP_HEAL).
# ⚠️ Số "Count" của Poise/Sinking cộng chung vào 1 số (bot chỉ có 1 số mỗi status).
# ✅ With Tempered Secret (P1): đã đối chiếu với đoạn wiki người dùng dán (Poise 2 / +2 Count, Sinking 2 / +2 Count, Unlock II xu cuối, Unlock III Final Power +2).
# ======================================================================================================
UNLOCK_LEVEL_BONUS = {0: 0, 1: 1, 2: 2, 3: 3}
UNLOCK_SP_HEAL = {0: 0, 1: 10, 2: 20, 3: 30}
P1_WEAPON_UNIFORM = True    # P1: bốc vũ khí đều 1:1:1

_N3 = [N, N, N]
SKILLS_P1: dict[str, dict] = {
    "Slam Down with Weight, Topple the Body": dict(
        type="blunt", base=2, coin=2, coins=[N, N], level="79 (85-1)", weapon=(0.20, -0.10), uniform_weapons=True,
        final_power_per_unlock=1, final_power_max=2, on_use=[_on_use(1)],            # [On Use] +1 Poise Count
        coin_fx={2: [_poise(2, 2)]}),                                                  # wiki P1: chỉ Poise, KHÔNG Sinking
    "Lay Vertical The End, Insert Up to the Wick": dict(
        type="pierce", base=2, coin=2, coins=[N, N], level="79 (85-1)", weapon=(0.20, -0.10), uniform_weapons=True,
        final_power_per_unlock=1, final_power_max=2, on_use=[_on_use(1)],
        coin_fx={1: [_poise(1, 1)], 2: [_poise(2, 1)]}),
    "Lay the Blade on its Side, Slice Like a Severed Breath": dict(
        type="slash", base=2, coin=2, coins=[N, N], level="79 (85-1)", weapon=(0.20, -0.10), uniform_weapons=True,
        final_power_per_unlock=1, final_power_max=2, on_use=[_on_use(1)],
        coin_fx={1: [_poise(1, 1)], 2: [_poise(2, 1)]}),                               # xu 2: +1 Poise Count -> cộng chung
    "Swing to Fell, Have it Meet the Ground": dict(
        type="blunt", base=2, coin=2, coins=list(_N3), level="80 (85+0)", weapon=(0.30, -0.15), uniform_weapons=True,
        final_power_per_unlock=1, final_power_max=2, unlock2_convert=[2], on_use=[_on_use(2)],
        unlock3_win=dict(do="stagger_threshold", who="self", amount=-10),
        coin_fx={2: [_sink(2, 3)], 3: [_poise(3, 1), _sink(3, 1, True)]}),
    "Aim Toward a Point, Let it Echo Within": dict(
        type="pierce", base=2, coin=2, coins=list(_N3), level="80 (85+0)", weapon=(0.30, -0.15), uniform_weapons=True,
        final_power_per_unlock=1, final_power_max=2, unlock2_convert=[2], on_use=[_on_use(2)],
        unlock3_win=dict(do="inflict_status", status="power_down", amount=1, next_turn=True),
        coin_fx={1: [_sink(1, 2)], 2: [_sink(2, 1)], 3: [_poise(3, 1), _sink(3, 1, True)]}),
    "Carve at a Low Slant, Peel What Remains": dict(
        type="slash", base=2, coin=2, coins=list(_N3), level="80 (85+0)", weapon=(0.30, -0.15), uniform_weapons=True,
        final_power_per_unlock=1, final_power_max=2, unlock2_convert=[2], on_use=[_on_use(2)],
        unlock3_win=dict(do="gain_status", status="power_up", amount=1, next_turn=True),
        coin_fx={1: [_sink(1, 1)], 2: [_sink(2, 2)], 3: [_poise(3, 1), _sink(3, 1, True)]}),
    "Destroy the Sound, Crush Flat the Thought": dict(
        type="blunt", base=3, coin=3, coins=[N, N, N, N], level="83 (85+3)", weapon=(0.50, -0.25), uniform_weapons=True,
        ignore_speed=True, unlock2_convert=[2, 3], on_use=[_on_use(4)],               # 2 Poise + 2 Count
        unlock3_win=dict(do="stagger_threshold", who="target", amount=15),
        coin_fx={1: [_sink(1, 2, True)], 2: [_sink(2, 2, True)], 3: [_poise(3, 2, True)], 4: [_poise(4, 2, True)]}),
    "Stab the Silence's Heart, Penetrate the Memory": dict(
        type="pierce", base=3, coin=3, coins=[N, N, N, N], level="83 (85+3)", weapon=(0.50, -0.25), uniform_weapons=True,
        ignore_speed=True, unlock2_convert=[2, 3], on_use=[_on_use(4)],
        unlock3_win=dict(do="gain_status", status="damage_up", amount=1, next_turn=True),
        coin_fx={1: [_sink(1, 2, True)], 2: [_poise(2, 2, True)], 3: [_sink(3, 2, True)], 4: [_poise(4, 2, True)]}),
    "With Tempered Secret, Cut the Form": dict(
        type="slash", base=3, coin=3, coins=[N, N, N, N], level="83 (85+3)", weapon=(0.50, -0.25), uniform_weapons=True,
        ignore_speed=True, unlock2_convert=[3], on_use=[_on_use(4)],
        unlock3_win=dict(do="final_power", amount=2),
        coin_fx={1: [_poise(1, 2, True)], 2: [_poise(2, 2, True)], 3: [_sink(3, 2, True)], 4: [_sink(4, 2, True)]}),
}

PHASE1 = [
    "Slam Down with Weight, Topple the Body", "Lay Vertical The End, Insert Up to the Wick",
    "Lay the Blade on its Side, Slice Like a Severed Breath", "Swing to Fell, Have it Meet the Ground",
    "Aim Toward a Point, Let it Echo Within", "Carve at a Low Slant, Peel What Remains",
    "Destroy the Sound, Crush Flat the Thought", "Stab the Silence's Heart, Penetrate the Memory",
    "With Tempered Secret, Cut the Form",
]
# Phase 2 dùng tên "Stab the Heart of Silence..." (bản dịch khác của cùng skill) -> alias sang cùng dữ liệu.
ALIASES = {"Stab the Heart of Silence, Penetrate the Memory": "Stab the Silence's Heart, Penetrate the Memory",
           "With Tempered Secret, Sever the Form": "With Tempered Secret, Cut the Form"}
PHASE2 = [n for n in PHASE1 if not n.startswith("Stab the Silence")] + [
    "Stab the Heart of Silence, Penetrate the Memory",
    "Remember This, Sweetheart? Only You Can Clash Against This Move.",
    "Furioso [Crescendo]", "Furioso [Lacrimosa-Crescendo]",
]


def phase_of(entity: dict | None) -> int:
    """1 = Phase 1, 2 = Phase 2 (kể cả 2-1 / 2-2) theo entity["phase"]."""
    return 2 if (entity or {}).get("phase", 1) == 2 else 1


def skill(name: str, phase: int = 2) -> dict:
    """Dữ liệu skill. phase=1 -> bảng Phase 1 nếu skill có ở đó (Replica dùng chung); mặc định phase=2 (hành vi cũ)."""
    canon = ALIASES.get(name, name)
    if phase == 1 and canon in SKILLS_P1:
        return SKILLS_P1[canon]
    return SKILLS[canon]


def effective_skill(name: str, phase: int = 2, unlock: int = 3) -> dict:
    """Skill sau khi áp Unlock. Phase 2 = bảng gốc (Unlock coi như đầy đủ, đã nằm sẵn trong số). Phase 1:
      • Unlock >= II: xu theo `unlock2_convert` đổi thành Unbreakable.
      • Unlock III: `clash_win` = `unlock3_win` (Swing/Aim/Carve/Destroy/Stab/Tempered).
    Trả bản COPY nông, không đụng bảng gốc."""
    s = skill(name, phase)
    if phase != 1 or "unlock2_convert" not in s and "unlock3_win" not in s:
        return s
    e = dict(s)
    coins = list(s["coins"])
    if unlock >= 2:
        for i in s.get("unlock2_convert", []):
            if 0 <= i < len(coins):
                coins[i] = U
    e["coins"] = coins
    e["clash_win"] = s.get("unlock3_win") if unlock >= 3 else None
    return e


def profile_override(name: str, phase: int, unlock: int = 0) -> tuple[int, int, list[str]] | None:
    """(Base, Coin, loại từng xu) THẬT của skill ở (phase, unlock) để đè lên SKILL_POWER. None nếu không phải skill Rien."""
    if ALIASES.get(name, name) not in SKILLS:
        return None
    e = effective_skill(name, phase, unlock)
    return e["base"], e["coin"], list(e["coins"])


def level_bonus(phase: int, unlock: int) -> int:
    """Offense/Defense Level cộng thêm theo Unlock (chỉ Phase 1; Phase 2 đã tính trong Level skill)."""
    return UNLOCK_LEVEL_BONUS.get(max(0, min(3, int(unlock))), 0) if phase == 1 else 0


def unlock_sp_heal(phase: int, unlock: int) -> int:
    return UNLOCK_SP_HEAL.get(max(0, min(3, int(unlock))), 0) if phase == 1 else 0


def all_names() -> list[str]:
    return list(dict.fromkeys(PHASE1 + [REPLICA] + PHASE2))


def offense_level(name: str, phase: int = 2, unlock: int = 0) -> int:
    """Offense Level của skill = số đầu của chuỗi thẻ, VD "79 (85-1)" -> 79; Phase 1 cộng thêm bậc Unlock (+1/+2/+3)."""
    s = skill(name, phase)
    bonus = level_bonus(phase, unlock) if s.get("unlock2_convert") else 0   # wiki: chỉ skill có [Combat Start] Unlock (Swing/Aim/Carve/Destroy/Stab/Tempered)
    return int(str(s["level"]).split()[0]) + bonus


def has_unlock_levels(name: str, phase: int) -> bool:
    """Skill Phase 1 có [Combat Start] Unlock (Offense/Defense Level +N): Swing/Aim/Carve/Destroy/Stab/Tempered."""
    return phase == 1 and bool(skill(name, 1).get("unlock2_convert"))


def defense_level(phase: int = 2, unlock: int = 0) -> int:
    """Defense Level thân Rien (88) + bậc Unlock ở Phase 1."""
    return DEFENSE_LEVEL + level_bonus(phase, unlock)


def total_tosses(name: str, phase: int = 2) -> int:
    """Số lần tung xu tối đa: số xu + số lần dùng lại (Furioso: 2 xu + xu 2 dùng lại 7 lần = 9)."""
    s = skill(name, phase)
    return len(s["coins"]) + (s["reuse_coin"][1] if s.get("reuse_coin") else 0)


def damage_dmg_range(name: str, phase: int = 2) -> tuple[int, int]:
    """Khoảng POWER (không phải sát thương cuối) — tính cả các lần dùng lại xu."""
    s = skill(name, phase)
    return s["base"], s["base"] + s["coin"] * total_tosses(name, phase)


def _cd(name: str) -> int:
    """Hồi chiêu (bot tự đặt, thẻ không có): skill nền 0, skill 4 xu / Remember / Furioso 2."""
    return 2 if (len(skill(name)["coins"]) >= 4 or name.startswith(("Remember", "Furioso"))) else 0


def _line(name: str, cd: int, phase: int = 2) -> str:
    s = skill(name, phase)
    lo, hi = damage_dmg_range(name, phase)
    return f"**{name}:** {len(s['coins'])} Dice, {lo}-{hi} DMG, {cd} CD"


PHASE2_1 = [n for n in PHASE2 if n != "Furioso [Lacrimosa-Crescendo]"]                       # còn > 25% HP: có Crescendo
PHASE2_2 = [n for n in PHASE2 if n != "Furioso [Crescendo]"]                                  # <= 25% HP: Lacrimosa thay Crescendo


def identity_skills_text(phase: int) -> str:
    """Chuỗi skills cho Identity: 1 = `skills` (Phase 1, số Phase 1), 2 = `phase2_skills` (Phase 2-1), 3 = `phase2_sub2_skills` (Phase 2-2)."""
    names = {1: PHASE1, 2: PHASE2_1, 3: PHASE2_2}[phase]
    ph = 1 if phase == 1 else 2
    lines = [_line(n, _cd(n), ph) for n in names]
    if phase == 1:
        lines.append(_line(REPLICA, 2, 1))
    return "\n".join(lines)


def skill_power_entries() -> dict[str, tuple]:
    """Mục cho data/skill_power.py::SKILL_POWER: (Base, Coin, [loại từng xu]). Khoá theo tên nên chỉ chứa số PHASE 2;
    Phase 1 đè lúc chạy bằng profile_override()."""
    return {n: (skill(n)["base"], skill(n)["coin"], list(skill(n)["coins"])) for n in all_names()}


def damage_types() -> dict[str, str]:
    return {n: skill(n)["type"] for n in all_names()}


def coin_types_table() -> dict[str, list[str]]:
    return {n: list(skill(n)["coins"]) for n in all_names()}


def atk_weights() -> dict[str, int]:
    return {n: skill(n).get("atk_weight", ATK_WEIGHT) for n in all_names()}


def skill_effects_for_engine(name: str, phase: int = 2, unlock: int = 3) -> list[dict]:
    s = effective_skill(name, phase, unlock)
    out = list(s["on_use"])
    cw = s.get("clash_win")
    # [Clash Win] chạy được: đổi ngưỡng Stagger + Power Up/Down, Damage Up "lượt sau" (core/skill_effects.py).
    # Final Power (With Tempered Secret) KHÔNG đưa vào: engine bắn clash_win SAU khi Clash xong nên không đổi được Power —
    # dungeon_battle._clash_attack cộng thẳng vào profile.
    if cw and cw["do"] != "final_power":
        eff = {"when": "clash_win", "if": None, "do": cw["do"], "amount": cw["amount"]}
        if cw["do"] == "stagger_threshold":
            eff["who"] = cw["who"]
        else:
            eff["status"], eff["next_turn"] = cw["status"], True
        if cw.get("fortuna_off"):
            eff["fortuna_off"] = cw["fortuna_off"]   # dungeon_battle bỏ hiệu ứng này khi Fortuna >= mốc
        out.append(eff)
    for c in sorted(s["coin_fx"]):
        out.extend(s["coin_fx"][c])
    return out


def weapon_roulette_table(fortuna: int = 0) -> dict[str, dict]:
    """Mục cho data/skill_effects.py::WEAPON_ROULETTE[RIEN_KEY] (số Phase 2). Skill Phase 2 vũ khí cố định (match 0) bỏ qua.
    Phase 1 (bốc đều, cộng/trừ thấp hơn) đè lúc chạy trong dungeon_battle."""
    out = {}
    for n in all_names():
        s = skill(n)
        if s["weapon"] != (0, 0):
            out[n] = {"weights": weapon_weights(s["type"], fortuna), "match": s["weapon"][0], "mismatch": s["weapon"][1]}
    return out


def skill_card_lines(name: str, phase: int = 2, unlock: int = 3) -> list[str]:
    """Dòng thẻ skill cho UI. Phase 1 hiện thêm hiệu ứng theo Unlock (đổi xu, Final Power, [Clash Win] Unlock III)."""
    from data.atk_weight import weight_squares
    s = effective_skill(name, phase, unlock)
    face = "".join("🔴" if t == U else "🟡" for t in s["coins"])
    w = s.get("atk_weight", ATK_WEIGHT)
    lv = offense_level(name, phase, unlock)
    tag = f" · Phase {phase}" + (f" · Unlock {unlock}" if phase == 1 else "")
    lines = [f"**{name}**",
             f"{BASE_VI[s['type']]} · {s['base']} +{s['coin']} · {face} · Lv {lv} · Atk Weight {weight_squares(w)}{tag}"]
    if s.get("ignore_speed"):
        lines.append("Có thể Clash bất kể Speed")
    if s["weapon"] != (0, 0):
        mix = "bốc vũ khí đều" if s.get("uniform_weapons") else "vũ khí cùng loại hay xuất hiện hơn"
        lines.append(f"Vũ khí cùng loại {s['weapon'][0]:+.0%} · lệch {s['weapon'][1]:+.0%} sát thương ({mix})")
    if s.get("only_ryoshu_ego_clash"):
        lines.append("Chỉ E.G.O của Ryōshū Clash được (Furioso-Replica thì không bị E.G.O khắc)")
    if s.get("only_ryoshu_clash"):
        lines.append("Chỉ Ryōshū Clash được; không bị Clash thì Coin Power +2, +50% sát thương")
    if s.get("final_power_per_unlock"):
        lines.append(f"Final Power +{s['final_power_per_unlock']} mỗi Unlock (tối đa {s.get('final_power_max', 3)})")
    if phase == 1 and s.get("unlock2_convert"):
        idx = ", ".join(str(i + 1) for i in s["unlock2_convert"])
        lines.append(f"Unlock II: xu {idx} thành Unbreakable" + (" (đã bật)" if unlock >= 2 else ""))
    for e in s["on_use"]:
        lines.append(f"[On Use] Gain {e['amount']} Poise")
    cw = s.get("clash_win")
    if cw:
        lines.append(f"[Clash Win]{' (Unlock III)' if phase == 1 else ''} {cw['do']} {cw.get('status', '')} {cw['amount']}".replace("  ", " "))
    elif phase == 1 and s.get("unlock3_win"):
        u3 = s["unlock3_win"]
        lines.append(f"[Clash Win] (chỉ khi Unlock III) {u3['do']} {u3.get('status', '')} {u3['amount']}".replace("  ", " "))
    for c in sorted(s["coin_fx"]):
        for e in s["coin_fx"][c]:
            nc = " (xu chưa nứt)" if (e["if"] or {}).get("coin_cracked") is False else ""
            what = f"Inflict {e['amount']} Sinking" if e["do"] == "inflict_status" else f"Gain {e['amount']} Poise"
            lines.append(f"Xu {c} [On Hit]{nc} {what}")
    return lines


if __name__ == "__main__":
    assert len(all_names()) == 14 and skill_power_entries()["Furioso-Replica"] == (5, 1, [U] * 9) and total_tosses("Furioso [Crescendo]") == 9
    assert skill("Stab the Heart of Silence, Penetrate the Memory") is skill("Stab the Silence's Heart, Penetrate the Memory")
    assert all(len(s["coins"]) >= 2 for s in SKILLS.values())
    assert skill_power_entries()["Swing to Fell, Have it Meet the Ground"] == (4, 2, [N, N, U])
    assert weapon_weights("blunt") == {"slash": 1.0, "pierce": 1.0, "blunt": 2.0}
    assert "Furioso [Crescendo]" not in weapon_roulette_table() and "Slam Down with Weight, Topple the Body" in weapon_roulette_table()
    assert atk_weights()["Furioso [Crescendo]"] == 7 and atk_weights()["Slam Down with Weight, Topple the Body"] == 1
    assert "Furioso [Crescendo]" in identity_skills_text(2) and "Lacrimosa" not in identity_skills_text(2)
    assert "Lacrimosa" in identity_skills_text(3) and "[Crescendo]" not in identity_skills_text(3)
    fx = skill_effects_for_engine("Aim Toward a Point, Let it Echo Within")
    assert any(e["when"] == "clash_win" and e["status"] == "power_down" and e["next_turn"] for e in fx)
    assert not any(e["when"] == "clash_win" for e in skill_effects_for_engine("With Tempered Secret, Cut the Form"))
    assert any(e.get("fortuna_off") == 75 for e in fx) and skill("Furioso [Lacrimosa-Crescendo]")["furioso"]["clash_power"] == 15
    # --- Phase 1 ---
    S, A, D = "Slam Down with Weight, Topple the Body", "Aim Toward a Point, Let it Echo Within", "Destroy the Sound, Crush Flat the Thought"
    assert profile_override(S, 1) == (2, 2, [N, N]) and profile_override(S, 2) == (4, 2, [N, N])
    assert not any(e["do"] == "inflict_status" for e in skill(S, 1)["coin_fx"][2])        # P1 Slam: không Sinking
    assert profile_override(A, 1, 1)[2] == [N, N, N] and profile_override(A, 1, 2)[2] == [N, N, U]
    assert profile_override(D, 1, 2)[2] == [N, N, U, U] and profile_override(D, 1, 1)[2] == [N, N, N, N]
    assert profile_override(D, 1, 0)[:2] == (3, 3) and profile_override(D, 2)[:2] == (4, 2)
    assert skill_effects_for_engine(A, 1, 2) != skill_effects_for_engine(A, 1, 3)
    assert not any(e["when"] == "clash_win" for e in skill_effects_for_engine(A, 1, 2))
    w3 = [e for e in skill_effects_for_engine(A, 1, 3) if e["when"] == "clash_win"]
    assert w3 and w3[0]["amount"] == 1 and w3[0]["status"] == "power_down" and "fortuna_off" not in w3[0]
    assert effective_skill("With Tempered Secret, Cut the Form", 1, 3)["clash_win"] == dict(do="final_power", amount=2)
    assert effective_skill("With Tempered Secret, Cut the Form", 1, 2)["clash_win"] is None
    assert offense_level(S, 1, 3) == 79 and offense_level(A, 1, 0) == 80 and offense_level(A, 1, 3) == 83 and offense_level(A, 2, 3) == 80
    assert defense_level(1, 2) == 90 and defense_level(2, 3) == 88 and unlock_sp_heal(1, 3) == 30 and unlock_sp_heal(2, 3) == 0
    assert skill(S, 1)["final_power_max"] == 2 and "inferred" not in skill("With Tempered Secret, Cut the Form", 1)
    assert skill(REPLICA, 1) is skill(REPLICA) and weapon_weights("blunt", 0, True) == {"slash": 1.0, "pierce": 1.0, "blunt": 1.0}
    assert "2-" in identity_skills_text(1).splitlines()[0] or "Dice" in identity_skills_text(1)
    assert all(len(profile_override(n, 1, 3)[2]) == len(skill(n)["coins"]) for n in PHASE1)  # số xu P1 = P2
    assert skill_card_lines(A, 1, 3) and skill_card_lines(A, 2)
    assert not any("suy theo mẫu" in l for l in skill_card_lines("With Tempered Secret, Cut the Form", 1, 3))
    assert has_unlock_levels(A, 1) and not has_unlock_levels(S, 1) and not has_unlock_levels(A, 2)
    # --- Oracle Device ---
    assert skill_tier("Slam Down with Weight, Topple the Body") == 1 and skill_tier("Swing to Fell, Have it Meet the Ground") == 2
    assert skill_tier("Furioso [Crescendo]") == 3 and skill_tier("không tồn tại") is None and weapon_url("hatchet", "x") == ""
    assert skill_anim_key("Slam Down with Weight, Topple the Body") == "1" and skill_anim_key("Furioso [Crescendo]") == "3-2"
    assert skill_anim_key("Remember This, Sweetheart? Only You Can Clash Against This Move.") is None and skill_anim_url("x", True) == ""
    assert len(WEAPON_KEYS) == 9 and all(len(v) == 3 for v in WEAPONS_BY_TYPE.values())
    assert weapon_fx("scythe", 1) == {"dmg": 0.20, "crit": True} and weapon_fx("scythe", 2)["dmg"] == 0.30
    assert weapon_fx("hatchet", 1)["poise"] == 2 and weapon_fx("hatchet", 2)["poise"] == 4 and weapon_fx("hammer", 2)["stagger"] == 5
    assert weapon_fx("bastard", 1).get("next_turn") and not weapon_fx("bastard", 2).get("next_turn")
    assert sorted(furioso_weapon_order()) == sorted(WEAPON_KEYS) and pick_weapon("pierce") in WEAPONS_BY_TYPE["pierce"]
    print("rien_kit: đạt")
