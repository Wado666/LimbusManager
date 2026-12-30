# LimbusManager & LimbusBot — Quản lý dữ liệu và Bot Discord Limbus Company

Hệ thống gồm **LimbusManager** (ứng dụng desktop Windows quản trị & tra cứu Wiki) và **LimbusBot** (bot Discord chạy chiến đấu, Dungeon, Gacha, Kinh tế, Lobotomy Corp...). Từ lúc nhập chỉ số, gắn hoạt ảnh, cấu hình cơ chế NPC/Boss đến đồng bộ và vận hành bot trên Discord đều làm trong một quy trình thống nhất.

Người chơi tương tác qua **Discord** (`/` slash & `!` prefix). Người dùng app **LimbusManager** gồm **Admin / Moderator** (quản trị dữ liệu, đồng bộ, vận hành) và **User** (tra cứu Wikipedia).

## Ảnh giao diện

| Đăng nhập | Tổng quan Wiki |
| :---: | :---: |
| ![Đăng nhập](docs/anh/dang-nhap.png) | ![Tổng quan Wiki](docs/anh/tong-quan.png) |

| Danh tính & E.G.O | Nhập liệu Data Studio |
| :---: | :---: |
| ![Danh tính & E.G.O](docs/anh/danh-tinh.png) | ![Nhập liệu Data Studio](docs/anh/data-studio.png) |

| Đồng bộ & Chạy Bot |
| :---: |
| ![Đồng bộ & Chạy Bot](docs/anh/dong-bo.png) |

## Hệ thống làm được gì

### 1. LimbusManager (Ứng dụng Windows)

#### Wikipedia & Tra cứu (User)
- **Tổng quan & Tìm kiếm:** tra cứu nhanh Identities, E.G.O, trang bị, shop, nhiệm vụ, dungeon gifts và bài viết Wiki.
- **Danh tính & E.G.O:** hiển thị giao diện kiểu Wiki (WebView2, infobox chỉ số, kháng tính, bộ kỹ năng, gallery ảnh/GIF).
- **Chức năng & Mode Bot:** tổng hợp các chế độ chơi, cơ chế chiến đấu và trạng thái Gacha Banner (`Đang mở`, `Luôn mở`, `Chưa mở`, `Đã hết hạn`, `Tạm khóa`).
- **Tra cứu lệnh Bot:** danh sách đầy đủ lệnh `/` và `!` quét tự động từ mã nguồn bot.

#### Nhập liệu Data Studio (Admin / Mod)
- Quản lý trực tiếp 9 nhóm dữ liệu: **Identities & Hoạt ảnh**, **E.G.O & Ăn Mòn**, **Trang bị & Vũ khí**, **Gacha Banners**, **Dungeon Gifts**, **Nhiệm vụ Hội**, **Quán & Vật phẩm**, **Bài viết Wiki**, **Save State người chơi**.
- **Hoạt ảnh & Sprites:** hỗ trợ Idle, Attack, Focus, Evade, Block/Counter, Clash và JSON ảnh riêng cho từng skill (`skill_images`), kèm khung xem trước.
- **Logic & Tự sinh Python:** cấu hình Damage Type, Coin Type, Status Kit, Follow-Up Consumer.
- **NPC / Boss / `???`:** tích hợp ngay trong tab `Identities` (sub-tab `4. 👑 NPC / Boss / ???`):
  - Ẩn toàn bộ chỉ số hiển thị thành `???` (HP, ATK, DEF, Speed, Kháng, Skill, Clash, Evade, Block, E.G.O).
  - Tùy chọn **Bất tử** (HP không xuống dưới `1`).
  - Tùy chọn cố định **Clash Base Power**, **Coin Power**, **Evade/Block Base Power** và **Sát thương cố định**.
  - Kết hợp ô **Boss / Giới hạn `/equip`** để chỉ Owner/Admin (hoặc người được `/grant_beta`) mới trang bị được.
- **Siêu Đồng Bộ:** bật sẵn để mỗi lần bấm `Lưu & Đồng bộ Bot` sẽ tự lưu DB, biên dịch kiểm tra logic bằng Python và xuất ra `LimbusBot/data/synced/*.json`.

