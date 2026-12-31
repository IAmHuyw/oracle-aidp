"""Configurable, reversible masking applied by the AI Gateway to everything sent outside the bank.

`privacy_gateway` always hides contact data and names taken from customer records. The rules here are the
ones an administrator switches on or adds. Values become numbered marks such as [STK_1]; the marks in the
model's reply are turned back into the original values before the caller sees it.
"""

import re
import unicodedata

# Same order as the saved "mask" flags
BUILTIN = [
    ("CCCD / CMND", "CCCD", re.compile(r"(?<!\d)\d{9}(?:\d{3})?(?!\d)")),
    ("Số điện thoại bàn", "SDT", re.compile(r"(?<!\d)0\d{9,10}(?!\d)")),
    ("Email", "THU_DIEN_TU", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z]{2,}", re.I)),
    ("Số tài khoản", "STK", re.compile(r"(?<!\d)\d{13,16}(?!\d)")),
    (
        "Họ tên trong câu chữ",
        "HO_TEN",
        re.compile(
            r"\b(?!Hồ Chí Minh\b)(?:Nguyễn|Trần|Lê|Phạm|Hoàng|Huỳnh|Phan|Vũ|Võ|Đặng|Bùi|Đỗ|Hồ|Ngô|Dương|Lý|Trương|Đinh|Đoàn"
            r"|Phùng|Trịnh|Đào|Tạ|Lương|Vương)\s+[A-ZÀ-Ỹ][a-zà-ỹ]+(?:\s+[A-ZÀ-Ỹ][a-zà-ỹ]+){1,3}\b"
        ),
    ),
]
_BUILTIN_ORDER = (2, 3, 1, 0, 4)
_NAME_RULE = 4

# Fields the assistant's tools and the Customer 360 prompt send to the model
MASKABLE_FIELDS = {
    "cif": "Mã CIF",
    "account_id": "Số tài khoản tiền gửi",
    "loan_id": "Số hợp đồng vay",
    "card_id": "Mã thẻ",
    "total_assets": "Tổng tài sản",
    "balance": "Số dư tiền gửi",
    "current_balance": "Dư nợ thẻ",
    "credit_limit": "Hạn mức thẻ",
    "principal_amount": "Số tiền vay",
    "remaining_balance": "Dư nợ còn lại",
    "core_balance": "Số dư trên Core",
    "crm_balance": "Số dư trên CRM",
    "credit_rating": "Xếp hạng tín dụng",
    "segment": "Phân khúc",
    "age": "Tuổi",
    "gender": "Giới tính",
    "region": "Khu vực",
    "branch_name": "Tên chi nhánh",
    "maturity_date": "Ngày đáo hạn",
    "interest_rate": "Lãi suất",
    "notes": "Ghi chú tương tác",
    "open_ticket_id": "Mã phiếu sự cố",
}

MARK = re.compile(r"\[[A-Z][A-Z0-9_]*_\d+\]")
KEEP_MARKS = (
    "Ký hiệu dạng [TÊN_1] là dữ liệu đã được che. Khi cần nhắc tới thì chép nguyên ký hiệu, kể cả trong tham số công cụ; "
    "không đoán giá trị thật."
)
_RESERVED = {"KH", "RM", "PHONE", "EMAIL", "ID", "CARD", *(code for _, code, _ in BUILTIN)}

# Codes the model has to send back unchanged; long digit runs in them are not personal numbers
_ID_KEY = re.compile(r"(^|_)(id|cif|code|tag|name)$", re.I)
_PERSON_NAME_KEYS = {"full_name", "customer_name", "display_name", "rm_name"}

_FIELD = re.compile("\ue000([a-z_]+)\ue001(.*?)\ue002", re.S)


def field(key: str, value) -> str:
    """Label a customer value written into a prompt, so that a rule on that field can find it."""
    return f"\ue000{key}\ue001{value}\ue002"


def _code(name: str) -> str:
    plain = unicodedata.normalize("NFD", name.replace("đ", "d").replace("Đ", "D"))
    plain = "".join(c for c in plain if not unicodedata.combining(c)).upper()
    return re.sub(r"[^A-Z0-9]+", "_", plain).strip("_")[:24].strip("_")


