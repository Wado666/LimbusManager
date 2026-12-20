"""core/dungeon_voice.py

Nhạc nền TỰ ĐỘNG trong Voice Channel khi có 1 trận Dungeon (`/dungeon`) hoặc Đợt Tràn
Ô Nhiễm (`/apoc_engage`, hoặc tự engage hộ qua core/apoc_idle.py) đang diễn ra — hết
bài này tự chuyển sang bài random kế tiếp (dùng CHUNG kho nhạc `assets/music` với
`cogs/music.py`/`send_loading_screen()`), và tự dừng + rời Voice Channel ngay khi trận
đó kết thúc (thắng/thua/rút lui/ép buộc kết thúc...).

⚠️ KHÁC với `/music` (cogs/music.py, gửi file mp3 dạng TIN NHẮN — người chơi tự bấm
play trên client Discord) — module NÀY phát THẬT vào 1 Voice Channel qua kết nối
VoiceClient, không đụng gì tới cơ chế cũ của `/music`.

===================================================================
CÁCH HOOK — KHÔNG cần sửa từng lệnh `/dungeon`, `/quit`, `/apoc_engage`,
`/surrender`, `dungeon_force_end`... rải rác ở cogs/dungeon.py, cogs/combat.py,
cogs/apocalypse.py, core/apoc_idle.py:
===================================================================
`bot.active_dungeons` (dict {channel_id: DungeonRun}) là NGUỒN DUY NHẤT xác định "có 1
trận Dungeon/Đợt Tràn đang diễn ra ở kênh này" (xem docstring core/storage.py) — MỌI nơi
bắt đầu trận đều làm `bot.active_dungeons[channel_id] = run`, MỌI nơi kết thúc trận đều
làm `del bot.active_dungeons[channel_id]`. `TrackedActiveDungeons` bên dưới là 1 dict
con override đúng 2 thao tác đó để TỰ ĐỘNG bắt sự kiện bắt đầu/kết thúc — thêm 1 nơi
tạo/xoá trận MỚI sau này (VD lệnh admin summon quái ở cogs/combat.py) tự động có nhạc
theo, không cần nhớ gọi thêm hàm nào ở đó.

1 SERVER = 1 KẾT NỐI VOICE (giới hạn CỨNG của Discord, không né được) — nếu server đó
ĐANG có phiên nhạc chạy cho 1 trận khác (VD 2 tổ đội Dungeon khác kênh cùng lúc), trận
thứ 2 KHÔNG tự mở kết nối riêng, chỉ "góp mặt" (thêm vào `_GuildMusicSession.owners`)
vào đúng phiên đang chạy — nhạc CHỈ thật sự dừng + rời voice khi TOÀN BỘ trận đang góp
mặt ở server đó đã kết thúc.

CHỈ tự vào Voice Channel nếu có ÍT NHẤT 1 người trong tổ đội (`run.players`) đang SẴN
ở 1 Voice Channel của server lúc trận bắt đầu — bot KHÔNG có API nào để tự kéo người
chơi vào voice, nên im lặng bỏ qua nhạc (không lỗi, không thông báo) nếu cả tổ đội
không ai đang ở voice channel nào.

⚠️ YÊU CẦU MÔI TRƯỜNG (thiếu 1 trong 2 thứ dưới đây, bot vẫn chạy bình thường — CHỈ
riêng nhạc voice tự bỏ qua kèm log console `[dungeon_voice]`, KHÔNG làm crash lệnh
`/dungeon`/`/apoc_engage` đang gọi):
    - `pip install pynacl`  — bắt buộc để discord.py mở được kết nối Voice.
    - `pip install davey`   — bắt buộc từ khi Discord ép DAVE (mã hoá đầu-cuối) cho
      Voice (01/03/2026) — thiếu gói này discord.py sẽ báo lỗi
      "davey library needed in order to use voice" dù đã có PyNaCl.
    - `ffmpeg` phải có sẵn trong PATH của máy chạy bot (Discord voice luôn cần
      FFmpeg để encode audio, không có cách nào né được). Nếu thêm vào PATH hệ
      thống bị lỗi vặt (hay gặp trên Windows), điền thẳng đường dẫn file ffmpeg.exe
      vào `.env` qua `FFMPEG_PATH=...` thay vì sửa PATH — xem config.py.
"""
import asyncio
import importlib.util
import os
import random
import re
import shutil

