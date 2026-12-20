"""cogs/maid_in_the_dark.py - UI/UX trực tiếp trên Discord.

BẢN NÂNG CẤP MULTIPLAYER (đồng bộ theo phong cách cogs/dungeon.py):
- Lệnh `/maid` giờ nhận thêm tham số `teammates` để tag (@mention) KHÔNG GIỚI HẠN đồng đội,
  y hệt cú pháp `/dungeon teammates:@A @B`.
- MaidView không còn khoá cứng theo 1 `player_id` — bất kỳ ai nằm trong `self.game.players`
  (tức là nằm trong tổ đội lúc mở ván) đều bấm nút điều khiển được.
- Mỗi lần bấm nút, tên người bấm (display_name) được truyền xuống MaidGame để tường thuật nêu
  đích danh ai vừa hành động khi chơi từ 2 người trở lên; chơi 1 mình thì trải nghiệm y hệt bản gốc.
- Embed hiển thị thêm 1 field "🧑‍🤝‍🧑 Tổ Đội" khi chơi nhóm.
"""
import os
import re
import discord
from discord.ext import commands
from discord import app_commands
from core.maid_engine import MaidGame
from data.maid_assets import (
    URL_ROOMS, URL_MAIDS, URL_COVER, MAID_DATA, URL_TIPS, EXIT_LOCKED_LINE,
    DIFFICULTY_LABELS, WEAPON_DATA,
)

# GHI CHÚ: URL_MAIDS giờ chứa ĐƯỜNG DẪN FILE CỤC BỘ (assets/maids/*.png), không phải link
# web nữa (link imgur cũ là giả, không tồn tại). Vì vậy embed không set_image(url=path) trực
# tiếp được - phải đính kèm ảnh vào message bằng discord.File rồi trỏ embed tới
# "attachment://<tên_file>.png". Xem MaidView._use_asset() / MaidView.get_files() bên dưới.
# URL_ROOMS vẫn còn là link placeholder giả (chưa có ảnh phòng thật) - việc đó nằm ngoài
# phạm vi thay đổi lần này, cần bổ sung ảnh phòng thật riêng sau.