#### Python Logic, Đồng bộ & Bảo trì
- **Python Logic Studio:** duyệt, sửa file `.py`, kiểm tra cú pháp và nhập gói vá nhanh qua **`Nhập Gói Patch (.zip)`**.
- **Đồng bộ & Chạy Bot:** `Import Bot → DB`, `Sync DB → Bot`, chạy `Compiler`, Start/Stop/Restart bot cục bộ.
- **Cloud & Phát hành:** Export `wiki_bundle.json`, Push GitHub, Push Wiki lên Supabase, Deploy & Restart `bot-hosting.net`, đăng Release `.exe` và tự kiểm tra cập nhật trên app.
- **Sao lưu & Phân quyền:** Backup/Restore nén `.zip`, quản lý tài khoản theo vai trò (RBAC), cấu hình Google/Gmail OTP và xem nhật ký Audit.

### 2. LimbusBot (Bot Discord)
- **Chiến đấu & Clash Engine v2:** tung xu Clash, kháng sát thương Slash/Pierce/Blunt, Power/Coin bonus, Guard/Evade/Clashable Counter, E.G.O / Corrosion / Manifest và hệ thống Action Slots (`!slots`).
- **Dungeon & Multi-party:** Dungeon solo/tổ đội nhiều tầng, E.G.O Gifts, bản đồ nối dây, sự kiện trạng thái (Shin, Hardblood, Poise, Deathrite, `Tianjiu Star's Blade` / gió lốc của Mao Faust...).
- **Cơ chế NPC đặc biệt (`core/npc_profile.py`):** đọc `extra.npc_profile` từ `data/synced/identities.json` để ẩn `???`, giữ HP bất tử và áp đè chỉ số Clash/Defense/Sát thương cố định.
- **Nội dung mở rộng:** Gacha Banner, Kinh tế / Shop / Tavern / Cooking, Guild Hall & Quests, Lobotomy Corp, Shadow Duel, Sword/Magic Path, Music/Voice, Backup tự động và Moderation (`cogs/moderation.py`).

## Phân quyền trong LimbusManager

| Việc | User | Moderator (theo quyền được cấp) | Admin |
| --- | :---: | :---: | :---: |
| Xem Wikipedia, tra cứu lệnh & mode bot | Có | Có | Có |
| Nhập/sửa dữ liệu & Wiki | Không | Tùy quyền | Có |
| Sửa Save State người chơi | Không | Tùy quyền | Có |
| Đồng bộ & chạy Bot | Không | Tùy quyền | Có |
| Quản lý Backup / Restore | Không | Tùy quyền | Có |
| Quản lý tài khoản & phân quyền | Không | Không | Có |

> Khi khởi động, chỉ tài khoản **User** (chỉ đọc) mới tự kéo `wiki_bundle.json` từ xa, tránh ghi đè dữ liệu mà **Admin/Editor** đang chỉnh sửa.

## Công nghệ

| Phần | Dùng gì |
| --- | --- |
| Ứng dụng Desktop | C#, `.NET 10`, Windows Forms (`net10.0-windows`) |
| Giao diện Wiki | `Microsoft.Web.WebView2` (render HTML/CSS) |
| Truy cập dữ liệu | Entity Framework Core 10 (SQLite / SQL Server) |
| Đóng gói cài đặt | Inno Setup 6 (`LimbusManager_Setup.exe`) |
| Bot Discord | Python 3, `discord.py >= 2.3.0` |
| Xử lý ảnh / âm thanh / hệ thống | `Pillow`, `numpy`, `psutil`, `mutagen`, `PyNaCl`, `davey`, `python-dotenv` |
| Cloud / Đồng bộ | GitHub (repo & Releases), Supabase (tùy chọn), `bot-hosting.net` |

## Cách hoạt động