def clean_rules(raw) -> list[dict]:
    """Validate rules sent by the settings screen. Raises ValueError with a message for the user."""
    if not isinstance(raw, list) or len(raw) > 50:
        raise ValueError("Danh sách trường cần che không hợp lệ (tối đa 50).")
    out, codes = [], set()
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Trường cần che không hợp lệ.")
        name = str(item.get("name") or "").strip()[:60]
        kind = item.get("type")
        code = _code(name)
        if not code or not code[0].isalpha():
            raise ValueError("Tên trường cần che phải bắt đầu bằng chữ.")
        if code in _RESERVED or code in codes:
            raise ValueError(f"Tên “{name}” đã được dùng. Hãy đặt tên khác.")
        values = item.get("values")
        values = [str(v).strip() for v in values] if isinstance(values, list) else []
        values = list(dict.fromkeys(v for v in values if v))
        if not values or len(values) > 100 or any(len(v) > 200 for v in values):
            raise ValueError(f"“{name}” chưa có nội dung cần che, hoặc có quá nhiều.")
        if kind == "field":
            if any(v not in MASKABLE_FIELDS for v in values):
                raise ValueError(f"“{name}” có trường dữ liệu không tồn tại.")
        elif kind == "format":
            if any(v.count("#") + v.count("@") < 3 for v in values):
                raise ValueError(f"Mẫu của “{name}” cần ít nhất 3 ký tự # hoặc @, nếu không sẽ che nhầm.")
        elif kind == "words":
            if any(len(v) < 2 for v in values):
                raise ValueError(f"Mỗi từ của “{name}” cần ít nhất 2 ký tự.")
        else:
            raise ValueError(f"“{name}” chưa chọn cách nhận biết.")
        codes.add(code)
        out.append({
            "id": str(item.get("id") or code.lower())[:60],
            "name": name,
            "type": kind,
            "values": values,
            "enabled": bool(item.get("enabled", True)),
        })
    return out


def _format_regex(template: str) -> str:
    return "".join({"#": r"\d", "@": "[A-Za-zĐđ]"}.get(c) or re.escape(c) for c in template)


class MaskSession:
    """Marks for one outgoing request. With no flags and no rules it only removes the field labels."""

    def __init__(self, flags=(), rules=()):
        self.counts: dict[str, int] = {}
        self._mark_of: dict = {}
        self._value_of: dict[str, tuple] = {}
        self._fields: dict[str, tuple] = {}
        self._patterns: list[tuple] = []  # (label, code, regex, needs the right to see personal data)
        for rule in rules or ():
            if not rule.get("enabled"):
                continue
            label, code = rule["name"], _code(rule["name"])
            if rule["type"] == "field":
                self._fields.update({key: (label, code) for key in rule["values"]})
                continue
            by_format = rule["type"] == "format"
            parts = sorted(rule["values"], key=len, reverse=True)
            body = "|".join(_format_regex(v) if by_format else re.escape(v) for v in parts)
            self._patterns.append(
                (label, code, re.compile(rf"(?<!\w)(?:{body})(?!\w)", 0 if by_format else re.I), False)
            )
        for i in _BUILTIN_ORDER:
            if i < len(flags) and flags[i]:
                label, code, regex = BUILTIN[i]
                self._patterns.append((label, code, regex, i != _NAME_RULE))

    def _mark(self, label, code, value, personal=False) -> str:
        key = (code, str(value))
        if key not in self._mark_of:
            self.counts[label] = self.counts.get(label, 0) + 1
            mark = f"[{code}_{sum(1 for c, _ in self._mark_of if c == code) + 1}]"
            self._mark_of[key] = mark
            self._value_of[mark] = (value, personal)
        return self._mark_of[key]

    def text(self, text: str) -> str:
        def labelled(m):
            rule = self._fields.get(m.group(1))
            hide = rule and m.group(2).strip() and not MARK.fullmatch(m.group(2).strip())
            return self._mark(*rule, m.group(2)) if hide else m.group(2)

        out = _FIELD.sub(labelled, text)
        for label, code, regex, personal in self._patterns:
            # Marks that are already in the text must stay whole
            pieces, last = [], 0
            for mark in [*MARK.finditer(out), None]:
                part = out[last : mark.start()] if mark else out[last:]
                pieces.append(regex.sub(lambda m: self._mark(label, code, m.group(0), personal), part))
                if mark:
                    pieces.append(mark.group(0))
                    last = mark.end()
            out = "".join(pieces)
        return out

    def _whole(self, value, rule):
        if isinstance(value, dict):
            return {k: self._whole(v, rule) for k, v in value.items()}
        if isinstance(value, list):
            return [self._whole(v, rule) for v in value]
        if value is None or isinstance(value, bool) or value == "" or MARK.fullmatch(str(value)):
            return value
        return self._mark(*rule, value)

    def payload(self, obj, in_tool_data: bool = False):
        """Mask every text part, and every value inside tool arguments and tool results."""
        if isinstance(obj, str):
            return self.text(obj)
        if isinstance(obj, list):
            return [self.payload(x, in_tool_data) if in_tool_data or isinstance(x, (dict, list)) else x for x in obj]
        if not isinstance(obj, dict):
            return obj
        out = {}
        for k, v in obj.items():
            rule = self._fields.get(str(k).lower()) if in_tool_data else None
            if rule:
                out[k] = self._whole(v, rule)
            elif k in ("functionCall", "functionResponse") and isinstance(v, dict) and not in_tool_data:
                out[k] = {kk: self.payload(vv, True) if kk in ("args", "response") else vv for kk, vv in v.items()}
            elif isinstance(v, (dict, list)):
                out[k] = self.payload(v, in_tool_data)
            elif isinstance(v, str) and (
                k == "text" or (in_tool_data and (k in _PERSON_NAME_KEYS or not _ID_KEY.search(str(k))))
            ):
                out[k] = self.text(v)
            else:
                out[k] = v
        return out

    def _restore_text(self, text: str, may_see_personal: bool) -> str:
        def original(m):
            if m.group(0) not in self._value_of:
                return m.group(0)
            value, personal = self._value_of[m.group(0)]
            if personal and not may_see_personal:
                return "*** (đã che PII)"
            if isinstance(value, (int, float)) and abs(value) >= 1000:
                return f"{value:,.0f}".replace(",", ".")
            return str(value)

        return MARK.sub(original, text)

    def _restore_args(self, obj, may_see_personal):
        if isinstance(obj, dict):
            return {k: self._restore_args(v, may_see_personal) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._restore_args(v, may_see_personal) for v in obj]
        if not isinstance(obj, str):
            return obj
        value, personal = self._value_of.get(obj, (None, True))
        return value if not personal else self._restore_text(obj, may_see_personal)

    def restore(self, body: dict, may_see_personal: bool = True) -> dict:
        """Put the original values back into a Gemini-format reply."""
        for candidate in body.get("candidates") or []:
            for part in (candidate.get("content") or {}).get("parts") or []:
                if isinstance(part.get("text"), str):
                    part["text"] = self._restore_text(part["text"], may_see_personal)
                if isinstance(part.get("functionCall"), dict) and "args" in part["functionCall"]:
                    part["functionCall"]["args"] = self._restore_args(part["functionCall"]["args"], may_see_personal)
        return body


