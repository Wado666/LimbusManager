"""core/day_gieng_run.py

Quản lý trạng thái một lượt chạy sự kiện THE WELL: BENEATH L CORP (bản 6, thiết kế dungeon v2).
Không import discord. Có lưu/nạp JSON riêng để giữ tiến trình qua lần restart bot.
"""
from __future__ import annotations

import json
import os
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from data import day_gieng_story as S
from data import day_gieng_chapters as C

SAVE_PATH = Path("data") / "day_gieng_state.json"
CONFIG_PATH = Path("data") / "day_gieng_config.json"


def load_forum_channels(path: Path = CONFIG_PATH) -> dict[int, int]:
    """Đọc danh sách kênh Forum mặc định theo guild (lưu bền vững qua !dg_quit & restart)."""
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return {int(gid): int(fid) for gid, fid in (raw.get("forum_channels") or {}).items()}
    except Exception:
        return {}


def save_forum_channels(forum_channels: dict[int, int], path: Path = CONFIG_PATH) -> None:
    os.makedirs(path.parent, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    payload = {"forum_channels": {str(gid): int(fid) for gid, fid in forum_channels.items()}}
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)

TRUST_MIN, TRUST_MAX = -5, 4
BOND_MIN, BOND_MAX = 0, 9
ALERT_MIN, ALERT_MAX = 0, 5
TOTAL_CARDS = 10
TOTAL_KEYS = 9


def _clamp(val: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, int(val)))