import discord

import config

# {guild_id: _GuildMusicSession} — 1 session/guild vì Discord chỉ cho bot giữ ĐÚNG 1
# kết nối Voice/guild.
_sessions: dict[int, "_GuildMusicSession"] = {}


# ---------------------------------------------------------------------------
# CHỌN NHẠC THEO CẢNH (tự động theo tên file/thư mục trong DUNGEON_MUSIC_FOLDER, tìm cả thư mục con)
#   • loading : đúng file mp3 mà màn hình loading của /dungeon đang gửi (đồng bộ với nhạc chờ)
#   • lobby   : sảnh Room chưa bấm Room chiến đấu -> IM LẶNG
#   • combat  : quái thường -> random bài "thường" (file KHÔNG dính tên boss/phase)
#   • boss    : tên file hoặc đường dẫn chứa tên boss (VD rien_phase1.mp3, boss/rien/phase2.mp3). Rien dùng 1 BÀI CỐ ĐỊNH
#               (Sakai - Mili, file có chữ `sakai`) cho MỌI phase, không đổi bài; boss khác thì đổi theo phase. Phase không có file riêng -> dùng bài phase thấp hơn/bài chung của boss.
#   Không có file riêng cho boss -> bài gắn "boss" bất kỳ -> cuối cùng random bài thường.
# Quy ước tên (không phân biệt hoa/thường, dấu gạch/khoảng trắng đều được):
#   Boss: rien | shi_faust | black_silence | angelica | mortenax | ryoshu | rodion
#   Phase: phase1/p1 · phase2/p2 · phase2_2/p3 (Phase 2-2 Indulgence)
# ---------------------------------------------------------------------------
_BOSS_ALIASES: dict[str, list[str]] = {
    "the index nursefather - rien": ["rien"],
    "shi faust": ["shi_faust", "shifaust"],
    "the black silence": ["black_silence", "blacksilence"],
    "angelica": ["angelica"],
    "mortenax blade": ["mortenax"],
    "ryoshu blade": ["ryoshu"],
    "the thumb nursefather - rodion": ["rodion"],
}
_BOSS_ENEMY_KEYS = {"the index nursefather - rien", "shi faust"}   # id chỉ xuất hiện dưới dạng Boss trong Dungeon
_PHASE_TAGS = {1: ("phase1", "phase_1", "p1"), 2: ("phase2", "phase_2", "p2"),
               3: ("phase2_2", "phase_2_2", "p3", "phase3", "phase_3")}
_ALL_ALIASES = [a for v in _BOSS_ALIASES.values() for a in v]

# Boss có 1 BÀI CỐ ĐỊNH cho MỌI phase (không random, không đổi bài khi sang Phase 2/2-2): khoá = id boss,
# giá trị = đoạn chữ phải có trong tên file (đã chuẩn hoá, không phân biệt hoa/thường, gạch/khoảng trắng).
# Rien: "Sakai" của Mili -> bỏ file tên có chữ `sakai` (VD sakai.mp3, Mili - Sakai.mp3) vào kho nhạc là xong.
_BOSS_FIXED_TRACK: dict[str, str] = {"the index nursefather - rien": "sakai"}
_FIXED_WORDS = tuple(_BOSS_FIXED_TRACK.values())

_loading: dict[int, str] = {}   # {channel_id: file mp3 nhạc chờ đang phát} — do dungeon.py::send_loading_screen đặt


def _ffmpeg_exe() -> str | None:
    """Tìm ffmpeg dùng được: FFMPEG_PATH trong config (nếu file có thật) -> `ffmpeg` trong PATH của server ->
    gói pip `imageio-ffmpeg` (không cần quyền root). None nếu không có cái nào."""
    cfg = getattr(config, "FFMPEG_PATH", None)
    if cfg and (os.path.isfile(cfg) or shutil.which(cfg)):
        return cfg
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.isfile(exe):
            return exe
    except Exception:
        pass
    return None


