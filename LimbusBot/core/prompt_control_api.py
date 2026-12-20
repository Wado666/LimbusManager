"""core/prompt_control_api.py

BỘ API RIÊNG cho tính năng điều khiển nhân vật bằng prompt (`/lenh`, `!lenh` ở
cogs/prompt_control.py, dịch câu chữ qua core/prompt_control_ai.py).

Vì sao tách khỏi core/npc_ai.py:
  - Key, model, "sổ" hết-quota (circuit breaker) hoàn toàn RIÊNG. NPC chat nhiều tới đâu cũng
    không làm `/lenh` hết quota, và ngược lại.
  - Điều khiển nhân vật cần NHANH + ổn định: prompt ngắn, temperature thấp, timeout ngắn.
    Khác NPC (lời thoại dài, nhiều context, cần ngân sách token động).

Cấu hình trong config.py (tất cả đều TUỲ CHỌN, thiếu thì bỏ qua, không crash):

    # Groq (chính) — có thể khai báo nhiều key, hết quota key #1 thì tự sang key #2...
    PROMPT_CONTROL_AI_API_KEY  = "gsk_xxx_chinh"
    PROMPT_CONTROL_AI_API_KEYS = ["gsk_xxx_phu_1", "gsk_xxx_phu_2"]
    PROMPT_CONTROL_AI_MODEL    = "llama-3.3-70b-versatile"   # dùng chung cho mọi key Groq

    # Gemini (phao cuối khi mọi key Groq đều hết quota) — cần CẢ HAI biến
    PROMPT_CONTROL_AI_FALLBACK_API_KEY = "AIza..."
    PROMPT_CONTROL_AI_FALLBACK_MODEL   = "gemini-2.5-flash"

    # (tuỳ chọn) True = nếu KHÔNG khai báo key riêng nào thì mượn key của NPC. Mặc định False.
    PROMPT_CONTROL_AI_SHARE_NPC_KEYS = False

API công khai (đồng bộ/blocking — gọi qua loop.run_in_executor như cog đang làm):

    request_json(system_prompt, user_message, *, max_tokens=None) -> dict | None
    is_configured() -> bool
    status() -> dict          # để debug: key nào đang bị breaker, còn bao lâu

Luôn trả None (không raise) khi chưa cấu hình / lỗi mạng / hết quota mọi ứng viên / JSON
hỏng -> cog tự hiện thông báo "AI không khả dụng, dùng lệnh thường".
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta

import config

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_API_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    "?key={api_key}"
)
# Cloudflare chặn User-Agent mặc định "Python-urllib" (lỗi 1010) -> giả trình duyệt như npc_ai.
_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

REQUEST_TIMEOUT_SECONDS = 15      # ngắn hơn NPC (30s): người chơi đang chờ nhân vật hành động.
DEFAULT_MAX_TOKENS = 400          # 4 bước JSON nhỏ là đủ.
TEMPERATURE = 0.2                 # dịch lệnh cần ổn định, không cần sáng tạo.
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"

_DEFAULT_BACKOFF_SECONDS = 60.0
_GEMINI_TRANSIENT_CODES = frozenset({500, 502, 503, 504})
_GEMINI_TRANSIENT_RETRY_DELAY = 1.0
_GEMINI_TRANSIENT_BACKOFF = 12.0
_JSON_VALIDATE_RETRY_LIMIT = 1

# candidate_id ("pc-groq#1", "pc-gemini") -> epoch tới lúc hết bị tạm ngưng. Không persist.
_breaker_until: dict[str, float] = {}


def _log(msg: str) -> None:
    print(f"[prompt_control_api] {msg}")


# ---------------------------------------------------------------------------
# Circuit breaker theo từng ứng viên
# ---------------------------------------------------------------------------
def _breaker_open(cid: str) -> bool:
    return time.time() < _breaker_until.get(cid, 0.0)


def _open_breaker(cid: str, wait: float, reason: str) -> None:
    wait = max(1.0, wait)
    until = time.time() + wait
    if until > _breaker_until.get(cid, 0.0):
        _breaker_until[cid] = until
        _log(f"'{cid}' {reason} — tạm ngưng ~{wait:.0f}s (tự thử lại, không cần restart).")


def _parse_duration(value: str | None) -> float | None:
    """'7.66s' / '2m59.5s' / '1h30m2s' -> giây (header rate-limit của Groq)."""
    if not value:
        return None
    m = re.fullmatch(r"(?:(?P<h>\d+)h)?(?:(?P<m>\d+)m)?(?:(?P<s>\d+(?:\.\d+)?)s)?", value.strip())
    if not m or not any(m.groups()):
        return None
    return float(m["h"] or 0) * 3600 + float(m["m"] or 0) * 60 + float(m["s"] or 0)


def _seconds_until_pt_midnight() -> float:
    """Gemini free-tier reset quota ngày lúc 00:00 giờ Thái Bình Dương."""
    try:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo("America/Los_Angeles"))
    except Exception:
        now = datetime.utcnow() - timedelta(hours=7)
    nxt = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(1.0, (nxt - now).total_seconds())


def _open_breaker_from_groq_headers(cid: str, headers) -> None:
    """Groq gửi header quota trên MỌI response thành công: thấy remaining=0 thì khoá sớm,
    lượt sau nhảy thẳng qua ứng viên khác thay vì ăn thêm 1 lần 429."""
    for rem_key, reset_key, label in (
        ("x-ratelimit-remaining-requests", "x-ratelimit-reset-requests", "hết quota request"),
        ("x-ratelimit-remaining-tokens", "x-ratelimit-reset-tokens", "hết quota token"),
    ):
        raw = headers.get(rem_key)
        if raw is None:
            continue
        try:
            if int(float(raw)) > 0:
                continue
        except ValueError:
            continue
        _open_breaker(cid, _parse_duration(headers.get(reset_key)) or _DEFAULT_BACKOFF_SECONDS, label)


# ---------------------------------------------------------------------------
# Đọc cấu hình
# ---------------------------------------------------------------------------
def _groq_model() -> str:
    return (
        getattr(config, "PROMPT_CONTROL_AI_MODEL", None)
        or (getattr(config, "NPC_AI_MODEL", None) if getattr(config, "PROMPT_CONTROL_AI_SHARE_NPC_KEYS", False) else None)
        or DEFAULT_GROQ_MODEL
    )


def _groq_candidates() -> list[tuple[str, str]]:
    keys: list[str] = []
    if getattr(config, "PROMPT_CONTROL_AI_API_KEY", None):
        keys.append(config.PROMPT_CONTROL_AI_API_KEY)
    keys += [k for k in (getattr(config, "PROMPT_CONTROL_AI_API_KEYS", None) or []) if k]
    if not keys and getattr(config, "PROMPT_CONTROL_AI_SHARE_NPC_KEYS", False):
        if getattr(config, "NPC_AI_API_KEY", None):
            keys.append(config.NPC_AI_API_KEY)
        keys += [k for k in (getattr(config, "NPC_AI_API_KEYS", None) or []) if k]
    return [(f"pc-groq#{i + 1}", k) for i, k in enumerate(keys)]


def _gemini_candidate() -> tuple[str, str, str] | None:
    key = getattr(config, "PROMPT_CONTROL_AI_FALLBACK_API_KEY", None)
    model = getattr(config, "PROMPT_CONTROL_AI_FALLBACK_MODEL", None)
    if not key or not model:
        return None
    return ("pc-gemini", key, model)


def is_configured() -> bool:
    return bool(_groq_candidates()) or _gemini_candidate() is not None


def status() -> dict:
    """Ảnh chụp trạng thái để debug (không lộ key)."""
    now = time.time()
    ids = [cid for cid, _ in _groq_candidates()]
    if _gemini_candidate():
        ids.append("pc-gemini")
    return {
        "configured": ids,
        "cooling_down": {c: round(t - now, 1) for c, t in _breaker_until.items() if t > now},
    }


# ---------------------------------------------------------------------------
# Gọi từng provider — trả raw_text hoặc None (mọi lỗi đã tự log)
# ---------------------------------------------------------------------------
def _call_groq(cid: str, api_key: str, model: str, system_prompt: str,
               user_message: str, max_tokens: int) -> str | None:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "max_tokens": max_tokens,
        "temperature": TEMPERATURE,
        "response_format": {"type": "json_object"},
    }
    if "gpt-oss" in str(model).lower():
        payload["reasoning_effort"] = "low"   # model reasoning tốn token nghĩ -> hạ xuống cho nhanh.
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "User-Agent": _USER_AGENT,
    }

    raw = None
    for attempt in range(_JSON_VALIDATE_RETRY_LIMIT + 1):
        req = urllib.request.Request(GROQ_API_URL, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
                raw = resp.read().decode("utf-8")
                _open_breaker_from_groq_headers(cid, resp.headers)
            break
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            if e.code == 429:
                wait = None
                if e.headers:
                    try:
                        wait = float(e.headers.get("Retry-After"))
                    except (TypeError, ValueError):
                        wait = (_parse_duration(e.headers.get("x-ratelimit-reset-requests"))
                                or _parse_duration(e.headers.get("x-ratelimit-reset-tokens")))
                _open_breaker(cid, wait or _DEFAULT_BACKOFF_SECONDS, "bị rate-limit (429)")
                return None
            if e.code == 400 and '"code":"json_validate_failed"' in body and attempt < _JSON_VALIDATE_RETRY_LIMIT:
                time.sleep(0.4)   # nhiễu ngẫu nhiên lúc sinh chữ -> thử lại đúng 1 lần.
                continue
            _log(f"Groq ({cid}) lỗi HTTP {e.code}: {body[:300]}")
            return None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            _log(f"Lỗi mạng Groq ({cid}): {e}")
            return None

    if raw is None:
        return None
    try:
        choices = json.loads(raw).get("choices") or []
    except json.JSONDecodeError:
        _log(f"Groq ({cid}) trả về không phải JSON.")
        return None
    if not choices or choices[0].get("finish_reason") == "content_filter":
        _log(f"Groq ({cid}) không có kết quả dùng được.")
        return None
    return ((choices[0].get("message") or {}).get("content") or "").strip()


def _call_gemini(cid: str, api_key: str, model: str, system_prompt: str,
                 user_message: str, max_tokens: int) -> str | None:
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_message}]}],
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "temperature": TEMPERATURE,
            "responseMimeType": "application/json",
        },
    }
    if "2.5-flash" in str(model).lower():
        # Token "thinking" của 2.5 Flash TÍNH VÀO maxOutputTokens -> với ngân sách 400 dễ bị
        # nuốt hết, JSON ra cụt/rỗng. Tắt thinking (budget 0) cho việc dịch lệnh ngắn này.
        payload["generationConfig"]["thinkingConfig"] = {"thinkingBudget": 0}
    req = urllib.request.Request(
        GEMINI_API_URL_TEMPLATE.format(model=model, api_key=api_key),
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": _USER_AGENT},
        method="POST",
    )
    raw = None
    for attempt in range(2):   # 1 lần thử lại, chỉ cho lỗi máy chủ tạm thời.
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
                raw = resp.read().decode("utf-8")
            break
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            if e.code == 429:
                try:
                    wait = float(e.headers.get("Retry-After")) if e.headers else None
                except (TypeError, ValueError):
                    wait = None
                _open_breaker(cid, wait or _seconds_until_pt_midnight(), "bị rate-limit (429)")
                return None
            _log(f"Gemini ({cid}) lỗi HTTP {e.code}: {body[:300]}")
            if e.code in _GEMINI_TRANSIENT_CODES:
                if attempt == 0:
                    time.sleep(_GEMINI_TRANSIENT_RETRY_DELAY)
                    continue
                _open_breaker(cid, _GEMINI_TRANSIENT_BACKOFF, f"quá tải (HTTP {e.code})")
            return None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            _log(f"Lỗi mạng Gemini ({cid}): {e}")
            return None
    if raw is None:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        _log(f"Gemini ({cid}) trả về không phải JSON.")
        return None
    if (data.get("promptFeedback") or {}).get("blockReason"):
        _log(f"Gemini ({cid}) chặn prompt.")
        return None
    cands = data.get("candidates") or []
    if not cands or cands[0].get("finishReason") == "SAFETY":
        _log(f"Gemini ({cid}) không có kết quả dùng được.")
        return None
    parts = (cands[0].get("content") or {}).get("parts") or []
    return "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()


def _extract_json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


# ---------------------------------------------------------------------------
# API công khai
# ---------------------------------------------------------------------------
def request_json(system_prompt: str, user_message: str, *, max_tokens: int | None = None) -> dict | None:
    """Thử lần lượt các key Groq riêng -> Gemini riêng; trả dict JSON đầu tiên hợp lệ.
    Trả None nếu không ứng viên nào cho ra kết quả (validate luật game là việc của
    prompt_control_ai / cog, module này chỉ lo vận chuyển + xoay vòng key)."""
    max_tokens = max_tokens or DEFAULT_MAX_TOKENS
    tried = False

    for cid, key in _groq_candidates():
        if _breaker_open(cid):
            continue
        tried = True
        result = _extract_json(_call_groq(cid, key, _groq_model(), system_prompt, user_message, max_tokens) or "")
        if result is not None:
            return result

    gem = _gemini_candidate()
    if gem and not _breaker_open(gem[0]):
        tried = True
        result = _extract_json(_call_gemini(*gem, system_prompt, user_message, max_tokens) or "")
        if result is not None:
            return result

    if not tried:
        _log("Không có ứng viên khả dụng (chưa cấu hình key hoặc tất cả đang hết quota).")
    return None