```text
LimbusManager (GUI + BLL + DAL)
   │  Lưu DB (EF Core) -> BotLogicCompiler -> BotSyncService
   ▼
LimbusBot/data/synced/*.json + wiki_bundle.json
   │  Push GitHub -> Deploy / Restart bot
   ▼
LimbusBot/core/synced_compiler.py
   │  Nạp đè in-place vào IDENTITY_DB, EGO_DB, STATUS_KIT, RESTRICTED_IDENTITY_KEYS, NPC_PROFILES...
   ▼
Discord Bot (55 cogs · 107 core · 54 data)
```

Quy trình hằng ngày cho người nhập liệu:
1. Sửa trên **Nhập liệu Data Studio** → bấm **`Lưu & Đồng bộ Bot`**.
2. Sang **Đồng bộ & Chạy Bot** → **`Export Wiki & Push GitHub`** → **`Deploy & Restart bot-hosting`**.

> **Lưu ý:** chỉ bấm **`Import Bot → DB`** khi mới cài app (DB trống) hoặc vừa sửa tay trực tiếp các file `.py` trong `LimbusBot/data/`. Không bấm nút này sau khi vừa nhập liệu trên app vì nó sẽ đọc file `.py` gốc ghi đè ngược vào DB.

> **Hợp nhất Bot Sạch** chỉ dùng một lần khi dựng mới thư mục `LimbusBot/` từ 2 thư mục nguồn cũ (tự bỏ qua `.env`, `venv`, `__pycache__`, `.git`).

## Các bảng dữ liệu (EF Core `LimbusDbContext`)

| Bảng (`DbSet`) | Lưu gì |
| --- | --- |
| `UserAccounts` | Tài khoản đăng nhập app và cờ phân quyền RBAC |
| `Sinners` | Danh sách Sinner |
| `BotIdentities` | Danh tính, chỉ số, skill, sprite URL và `ExtraJson` (gồm `npc_profile`, `skill_images`, `status_kit`) |
| `EgoSkills` | E.G.O, thông số Corrosion/Manifest và ảnh |
| `EquipmentItems` | Vũ khí, giáp, phụ kiện, khiên |
| `Shops`, `ShopItems` | Quán và danh sách món ăn/đồ uống |
| `GachaBanners` | Banner Gacha, lịch mở/khóa và pool rate-up |
| `GuildQuests` | Nhiệm vụ Hội |
| `DungeonGifts` | E.G.O Gifts trong Dungeon và rule logic |
| `BotCommands` | Danh mục lệnh `/` và `!` của bot |
| `WikiArticles` | Bài viết hướng dẫn / Wiki tùy chỉnh |
| `PlayerSaveProfiles` | Bản ghi Save State người chơi |
| `SyncHistoryLogs` | Lịch sử đồng bộ DB ↔ Bot |
| `BackupSnapshots` | Danh sách bản sao lưu `.zip` |
| `AuditLogs` | Nhật ký thao tác quản trị |

## Cài đặt và chạy

### 1. Chạy LimbusBot (Python)
Cần Python 3 (khuyến nghị 3.12+) và file `.env` chứa `DISCORD_TOKEN`.

```powershell
cd LimbusBot
pip install -r requirements.txt
python main.py
```

### 2. Build & chạy LimbusManager (.NET 10, Windows)
Cần `.NET 10 SDK` (chạy trên Windows do dùng WinForms & WebView2).

```powershell
dotnet build LimbusManager/LimbusManager.GUI/LimbusManager.GUI.csproj -c Release
```

### 3. Đóng gói bộ cài (`LimbusManager_Setup.exe`)
Cần Inno Setup 6 (`ISCC.exe`):

```powershell
dotnet publish LimbusManager/LimbusManager.GUI/LimbusManager.GUI.csproj -c Release -r win-x64 --self-contained true -o publish/LimbusManager
iscc LimbusManager/installer/LimbusManager.iss
```

File cài đặt xuất ra tại: `publish/LimbusManager_Setup.exe`.

## Kiểm thử

### Kiểm thử .NET (`LimbusManager.Tests`)
```powershell
dotnet test LimbusManager/LimbusManager.Tests/LimbusManager.Tests.csproj
```
Gồm các bài test cho Auth/RBAC, DAL schema, Importer, Logic Compiler, Sync/Backup, Cloud/Update và tích hợp Python runtime.