def _norm(text: str) -> str:
    return "_" + re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") + "_"


def _tagged(norm: str, tags) -> bool:
    return any(f"_{t}_" in norm for t in tags)


def _is_themed(norm: str) -> bool:
    """File thuộc nhạc boss/phase/loading riêng -> KHÔNG nằm trong pool nhạc combat thường."""
    return (_tagged(norm, _ALL_ALIASES) or any(w in norm for w in _FIXED_WORDS) or _tagged(norm, ("boss", "loading"))
            or any(_tagged(norm, t) for t in _PHASE_TAGS.values()))


def _music_library() -> list[tuple[str, str]]:
    """[(đường_dẫn_đầy_đủ, tên_chuẩn_hoá_gồm_thư_mục_con)] của mọi .mp3 trong kho nhạc (đệ quy)."""
    import data.assets as assets

    folder = getattr(assets, "DUNGEON_MUSIC_FOLDER", None)
    if not folder or not os.path.isdir(folder):
        return []
    out = []
    for root, _dirs, files in os.walk(folder):
        for f in files:
            if f.lower().endswith(".mp3"):
                full = os.path.join(root, f)
                out.append((full, _norm(os.path.splitext(os.path.relpath(full, folder))[0])))
    return out


def _pick_scene_track(kind: str, theme_key: str | None = None, phase: int = 1, exclude: str | None = None) -> str | None:
    """Chọn 1 file cho cảnh `kind` ("combat" | "boss"). phase: 1 / 2 / 3 (=Phase 2-2). None nếu kho nhạc trống."""
    lib = _music_library()
    if not lib:
        return None
    pool = None
    if kind == "boss" and theme_key in _BOSS_FIXED_TRACK:
        word = _BOSS_FIXED_TRACK[theme_key]
        fixed = [c for c in lib if word in c[1]]
        if fixed:
            return fixed[0][0]   # đúng 1 bài, mọi phase
        print(f"[dungeon_voice] Chưa thấy file nhạc có chữ `{word}` trong kho nhạc cho {theme_key} — tạm dùng bài boss khác.")
    if kind == "boss":
        aliases = _BOSS_ALIASES.get(theme_key or "") or [_norm(theme_key or "").strip("_")]
        mine = [c for c in lib if _tagged(c[1], aliases)]
        if mine:
            for ph in ([3, 2, 1] if phase == 3 else [2, 1] if phase == 2 else [1]):
                cands = [c for c in mine if _tagged(c[1], _PHASE_TAGS[ph])]
                if ph == 2:
                    cands = [c for c in cands if not _tagged(c[1], _PHASE_TAGS[3])]
                if cands:
                    pool = cands
                    break
            if pool is None:   # chỉ có file không gắn phase -> dùng chung mọi phase của boss này
                pool = [c for c in mine if not any(_tagged(c[1], t) for t in _PHASE_TAGS.values())] or mine
        if pool is None:
            pool = [c for c in lib if _tagged(c[1], ("boss",))] or None
    if pool is None:
        pool = [c for c in lib if not _is_themed(c[1])] or lib
    paths = [p for p, _ in pool]
    if exclude and len(paths) > 1:
        paths = [p for p in paths if p != exclude] or paths
    return random.choice(paths)


def pick_loading_track() -> str | None:
    """Bài cho màn loading của /dungeon: ưu tiên file gắn tag `loading`; không có thì random bài THƯỜNG.
    KHÔNG bao giờ chọn nhạc boss/phase (để dành cho trận boss, tránh nghe nhạc Rien ngay lúc loading)."""
    lib = _music_library()
    if not lib:
        return None
    pool = [c for c in lib if _tagged(c[1], ("loading",))] or [c for c in lib if not _is_themed(c[1])] or lib
    return random.choice([p for p, _ in pool])


