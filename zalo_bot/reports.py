"""Read only configured entities and summarize Recorder data by local day."""
import math
import re
import unicodedata
from datetime import datetime, timedelta
from urllib.parse import quote, urlencode


def normalize(text):
    s = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def display(value, unit):
    if value in (None, "unknown", "unavailable", ""):
        return "chưa có dữ liệu"
    if value in ("on", "off"):
        return {"on": "bật", "off": "tắt"}[value]
    return f"{value} {unit}".strip()


def summarize(kind, rows, start, end):
    """Reject incomplete boundaries instead of assuming zero or an off state."""
    points = []
    for row in rows:
        t = datetime.fromisoformat(row["last_changed"]).timestamp()
        if t >= end.timestamp():
            continue
        if row.get("state") in ("unknown", "unavailable", None):
            return "có khoảng mất dữ liệu"
        points.append((max(t, start.timestamp()), row["state"]))
    if not points or points[0][0] > start.timestamp():
        return "thiếu dữ liệu đầu ngày"
    if kind == "switch":
        if any(s not in ("on", "off") for _, s in points):
            return "trạng thái không hợp lệ"
        stops = [t for t, _ in points[1:]] + [end.timestamp()]
        seconds = sum(b - a for (a, state), b in zip(points, stops) if state == "on")
        return f"bật khoảng {seconds / 60:.1f} phút"
    try:
        values = [float(v) for _, v in points]
    except (ValueError, TypeError):
        return "không phải số"
    if not all(map(math.isfinite, values)):
        return "số đo không hợp lệ"
    units = {r.get("attributes", {}).get("unit_of_measurement") or "" for r in rows}
    if len(units) != 1:
        return "đơn vị đã thay đổi"
    unit = units.pop()
    if kind == "counter":
        if any(a > b for a, b in zip(values, values[1:])):
            return "bộ đếm đã giảm hoặc đặt lại"
        return f"tăng {values[-1] - values[0]:.3f} {unit}".strip()
    return f"thấp nhất {min(values):g}, cao nhất {max(values):g} {unit}".strip()


DAYS = {"hom nay": 0, "hom qua": 1, "hom kia": 2}


class Reports:
    def __init__(self, entities, ha):
        self.items = {}
        self.previous = None
        self.ha = ha
        for item in entities:
            name = normalize(item["name"])
            if (not name or len(name) > 48 or name in self.items or len(self.items) >= 20
                    or not re.fullmatch(r"(sensor|binary_sensor|light|switch|fan)\.[a-z0-9_]+",
                                        item["entity_id"])
                    or item["kind"] not in ("value", "counter", "switch")):
                raise ValueError("entities")
            self.items[name] = item

    def names(self):
        return "\n".join(e["name"] for e in self.items.values()) or "Chưa thêm thiết bị."

    def current(self, item):
        state = self.ha("states/" + item["entity_id"])
        unit = state.get("attributes", {}).get("unit_of_measurement", "")
        return item["name"] + " • " + display(state["state"], unit or "")

    def status(self):
        if not self.items:
            return self.names()
        result = []
        for item in self.items.values():
            try:
                result.append(self.current(item))
            except Exception:
                result.append(item["name"] + " • chưa đọc được")
        return "\n".join(result)

    def history(self, item, day, now):
        start = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=day)
        end = start + timedelta(days=1) if day else now
        query = urlencode({"filter_entity_id": item["entity_id"], "end_time": end.isoformat()})
        rows = self.ha("history/period/" + quote(start.isoformat(), safe=":") + "?" + query)
        result = summarize(item["kind"], rows[0] if rows else [], start, end)
        return f"{start:%d/%m} → {end:%H:%M} • {result}"

    def ask(self, text, now):
        q = normalize(text)
        hits = [name for name in self.items if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", q)]
        days = list(dict.fromkeys(re.findall(r"\bhom (?:nay|qua|kia)\b", q)))
        if not hits and days and re.fullmatch(r"(?:con )?hom (?:nay|qua|kia)(?: thi sao)?\??", q):
            if self.previous:
                hits = [self.previous]
        if len(hits) > 1 and q not in self.items:
            return "Hãy hỏi riêng từng thiết bị bằng đúng tên trong danh sách."
        if not hits:
            return "Nhắn menu để xem lệnh hoặc danh sách để xem tên thiết bị."
        if re.search(r"\b(?:tuan|thang|nam ngoai|ngay mai|hom truoc)\b|\d+/\d+", q):
            return "Chỉ hỗ trợ hôm nay, hôm qua và hôm kia."
        self.previous = q if q in self.items else hits[0]
        item = self.items[self.previous]
        if not days:
            return self.current(item)
        return "\n".join([item["name"]] + [self.history(item, DAYS[d], now) for d in days])