class MaidView(discord.ui.View):
    def __init__(self, game: MaidGame, cog):
        # Đặt thời gian chờ là 10 phút (600 giây)
        super().__init__(timeout=600)
        self.game = game
        self.cog = cog
        self._pending_assets: list[str] = []  # đường dẫn file cần đính kèm cho lần get_embed() gần nhất
        self._companion_tip_shown = False  # MỚI: chỉ hiện ảnh tip "Đồng hành" 1 lần đầu tiên có đồng hành
        self.build_buttons()

    def _use_asset(self, embed: discord.Embed, setter: str, path: str):
        """Gắn 1 ảnh cục bộ (từ assets/maids/) vào embed thông qua attachment://.
        `setter` là 'set_image' hoặc 'set_thumbnail'. File thật sẽ được gửi kèm message qua
        get_files(), phải gọi cùng lúc với embed này (xem update_ui / play_maid)."""
        filename = os.path.basename(path)
        getattr(embed, setter)(url=f"attachment://{filename}")
        self._pending_assets.append(path)

    def get_files(self) -> list[discord.File]:
        """Trả về danh sách discord.File cần đính kèm khớp với embed vừa dựng ở get_embed().
        PHẢI gọi get_embed() trước, và luôn gửi/sửa message kèm files=self.get_files()."""
        return [discord.File(p, filename=os.path.basename(p)) for p in self._pending_assets if os.path.isfile(p)]

    async def on_timeout(self):
        """Hàm tự động chạy khi hết 10 phút không có ai bấm nút (Chống kẹt game)"""
        for channel_id, game in list(self.cog.active_games.items()):
            if game == self.game:
                del self.cog.active_games[channel_id]
                break

    def build_buttons(self):
        self.clear_items()
        
        if self.game.state in ["dead", "won", "ended"]: return

        if self.game.state == "trust_choice":
            c_name = MAID_DATA[self.game.companion]['name']
            btn_rescue = discord.ui.Button(label=f"🤝 Giải Cứu {c_name}", style=discord.ButtonStyle.success)
            btn_rescue.callback = lambda i: self.cb_trust(i, True)
            self.add_item(btn_rescue)

            btn_abandon = discord.ui.Button(label=f"💔 Bỏ Lại {c_name}", style=discord.ButtonStyle.danger)
            btn_abandon.callback = lambda i: self.cb_trust(i, False)
            self.add_item(btn_abandon)
            return

        if self.game.state.startswith("prologue"):
            btn_style = discord.ButtonStyle.secondary
            if self.game.state == "prologue_1":
                btn_label = "Bật công tắc đèn"
            elif self.game.state == "prologue_2":
                btn_label = "Tìm nguồn sáng"
            elif self.game.state == "prologue_3":
                btn_label = "Mở cửa ra hành lang"
                btn_style = discord.ButtonStyle.primary
            elif self.game.state == "prologue_4":
                btn_label = "Nghe ngóng..."
            elif self.game.state == "prologue_5":
                btn_label = "Trốn vào tủ!"
                btn_style = discord.ButtonStyle.danger
            elif self.game.state == "prologue_6":
                btn_label = "Nhìn qua khe cửa tủ..."
            elif self.game.state == "prologue_7":
                btn_label = "Rùng mình hoảng sợ..."
                btn_style = discord.ButtonStyle.danger
            else: # prologue_8
                btn_label = "Bắt đầu trốn chạy!"
                btn_style = discord.ButtonStyle.success

            btn = discord.ui.Button(label=btn_label, style=btn_style)
            btn.callback = self.cb_prologue
            self.add_item(btn)
            return

        if self.game.state == "chasing":
            dirs = ["Tiến Lên", "Quay Lại", "Phòng Bên Trái", "Phòng Bên Phải"]
            for d in dirs:
                btn = discord.ui.Button(label=d, style=discord.ButtonStyle.primary)
                btn.callback = lambda i, d_bound=d: self.cb_move(i, d_bound)
                self.add_item(btn)
                
            room = self.game.mansion[self.game.current_room]
            if room.hiding_spot:
                btn = discord.ui.Button(label=f"Trốn ({room.hiding_spot})", style=discord.ButtonStyle.success, row=1)
                btn.callback = self.cb_hide
                self.add_item(btn)

            # MỚI: xem Túi Đồ ngay cả khi đang bị truy đuổi - đây chỉ là xem thông tin
            # (ephemeral, không tốn lượt) nên không ảnh hưởng tới nhịp trốn chạy.
            btn_bag = discord.ui.Button(label="🎒 Túi Đồ", style=discord.ButtonStyle.secondary, row=2)
            btn_bag.callback = self.cb_inventory
            self.add_item(btn_bag)
            return

        # ---- Playing State ----
        dirs = ["Tiến Lên", "Quay Lại", "Phòng Bên Trái", "Phòng Bên Phải"]
        for d in dirs:
            btn = discord.ui.Button(label=d, style=discord.ButtonStyle.secondary, row=0)
            btn.callback = lambda i, d_bound=d: self.cb_move(i, d_bound)
            self.add_item(btn)

        btn_search = discord.ui.Button(label="🔍 Lục Soát", style=discord.ButtonStyle.primary, row=1)
        btn_search.callback = self.cb_search
        self.add_item(btn_search)
        
        btn_light = discord.ui.Button(label="🕯️ Đốt Nến", style=discord.ButtonStyle.success, row=1)
        btn_light.callback = self.cb_light
        self.add_item(btn_light)

        # MỚI: Đốt Dây Leo - chỉ hiện khi phòng hiện tại có 1 cạnh đang bị Dây Leo chặn
        # (xem MaidGame.vine_blocked_here() / puzzle Bùa Cừu trong data/maid_assets.py).
        vine_left = self.game.vine_blocked_here()
        if vine_left > 0:
            btn_vine = discord.ui.Button(
                label=f"🔥 Đốt Dây Leo ({self.game.inventory['matches']} Diêm)",
                style=discord.ButtonStyle.danger, row=1,
            )
            btn_vine.callback = self.cb_burn_vines
            self.add_item(btn_vine)

            # MỚI: cách thứ 2 để dọn Dây Leo - "Phá Nó" bằng vũ khí, hoặc MIỄN PHÍ nếu
            # đồng hành hiện tại là Lucy (đối chiếu CE258 gốc - xem MaidGame.break_vines()).
            weapon = self.game.inventory.get("weapon")
            if self.game.companion == "lucy":
                btn_break_vine = discord.ui.Button(
                    label="🗡️ Nhờ Lucy Chặt Dây Leo (Miễn Phí)",
                    style=discord.ButtonStyle.success, row=1,
                )
                btn_break_vine.callback = self.cb_break_vines
                self.add_item(btn_break_vine)
            elif weapon:
                w = WEAPON_DATA[weapon]
                btn_break_vine = discord.ui.Button(
                    label=f"{w['emoji']} Phá Dây Leo ({w['name']})",
                    style=discord.ButtonStyle.danger, row=1,
                )
                btn_break_vine.callback = self.cb_break_vines
                self.add_item(btn_break_vine)

        # MỚI: Tặng Bùa - chỉ hiện khi đang mang Bùa Cừu VÀ có đồng hành đi cùng.
        if self.game.inventory.get("charm_durability", 0) > 0 and self.game.companion:
            c_name = MAID_DATA[self.game.companion]['name']
            btn_charm = discord.ui.Button(label=f"🎁 Tặng Bùa cho {c_name}", style=discord.ButtonStyle.secondary, row=1)
            btn_charm.callback = self.cb_give_charm
            self.add_item(btn_charm)

        # MỚI: Phá Khóa Cửa Đại Sảnh - cách thứ 2 để thoát ra ngoài, thay cho tìm đủ 2
        # Mảnh Chìa Khóa (đối chiếu CE118 "★玄関扉" gốc, lựa chọn "Mở Nó"/"Phá khóa"). Chỉ
        # hiện khi đang đứng ở Sảnh Chính, chưa mở được cửa, và đang có vũ khí trong tay.
        if (
            self.game.current_room == self.game.exit_room_id
            and not self.game.inventory.get("otherworld_key")
            and not self.game.lock_broken
            and self.game.inventory.get("weapon")
        ):
            w = WEAPON_DATA[self.game.inventory["weapon"]]
            btn_break_lock = discord.ui.Button(
                label=f"{w['emoji']} Phá Khóa Cửa Đại Sảnh ({w['name']})",
                style=discord.ButtonStyle.danger, row=1,
            )
            btn_break_lock.callback = self.cb_break_lock
            self.add_item(btn_break_lock)

        # MỚI: xem Túi Đồ - ephemeral, chỉ người bấm thấy, KHÔNG gọi update_ui/tốn lượt.
        # Đặt ở row riêng (4) để không tranh chỗ với các hàng nút hành động khác.
        btn_bag = discord.ui.Button(label="🎒 Túi Đồ", style=discord.ButtonStyle.secondary, row=4)
        btn_bag.callback = self.cb_inventory
        self.add_item(btn_bag)

        room = self.game.mansion[self.game.current_room]
        maid_here = room.maid_here
        comp = self.game.companion

        if maid_here:
            m_name = MAID_DATA[maid_here]['name']
            
            btn_talk = discord.ui.Button(label=f"💬 Hỏi {m_name}", style=discord.ButtonStyle.primary, row=2)
            btn_talk.callback = lambda i: self.cb_interact(i, "talk", "room")
            self.add_item(btn_talk)

            btn_obs = discord.ui.Button(label=f"👁️ Nhìn {m_name}", style=discord.ButtonStyle.primary, row=2)
            btn_obs.callback = lambda i: self.cb_interact(i, "observe", "room")
            self.add_item(btn_obs)

            if comp is None:
                btn_follow = discord.ui.Button(label="🤝 Dắt theo", style=discord.ButtonStyle.success, row=2)
                btn_follow.callback = lambda i: self.cb_interact(i, "follow", "room")
                self.add_item(btn_follow)
                
                btn_reject = discord.ui.Button(label="👋 Bỏ qua", style=discord.ButtonStyle.secondary, row=2)
                btn_reject.callback = lambda i: self.cb_interact(i, "reject", "room")
                self.add_item(btn_reject)
            else:
                btn_swap = discord.ui.Button(label=f"🔄 Đổi lấy {m_name}", style=discord.ButtonStyle.success, row=2)
                btn_swap.callback = lambda i: self.cb_interact(i, "swap", "room")
                self.add_item(btn_swap)

            btn_accuse = discord.ui.Button(label=f"🗡️ Chỉ điểm {m_name}!", style=discord.ButtonStyle.danger, row=2)
            btn_accuse.callback = lambda i: self.cb_interact(i, "accuse", "room")
            self.add_item(btn_accuse)

        if comp:
            c_name = MAID_DATA[comp]['name']
            btn_c_talk = discord.ui.Button(label=f"💬 Hỏi {c_name} (Đồng hành)", style=discord.ButtonStyle.secondary, row=3)
            btn_c_talk.callback = lambda i: self.cb_interact(i, "talk", "companion")
            self.add_item(btn_c_talk)

            btn_c_accuse = discord.ui.Button(label=f"🗡️ Chỉ điểm {c_name}!", style=discord.ButtonStyle.danger, row=3)
            btn_c_accuse.callback = lambda i: self.cb_interact(i, "accuse", "companion")
            self.add_item(btn_c_accuse)

    def get_embed(self) -> discord.Embed:
        self._pending_assets = []  # reset mỗi lần dựng embed mới
        self._pending_room_embed = None  # reset embed phòng (embed 2) - chỉ set khi có Hầu Gái + ảnh phòng thật

        if self.game.state == "dead":
            em = discord.Embed(title="💀 GAME OVER", description=self.game.log, color=0x000000)
            self._use_asset(em, "set_image", URL_MAIDS["monster"])
            return em
            
        if self.game.state == "won":
            return discord.Embed(title="🏆 CHIẾN THẮNG", description=self.game.log, color=0x2ECC71)

        if self.game.state == "ended":
            em = discord.Embed(title="🌅 KẾT THÚC", description=self.game.log, color=0xD4AF37)
            thumb_maid = self.game.companion
            if thumb_maid:
                asset_key = f"{thumb_maid}_normal"
                if asset_key in URL_MAIDS:
                    self._use_asset(em, "set_thumbnail", URL_MAIDS[asset_key])
            return em

        if self.game.state == "trust_choice":
            em = discord.Embed(title="🚪 Sảnh Chính - Cổng Ra Vào", description=self.game.log, color=0xD4AF37)
            c_name = MAID_DATA[self.game.companion]['name']
            asset_key = f"{self.game.companion}_normal"
            if asset_key in URL_MAIDS:
                self._use_asset(em, "set_thumbnail", URL_MAIDS[asset_key])
            em.add_field(name="🤝 Đồng hành", value=f"**{c_name}**", inline=True)
            return em
            
        if self.game.state.startswith("prologue"):
            em = discord.Embed(title="Ký ức đêm kinh hoàng...", description=self.game.log, color=0x2C3E50)
            
            # Đổi ảnh quái vật ở cảnh số 8 (Sau khi nhìn qua khe cửa)
            if self.game.state == "prologue_8":
                self._use_asset(em, "set_image", URL_MAIDS["monster"])
                em.color = 0xFF0000
                
            # Hiển thị bảng mẹo hướng dẫn
            if self.game.state == "prologue_3":
                em.add_field(
                    name="📖 Mẹo Hệ Thống", 
                    value=(
                        "**[X]Menu ▸ Vật Phẩm ▸ Diêm**\n"
                        "Dùng Diêm để đốt Đèn Dầu và mang nó theo bạn.\n\n"
                        "⚠️ **Tinh Thần Của Bạn** sẽ bị suy giảm nhanh chóng trong khu vực không có ánh sáng.\n"
                        "⚠️ Nếu Tinh Thần của bạn hoàn toàn cạn kiệt, Trò Chơi Sẽ Kết Thúc. Màn hình của bạn sẽ bị nhiễu khi Tinh Thần của bạn thấp. Hãy quan sát cẩn thận."
                    ), 
                    inline=False
                )
            elif self.game.state == "prologue_6":
                em.add_field(
                    name="📖 Mẹo Trốn Tìm", 
                    value="**[Z]Mở/Đóng**\nNếu bạn bị truy đuổi, bạn có thể trốn việc truy bắt bằng cách đóng cửa và ở yên trong đó hoặc trốn trong tủ.", 
                    inline=False
                )

            if len(self.game.players) > 1:
                em.add_field(
                    name="🧑‍🤝‍🧑 Tổ Đội",
                    value=", ".join(self.game.players.values()),
                    inline=False
                )

            return em

        color = 0x8B0000 if self.game.state == "chasing" else 0x2C3E50
        room = self.game.mansion[self.game.current_room]
        
        embed = discord.Embed(title=f"📍 {room.name}", description=self.game.log, color=color)
        embed.set_footer(text=f"🎚️ Độ Khó: {DIFFICULTY_LABELS[self.game.difficulty]}")

        thumb_maid = room.maid_here or self.game.companion
        maid_asset_path = None
        if thumb_maid and self.game.state != "chasing":
            img_type = "creepy" if self.game.fear >= 70 else "normal"
            asset_key = f"{thumb_maid}_{img_type}"
            maid_asset_path = URL_MAIDS.get(asset_key)

        # BỐ CỤC MỚI (2 embed ảnh khi có Hầu Gái):
        # - Có Hầu Gái (đồng hành HOẶC vừa gặp trong phòng): embed CHÍNH (embed 1) hiện ảnh
        #   Hầu Gái to ở set_image; ảnh PHÒNG (nếu đã có file thật) được đẩy sang embed 2
        #   (self._pending_room_embed) - Discord xếp nhiều embed ảnh chồng dọc trong 1 message
        #   nên phòng vẫn hiện to, không bị thu nhỏ như thumbnail.
        # - Không có Hầu Gái nào: không cần embed 2, ảnh PHÒNG chiếm luôn ô ảnh chính (to nhất).
        # - Nếu ảnh phòng chưa tồn tại (file thật chưa có): giữ hành vi chữa cháy cũ - Hầu Gái
        #   (nếu có) chiếm ô ảnh chính; nếu không ai cả thì dùng URL_COVER.
        room_path = URL_ROOMS.get(room.name, URL_ROOMS.get("Sảnh Chính"))
        room_exists = bool(room_path and os.path.isfile(room_path))

        self._pending_room_embed = None

        if thumb_maid and maid_asset_path:
            self._use_asset(embed, "set_image", maid_asset_path)
            if room_exists:
                room_embed = discord.Embed(color=color)
                self._use_asset(room_embed, "set_image", room_path)
                self._pending_room_embed = room_embed
        elif room_exists:
            self._use_asset(embed, "set_image", room_path)
        elif thumb_maid:
            embed.set_image(url=URL_COVER)

        embed.add_field(name="💡 Ánh Sáng", value=f"{self.game.light}%", inline=True)
        embed.add_field(name="😰 Nỗi Sợ", value=f"{self.game.fear}/100", inline=True)
        embed.add_field(name="🔥 Diêm", value=str(self.game.inventory["matches"]), inline=True)

        # MỚI: hiện trạng thái Mảnh Chìa Khóa / Chìa Khóa Dị Giới và Bùa Cừu (nếu đang mang).
        if self.game.inventory.get("otherworld_key"):
            embed.add_field(name="🗝️ Chìa Khóa Dị Giới", value="✅ Đã ghép đủ", inline=True)
        else:
            embed.add_field(name="🗝️ Mảnh Chìa Khóa", value=f"{self.game.inventory['key_fragments']}/2", inline=True)
        if self.game.inventory.get("charm_durability", 0) > 0:
            embed.add_field(name="🐑 Bùa Cừu", value=f"{self.game.inventory['charm_durability']} độ bền", inline=True)
        if self.game.inventory.get("weapon"):
            w = WEAPON_DATA[self.game.inventory["weapon"]]
            embed.add_field(name=f"{w['emoji']} Vũ Khí", value=w["name"], inline=True)

        if self.game.companion:
            c_name = MAID_DATA[self.game.companion]['name']
            embed.add_field(name="🤝 Đồng hành", value=f"**{c_name}**", inline=True)
        elif self.game.stray_turns_left > 0 and self.game.stray_companion:
            # MỚI: đối chiếu CE169-172 "--<Tên>失踪中" - đồng hành tạm rời nhóm.
            s_name = MAID_DATA[self.game.stray_companion]['name']
            embed.add_field(name="🤝 Đồng hành", value=f"*{s_name} đang lạc mất... ({self.game.stray_turns_left} lượt)*", inline=True)
        else:
            embed.add_field(name="🤝 Đồng hành", value="*Không có ai*", inline=True)

        if self.game.state == "chasing":
            embed.add_field(name="🏃 Trốn chạy", value=f"{self.game.chase_dist}/3 Phòng để cắt đuôi", inline=False)

        if len(self.game.players) > 1:
            embed.add_field(
                name="🧑‍🤝‍🧑 Tổ Đội",
                value=", ".join(self.game.players.values()),
                inline=False
            )

        return embed

    def get_room_embed(self) -> discord.Embed | None:
        """Trả về embed ẢNH PHÒNG phụ (embed 2), CHỈ tồn tại khi get_embed() vừa dựng có
        Hầu Gái chiếm ô ảnh chính VÀ đã có ảnh phòng thật trong assets/rooms/.
        PHẢI gọi SAU get_embed(), giống get_tip_embeds()."""
        return self._pending_room_embed

    def get_tip_embeds(self) -> list[discord.Embed]:
        """MỚI: trả về danh sách embed ẢNH tutorial riêng (mỗi ảnh 1 embed, y hệt phong
        cách 3 ảnh mẫu 'Mẹo' - nền game mờ + panel chữ đỏ - mà bạn cung cấp), gắn thêm
        VÀO SAU embed chính chứ không thay thế. Discord cho phép 1 message có nhiều embed
        (tối đa 10) nên có thể hiện liền một lúc nhiều ảnh 'Mẹo' như một slideshow nhỏ.

        QUAN TRỌNG VỀ THỨ TỰ GỌI: hàm này PHẢI được gọi SAU get_embed() (không tự reset
        _pending_assets, chỉ nối thêm), rồi mới gọi get_files() để lấy đủ file đính kèm.
        Nếu ảnh chưa tồn tại trên đĩa (xem URL_TIPS trong data/maid_assets.py), get_files()
        sẽ tự bỏ qua nhờ os.path.isfile() nên không văng lỗi, chỉ đơn giản ảnh không hiện."""
        keys: list[str] = []
        if self.game.state == "prologue_3":
            # Đúng lúc thoại nhắc "Tôi có thể đốt nó nếu tôi có diêm" - hiện đủ cả 3 ảnh
            # mẹo gốc: cách đốt đèn, cảnh báo bóng tối, cảnh báo hết Tinh Thần.
            keys = ["matches", "darkness", "spirit_drain"]
        elif self.game.state == "prologue_6":
            # Đúng lúc nhân vật trốn vào tủ - ảnh mẹo gốc [Z]Mở/Đóng cửa để trốn truy đuổi.
            keys = ["hiding"]
        else:
            # MỚI: 2 mốc dùng chung state "playing" nên không dựa vào self.game.state,
            # phải soát nội dung self.log để bắt đúng thời điểm.
            if EXIT_LOCKED_LINE in self.game.log:
                keys.append("lock")
            if self.game.companion and not self._companion_tip_shown:
                keys += ["companion_info", "companion_warn"]
                self._companion_tip_shown = True

        embeds = []
        for key in keys:
            path = URL_TIPS.get(key)
            if not path:
                continue
            tip_embed = discord.Embed(color=0x8B0000)
            self._use_asset(tip_embed, "set_image", path)
            embeds.append(tip_embed)
        return embeds

    async def update_ui(self, interaction: discord.Interaction):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)

        # QUAN TRỌNG: defer() NGAY LẬP TỨC trước khi làm bất kỳ việc gì tốn thời gian.
        # edit_message() trực tiếp phải hoàn tất (kể cả upload file đính kèm) trong đúng
        # 3 giây kể từ lúc nhận interaction, nếu không Discord sẽ huỷ token và trả về lỗi
        # "404 Unknown interaction" (đã từng xảy ra khi update_ui() đính kèm nhiều ảnh cục
        # bộ cùng lúc - ảnh chính + ảnh phòng + ảnh mẹo - và upload không kịp trong 3s).
        # defer() là 1 lệnh gần như tức thời, luôn kịp trong 3s; sau khi đã defer, thời hạn
        # chỉnh sửa message kéo dài ra ~15 phút (dùng edit_original_response thay vì
        # response.edit_message), đủ thời gian để build embed + upload file thoải mái.
        await interaction.response.defer()

        self.build_buttons()
        embed = self.get_embed()  # PHẢI gọi trước get_files() để _pending_assets được cập nhật đúng
        room_embed = self.get_room_embed()  # embed 2: ảnh phòng phụ, chỉ có khi có Hầu Gái + ảnh phòng thật
        tip_embeds = self.get_tip_embeds()  # ảnh "Mẹo" phụ (nếu đúng bước mở màn) - gọi SAU get_embed()
        embeds = [embed] + ([room_embed] if room_embed else []) + tip_embeds

        try:
            await interaction.edit_original_response(embeds=embeds, view=self, attachments=self.get_files())
        except discord.NotFound:
            # Trường hợp cực hiếm: token interaction hết hạn ngay cả sau defer() (VD mất
            # mạng kéo dài, bot bị treo...). Bỏ qua thay vì văng traceback - ván chơi vẫn
            # còn nguyên trong self.cog.active_games, người chơi bấm nút lần nữa là được.
            return

        if self.game.state in ["dead", "won", "ended"]:
            del self.cog.active_games[interaction.channel_id]

    async def cb_prologue(self, interaction: discord.Interaction):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.advance_prologue()
        await self.update_ui(interaction)

    async def cb_move(self, interaction: discord.Interaction, direction: str):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.move(direction, actor_name=interaction.user.display_name)
        await self.update_ui(interaction)

    async def cb_hide(self, interaction: discord.Interaction):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.hide(actor_name=interaction.user.display_name)
        await self.update_ui(interaction)

    async def cb_search(self, interaction: discord.Interaction):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.search(actor_name=interaction.user.display_name)
        await self.update_ui(interaction)

    async def cb_light(self, interaction: discord.Interaction):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.use_candle(actor_name=interaction.user.display_name)
        await self.update_ui(interaction)

    async def cb_burn_vines(self, interaction: discord.Interaction):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.burn_vines(actor_name=interaction.user.display_name)
        await self.update_ui(interaction)

    async def cb_break_vines(self, interaction: discord.Interaction):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.break_vines(actor_name=interaction.user.display_name)
        await self.update_ui(interaction)

    async def cb_break_lock(self, interaction: discord.Interaction):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.break_lock(actor_name=interaction.user.display_name)
        await self.update_ui(interaction)

    async def cb_give_charm(self, interaction: discord.Interaction):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.give_charm(actor_name=interaction.user.display_name)
        await self.update_ui(interaction)

    async def cb_interact(self, interaction: discord.Interaction, action: str, target: str):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.interact(action, target, actor_name=interaction.user.display_name)
        await self.update_ui(interaction)

    async def cb_inventory(self, interaction: discord.Interaction):
        """MỚI: Xem Túi Đồ. Khác với các cb_* khác, hàm này KHÔNG gọi self.game.<hành_động>
        và KHÔNG gọi update_ui() - chỉ đọc self.game.inventory rồi trả lời ephemeral
        (chỉ người bấm thấy), vì vậy không tốn lượt và không ảnh hưởng nhịp chơi của
        những người khác trong đội (đặc biệt hữu ích lúc đang bị truy đuổi)."""
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)

        inv = self.game.inventory
        embed = discord.Embed(title="🎒 Túi Đồ", color=0x8B7355)
        embed.add_field(name="🕯️ Nến / Đèn Dầu", value=str(inv.get("candles", 0)), inline=True)
        embed.add_field(name="🔥 Diêm", value=str(inv.get("matches", 0)), inline=True)

        if inv.get("otherworld_key"):
            embed.add_field(name="🗝️ Chìa Khóa Dị Giới", value="✅ Đã ghép đủ", inline=True)
        else:
            embed.add_field(name="🗝️ Mảnh Chìa Khóa", value=f"{inv.get('key_fragments', 0)}/2", inline=True)

        if inv.get("charm_durability", 0) > 0:
            embed.add_field(name="🐑 Bùa Cừu", value=f"{inv['charm_durability']} độ bền", inline=True)

        if inv.get("weapon"):
            w = WEAPON_DATA[inv["weapon"]]
            embed.add_field(name=f"{w['emoji']} Vũ Khí", value=w["name"], inline=True)

        embed.add_field(
            name="📓 Nhật Ký Cũ",
            value="✅ Đã tìm thấy (manh mối ẩn)" if inv.get("diary") else "❌ Chưa tìm thấy",
            inline=True,
        )
        embed.set_footer(text="Chỉ mình bạn nhìn thấy tin nhắn này.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def cb_trust(self, interaction: discord.Interaction, trust: bool):
        if not self.game.is_member(interaction.user.id):
            return await interaction.response.send_message("❌ Bạn không nằm trong tổ đội đang chơi ván này!", ephemeral=True)
        self.game.choose_trust(trust, actor_name=interaction.user.display_name)
        await self.update_ui(interaction)

class DifficultyView(discord.ui.View):
    """MỚI: đối chiếu CE286 "難易度選択" gốc - màn chọn Độ Khó (Bình Thường/Khó/Cực Khó)
    trước khi ván chơi thực sự bắt đầu. TRƯỚC ĐÂY bot không có lựa chọn Độ Khó nào, luôn
    cố định 1 mức - xem DIFFICULTY_FEAR_MULT trong data/maid_assets.py."""
    def __init__(self, cog, party_info: list[dict], content: str | None):
        super().__init__(timeout=120)
        self.cog = cog
        self.party_info = party_info
        self.content = content
        self.host_id = party_info[0]["id"]
        self.message: discord.Message | None = None
        for key, label in DIFFICULTY_LABELS.items():
            btn = discord.ui.Button(label=f"🎚️ {label}", style=discord.ButtonStyle.primary)
            btn.callback = lambda i, k=key: self.cb_choose(i, k)
            self.add_item(btn)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        # Dọn sentinel "choosing_difficulty" nếu host không chọn kịp trong 120s, tránh kẹt
        # kênh mãi mãi không ai gõ !maid lại được.
        if self.message and self.cog.active_games.get(self.message.channel.id) == "choosing_difficulty":
            del self.cog.active_games[self.message.channel.id]

    async def cb_choose(self, interaction: discord.Interaction, difficulty: str):
        if interaction.user.id != self.host_id:
            return await interaction.response.send_message("❌ Chỉ người mở ván mới được chọn Độ Khó!", ephemeral=True)

        # defer() trước - xem giải thích chi tiết ở MaidView.update_ui(). Ván mới bắt đầu
        # thường đính kèm NHIỀU ảnh nhất (ảnh chính + ảnh phòng + tối đa 3 ảnh mẹo mở màn),
        # nên đây là chỗ dễ vượt quá 3s nhất nếu không defer trước.
        await interaction.response.defer()

        game = MaidGame(self.party_info, difficulty=difficulty)
        self.cog.active_games[interaction.channel_id] = game
        view = MaidView(game, self.cog)

        embed = view.get_embed()
        room_embed = view.get_room_embed()
        tip_embeds = view.get_tip_embeds()
        embeds = [embed] + ([room_embed] if room_embed else []) + tip_embeds

        try:
            await interaction.edit_original_response(
                content=self.content, embeds=embeds, view=view, attachments=view.get_files()
            )
        except discord.NotFound:
            del self.cog.active_games[interaction.channel_id]
            return


class MaidCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.active_games = {}

    @commands.hybrid_command(name="maid", description="Bắt đầu đêm kinh hoàng: Tìm ra hầu gái giả mạo (chơi nhóm được)")
    @app_commands.describe(teammates="Tag (@mention) KHÔNG GIỚI HẠN đồng đội muốn chơi cùng (vd: @A @B)")
    async def play_maid(self, ctx: commands.Context, *, teammates: str = ""):
        if ctx.channel.id in self.active_games:
            return await ctx.send("❌ Đang có một trò chơi diễn ra ở kênh này!", ephemeral=True)

        # Gom tổ đội y hệt cách /dungeon làm ở cogs/dungeon.py: tự thân người gọi lệnh + toàn
        # bộ mention hợp lệ (không lấy trùng, không lấy bot).
        party_members = [ctx.author]
        if ctx.interaction is not None:
            mentions = re.findall(r'<@!?(\d+)>', teammates)
            for uid in mentions:
                member = ctx.guild.get_member(int(uid)) if ctx.guild else self.bot.get_user(int(uid))
                if member and member not in party_members and not member.bot:
                    party_members.append(member)
        else:
            for member in ctx.message.mentions:
                if member not in party_members and not member.bot:
                    party_members.append(member)

        party_info = [{"id": m.id, "name": m.display_name} for m in party_members]

        # MỚI: đặt chỗ giữ kênh NGAY LẬP TỨC bằng sentinel "choosing_difficulty" để chặn
        # 1 người khác gõ !maid lần 2 trong lúc host còn đang chọn Độ Khó (tránh race
        # condition tạo 2 ván cùng lúc trong 1 kênh).
        self.active_games[ctx.channel.id] = "choosing_difficulty"

        content = None
        if len(party_info) > 1:
            party_names = ", ".join(p["name"] for p in party_info)
            content = f"👥 **Tổ đội ({len(party_info)} người):** {party_names} — cùng nhau sống sót qua đêm nay!"

        diff_view = DifficultyView(self, party_info, content)
        msg = await ctx.send(
            content=content,
            embed=discord.Embed(
                title="🎚️ Chọn Độ Khó",
                description=(
                    "Độ Khó càng cao, Nỗi Sợ và cảm giác Tội Lỗi (khi Từ Chối/Đổi đồng hành) "
                    "càng tăng nhanh hơn.\n\nChỉ **người mở ván** mới bấm được nút bên dưới."
                ),
                color=0x2C3E50,
            ),
            view=diff_view,
        )
        diff_view.message = msg

    @commands.command(name="endmaid", help="[Admin] Buộc kết thúc ván Maid in the Dark tại kênh này")
    @commands.has_permissions(administrator=True)
    async def end_maid_game(self, ctx: commands.Context):
        """Lệnh dành cho Admin để xóa ván game đang bị kẹt."""
        if ctx.channel.id in self.active_games:
            del self.active_games[ctx.channel.id]
            await ctx.send("✅ **Admin đã can thiệp:** Ván game tại kênh này đã bị hủy. Bất kỳ ai cũng có thể gõ `!maid` để tạo ván mới ngay bây giờ.")
        else:
            await ctx.send("❌ Không có ván game Maid in the Dark nào đang chạy ở kênh này để hủy.", ephemeral=True)
            
    @end_maid_game.error
    async def end_maid_error(self, ctx: commands.Context, error):
        """Bắt lỗi nếu người dùng không phải Admin."""
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("⛔ Bạn không có quyền Administrator để sử dụng lệnh này!", ephemeral=True)

async def setup(bot):
    await bot.add_cog(MaidCog(bot))