def _scene_for_run(bot, channel_id: int, run) -> tuple:
    """(kind, theme_key, phase, loading_path) của 1 trận lúc này. kind: loading | lobby | combat | boss."""
    if channel_id in _loading:
        return ("loading", None, 0, _loading[channel_id])
    state = getattr(bot, "dungeon_room_state", {}).get(channel_id)
    if state is None and not getattr(run, "is_apoc_encounter", False):
        return ("lobby", None, 0, None)   # chưa mở sảnh Room (đang khởi động/chờ) -> im lặng
    if state is not None and not state.get("combat_revealed", False):
        return ("lobby", None, 0, None)   # đang ở sảnh, chưa bấm Room chiến đấu
    alive = [e for e in getattr(run, "enemies", {}).values() if e.get("hp", 0) > 0 and not e.get("is_boss_part")]
    if not alive:
        return ("lobby", None, 0, None)
    for e in alive:
        key = e.get("equip_key") or e.get("identity_key")
        if e.get("is_boss") or str(e.get("name", "")).startswith("💀 BOSS") or key in _BOSS_ENEMY_KEYS:
            phase = 1 if e.get("phase", 1) != 2 else (3 if e.get("sub_phase", 1) == 2 else 2)
            if key in _BOSS_FIXED_TRACK:
                phase = 1   # 1 bài cho mọi phase: không đổi key cảnh -> sang Phase 2 nhạc KHÔNG bị ngắt/phát lại
            return ("boss", key, phase, None)
    # Mình ĐANG CẦM Rien: chỉ khi sang Phase 2 mới mở nhạc Rien (Phase 1 vẫn là nhạc combat thường).
    # Gặp BOSS Rien thì đã trả "boss" ở vòng lặp trên -> nhạc ngay từ Phase 1.
    for pl in getattr(run, "players", {}).values():
        if not isinstance(pl, dict):
            continue
        pkey = pl.get("equip_key") or pl.get("identity_key")
        if pkey in _BOSS_FIXED_TRACK and pl.get("phase", 1) == 2:
            return ("boss", pkey, 1, None)
    return ("combat", None, 0, None)


_SCENE_PRIO = {"lobby": 0, "combat": 1, "boss": 2, "loading": 3}