_SAMPLE_RECORD = {
    "full_name": "Nguyễn Minh Châu", "cif": "200099", "phone": "0901234567", "address": "12 Lê Lợi, Hà Nội",
    "account_id": "10020030040099", "total_assets": 1850000000, "balance": 500000000, "current_balance": 12000000,
    "credit_limit": 50000000, "loan_id": "LN-0099", "card_id": "CARD-0099", "principal_amount": 900000000,
    "remaining_balance": 640000000, "core_balance": 500000000, "crm_balance": 500000000, "credit_rating": "AA",
    "segment": "Affluent", "age": 41, "gender": "Nữ", "region": "Miền Bắc", "branch_name": "Chi nhánh Hà Nội",
    "maturity_date": "2027-03-01", "interest_rate": 5.6, "notes": "Khách hỏi lãi suất kỳ hạn 6 tháng",
    "open_ticket_id": "TCK-0099",
}
_SAMPLE_LABELS = {"full_name": "Họ tên khách hàng", "phone": "Số điện thoại", "address": "Địa chỉ", **MASKABLE_FIELDS}


def preview(text: str, flags, rules) -> dict:
    """What the model would receive for a sample question and a made-up customer record."""
    from services.privacy_gateway import scrub_for_llm

    sample = {"contents": [
        {"parts": [{"functionResponse": {"response": dict(_SAMPLE_RECORD)}}]},
        {"parts": [{"text": text}]},
    ]}
    session = MaskSession(flags, rules)
    sent = session.payload(scrub_for_llm(sample)[0])["contents"]
    record = sent[0]["parts"][0]["functionResponse"]["response"]
    return {
        "text": sent[1]["parts"][0]["text"],
        "fields": [
            {"key": k, "label": _SAMPLE_LABELS[k], "before": str(v), "after": str(record[k]) if k in record else None}
            for k, v in _SAMPLE_RECORD.items()
            if record.get(k) != v
        ],
    }