### Kiểm thử nhanh Python (`LimbusBot`)
```powershell
python -m py_compile LimbusBot/core/npc_profile.py LimbusBot/core/synced_compiler.py LimbusBot/core/mao_faust_state.py
python LimbusBot/smoke_test.py
```

## Cấu trúc thư mục

```text
Limbus_app/
├── LimbusManager/
│   ├── LimbusManager.DAL/        # DbContext (16 bảng), Entities, migration/factory
│   ├── LimbusManager.BLL/        # Services: Auth, Catalog, Importer, Compiler, Sync, Backup, Cloud, Update
│   ├── LimbusManager.Executor/   # Quản lý tiến trình bot, dựng workspace, python runner
│   ├── LimbusManager.GUI/        # WinForms UI, WebView2 Wiki, Data Studio, Python Studio
│   ├── LimbusManager.Tests/      # Unit & integration tests (.NET)
│   └── installer/                # LimbusManager.iss (Inno Setup)
├── LimbusBot/
│   ├── main.py                   # Điểm khởi chạy bot
│   ├── config.py                 # Cấu hình bot & quyền Owner (CREATOR_ID)
│   ├── cogs/                     # 55 file lệnh Discord
│   ├── core/                     # 107 module engine (clash, dungeon, synced_compiler, npc_profile...)
│   ├── data/                     # 54 module dữ liệu gốc + data/synced/*.json
│   ├── assets/                   # Nhạc nền, font, ảnh tài nguyên
│   └── requirements.txt
├── publish/                      # Đầu ra build & LimbusManager_Setup.exe
├── wiki_bundle.json              # Dữ liệu Wiki đồng bộ cho máy User
└── README.md
```

## Giới hạn hiện tại

- **Ảnh trên Discord phải là URL `http://` hoặc `https://`:** nếu lưu đường dẫn file cục bộ (`C:\...`) hoặc link Tenor dạng `/m/`, Discord có thể không hiển thị ảnh hoặc từ chối embed.
- **Form E.G.O chưa có ô sửa `manifest_skill`:** chỉ sửa được thông số E.G.O chính; `extra.manifest_skill` vẫn cần sửa trong dữ liệu nguồn nếu muốn đổi.
- **Upload Release `.exe` lớn (~426 MB) qua app có thể bị `HTTP 408`:** khi mạng chậm, nên upload trực tiếp trên trình duyệt tại GitHub Releases.
- **App desktop chỉ chạy trên Windows** (WinForms + WebView2).
- **Chỉnh sửa trên app chưa tự push GitHub / restart bot:** cần chạy bước Push & Deploy để thay đổi áp dụng lên Discord.

## Bản quyền & Điều khoản

- **Mục đích dự án:** Đây là dự án cá nhân **phi lợi nhuận** và **mã nguồn mở**, xây dựng phục vụ cộng đồng người chơi và mục đích học tập, **không** thu phí hay phục vụ hoạt động thương mại.
- **Bản quyền nội dung gốc:** Dự án này **không** trực thuộc hay được bảo trợ bởi Project Moon. Mọi nhân vật, hình ảnh/GIF, âm thanh, cốt truyện, tên gọi và tài sản trí tuệ liên quan đến *Limbus Company* (cùng *Library of Ruina* / *Lobotomy Corporation*) đều thuộc bản quyền của **Project Moon**. Nếu có yêu cầu gỡ bỏ nội dung vì lý do bản quyền, chủ sở hữu có thể liên hệ qua GitHub để được xử lý ngay.
- **Điều khoản & Chính sách:**
  - [Điều khoản dịch vụ (Terms of Service)](https://sites.google.com/view/terms-of-service-faust-system/trang-ch%E1%BB%A7)
  - [Chính sách bảo mật (Privacy Policy)](https://sites.google.com/view/privacy-policy-faust-system/trang-ch%E1%BB%A7)
  - [PRIVACY.md](PRIVACY.md) (bản lưu trong kho mã nguồn)