class _GuildMusicSession:
    """1 phiên nhạc nền cho 1 guild. Cảnh (loading/lobby/combat/boss + phase) được tính lại mỗi 2 giây và ngay khi
    có hook (loading_begin/loading_end); đổi cảnh thì dừng bài cũ, bật bài mới. `owners` = các trận đang góp mặt."""

    def __init__(self, guild_id: int, voice_client: discord.VoiceClient, bot=None):
        self.guild_id = guild_id
        self.voice_client = voice_client
        self.bot = bot
        self.owners: set[int] = set()
        self.stopped = False
        self.last_path: str | None = None
        self.scene: tuple | None = None
        self.scene_key: tuple | None = None
        self.gen = 0
        self.poll_task = None

    def start(self) -> None:
        self.refresh()
        try:
            self.poll_task = asyncio.get_running_loop().create_task(self._poll())
        except RuntimeError:
            pass

    async def _poll(self) -> None:
        while not self.stopped:
            await asyncio.sleep(2.0)
            try:
                self.refresh()
            except Exception as e:
                print(f"[dungeon_voice] Lỗi cập nhật cảnh nhạc (guild {self.guild_id}): {e}")

    def _compute_scene(self) -> tuple:
        best = ("lobby", None, 0, None)
        for ch in list(self.owners):
            run = getattr(self.bot, "active_dungeons", {}).get(ch)
            if run is None:
                continue
            sc = _scene_for_run(self.bot, ch, run)
            if _SCENE_PRIO[sc[0]] > _SCENE_PRIO[best[0]]:
                best = sc
        return best

    def refresh(self) -> None:
        """Gọi trên event loop. Đổi cảnh -> chuyển nhạc ngay."""
        if self.stopped or not self.owners or self.voice_client is None or not self.voice_client.is_connected():
            return
        sc = self._compute_scene()
        key = ("loading", sc[3]) if sc[0] == "loading" else sc[:3]
        if key == self.scene_key:
            return
        self.scene_key, self.scene = key, sc
        self.gen += 1
        try:
            if self.voice_client.is_playing() or self.voice_client.is_paused():
                self.voice_client.stop()
        except Exception:
            pass
        self._play_current()

    def _play_current(self) -> None:
        kind, theme, phase, lpath = self.scene or ("lobby", None, 0, None)
        if kind == "lobby":
            return
        if kind == "loading":
            path = lpath if lpath and os.path.isfile(lpath) else None
        else:
            path = _pick_scene_track(kind, theme, phase, exclude=self.last_path)
        if path is None:
            print(f"[dungeon_voice] Không có file nhạc cho cảnh `{kind}` (guild {self.guild_id}) — kiểm tra kho nhạc assets/music.")
            return
        self.last_path = path
        gen = self.gen
        try:
            _ff = _ffmpeg_exe()
            if _ff is None:
                raise FileNotFoundError("ffmpeg")
            source = discord.FFmpegPCMAudio(path, executable=_ff)
            self.voice_client.play(source, after=lambda e, g=gen: self._after(e, g))
            print(f"[dungeon_voice] ▶ {kind}{f' ({theme}, phase {phase})' if theme else ''}: {os.path.basename(path)} (guild {self.guild_id})")
        except FileNotFoundError:
            print(f"[dungeon_voice] Không tìm thấy ffmpeg (guild {self.guild_id}; FFMPEG_PATH=`{getattr(config, 'FFMPEG_PATH', None)}`) — "
                  f"trên server Linux: `sudo apt install ffmpeg`, hoặc không có root thì `pip install imageio-ffmpeg`.")
        except Exception as e:
            print(f"[dungeon_voice] Không phát được nhạc `{path}` (guild {self.guild_id}): {e}")

    def _after(self, error: Exception | None, gen: int) -> None:
        """Chạy trên thread của AudioPlayer khi bài hết. gen khác = bài đã bị thay bởi đổi cảnh -> bỏ qua."""
        if error:
            print(f"[dungeon_voice] Lỗi phát nhạc (guild {self.guild_id}): {error}")
        if self.stopped or not self.owners or gen != self.gen:
            return
        if self.voice_client is None or not self.voice_client.is_connected():
            return
        if self.scene and self.scene[0] in ("combat", "boss"):
            self._play_current()   # hết bài -> bài kế tiếp cùng cảnh (boss chỉ có 1 file thì lặp lại)


def _refresh_for_channel(bot, channel_id: int) -> None:
    tc = bot.get_channel(channel_id)
    guild = getattr(tc, "guild", None)
    sess = _sessions.get(guild.id) if guild is not None else None
    if sess is not None:
        sess.refresh()


def loading_begin(bot, channel_id: int, path: str | None) -> None:
    """dungeon.py::send_loading_screen gọi khi gửi nhạc chờ: voice phát ĐÚNG file đó cùng lúc."""
    if not path:
        return
    _loading[channel_id] = path
    _refresh_for_channel(bot, channel_id)


def loading_end(bot, channel_id: int) -> None:
    """Hết loading hoặc cả tổ đội bấm bỏ qua -> nhạc loading dừng ngay (sảnh Room im lặng cho tới khi vào combat)."""
    _loading.pop(channel_id, None)
    _refresh_for_channel(bot, channel_id)


def _voice_env_problems(bot=None) -> list[str]:
    """Liệt kê thứ còn thiếu khiến nhạc voice không phát được (thiếu 1 trong số này thì bot có thể vào voice
    nhưng im lặng). Trả list rỗng nếu môi trường đủ."""
    problems = []
    if importlib.util.find_spec("nacl") is None:
        problems.append("thiếu PyNaCl (pip install pynacl)")
    if importlib.util.find_spec("davey") is None:
        problems.append("thiếu davey (pip install davey) — Discord ép DAVE cho Voice")
    if _ffmpeg_exe() is None:
        problems.append(f"không tìm thấy ffmpeg (FFMPEG_PATH=`{getattr(config, 'FFMPEG_PATH', None)}` không có trên máy này) — "
                        "server Linux: `sudo apt install ffmpeg` hoặc `pip install imageio-ffmpeg`")
    intents = getattr(bot, "intents", None)
    if intents is not None and not intents.voice_states:
        problems.append("bot chưa bật intent `voice_states` (không thấy ai đang ở voice)")
    if intents is not None and not intents.members:
        problems.append("bot chưa bật intent `members` (guild.get_member() có thể trả None -> không tìm ra người đang ở voice)")
    return problems