@dataclass
class DayGiengRun:
    guild_id: int
    leader_id: int
    lobby_channel_id: int
    forum_channel_id: int | None = None
    lobby_thread_id: int | None = None
    active_thread_id: int | None = None
    control_thread_id: int | None = None
    highlight_thread_id: int | None = None
    boss_room_thread_id: int | None = None
    location_history: list[dict[str, Any]] = field(default_factory=list)
    members: list[int] = field(default_factory=list)
    phase: str = "lobby"  # lobby | gate | running | ended | failed
    floor: int = 0

    # Biến trạng thái lượt chạy (mục 2 thiết kế v2)
    trust: int = 0             # -5 .. +4
    bond: int = 0              # 0 .. 9 (4: đòn phối hợp, 7: đủ thoại tầng 20)
    cards: set[str] = field(default_factory=set)        # 0 .. 10 (chỉ nhận khi chọn đúng)
    keys: set[str] = field(default_factory=set)         # 0 .. 9
    alert: int = 0             # 0 .. 5 (+5% HP mỗi mức, +1 Power ở 3 và 5)
    redo_ticket: int = 1       # chỉ Boss Room / Trạm Nghỉ trước tầng 19 (KHÔNG gồm cần gạt tầng 14)

    # Cổng Vergilius
    gate_step: int = 0
    gate_log: list[str] = field(default_factory=list)
    gate_clash_done: bool = False
    gate_clash_won: bool | None = None
    remembered_name: str | None = None

    # Vai trò, đồng đội & người điều khiển
    roles: dict[int, str] = field(default_factory=dict)           # user_id -> front/rear/scribe/asker
    recruited_elites: set[str] = field(default_factory=set)     # tối đa 9
    active_elites: list[str] = field(default_factory=list)        # tối đa 2 ra sân mỗi trận
    kali_recruited: bool = False
    mira_recruited: bool = False
    chapter_index: int = 0   # 0=Tầng 1 Mira, 1..9=Ban 1..9, 10=Tầng 19, 11=Tầng 20 Garion
    room_buff: str | None = None
    flags: set[str] = field(default_factory=set)
    player_lines: dict[int, str] = field(default_factory=dict)  # Trạm 9: câu mỗi người gõ
    ending: str | None = None
    controllers: dict[str, int | None] = field(
        default_factory=lambda: {"vergilius": None, "kali": None, "garion": None}
    )  # None = bot điều khiển; int = Discord user_id

    def __post_init__(self) -> None:
        if self.leader_id not in self.members:
            self.members.insert(0, self.leader_id)

    # ---- Thành viên & vai trò ----
    def join(self, user_id: int) -> bool:
        if user_id in self.members:
            return False
        self.members.append(user_id)
        return True

    def leave(self, user_id: int) -> bool:
        if user_id == self.leader_id or user_id not in self.members:
            return False
        self.members.remove(user_id)
        self.roles.pop(user_id, None)
        for ck, cid in list(self.controllers.items()):
            if cid == user_id and ck != "garion":
                self.controllers[ck] = None
        return True

    def set_role(self, user_id: int, role_key: str) -> bool:
        if role_key not in S.TEAM_ROLES:
            return False
        if user_id not in self.members:
            self.members.append(user_id)
        self.roles[user_id] = role_key
        return True

    # ---- Điều khiển Vergilius / Kali / Garion / Elite (bot hoặc người) ----
    def set_controller(self, slot_key: str, user_id: int | None) -> tuple[bool, str]:
        """Vergilius/Kali/Elite: thành viên trong đội hoặc bot (None).
        Garion: người NGOÀI đội (hoặc bot) kiểu chủ phòng."""
        if user_id is not None and slot_key == "garion" and user_id in self.members:
            return False, "Người cầm **Garion** phải là người **không thuộc đội** (hoặc chọn Bot)."
        if user_id is not None and slot_key in S.STORY_ALLIES and user_id not in self.members:
            return False, f"Người cầm **{slot_key.title()}** phải ở trong đội (hoặc chọn Bot)."
        self.controllers[slot_key] = user_id
        return True, "OK"

    def set_active_elites(self, elite_keys: list[str]) -> list[str]:
        """Tối đa 2 Elite ra sân; Vergilius và Kali không chiếm suất."""
        valid = [k for k in elite_keys if k in self.recruited_elites]
        dedup: list[str] = []
        for k in valid:
            if k not in dedup:
                dedup.append(k)
        self.active_elites = dedup[: S.MAX_ACTIVE_ELITES]
        return list(self.active_elites)

    # ---- Chỉ số biến trạng thái ----
    def add_trust(self, delta: int) -> int:
        self.trust = _clamp(self.trust + delta, TRUST_MIN, TRUST_MAX)
        return self.trust

    def add_bond(self, delta: int) -> int:
        self.bond = _clamp(self.bond + delta, BOND_MIN, BOND_MAX)
        return self.bond

    def add_alert(self, delta: int) -> int:
        self.alert = _clamp(self.alert + delta, ALERT_MIN, ALERT_MAX)
        return self.alert

    def grant_card(self, card_name: str, *, answered_correctly: bool) -> bool:
        """Quy tắc bản 6: CHỈ nhận Thẻ Tên khi chọn đúng. Hạ Elite không được thẻ."""
        if not answered_correctly:
            return False
        if card_name in self.cards or len(self.cards) >= TOTAL_CARDS:
            return False
        self.cards.add(card_name)
        return True

    def grant_key(self, key_name: str) -> bool:
        if key_name in self.keys or len(self.keys) >= TOTAL_KEYS:
            return False
        self.keys.add(key_name)
        return True

    def can_use_redo(self, scene_kind: str) -> bool:
        """Phiếu làm lại: chỉ Boss Room hoặc Trạm Nghỉ trước tầng 19; KHÔNG gồm cần gạt tầng 14."""
        if self.redo_ticket <= 0 or self.floor >= 19:
            return False
        return scene_kind in ("boss_room", "rest_stop")

    def consume_redo(self, scene_kind: str) -> bool:
        if not self.can_use_redo(scene_kind):
            return False
        self.redo_ticket -= 1
        return True

    # ---- Hiệu ứng Cảnh Báo (mục 2 thiết kế v2) ----
    def alert_enemy_bonuses(self) -> tuple[float, int]:
        """Trả (hp_mult, power_bonus): mỗi mức +5% HP; +1 Power ở mức 3 và mức 5."""
        hp_mult = 1.0 + 0.05 * self.alert
        pw = (1 if self.alert >= 3 else 0) + (1 if self.alert >= 5 else 0)
        return hp_mult, pw

    # ---- Cổng Vergilius ----
    def start_gate(self) -> None:
        self.phase = "gate"
        self.gate_step = 0
        self.gate_log = []
        self.gate_clash_done = False
        self.gate_clash_won = None

    def answer_gate_question(self, option_key: str | None) -> dict[str, Any]:
        """option_key=None nghĩa là hết giờ (30s)."""
        if self.gate_step >= len(S.GATE_QUESTIONS):
            return {"done": True, "trust": self.trust, "reply": ""}
        q = S.GATE_QUESTIONS[self.gate_step]
        if option_key is None:
            delta = int(q["timeout_trust"])
            reply = q["timeout_reply"]
            label = "(Hết giờ)"
        else:
            opt = next((o for o in q["options"] if o["key"] == option_key), None)
            if opt is None:
                return {"done": False, "error": "invalid_option"}
            delta = int(opt["trust"])
            reply = opt["reply"]
            label = opt["label"]
        self.add_trust(delta)
        self.gate_step += 1
        self.gate_log.append(f"**{q['title']}** → *{label}* (Niềm Tin {delta:+d} → **{self.trust}**)\n> {reply}")
        return {
            "done": self.gate_step >= len(S.GATE_QUESTIONS),
            "delta": delta,
            "trust": self.trust,
            "reply": reply,
            "label": label,
            "step": self.gate_step,
        }

    def gate_branch(self) -> str:
        """Nhánh sau 3 câu hỏi:
        - trust >= 3: 'survive_hit' (chỉ cần trụ qua 1 đòn)
        - 0 <= trust <= 2: 'clash' (phải thắng Clash)
        - trust < 0: 'persuasion' (1 cơ hội thuyết phục cuối)"""
        if self.trust >= 3:
            return "survive_hit"
        if self.trust >= 0:
            return "clash"
        return "persuasion"

    def resolve_gate_clash(self, player_base: int = 8, player_coin: int = 4, player_coins: int = 2,
                           *, rng: random.Random | None = None) -> dict[str, Any]:
        """Chạy 1 lượt Clash tạm với Vergilius (chỉ số tạm từ data/day_gieng_story.py)."""
        r = rng or random.Random()
        v = S.VERGILIUS_TEMP_PROFILE
        p_roll = player_base + sum(player_coin for _ in range(player_coins) if r.random() < 0.5)
        v_roll = v["base_power"] + sum(v["coin_power"] for _ in range(v["coins"]) if r.random() < 0.5)
        won = p_roll >= v_roll
        self.gate_clash_done = True
        self.gate_clash_won = won
        if won:
            self.pass_gate()
        return {"won": won, "player_power": p_roll, "vergilius_power": v_roll}

    def resolve_gate_persuasion(self, option_key: str, typed_name: str = "",
                                *, rng: random.Random | None = None) -> dict[str, Any]:
        r = rng or random.Random()
        opt = next((o for o in S.GATE_PERSUASION_OPTIONS if o["key"] == option_key), None)
        if opt is None:
            return {"ok": False, "passed": False, "reply": "Lựa chọn không hợp lệ."}
        if opt["kind"] == "fail":
            self.phase = "lobby"
            return {"ok": True, "passed": False, "reply": opt["reply"]}
        if opt["kind"] == "input":
            name = typed_name.strip()
            if not name:
                return {"ok": False, "passed": False, "reply": "Bạn cần gõ một cái tên."}
            self.remembered_name = name
            self.pass_gate()
            return {"ok": True, "passed": True, "reply": opt["reply"], "name": name}
        # kind == "chance"
        passed = r.random() < float(opt.get("chance", 0.5))
        if passed:
            self.pass_gate()
            return {"ok": True, "passed": True, "reply": opt["reply_ok"]}
        self.phase = "lobby"
        return {"ok": True, "passed": False, "reply": opt["reply_fail"]}

    def pass_gate(self) -> None:
        self.phase = "running"
        self.floor = max(1, self.floor)

    # ---- Đợt 2–4: Tầng 1 (Mira), 9 Ban, Cần gạt 14, Huyết Vụ, Garion, Hậu kết ----
    def meet_mira(self, typed_name: str) -> dict[str, Any]:
        if typed_name.strip().lower() == "mira":
            self.mira_recruited = True
            self.grant_card("Mira", answered_correctly=True)
            self.chapter_index = max(self.chapter_index, 1)
            self.floor = max(self.floor, 2)
            return {"ok": True, "reply": "**Mira:** “Em không đánh được đâu. Nhưng em nhớ ai ngồi ở đâu.” (Nhận Thẻ Tên **Mira**!)"}
        return {"ok": False, "reply": "Chưa đúng tên cô thư ký ca đêm. Hãy nhìn kỹ bìa cuốn sổ."}

    def apply_room_choice(self, room_key: str) -> dict[str, Any]:
        opt = next((r for r in C.ROOM_CHOICES if r["key"] == room_key), None)
        if not opt:
            return {"ok": False, "reply": "Phòng không hợp lệ."}
        self.room_buff = opt["effect"]
        return {"ok": True, "label": opt["label"], "desc": opt["desc"], "effect": opt["effect"]}

    def apply_elite_choice(self, chapter_idx: int, option_key: str) -> dict[str, Any]:
        ch = next((x for x in C.CHAPTERS if x["index"] == chapter_idx), None)
        if not ch:
            return {"ok": False, "reply": "Không tìm thấy ban."}
        opt = next((o for o in ch["elite_options"] if o["key"] == option_key), None)
        if not opt:
            return {"ok": False, "reply": "Lựa chọn không hợp lệ."}
        gained_card = False
        if opt.get("correct"):
            self.recruited_elites.add(ch["elite_key"])
            if len(self.active_elites) < S.MAX_ACTIVE_ELITES and ch["elite_key"] not in self.active_elites:
                self.active_elites.append(ch["elite_key"])
            if opt.get("flag"):
                self.flags.add(str(opt["flag"]))
            if ch.get("card") and not opt.get("no_auto_card"):
                gained_card = self.grant_card(ch["card"], answered_correctly=True)
            return {
                "ok": True, "correct": True, "reply": opt["reply"],
                "recruited": ch["elite_name"], "gained_card": ch["card"] if gained_card else None,
            }
        if opt.get("penalty") == "lose_card" and ch.get("card"):
            self.cards.discard(ch["card"])
        return {"ok": True, "correct": False, "reply": opt["reply"], "penalty": opt.get("penalty")}

    def apply_lever_14(self, option_key: str) -> dict[str, Any]:
        """Cần gạt tầng 14: KHÔNG được dùng Phiếu làm lại.
        Chỉ lựa chọn 'choose' ('Anh tự chọn...') mới nhận Thẻ Tên Daniel."""
        opt = next((o for o in C.LEVER_14_OPTIONS if o["key"] == option_key), None)
        if not opt:
            return {"ok": False, "reply": "Lựa chọn không hợp lệ."}
        if opt["alert"]:
            self.add_alert(int(opt["alert"]))
        gained = False
        if opt["grants_daniel"]:
            gained = self.grant_card("Daniel", answered_correctly=True)
        self.flags.add("lever_14_done")
        return {"ok": True, "reply": opt["reply"], "gained_daniel": gained, "alert": self.alert}

    def apply_rest_choice(self, chapter_idx: int, option_key: str, *, user_id: int | None = None,
                          typed_line: str = "") -> dict[str, Any]:
        ch = next((x for x in C.CHAPTERS if x["index"] == chapter_idx), None)
        if not ch:
            return {"ok": False, "reply": "Không tìm thấy Trạm Nghỉ."}
        opt = next((o for o in ch["rest_options"] if o["key"] == option_key), None)
        if not opt:
            return {"ok": False, "reply": "Lựa chọn không hợp lệ."}
        if opt.get("bond"):
            self.add_bond(int(opt["bond"]))
        if opt.get("flag"):
            self.flags.add(str(opt["flag"]))
        if user_id is not None and typed_line.strip():
            self.player_lines[user_id] = typed_line.strip()
        gained_key = False
        if opt.get("grants_key"):
            if chapter_idx == 9:
                # Chìa Đầu Bên Kia: cần mọi thành viên đã gõ câu của mình
                all_wrote = all(uid in self.player_lines for uid in self.members)
                if all_wrote:
                    gained_key = self.grant_key(ch["key_name"])
            else:
                gained_key = self.grant_key(ch["key_name"])
        self.room_buff = None  # buff/debuff phòng hết hiệu lực khi rời ban
        self.chapter_index = max(self.chapter_index, chapter_idx + 1)
        self.floor = max(self.floor, int(ch["floor_num"]) + 1)
        return {
            "ok": True, "bond": self.bond,
            "gained_key": ch["key_name"] if gained_key else None,
            "all_keys": len(self.keys),
        }

    def kali_roll_chance(self, after_floor: int) -> float:
        base = C.KALI_ROLL_CHANCES.get(after_floor, 0.0)
        if base <= 0:
            return 0.0
        bonus = (0.05 if "rodion_boost" in self.flags else 0.0) + (0.05 if "chair_for_kali" in self.flags else 0.0)
        return min(1.0, base + bonus)

    def roll_kali_corridor(self, after_floor: int, *, rng: random.Random | None = None) -> bool:
        if self.kali_recruited:
            return False
        chance = self.kali_roll_chance(after_floor)
        if chance <= 0:
            return False
        hit = (rng or random.Random()).random() < chance
        if hit:
            self.flags.add("kali_seen")
        return hit

    def resolve_kali_corridor(self, choice: str) -> dict[str, Any]:
        """Thuyết phục Kali tại Hành lang Huyết Vụ."""
        if choice == "cards":
            if len(self.cards) >= 3:
                self.kali_recruited = True
                return {"ok": True, "recruited": True, "reply": "Kali dừng tay lau kiếm rồi đứng dậy: **Huyết Vụ đã nhập đội!**"}
            return {"ok": True, "recruited": False, "reply": f"Cần ít nhất **3 Thẻ Tên** (hiện có `{len(self.cards)}`)."}
        if choice == "clash":
            self.kali_recruited = True
            return {"ok": True, "recruited": True, "reply": "Sau một đòn chứng minh, Kali gật đầu: **Huyết Vụ đã nhập đội!**"}
        if choice == "vergilius":
            self.kali_recruited = True
            return {"ok": True, "recruited": True, "reply": "Vergilius cất lời. Kali lặng lẽ đứng lên: **Huyết Vụ đã nhập đội!**"}
        return {"ok": True, "recruited": False, "reply": "Cô vẫn ngồi đó. Đội còn cơ hội gặp lại nếu roll trúng."}

    def garion_branch(self) -> str:
        return "B" if self.kali_recruited else "A"

    def finalize_ending(self, choice_key: str, *, mira_typed_name: str = "") -> dict[str, Any]:
        if choice_key == "dream":
            self.ending = "Giấc Mơ Đẹp"
            self.phase = "ended"
            return {"ending": self.ending, "true_ending": False, "desc": "Mọi người cười nói quanh bàn. Kim đồng hồ của Dante đứng yên. Không ai thức dậy."}
        if choice_key == "stop_a":
            self.ending = "Không Còn Ngày Mai"
            self.phase = "ended"
            self.cards.clear()
            return {"ending": self.ending, "true_ending": False, "desc": "Ký ức vỡ: không Binah, không L Corp, mọi Thẻ Tên trắng trở lại."}
        if choice_key == "walk_away":
            self.ending = "Người Đứng Xem"
            self.phase = "ended"
            return {"ending": self.ending, "true_ending": False, "desc": "Cửa đóng sau lưng. Hoàn thành event."}
        # stay_watch -> check Hậu kết Giờ tan ca & Kết cục thật
        can_true = (
            len(self.cards) >= TOTAL_CARDS
            and len(self.keys) >= TOTAL_KEYS
            and self.kali_recruited
            and mira_typed_name.strip().lower() == "mira"
        )
        if can_true:
            self.ending = "NGƯỜI CÒN NHỚ"
            self.phase = "ended"
            return {
                "ending": self.ending, "true_ending": True,
                "desc": "Đủ 10 Thẻ Tên, 9 Chìa Khóa, có Kali, ở lại nhìn đến cùng và gọi đúng tên **Mira**!",
            }
        self.ending = "Người Đứng Xem"
        self.phase = "ended"
        missing = []
        if len(self.cards) < TOTAL_CARDS:
            missing.append(f"Thẻ Tên {len(self.cards)}/{TOTAL_CARDS}")
        if len(self.keys) < TOTAL_KEYS:
            missing.append(f"Chìa Khóa {len(self.keys)}/{TOTAL_KEYS}")
        if not self.kali_recruited:
            missing.append("chưa có Kali")
        if mira_typed_name.strip().lower() != "mira":
            missing.append("chưa gọi đúng tên Mira")
        return {
            "ending": self.ending, "true_ending": False,
            "desc": f"Chưa mở được Kết cục thật ({', '.join(missing)}). Đã ghi nhận để lần sau đi lại.",
        }

    # ---- Bình chọn đa số (hoà -> đội trưởng quyết) ----
    def resolve_vote(self, votes: dict[int, str], default_key: str) -> str:
        if not votes:
            return default_key
        counts: dict[str, int] = {}
        for choice in votes.values():
            counts[choice] = counts.get(choice, 0) + 1
        top = max(counts.values())
        tied = [k for k, v in counts.items() if v == top]
        if len(tied) == 1:
            return tied[0]
        leader_choice = votes.get(self.leader_id)
        if leader_choice in tied:
            return leader_choice
        return tied[0]

    # ---- Tóm tắt hiển thị ----
    def status_summary(self) -> str:
        return (
            f"• **Trạng thái:** `{self.phase}` · **Tầng:** `{self.floor}`\n"
            f"• **Niềm Tin:** `{self.trust}` ({TRUST_MIN}..{TRUST_MAX})\n"
            f"• **Gắn Kết:** `{self.bond}/{BOND_MAX}`"
            + (" *(mở đủ thoại tầng 20)*" if self.bond >= 7 else (" *(mở đòn phối hợp)*" if self.bond >= 4 else ""))
            + "\n"
            f"• **Thẻ Tên:** `{len(self.cards)}/{TOTAL_CARDS}`\n"
            f"• **Chìa Khóa:** `{len(self.keys)}/{TOTAL_KEYS}`\n"
            f"• **Cảnh Báo:** `{self.alert}/{ALERT_MAX}`\n"
            f"• **Phiếu làm lại:** `{self.redo_ticket}` *(không dùng cho cần gạt tầng 14)*"
        )

    # ---- Serialize ----
    def to_dict(self) -> dict[str, Any]:
        return {
            "guild_id": self.guild_id,
            "leader_id": self.leader_id,
            "lobby_channel_id": self.lobby_channel_id,
            "forum_channel_id": self.forum_channel_id,
            "lobby_thread_id": self.lobby_thread_id,
            "active_thread_id": self.active_thread_id,
            "control_thread_id": self.control_thread_id,
            "highlight_thread_id": self.highlight_thread_id,
            "boss_room_thread_id": self.boss_room_thread_id,
            "location_history": list(self.location_history),
            "members": list(self.members),
            "phase": self.phase,
            "floor": self.floor,
            "trust": self.trust,
            "bond": self.bond,
            "cards": sorted(self.cards),
            "keys": sorted(self.keys),
            "alert": self.alert,
            "redo_ticket": self.redo_ticket,
            "gate_step": self.gate_step,
            "gate_log": list(self.gate_log),
            "gate_clash_done": self.gate_clash_done,
            "gate_clash_won": self.gate_clash_won,
            "remembered_name": self.remembered_name,
            "roles": {str(k): v for k, v in self.roles.items()},
            "recruited_elites": sorted(self.recruited_elites),
            "active_elites": list(self.active_elites),
            "kali_recruited": self.kali_recruited,
            "mira_recruited": self.mira_recruited,
            "chapter_index": self.chapter_index,
            "room_buff": self.room_buff,
            "flags": sorted(self.flags),
            "player_lines": {str(k): v for k, v in self.player_lines.items()},
            "ending": self.ending,
            "controllers": {k: v for k, v in self.controllers.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DayGiengRun":
        return cls(
            guild_id=int(data["guild_id"]),
            leader_id=int(data["leader_id"]),
            lobby_channel_id=int(data["lobby_channel_id"]),
            forum_channel_id=data.get("forum_channel_id"),
            lobby_thread_id=data.get("lobby_thread_id"),
            active_thread_id=data.get("active_thread_id"),
            control_thread_id=data.get("control_thread_id"),
            highlight_thread_id=data.get("highlight_thread_id"),
            boss_room_thread_id=data.get("boss_room_thread_id"),
            location_history=list(data.get("location_history", [])),
            members=[int(x) for x in data.get("members", [])],
            phase=str(data.get("phase", "lobby")),
            floor=int(data.get("floor", 0)),
            trust=int(data.get("trust", 0)),
            bond=int(data.get("bond", 0)),
            cards=set(data.get("cards", [])),
            keys=set(data.get("keys", [])),
            alert=int(data.get("alert", 0)),
            redo_ticket=int(data.get("redo_ticket", 1)),
            gate_step=int(data.get("gate_step", 0)),
            gate_log=list(data.get("gate_log", [])),
            gate_clash_done=bool(data.get("gate_clash_done", False)),
            gate_clash_won=data.get("gate_clash_won"),
            remembered_name=data.get("remembered_name"),
            roles={int(k): str(v) for k, v in (data.get("roles") or {}).items()},
            recruited_elites=set(data.get("recruited_elites", [])),
            active_elites=list(data.get("active_elites", [])),
            kali_recruited=bool(data.get("kali_recruited", False)),
            mira_recruited=bool(data.get("mira_recruited", False)),
            chapter_index=int(data.get("chapter_index", 0)),
            room_buff=data.get("room_buff"),
            flags=set(data.get("flags", [])),
            player_lines={int(k): str(v) for k, v in (data.get("player_lines") or {}).items()},
            ending=data.get("ending"),
            controllers=dict(data.get("controllers") or {"vergilius": None, "kali": None, "garion": None}),
        )


def load_runs(path: Path = SAVE_PATH) -> dict[int, DayGiengRun]:
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        out: dict[int, DayGiengRun] = {}
        for gid_str, payload in (raw or {}).items():
            out[int(gid_str)] = DayGiengRun.from_dict(payload)
        return out
    except Exception:
        return {}


def save_runs(runs: dict[int, DayGiengRun], path: Path = SAVE_PATH) -> None:
    os.makedirs(path.parent, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    payload = {str(gid): r.to_dict() for gid, r in runs.items()}
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
