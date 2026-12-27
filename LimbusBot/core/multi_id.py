"""core/multi_id.py — Dungeon chế độ NHIỀU ID: 1 người điều khiển nhiều ID cùng lúc.

Mỗi ID triển khai là 1 "người chơi" trong DungeonRun.players, nên engine (Clash, tỉ lệ thắng, sát thương, Gift)
chạy y hệt chế độ thường. ID đầu dùng đúng user id Discord; ID thứ i dùng số âm -(owner*100+i).
Module thuần Python (không import discord).
"""
from data.sinners import IDENTITY_TO_SINNER, ALL_SINNERS

MAX_UNITS = 12          # trần số ID triển khai, cũng là trần tổng Ô hành động
MAX_SINNER_PICKS = 12   # muốn giới hạn còn 6 Sinner thì sửa số này
LEAD_MAX_SLOTS = 3      # ID đứng đầu
OTHER_MAX_SLOTS = 2     # các ID còn lại


def unit_id(owner: int, index: int) -> int:
    return owner if index == 0 else -(owner * 100 + index)


def owner_of_uid(uid: int) -> int:
    """Người Discord đang điều khiển uid này."""
    return uid if uid >= 0 else (-uid) // 100


def is_multi(run) -> bool:
    return bool(getattr(run, "multi_owner", None))


def sinner_of(id_key: str) -> str | None:
    """Sinner của 1 ID, None = ID ngoài 12 Sinner (vào ô ➕)."""
    if id_key in IDENTITY_TO_SINNER:
        return IDENTITY_TO_SINNER[id_key]
    tail = id_key.rsplit(" - ", 1)[-1] if " - " in id_key else None
    return tail if tail in ALL_SINNERS else None


def slot_state(all_uids: list, living_uids: list, growth: int) -> dict:
    """Ô của từng ID. Ai cũng có 1; mỗi turn (từ turn 2) thêm 1 Ô: ID đầu còn sống lên tối đa 3, sau đó
    các ID kế tiếp theo thứ tự chọn lên tối đa 2. Tổng tối đa 12. Đội đủ 12 ID thì không ai được thêm."""
    state = {u: 1 for u in all_uids}
    if len(all_uids) >= MAX_UNITS or not living_uids:
        return state
    extra = max(0, min(growth, MAX_UNITS - len(living_uids)))
    for i, uid in enumerate(living_uids):
        cap = LEAD_MAX_SLOTS if i == 0 else OTHER_MAX_SLOTS
        add = min(extra, cap - 1)
        state[uid] += add
        extra -= add
        if extra <= 0:
            break
    return state


def living(run) -> list:
    return [u for u, p in run.players.items() if p["hp"] > 0]


def has_living(run, discord_id: int) -> bool:
    """Người này còn quyền bấm chọn Gift/Pack/rời Shop không."""
    if is_multi(run):
        return discord_id == run.multi_owner and bool(living(run))
    p = run.players.get(discord_id)
    return p is not None and p.get("hp", 0) > 0


def needs_input(run, uid) -> bool:
    p = run.players[uid]
    if p["hp"] <= 0 or run.slots_remaining(uid) <= 0:
        return False
    return (p.get("action") or {}).get("type") not in ("stagger_skip", "frozen")


def current_unit(run) -> int:
    """ID đang được thao tác: ID người chơi tự chọn (!chon) nếu còn Ô, không thì ID đầu tiên còn Ô."""
    alive = living(run)
    pending = [u for u in alive if needs_input(run, u)]
    chosen = getattr(run, "multi_active", None)
    if chosen in pending:
        return chosen
    if pending:
        return pending[0]
    if chosen in alive:
        return chosen
    return alive[0] if alive else next(iter(run.players))


def acting_uid(run, discord_id: int) -> int:
    """uid mà thao tác của người này áp lên (chế độ thường: chính họ)."""
    if is_multi(run) and discord_id == run.multi_owner:
        return current_unit(run)
    return discord_id


def reward_members(game) -> dict:
    """{user id Discord: {"name", "hp", ...}} để phát thưởng/tiến độ đúng 1 lần cho mỗi NGƯỜI."""
    if not is_multi(game):
        return dict(game.players)
    lead = game.players.get(game.multi_owner) or next(iter(game.players.values()))
    hp = sum(max(0, p["hp"]) for p in game.players.values())
    return {game.multi_owner: {**lead, "name": getattr(game, "multi_owner_name", lead["name"]), "hp": hp}}


class ActorProxy:
    """Đứng thay ctx.author: cùng 1 người Discord nhưng .id/.display_name là của ID đang thao tác."""

    def __init__(self, member, uid: int, name: str):
        self.real = member
        self.id = uid
        self.display_name = name

    def __getattr__(self, attr):
        return getattr(self.real, attr)