_starting: set[int] = set()   # guild đang trong lúc kết nối voice — tránh 2 sự kiện cùng lúc kết nối đôi


async def _find_voice_channel_for_run(guild: discord.Guild, run) -> "discord.VoiceChannel | None":
    """Voice Channel của thành viên ĐẦU TIÊN trong tổ đội (`run.players`, xem
    core/dungeon_battle.py::DungeonRun) hiện đang ở trong 1 Voice Channel của `guild`,
    None nếu không ai trong tổ đội đang ở voice channel nào (kể cả không còn trong
    server, hoặc `member.voice` là None)."""
    for uid in run.players.keys():
        member = guild.get_member(uid)
        if member is not None and member.voice is not None and member.voice.channel is not None:
            return member.voice.channel
    return None


async def _start_or_join_session(bot, channel_id: int, run) -> None:
    """Bắt đầu (hoặc góp mặt vào) 1 phiên nhạc cho trận `run` vừa được tạo ở `channel_id`
    — gọi khi `bot.active_dungeons[channel_id] = run` (xem TrackedActiveDungeons bên
    dưới) HOẶC lúc resume sau restart (xem resume_all_music_sessions())."""
    text_channel = bot.get_channel(channel_id)
    guild = getattr(text_channel, "guild", None)
    if guild is None:
        print(f"[dungeon_voice] Bỏ qua nhạc: không xác định được server của kênh {channel_id} (chưa cache hoặc là DM).")
        return  # Channel không cache được / không thuộc guild nào (VD DM) -> bỏ qua.

    session = _sessions.get(guild.id)
    if session is not None and not session.stopped and session.voice_client.is_connected():
        session.owners.add(channel_id)
        session.refresh()
        return  # Server đã có phiên nhạc đang chạy -> góp mặt luôn, KHÔNG join lại.

    if guild.id in _starting:
        return
    _starting.add(guild.id)
    try:
        await _start_session_inner(bot, guild, channel_id, run)
    finally:
        _starting.discard(guild.id)


async def _start_session_inner(bot, guild, channel_id: int, run) -> None:
    session = _sessions.get(guild.id)
    if session is not None:
        # Phiên cũ tồn tại nhưng đã bị dừng/mất kết nối (VD bot bị kick khỏi voice) ->
        # dọn sạch trước khi tạo phiên mới, tránh giữ tham chiếu VoiceClient chết.
        _sessions.pop(guild.id, None)

    target_vc = await _find_voice_channel_for_run(guild, run)
    if target_vc is None:
        # Không ai trong tổ đội đang ở voice (hoặc bot không thấy). Bot KHÔNG tự kéo ai vào; khi có người vào
        # voice sau đó thì listener on_voice_state_update (bên dưới) sẽ tự bắt nhạc lên.
        print(f"[dungeon_voice] Chưa thấy ai trong tổ đội ở voice (guild {guild.id}) — sẽ tự vào khi có người join voice."
              + (f" Lưu ý: {'; '.join(_voice_env_problems(bot))}" if _voice_env_problems(bot) else ""))
        return

    _problems = _voice_env_problems(bot)
    if _problems:
        print(f"[dungeon_voice] Cảnh báo môi trường voice (guild {guild.id}): " + "; ".join(_problems))
    _perms = target_vc.permissions_for(guild.me)
    if not _perms.connect:
        print(f"[dungeon_voice] Bot KHÔNG có quyền Connect ở `{target_vc}` — không vào được voice.")
        return
    if not _perms.speak:
        print(f"[dungeon_voice] Bot KHÔNG có quyền Speak ở `{target_vc}` — vào được nhưng sẽ không nghe thấy gì. Cấp quyền Speak.")

    try:
        voice_client = guild.voice_client
        if voice_client is not None and voice_client.is_connected():
            await voice_client.move_to(target_vc)
        else:
            voice_client = await target_vc.connect(reconnect=True)
    except discord.ClientException as e:
        print(f"[dungeon_voice] Không vào được voice channel `{target_vc}` (guild {guild.id}): {e}")
        return
    except Exception as e:
        # Bắt rộng luôn cả lỗi thiếu PyNaCl / ffmpeg (opus.OpusNotLoaded, RuntimeError...)
        # để KHÔNG làm crash lệnh /dungeon hay /apoc_engage đang gọi tới đây.
        print(f"[dungeon_voice] Lỗi khi kết nối voice (guild {guild.id}): {e}")
        return

    new_session = _GuildMusicSession(guild.id, voice_client, bot)
    new_session.owners.add(channel_id)
    _sessions[guild.id] = new_session
    new_session.start()
    kind = "Đợt Tràn Ô Nhiễm" if getattr(run, "is_apoc_encounter", False) else "Dungeon"
    print(f"[dungeon_voice] Bắt đầu nhạc nền ({kind}) tại voice `{target_vc}` (guild {guild.id}).")


async def _stop_session(guild_id: int) -> None:
    session = _sessions.pop(guild_id, None)
    if session is None:
        return
    session.stopped = True
    if session.poll_task is not None:
        session.poll_task.cancel()
    try:
        if session.voice_client.is_playing():
            session.voice_client.stop()
    except Exception:
        pass
    try:
        await session.voice_client.disconnect(force=True)
    except Exception as e:
        print(f"[dungeon_voice] Lỗi khi rời voice channel (guild {guild_id}): {e}")
    print(f"[dungeon_voice] Đã dừng nhạc nền + rời voice (guild {guild_id}).")


async def _handle_dungeon_ended(bot, channel_id: int) -> None:
    """Gọi khi `del bot.active_dungeons[channel_id]` — gỡ `channel_id` khỏi phiên nhạc
    guild tương ứng, tự dừng nhạc + rời voice nếu đó là trận CUỐI CÙNG đang góp mặt."""
    text_channel = bot.get_channel(channel_id)
    guild = getattr(text_channel, "guild", None)
    guild_id = guild.id if guild is not None else None

    if guild_id is None:
        # Channel không cache được nữa (hiếm) -> quét toàn bộ session để tìm đúng
        # guild đang giữ channel_id này trong owners.
        for gid, session in _sessions.items():
            if channel_id in session.owners:
                guild_id = gid
                break
    if guild_id is None:
        return

    session = _sessions.get(guild_id)
    if session is None:
        return
    session.owners.discard(channel_id)
    _loading.pop(channel_id, None)
    if not session.owners:
        await _stop_session(guild_id)
    else:
        session.refresh()


async def _resolve_lcorp_engage(bot, run) -> None:
    """Wrapper mỏng — import trễ core/lcorp_engage_link.py (xem module đó để biết lý do
    tách riêng khỏi file âm thanh thuần này) rồi giao hẳn việc xử lý cho nó."""
    from core.lcorp_engage_link import resolve_if_lcorp_engage
    await resolve_if_lcorp_engage(bot, run)


class TrackedActiveDungeons(dict):
    """Dict con thay thế `bot.active_dungeons = {}` — TỰ ĐỘNG bắt đầu/dừng nhạc nền
    voice mỗi khi có trận Dungeon/Đợt Tràn được tạo (`__setitem__`) hoặc kết thúc
    (`__delitem__`), xem docstring đầu file. Hành vi dict bình thường (đọc, `.get()`,
    `in`, lặp `.items()`...) giữ NGUYÊN 100% — KHÔNG cần sửa gì ở cogs/dungeon.py,
    cogs/combat.py, cogs/apocalypse.py, core/apoc_idle.py, core/storage.py (ngoài chỗ
    khởi tạo `bot.active_dungeons`)."""

    def __init__(self, bot):
        super().__init__()
        self._bot = bot
        if not getattr(bot, "_dungeon_voice_listener", False):
            # Người chơi vào voice SAU khi trận đã bắt đầu -> tự bắt nhạc lên (trước đây bị bỏ lỡ vĩnh viễn).
            async def _vsu(member, before, after, _bot=bot):
                await _on_voice_state_update(_bot, member, before, after)
            bot.add_listener(_vsu, "on_voice_state_update")
            bot._dungeon_voice_listener = True

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        self._schedule(_start_or_join_session(self._bot, key, value))

    def __delitem__(self, key):
        # Lấy `run` TRƯỚC khi xoá — cần truyền cho _resolve_lcorp_engage() bên dưới
        # (xem docstring class) để đọc run.enemies/run.lcorp_engage_ctx; sau khi
        # super().__delitem__() chạy thì key không còn tự lấy lại được nữa.
        run = self.get(key)
        super().__delitem__(key)
        self._schedule(_handle_dungeon_ended(self._bot, key))
        # 🏢 (MỚI) Nếu đây là 1 trận `/lcorp_engage` thật (cogs/lcorp.py gắn
        # run.lcorp_engage_ctx lúc dựng trận) -> tự áp kết quả Breach ngay khi trận kết
        # thúc, KHÔNG phân biệt thắng qua đường nào (cleared/apoc_cleared/wiped/
        # surrender) — xem core/lcorp_engage_link.py để biết vì sao hook đúng tại đây.
        # no-op tức thì cho MỌI DungeonRun khác (Dungeon/Apoc thường) vì chúng không có
        # attribute này.
        self._schedule(_resolve_lcorp_engage(self._bot, run))

    def _schedule(self, coro) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # Chưa có event loop nào đang chạy (VD lúc load_state() được gọi trong
            # LimbusBot.__init__(), TRƯỚC khi bot.run() khởi động loop) -> bỏ qua ở
            # đây, các trận đang dở dang từ save_state.json sẽ tự "bắt kịp" nhạc qua
            # resume_all_music_sessions() (gọi ở main.py::on_ready(), xem hàm đó).
            coro.close()
            return
        loop.create_task(coro)


async def _on_voice_state_update(bot, member, before, after) -> None:
    """Có thành viên vừa vào/đổi voice channel: nếu họ thuộc 1 trận đang chạy ở server này mà chưa có phiên nhạc,
    bắt đầu nhạc ngay (phủ trường hợp vào voice sau khi `/dungeon` đã mở)."""
    if member.bot or after.channel is None or after.channel == before.channel:
        return
    guild = member.guild
    sess = _sessions.get(guild.id)
    if sess is not None and not sess.stopped and sess.voice_client.is_connected():
        return
    for ch_id, run in list(getattr(bot, "active_dungeons", {}).items()):
        tc = bot.get_channel(ch_id)
        if getattr(tc, "guild", None) is guild and member.id in run.players:
            await _start_or_join_session(bot, ch_id, run)
            return


async def resume_all_music_sessions(bot) -> None:
    """Gọi 1 LẦN ở `on_ready()` (main.py) — bắt kịp nhạc cho các trận Dungeon/Đợt Tràn
    ĐÃ ĐANG DỞ DANG từ TRƯỚC lúc bot restart (khôi phục qua core/storage.py::
    load_state()), vì lúc đó `TrackedActiveDungeons.__setitem__` không kịp bắt được
    (event loop chưa chạy — xem `_schedule()` ở trên). Cần đợi tới `on_ready()` (thay
    vì gọi ngay trong `setup_hook()`) để cache `member.voice.channel` của server đã
    được Discord đồng bộ đầy đủ, nếu không `_find_voice_channel_for_run()` sẽ không
    thấy ai đang ở voice dù thực tế có."""
    for channel_id, run in list(getattr(bot, "active_dungeons", {}).items()):
        await _start_or_join_session(bot, channel_id, run)