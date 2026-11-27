# -*- coding: utf-8 -*-
"""搬砖计薪器（flex 版）：桌面悬浮小窗，手动打卡，实时看本月已经赚了多少日元。

计薪方式：每秒工资 = 月薪 ÷ 本月所定工时 ÷ 3600
本月所定工时默认 = 本月工作日（扣除周末和日本祝日）× 每日标准工时，可按月手动改。
午休时段（可关闭）不计薪。数据保存在 %APPDATA%\\SalaryTicker\\data.json。
"""
import calendar
import ctypes
import json
import math
import os
import sys
from collections import OrderedDict
from datetime import date, datetime, time, timedelta
from time import perf_counter

import tkinter as tk
import tkinter.font as tkfont

APP_NAME = "搬砖计薪器"
DATA_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "SalaryTicker")
DATA_FILE = os.path.join(DATA_DIR, "data.json")
ISO = "%Y-%m-%dT%H:%M:%S"
WEEKDAY_NAMES = "一二三四五六日"

# 薪资币种：代码 -> (符号, 小数位数, 中文名, 输入框单位)。只换单位，不做汇率换算
CURRENCIES = {
    "JPY": ("¥", 0, "日元", "円"),
    "CNY": ("¥", 2, "人民币", "元"),
    "USD": ("$", 2, "美元", "USD"),
    "EUR": ("€", 2, "欧元", "EUR"),
    "GBP": ("£", 2, "英镑", "GBP"),
    "KRW": ("₩", 0, "韩元", "원"),
    "HKD": ("HK$", 2, "港币", "HKD"),
    "TWD": ("NT$", 2, "新台币", "TWD"),
}
CURRENCY = "JPY"   # 当前币种，由 set_currency() 设置


def set_currency(code):
    global CURRENCY
    CURRENCY = code if code in CURRENCIES else "JPY"


def cur_info(code=None):
    return CURRENCIES.get(code or CURRENCY, CURRENCIES["JPY"])

DEFAULT_SETTINGS = {
    "monthly_salary": 0.0,
    "daily_std_hours": 8.0,
    "work_weekdays": [0, 1, 2, 3, 4],
    "jp_holidays": True,
    "lunch_enabled": True,
    "lunch_start": "12:00",
    "lunch_end": "13:00",
    "theme": "dark",
    "currency": "JPY",
}

# 配色：采用 Microsoft Teams 的配色（Fluent UI v9 的 teamsLightTheme / teamsDarkTheme 设计令牌，
# 来源 github.com/microsoft/fluentui packages/tokens）。注释里是对应的令牌名。
# apply_theme() 把选中主题的颜色写进模块全局变量，所有绘制代码在运行时读取它们；
# 切换动画时写入的是两套颜色的插值。
THEMES = {
    "light": {
        "DARK": False,
        "BG": "#f5f5f5",            # colorNeutralBackground3
        "CARD": "#ffffff",          # colorNeutralBackground1
        "INPUT": "#ffffff",         # colorNeutralBackground1
        "BORDER": "#d1d1d1",        # colorNeutralStroke1
        "CARD_BORDER": "#e0e0e0",   # colorNeutralStroke2
        "TRACK": "#e0e0e0",         # colorNeutralStroke2
        "TEXT": "#242424",          # colorNeutralForeground1
        "SECTION": "#424242",       # colorNeutralForeground2
        "MUTED": "#616161",         # colorNeutralForeground3
        "PLACEHOLDER": "#707070",   # colorNeutralForeground4
        "GRAY": "#bdbdbd",          # colorNeutralForegroundDisabled
        "ACCENT": "#5b5fc7",        # colorBrandForeground1 (Teams 紫)
        "GOLD": "#5b5fc7",          # 金额数字：colorBrandForeground1
        "BTN_IN": "#5b5fc7",        # colorBrandBackground
        "BTN_IN_HOVER": "#4f52b2",  # colorBrandBackgroundHover
        "BTN_OUT": "#c50f1f",       # colorStatusDangerBackground3
        "BTN_OUT_HOVER": "#b10e1c", # cranberry shade10
        "GREEN": "#107c10",         # colorStatusSuccessBackground3
        "AMBER": "#bc4b09",         # colorStatusWarningForeground1
        "RED": "#b10e1c",           # colorStatusDangerForeground1
        "ICON_HOVER": "#ebebeb",    # colorNeutralBackground5
        "MENU_HOVER": "#f5f5f5",    # colorNeutralBackground1Hover
        "GHOST": "#ebebeb",         # colorNeutralBackground5
        "GHOST_HOVER": "#e0e0e0",   # colorNeutralStroke2
        "SWITCH_OFF": "#d1d1d1",    # colorNeutralStroke1
        "SELECT_BG": "#dce0fa",     # brand 150
    },
    "dark": {
        "DARK": True,
        "BG": "#1f1f1f",            # colorNeutralBackground3
        "CARD": "#292929",          # colorNeutralBackground1
        "INPUT": "#1f1f1f",         # colorNeutralBackground3
        "BORDER": "#525252",        # colorNeutralStroke2
        "CARD_BORDER": "#292929",   # 与卡片同色（不显示边框）
        "TRACK": "#3d3d3d",         # colorNeutralBackground1Hover
        "TEXT": "#ffffff",          # colorNeutralForeground1
        "SECTION": "#d6d6d6",       # colorNeutralForeground2
        "MUTED": "#adadad",         # colorNeutralForeground3
        "PLACEHOLDER": "#999999",   # colorNeutralForeground4
        "GRAY": "#5c5c5c",          # colorNeutralForegroundDisabled
        "ACCENT": "#7f85f5",        # colorBrandForeground1 (Teams 紫)
        "GOLD": "#7f85f5",          # 金额数字：colorBrandForeground1
        "BTN_IN": "#4f52b2",        # colorBrandBackground
        "BTN_IN_HOVER": "#5b5fc7",  # colorBrandBackgroundHover
        "BTN_OUT": "#c50f1f",       # colorStatusDangerBackground3
        "BTN_OUT_HOVER": "#d13438", # red primary
        "GREEN": "#54b054",         # colorStatusSuccessForeground1
        "AMBER": "#faa06b",         # colorStatusWarningForeground1
        "RED": "#dc626d",           # colorStatusDangerForeground1
        "ICON_HOVER": "#383838",    # colorSubtleBackgroundHover
        "MENU_HOVER": "#3d3d3d",    # colorNeutralBackground1Hover
        "GHOST": "#3d3d3d",         # colorNeutralBackground1Hover
        "GHOST_HOVER": "#474747",   # grey 28
        "SWITCH_OFF": "#666666",    # colorNeutralStroke1
        "SELECT_BG": "#444791",     # brand 60
    },
}
THEME_MODES = ("light", "dark", "system")
THEME_NAMES = {"light": "浅色", "dark": "深色", "system": "跟随系统"}


def apply_theme(name):
    globals().update(THEMES.get(name, THEMES["dark"]))


def system_theme():
    """读取 Windows「应用模式」：浅色 / 深色"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return "light" if value else "dark"
    except (OSError, ImportError):
        return "light"


def resolve_theme(mode):
    if mode == "system":
        return system_theme()
    return mode if mode in THEMES else "dark"


apply_theme("dark")

FONT_UI = "Microsoft YaHei UI"
FONT_NUM = "Bahnschrift"
ICON_FONT = "Segoe Fluent Icons"  # Win10 上回退到 Segoe MDL2 Assets，见 init_fonts()


class I:
    """图标（Segoe Fluent Icons / MDL2 Assets 码位）"""
    SETTINGS = ""
    CLOSE = ""
    SUN = ""
    MOON = ""
    SYSTEM = ""
    CHECK = ""
    PLAY = ""
    STOP = ""
    MORE = ""
    CHEVRON = ""
    HIDE = ""
    VIEW = ""

    CLOCK = ""
    CALENDAR = ""
    STOPWATCH = ""
    EDIT = ""
    FOLDER = ""
    POWER = ""
    CAFE = ""
    WALLET = ""
    FLAG = ""
    INFO = ""


# 设计规范（逻辑像素，按 DPI 缩放）：所有控件统一圆角和尺寸
R_CTRL = 6     # 控件圆角：按钮、输入框、星期按钮、图标按钮、菜单高亮
R_SURF = 8     # 容器圆角：卡片、菜单、提示、窗口（Windows 11 系统圆角也是 8）
CTRL_H = 32    # 控件高度：按钮、输入框、星期按钮


def init_fonts(root):
    global ICON_FONT
    fams = set(tkfont.families(root))
    for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if f in fams:
            ICON_FONT = f
            return
    ICON_FONT = "Segoe UI Symbol"


def mix(a, b, t):
    """两个 #rrggbb 颜色按 t 插值"""
    ra, ga, ba = int(a[1:3], 16), int(a[3:5], 16), int(a[5:7], 16)
    rb, gb, bb = int(b[1:3], 16), int(b[3:5], 16), int(b[5:7], 16)
    return "#%02x%02x%02x" % (round(ra + (rb - ra) * t), round(ga + (gb - ga) * t),
                              round(ba + (bb - ba) * t))


def ease_in_out(t):
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


# ---------------------------------------------------------------- 工具函数
def parse_hm(text):
    text = text.strip().replace("：", ":")
    h, m = text.split(":")
    return time(int(h), int(m))


def parse_hours(text):
    """'98.5' 或 '98:30' -> 98.5"""
    text = text.strip().replace("：", ":")
    if not text:
        return 0.0
    if ":" in text:
        h, m = text.split(":")
        m = int(m)
        if not 0 <= m < 60:
            raise ValueError
        return int(h) + m / 60
    return float(text)


def fmt_num(v):
    v = float(v)
    return str(int(v)) if v == int(v) else f"{v:g}"


def fmt_int(v, code=None):
    """金额整数部分（向下取整，带千分位）"""
    return f"{cur_info(code)[0]}{math.floor(v + 1e-9):,}"


def fmt_money(v, code=None):
    """按币种的小数位显示金额（向下取整，不会“提前”显示还没赚到的钱）"""
    sym, dec = cur_info(code)[:2]
    if dec == 0:
        return fmt_int(v, code)
    return f"{sym}{math.floor(v * 100 + 1e-6) / 100:,.2f}"


def fmt_rate(v, code=None):
    """每秒/每分钟这类小金额：太小时多显示两位，避免一直是 0.00"""
    sym = cur_info(code)[0]
    return f"{sym}{v:,.2f}" if v >= 0.1 or v == 0 else f"{sym}{v:.4f}"


def fmt_hm(secs):
    secs = int(secs)
    return f"{secs // 3600}:{secs % 3600 // 60:02d}"


def fmt_hms(secs):
    secs = int(secs)
    return f"{secs // 3600:02d}:{secs % 3600 // 60:02d}:{secs % 60:02d}"


def month_key(y, m):
    return f"{y:04d}-{m:02d}"


def month_range(y, m):
    start = datetime(y, m, 1)
    end = datetime(y + 1, 1, 1) if m == 12 else datetime(y, m + 1, 1)
    return start, end


def overlap(a1, a2, b1, b2):
    return max(0.0, (min(a2, b2) - max(a1, b1)).total_seconds())


_hol_cache = {}


def jp_holidays(y):
    """日本祝日（含振替休日、国民の休日），返回 {date: 名称}"""
    if y in _hol_cache:
        return _hol_cache[y]
    h = {}

    def nth_mon(m, n):
        return 1 + (7 - date(y, m, 1).weekday()) % 7 + (n - 1) * 7

    def eq(c):
        return math.floor(c + 0.242194 * (y - 1980) - math.floor((y - 1980) / 4))

    for m, d, name in [
        (1, 1, "元日"), (1, nth_mon(1, 2), "成人の日"), (2, 11, "建国記念の日"),
        (2, 23, "天皇誕生日"), (3, eq(20.8431), "春分の日"), (4, 29, "昭和の日"),
        (5, 3, "憲法記念日"), (5, 4, "みどりの日"), (5, 5, "こどもの日"),
        (7, nth_mon(7, 3), "海の日"), (8, 11, "山の日"), (9, nth_mon(9, 3), "敬老の日"),
        (9, eq(23.2488), "秋分の日"), (10, nth_mon(10, 2), "スポーツの日"),
        (11, 3, "文化の日"), (11, 23, "勤労感謝の日"),
    ]:
        h[date(y, m, d)] = name
    base = dict(h)
    d = date(y, 1, 2)
    while d.year == y:
        if d not in base and d.weekday() != 6 and \
                (d - timedelta(days=1)) in base and (d + timedelta(days=1)) in base:
            h[d] = "国民の休日"
        d += timedelta(days=1)
    for d in base:
        if d.weekday() == 6:
            n = d + timedelta(days=1)
            while n in h:
                n += timedelta(days=1)
            if n.year == y:
                h[n] = "振替休日"
    _hol_cache[y] = h
    return h


# ---------------------------------------------------------------- 数据
class Store:
    def __init__(self):
        self.settings = dict(DEFAULT_SETTINGS)
        self.sessions = []        # [[start, end或None], ...]
        self.target_hours = {}    # "YYYY-MM" -> 手动指定的所定工时
        self.offset_hours = {}    # "YYYY-MM" -> 补录的此前已工作工时
        self.window_pos = None
        # 计算缓存：数据每次 save() 版本号 +1，缓存随之失效（悬浮窗每 0.1 秒刷新一次，避免重复计算）
        self._ver = 0
        self._cache = {}
        self.load()

    def _cached(self, key, fn):
        k = (self._ver, len(self.sessions)) + key
        if k not in self._cache:
            if len(self._cache) > 64:
                self._cache.clear()
            self._cache[k] = fn()
        return self._cache[k]

    def load(self):
        if not os.path.exists(DATA_FILE):
            return
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            s = d.get("settings", {})
            if "daily_hours" in s and "daily_std_hours" not in s:  # 旧版本字段
                s["daily_std_hours"] = s["daily_hours"]
            self.settings.update({k: v for k, v in s.items() if k in DEFAULT_SETTINGS})
            self.sessions = [
                [datetime.strptime(a, ISO), datetime.strptime(b, ISO) if b else None]
                for a, b in d.get("sessions", [])
            ]
            self.target_hours = {k: float(v) for k, v in d.get("target_hours", {}).items()}
            self.offset_hours = {k: float(v) for k, v in d.get("offset_hours", {}).items()}
            self.window_pos = d.get("window_pos")
        except Exception:
            # 文件坏了就备份一份，重新开始
            bak = DATA_FILE + datetime.now().strftime(".broken-%Y%m%d%H%M%S")
            try:
                os.replace(DATA_FILE, bak)
            except OSError:
                pass

    def save(self):
        self._ver += 1
        os.makedirs(DATA_DIR, exist_ok=True)
        d = {
            "settings": self.settings,
            "sessions": [[a.strftime(ISO), b.strftime(ISO) if b else None] for a, b in self.sessions],
            "target_hours": self.target_hours,
            "offset_hours": self.offset_hours,
            "window_pos": self.window_pos,
        }
        tmp = DATA_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
        os.replace(tmp, DATA_FILE)

    # ---- 打卡
    @property
    def active(self):
        if self.sessions and self.sessions[-1][1] is None:
            return self.sessions[-1]
        return None

    def clock_in(self):
        if not self.active:
            self.sessions.append([datetime.now().replace(microsecond=0), None])
            self.save()

    def clock_out(self):
        act = self.active
        if act:
            act[1] = max(act[0], datetime.now().replace(microsecond=0))
            self.save()

    # ---- 所定工时 & 时薪
    def workdays(self, y, m, weekdays=None, use_hol=None):
        weekdays = set(self.settings["work_weekdays"] if weekdays is None else weekdays)
        use_hol = self.settings["jp_holidays"] if use_hol is None else use_hol
        hol = jp_holidays(y) if use_hol else {}
        n = calendar.monthrange(y, m)[1]
        return sum(1 for d in range(1, n + 1)
                   if date(y, m, d).weekday() in weekdays and date(y, m, d) not in hol)

    def auto_target(self, y, m, **kw):
        return self.workdays(y, m, **kw) * float(self.settings["daily_std_hours"])

    def target(self, y, m):
        """本月所定工时（小时）"""
        return self._cached(("target", y, m), lambda: max(
            1.0, self.target_hours.get(month_key(y, m)) or self.auto_target(y, m)))

    def rate(self, y, m):
        """每秒工资"""
        return float(self.settings["monthly_salary"]) / self.target(y, m) / 3600.0

    # ---- 午休
    def _lunch_times(self):
        s = self.settings
        if not s["lunch_enabled"]:
            return None
        try:
            a, b = parse_hm(s["lunch_start"]), parse_hm(s["lunch_end"])
        except Exception:
            return None
        return (a, b) if b > a else None

    def lunch_window(self, day):
        t = self._cached(("lunch",), self._lunch_times)
        if not t:
            return None
        return datetime.combine(day, t[0]), datetime.combine(day, t[1])

    def lunch_seconds(self):
        w = self.lunch_window(date.today())
        return (w[1] - w[0]).total_seconds() if w else 0.0

    def in_lunch(self, now):
        w = self.lunch_window(now.date())
        return bool(w and w[0] <= now < w[1])

    def segments(self, a, b):
        """把 [a, b) 按天切开，返回 (日期, 去掉午休后的有效秒数)"""
        cur = a
        while cur < b:
            day = cur.date()
            nxt = min(b, datetime.combine(day, time()) + timedelta(days=1))
            secs = (nxt - cur).total_seconds()
            w = self.lunch_window(day)
            if w:
                secs -= overlap(cur, nxt, w[0], w[1])
            yield day, secs
            cur = nxt

    def totals(self, now):
        """返回 (本月已赚, 今日已赚, 今日工时秒, 本月工时秒)"""
        y, m = now.year, now.month
        ms, me = month_range(y, m)
        today = now.date()
        # 已结束的打卡记录结果不会变，缓存起来；只有正在进行的那段每次实时算
        month_secs, today_secs = self._cached(("closed", y, m, today),
                                              lambda: self._sum_closed(ms, me, today))
        act = self.active
        if act:
            a, b = max(act[0], ms), min(me, now)
            for day, secs in (self.segments(a, b) if a < b else ()):
                month_secs += secs
                if day == today:
                    today_secs += secs
        month_secs += self.offset_hours.get(month_key(y, m), 0.0) * 3600
        r = self.rate(y, m)
        return month_secs * r, today_secs * r, today_secs, month_secs

    def _sum_closed(self, ms, me, today):
        month_secs = today_secs = 0.0
        for s, e in self.sessions:
            if e is None:
                continue
            a, b = max(s, ms), min(e, me)
            if a >= b:
                continue
            for day, secs in self.segments(a, b):
                month_secs += secs
                if day == today:
                    today_secs += secs
        return month_secs, today_secs


# ---------------------------------------------------------------- 抗锯齿绘制
# Tk 的 canvas 画圆和圆角没有抗锯齿。这里用“有向距离场”算出每个像素的覆盖率，
# 再和已知的背景色混合，生成平滑边缘的图片；水平/垂直对称的部分直接复用，速度很快。
def _rgb(h):
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def _sdf_rrect(px, py, hw, hh, r):
    qx = abs(px) - (hw - r)
    qy = abs(py) - (hh - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def _cov(d):
    return 1.0 if d <= -0.5 else (0.0 if d >= 0.5 else 0.5 - d)


_IMG_CACHE = OrderedDict()


def shape_image(w, h, r, fill, bg, border=None, bw=1.0, cache=True):
    """抗锯齿圆角矩形（r 取一半边长即为圆形/胶囊形），边缘与 bg 颜色混合"""
    w, h = max(1, int(round(w))), max(1, int(round(h)))
    r = max(0.0, min(float(r), w / 2, h / 2))
    key = (w, h, round(r, 2), fill, bg, border, round(bw, 2))
    if cache and key in _IMG_CACHE:
        _IMG_CACHE.move_to_end(key)
        return _IMG_CACHE[key]
    F, B = _rgb(fill), _rgb(bg)
    E = _rgb(border) if border else None
    hw, hh = w / 2, h / 2

    def color(x, y):
        d = _sdf_rrect(x + 0.5 - hw, y + 0.5 - hh, hw, hh, r)
        co = _cov(d)
        if E:
            ci = _cov(d + bw)
            ch = [B[i] * (1 - co) + E[i] * (co - ci) + F[i] * ci for i in range(3)]
        else:
            ch = [B[i] + (F[i] - B[i]) * co for i in range(3)]
        return "#%02x%02x%02x" % tuple(min(255, max(0, round(v))) for v in ch)

    edge = int(math.ceil(r + bw + 1))

    def row(y):
        if w <= 2 * edge + 1:
            return " ".join(color(x, y) for x in range(w))
        left = [color(x, y) for x in range(edge)]
        return " ".join(left + [color(edge, y)] * (w - 2 * edge) + left[::-1])

    img = tk.PhotoImage(width=w, height=h)
    if h <= 2 * edge + 1:
        img.put(" ".join("{" + row(y) + "}" for y in range(h)))
    else:
        # 只算上边缘几行；中间各行完全相同，交给 Tk 纵向平铺；下边缘是上边缘的镜像
        top = ["{" + row(y) + "}" for y in range(edge)]
        img.put(" ".join(top), to=(0, 0))
        img.put("{" + row(edge) + "}", to=(0, edge, w, h - edge))
        img.put(" ".join(top[::-1]), to=(0, h - edge))
    if cache and w * h > 20000:
        cache = False  # 大图（卡片）不进缓存，避免占内存
    if cache:
        _IMG_CACHE[key] = img
        if len(_IMG_CACHE) > 600:
            _IMG_CACHE.popitem(last=False)
    return img


class AAShape:
    """canvas 上的一个抗锯齿形状（图片），可随时改尺寸、颜色、位置"""

    def __init__(self, canvas, x, y, w, h, r, anchor="nw", tags=(), cache=True):
        self.c, self.w, self.h, self.r, self.cache = canvas, w, h, r, cache
        self.item = canvas.create_image(x, y, anchor=anchor, tags=tags)
        self.img = None
        self.colors = None

    def paint(self, fill, bg, border=None, bw=1.0, w=None, h=None, r=None):
        if w is not None:
            self.w = w
        if h is not None:
            self.h = h
        if r is not None:
            self.r = r
        img = shape_image(self.w, self.h, self.r, fill, bg, border, bw, cache=self.cache)
        if img is not self.img:
            self.img = img  # 持有引用，防止图片被回收
            self.c.itemconfig(self.item, image=img)

    def move(self, x, y):
        self.c.coords(self.item, x, y)

    def show(self, on=True):
        if getattr(self, "_shown", None) != on:
            self._shown = on
            self.c.itemconfig(self.item, state="normal" if on else "hidden")


# ---------------------------------------------------------------- Windows 窗口外观
def colorref(hex_color):
    r, g, b = _rgb(hex_color)
    return r | (g << 8) | (b << 16)


def _hwnd(win):
    win.update_idletasks()
    return ctypes.windll.user32.GetParent(win.winfo_id())


def _dwm_set(hwnd, attr, val):
    v = ctypes.c_int(val)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), ctypes.sizeof(v))


def style_titlebar(win):
    """Windows 11：标题栏颜色跟随主题"""
    if sys.platform != "win32":
        return
    try:
        hwnd = _hwnd(win)
        for attr, val in ((20, int(DARK)), (35, colorref(BG)), (36, colorref(TEXT)), (34, colorref(BORDER))):
            _dwm_set(hwnd, attr, val)
    except Exception:
        pass


def style_popup(win, border, hwnd=None):
    """Windows 11：无边框窗口使用系统抗锯齿圆角（8px）和细边框"""
    if sys.platform != "win32":
        return
    try:
        hwnd = hwnd or _hwnd(win)
        _dwm_set(hwnd, 33, 2)                  # DWMWA_WINDOW_CORNER_PREFERENCE = ROUND
        _dwm_set(hwnd, 34, colorref(border))   # DWMWA_BORDER_COLOR
    except Exception:
        pass


def fade_in(win, target=1.0, ms=120, steps=6):
    def step(i):
        try:
            win.attributes("-alpha", target * i / steps)
        except tk.TclError:
            return
        if i < steps:
            win.after(max(1, ms // steps), step, i + 1)
    step(1)


def popup_window(master, bg):
    """无边框、置顶的小窗口（菜单、提示用）"""
    win = tk.Toplevel(master)
    win.withdraw()
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    win.config(bg=bg)
    return win


def set_no_activate(win):
    """WS_EX_NOACTIVATE：点击窗口也不会把它变成前台窗口（菜单、提示用）"""
    if sys.platform != "win32":
        return
    try:
        u32 = ctypes.windll.user32
        u32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        u32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        u32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        u32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        hwnd = _hwnd(win)
        ex = u32.GetWindowLongPtrW(hwnd, -20)                     # GWL_EXSTYLE
        u32.SetWindowLongPtrW(hwnd, -20, ex | 0x08000000)         # WS_EX_NOACTIVATE
    except Exception:
        pass


def work_area(win, x, y, nearest=True):
    """(x, y) 所在显示器的可用区域（不含任务栏）：(left, top, right, bottom)。
    nearest=False 时，若该点不在任何显示器上返回 None。支持多显示器。"""
    if sys.platform == "win32":
        try:
            import ctypes.wintypes as _wt

            class MONITORINFO(ctypes.Structure):
                _fields_ = [("cbSize", _wt.DWORD), ("rcMonitor", _wt.RECT),
                            ("rcWork", _wt.RECT), ("dwFlags", _wt.DWORD)]

            u32 = ctypes.windll.user32
            u32.MonitorFromPoint.restype = ctypes.c_void_p
            u32.MonitorFromPoint.argtypes = [_wt.POINT, _wt.DWORD]
            u32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MONITORINFO)]
            mon = u32.MonitorFromPoint(_wt.POINT(int(x), int(y)), 2 if nearest else 0)
            if not mon:
                return None
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if u32.GetMonitorInfoW(mon, ctypes.byref(mi)):
                r = mi.rcWork
                return r.left, r.top, r.right, r.bottom
        except Exception:
            pass
    return 0, 0, win.winfo_screenwidth(), win.winfo_screenheight()


def place_popup(win, x, y, w, h, flip_x=None, flip_y=None):
    """把 w×h 的弹出窗放在 (x, y)，超出所在显示器时翻到另一侧，并限制在显示器内"""
    left, top, right, bottom = work_area(win, x, y)
    if x + w > right:
        x = flip_x if flip_x is not None else x - w
    if y + h > bottom:
        y = flip_y if flip_y is not None else y - h
    return max(left, min(x, right - w)), max(top, min(y, bottom - h))


def set_foreground(win):
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.SetForegroundWindow(_hwnd(win))
        except Exception:
            pass


# ---------------------------------------------------------------- 提示 & 菜单
class Tooltip:
    """悬停 0.45 秒后出现的小提示"""

    def __init__(self, master, k):
        self.master, self.k = master, k
        self.win = None
        self.job = None

    def s(self, v):
        return int(round(v * self.k))

    def bind_canvas(self, canvas, tag, text):
        canvas.tag_bind(tag, "<Enter>", lambda e: self.schedule(text, e), add="+")
        canvas.tag_bind(tag, "<Leave>", lambda e: self.hide(), add="+")
        canvas.tag_bind(tag, "<ButtonPress>", lambda e: self.hide(), add="+")

    def bind_widget(self, widget, text):
        widget.bind("<Enter>", lambda e: self.schedule(text, e), add="+")
        widget.bind("<Leave>", lambda e: self.hide(), add="+")
        widget.bind("<ButtonPress>", lambda e: self.hide(), add="+")

    def schedule(self, text, e):
        self.hide()
        x, y = e.x_root, e.y_root
        self.job = self.master.after(450, lambda: self.show(text() if callable(text) else text, x, y))

    def show(self, text, x, y):
        self.job = None
        if not text:
            return
        s = self.s
        font = (FONT_UI, 9)
        f = tkfont.Font(root=self.master, font=font)
        lines = text.split("\n")
        w = max(f.measure(line) for line in lines) + s(24)
        h = f.metrics("linespace") * len(lines) + s(14)
        win = popup_window(self.master, CARD)
        tk.Label(win, text=text, bg=CARD, fg=TEXT, font=font, justify="left").place(x=s(12), rely=0.5, anchor="w")
        px, py = place_popup(win, x + s(10), y + s(18), w, h, flip_y=y - h - s(8))
        win.geometry(f"{w}x{h}+{px}+{py}")
        win.attributes("-alpha", 0.0)
        win.deiconify()
        style_popup(win, BORDER)
        set_no_activate(win)
        self.win = win
        fade_in(win, 1.0, 100)

    def hide(self):
        if self.job:
            self.master.after_cancel(self.job)
            self.job = None
        if self.win:
            try:
                self.win.destroy()
            except tk.TclError:
                pass
            self.win = None


class PopupMenu:
    """自绘菜单。items: (图标, 文字, 回调, 是否可用[, 是否选中]) 或 None（分隔线）"""

    def __init__(self, app, items, x, y, below=False, master=None, min_w=0):
        """app：拥有这个菜单的对象（需有 s()、_menu、_menu_closed_at）；master：父窗口（默认 app.root）"""
        self.app, self.items, self.closed = app, items, False
        self.master = master or app.root
        s = app.s
        self.font = (FONT_UI, 10)
        f = tkfont.Font(root=self.master, font=self.font)
        self.pad, row_h, sep_h = s(4), s(CTRL_H), s(9)
        label_w = max(f.measure(it[1]) for it in items if it)
        # 没有图标的菜单（如下拉框选项）文字不用为图标留位置
        self.text_x = s(40) if any(it and it[0] for it in items) else s(12)
        self.w = w = max(min_w, self.pad * 2 + self.text_x + label_w + s(40))
        self.rows, yy = [], self.pad
        for it in items:
            hgt = sep_h if it is None else row_h
            self.rows.append((it, yy, yy + hgt))
            yy += hgt
        h = yy + self.pad

        self.win = win = popup_window(self.master, CARD)
        self.c = c = tk.Canvas(win, width=w, height=h, bg=CARD, highlightthickness=0, bd=0)
        c.pack()
        self.hl = AAShape(c, self.pad, 0, w - 2 * self.pad, row_h, s(R_CTRL))
        self.hl.paint(MENU_HOVER, CARD)
        self.hl.show(False)
        for it, y1, y2 in self.rows:
            cy = (y1 + y2) / 2
            if it is None:
                c.create_line(self.pad + s(12), cy, w - self.pad - s(12), cy, fill=BORDER)
                continue
            icon, label, _cmd, enabled = it[:4]
            checked = len(it) > 4 and it[4]
            c.create_text(self.pad + s(20), cy, text=icon, font=(ICON_FONT, 11),
                          fill=(ACCENT if checked else MUTED) if enabled else GRAY)
            c.create_text(self.pad + self.text_x, cy, text=label, anchor="w", font=self.font,
                          fill=TEXT if enabled else GRAY)
            if checked:
                c.create_text(w - self.pad - s(18), cy, text=I.CHECK, font=(ICON_FONT, 10), fill=ACCENT)

        c.bind("<Motion>", lambda e: self._hover(self._row_at(e.y)))
        c.bind("<Leave>", lambda e: self._hover(None))
        c.bind("<ButtonRelease-1>", self._click)

        if below:
            # 从按钮弹出：菜单右边和按钮右边对齐；下方放不下时放到按钮上方
            px, py = place_popup(win, x - w, y, w, h, flip_y=y - h - s(36))
        else:
            px, py = place_popup(win, x, y, w, h)
        win.geometry(f"{w}x{h}+{px}+{py}")
        win.attributes("-alpha", 0.0)
        win.deiconify()
        style_popup(win, BORDER)
        # 像系统菜单一样不抢焦点：否则托盘的“隐藏图标”面板会因失去焦点而在鼠标移开时关闭。
        # 因为没有焦点，点外面/按 Esc 关闭改为轮询鼠标和键盘状态来判断。
        set_no_activate(win)
        win.after(40, self._poll)
        fade_in(win, 1.0, 100)

    def _row_at(self, y):
        for i, (it, y1, y2) in enumerate(self.rows):
            if it and it[3] and y1 <= y < y2:
                return i
        return None

    def _hover(self, idx):
        if self.closed:
            return
        if idx is None:
            self.hl.show(False)
            return
        self.hl.move(self.pad, self.rows[idx][1])
        self.hl.show(True)

    def _click(self, e):
        idx = self._row_at(e.y)
        if idx is None or not 0 <= e.x < self.w:
            return
        cmd = self.rows[idx][0][2]
        self.close()
        self.master.after_idle(cmd)

    def _poll(self):
        """在菜单外按下任意鼠标键，或按下 Esc，就关闭菜单"""
        if self.closed:
            return
        if sys.platform == "win32":
            u32 = ctypes.windll.user32
            if any(u32.GetAsyncKeyState(vk) & 0x8000 for vk in (0x01, 0x02, 0x04)):
                try:
                    x, y = self.win.winfo_pointerxy()
                    rx, ry = self.win.winfo_rootx(), self.win.winfo_rooty()
                    inside = rx <= x < rx + self.win.winfo_width() and ry <= y < ry + self.win.winfo_height()
                except tk.TclError:
                    inside = False
                if not inside:
                    self.close()
                    return
            if u32.GetAsyncKeyState(0x1B) & 0x8000:
                self.close()
                return
        self.win.after(30, self._poll)

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.app._menu is self:
            self.app._menu = None
        self.app._menu_closed_at = perf_counter()
        self.master.after_idle(self.win.destroy)  # 事件处理完再销毁


# ---------------------------------------------------------------- 设置窗口里的控件（统一圆角/尺寸）
class Field(tk.Canvas):
    """输入框：圆角 R_CTRL、高 CTRL_H；聚焦变主题色、出错变红；支持后缀和占位文字"""

    def __init__(self, master, var, k, width=8, suffix="", placeholder="", bg=None, suffix_room=""):
        """suffix_room：为可能变长的单位预留宽度（例如币种单位会在 円 / USD 之间切换）"""
        self.k = k
        self.pbg = bg or CARD
        s = lambda v: int(round(v * k))
        font = (FONT_NUM, 11)
        fm = tkfont.Font(root=master, font=font)
        ent_w = fm.measure("0" * width)
        sfm = tkfont.Font(root=master, font=(FONT_UI, 9))
        suf_w = max(sfm.measure(suffix), sfm.measure(suffix_room)) + s(8) if suffix else 0
        self.W, self.H = s(10) + ent_w + suf_w + s(10), s(CTRL_H)
        super().__init__(master, width=self.W, height=self.H, bg=self.pbg, highlightthickness=0,
                         bd=0, cursor="xterm")
        self.var, self._focus, self._error, self._enabled = var, False, False, True
        self.shape = AAShape(self, 0, 0, self.W, self.H, s(R_CTRL))
        self.entry = e = tk.Entry(
            self, textvariable=var, width=width, font=font, relief="flat", bd=0,
            bg=INPUT, fg=TEXT, insertbackground=TEXT, disabledbackground=INPUT,
            disabledforeground=GRAY, selectbackground=SELECT_BG, selectforeground=TEXT)
        self.create_window(s(10), self.H / 2, anchor="w", window=e, width=ent_w)
        self.suffix = self.create_text(self.W - s(10), self.H / 2, anchor="e", text=suffix,
                                       fill=MUTED, font=(FONT_UI, 9))
        self.ph = tk.Label(self, text=placeholder, bg=INPUT, fg=PLACEHOLDER, font=font, cursor="xterm")
        for w in (self, self.ph):
            w.bind("<Button-1>", lambda _e: self.entry.focus_set())
        e.bind("<FocusIn>", lambda _e: self._set_focus(True))
        e.bind("<FocusOut>", lambda _e: self._set_focus(False))
        var.trace_add("write", self._on_write)
        self._refresh()

    def _on_write(self, *_):
        self._error = False
        self._refresh()

    def _set_focus(self, on):
        self._focus = on
        self._refresh()

    def set_placeholder(self, text):
        self.ph.config(text=text)
        self._refresh()

    def set_suffix(self, text):
        self.itemconfig(self.suffix, text=text)

    def set_error(self, on=True):
        self._error = on
        self._refresh()
        if on:
            self.entry.focus_set()

    def set_enabled(self, on):
        self._enabled = on
        self.entry.config(state="normal" if on else "disabled")
        self._refresh()

    def _refresh(self):
        border = RED if self._error else (ACCENT if self._focus else BORDER)
        self.shape.paint(INPUT, self.pbg, border, bw=max(1.0, self.k * (1.6 if self._focus or self._error else 1.0)))
        if not self.var.get() and not self._focus and self.ph.cget("text"):
            self.ph.place(in_=self.entry, x=0, rely=0.5, anchor="w")
        else:
            self.ph.place_forget()


class Select(tk.Canvas):
    """下拉选择框：外观同输入框（圆角 R_CTRL、高 CTRL_H），点开是统一风格的菜单。
    owner：所在对话框（需有 s()、_menu、_menu_closed_at）；options：[(值, 显示文字)]"""

    def __init__(self, master, owner, var, options, k, bg=None, command=None):
        s = lambda v: int(round(v * k))
        self.k, self.owner, self.var, self.options, self.command = k, owner, var, options, command
        self.pbg = bg or CARD
        self.font = (FONT_UI, 10)
        tw = max(tkfont.Font(root=master, font=self.font).measure(t) for _v, t in options)
        self.W, self.H = s(12) + tw + s(36), s(CTRL_H)
        super().__init__(master, width=self.W, height=self.H, bg=self.pbg, highlightthickness=0,
                         bd=0, cursor="hand2")
        self.shape = AAShape(self, 0, 0, self.W, self.H, s(R_CTRL))
        self.t = self.create_text(s(12), self.H / 2, anchor="w", font=self.font, fill=TEXT)
        self.create_text(self.W - s(16), self.H / 2, text=I.CHEVRON, font=(ICON_FONT, 8), fill=MUTED)
        self.hover = False
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>",
                  lambda e: self.open() if 0 <= e.x < self.W and 0 <= e.y < self.H else None)
        var.trace_add("write", lambda *_: self._draw())
        self._draw()

    def _set_hover(self, on):
        self.hover = on
        self._draw()

    def _draw(self):
        self.itemconfig(self.t, text=dict(self.options).get(self.var.get(), self.var.get()))
        self.shape.paint(GHOST_HOVER if self.hover else INPUT, self.pbg, BORDER, bw=max(1.0, self.k))

    def open(self):
        if perf_counter() - self.owner._menu_closed_at < 0.3:  # 菜单开着时再点一次 = 关闭
            return
        if self.owner._menu:
            self.owner._menu.close()
        cur = self.var.get()
        items = [("", text, (lambda v=v: self._choose(v)), True, v == cur) for v, text in self.options]
        self.owner._menu = PopupMenu(self.owner, items, self.winfo_rootx(),
                                     self.winfo_rooty() + self.H + int(4 * self.k),
                                     master=self.winfo_toplevel(), min_w=self.W)

    def _choose(self, value):
        self.var.set(value)
        if self.command:
            self.command()


class Switch(tk.Canvas):
    """开关：40×20 胶囊形，圆点滑动动画"""

    def __init__(self, master, var, k, bg, command=None):
        s = lambda v: int(round(v * k))
        self.w, self.h, self.k, self.pbg = s(40), s(20), k, bg
        super().__init__(master, width=self.w, height=self.h, bg=bg, highlightthickness=0,
                         bd=0, cursor="hand2")
        self.var, self.command = var, command
        self.track = AAShape(self, 0, 0, self.w, self.h, self.h / 2)
        self.knob_d = s(14)
        self.knob = AAShape(self, 0, 0, self.knob_d, self.knob_d, self.knob_d / 2)
        self.pos = 1.0 if var.get() else 0.0
        self._job = None
        self.bind("<Button-1>", self._toggle)
        var.trace_add("write", lambda *_: self._animate())
        self._draw()

    def _toggle(self, _e=None):
        self.var.set(not self.var.get())
        if self.command:
            self.command()

    def _animate(self):
        if self._job:  # 连续快速点击：取消上一段动画，从当前位置接着滑
            self.after_cancel(self._job)
            self._job = None
        target = 1.0 if self.var.get() else 0.0
        start, t0 = self.pos, perf_counter()

        def step():
            self._job = None
            t = min(1.0, (perf_counter() - t0) / 0.14)
            self.pos = start + (target - start) * ease_in_out(t)
            self._draw()
            if t < 1.0:
                self._job = self.after(12, step)
        step()

    def _draw(self):
        on_col, off_col = BTN_IN, SWITCH_OFF
        track_col = mix(off_col, on_col, self.pos)
        self.track.paint(track_col, self.pbg)
        pad = (self.h - self.knob_d) / 2
        x = pad + (self.w - self.knob_d - 2 * pad) * self.pos
        self.knob.move(x, pad)
        self.knob.paint("#ffffff", track_col)


class DayPill(tk.Canvas):
    """星期按钮：32×32，圆角 R_CTRL"""

    def __init__(self, master, var, text, k, command=None):
        s = lambda v: int(round(v * k))
        self.w = self.h = s(CTRL_H)
        super().__init__(master, width=self.w, height=self.h, bg=CARD, highlightthickness=0,
                         bd=0, cursor="hand2")
        self.var, self.k, self.command, self.hover = var, k, command, False
        self.shape = AAShape(self, 0, 0, self.w, self.h, s(R_CTRL))
        self.t = self.create_text(self.w / 2, self.h / 2, text=text)
        self.bind("<Button-1>", self._toggle)
        self.bind("<Enter>", lambda e: self._hover(True))
        self.bind("<Leave>", lambda e: self._hover(False))
        self._draw()

    def _hover(self, on):
        self.hover = on
        self._draw()

    def _toggle(self, _e=None):
        self.var.set(not self.var.get())
        self._draw()
        if self.command:
            self.command()

    def _draw(self):
        if self.var.get():
            self.shape.paint(BTN_IN_HOVER if self.hover else BTN_IN, CARD)
            self.itemconfig(self.t, fill="white", font=(FONT_UI, 9, "bold"))
        else:
            self.shape.paint(GHOST_HOVER if self.hover else INPUT, CARD, BORDER, bw=max(1.0, self.k))
            self.itemconfig(self.t, fill=MUTED, font=(FONT_UI, 9))


class FlatButton(tk.Canvas):
    """按钮：高 CTRL_H，圆角 R_CTRL"""

    def __init__(self, master, text, command, k, primary=True, bg=None):
        s = lambda v: int(round(v * k))
        self.pbg = bg or BG
        font = (FONT_UI, 10, "bold")
        self.w = max(s(80), tkfont.Font(root=master, font=font).measure(text) + s(32))
        self.h = s(CTRL_H)
        super().__init__(master, width=self.w, height=self.h, bg=self.pbg, highlightthickness=0,
                         bd=0, cursor="hand2")
        self.colors = (BTN_IN, BTN_IN_HOVER) if primary else (GHOST, GHOST_HOVER)
        self.command = command
        self.shape = AAShape(self, 0, 0, self.w, self.h, s(R_CTRL))
        self.create_text(self.w / 2, self.h / 2, text=text, fill="white" if primary else TEXT, font=font)
        self.bind("<Enter>", lambda e: self._draw(True))
        self.bind("<Leave>", lambda e: self._draw(False))
        # 松开时鼠标还在按钮上才算点击（按下后移开再松开 = 取消）
        self.bind("<ButtonRelease-1>", lambda e: self.command() if 0 <= e.x < self.w and 0 <= e.y < self.h else None)
        self._draw(False)

    def _draw(self, hover):
        self.shape.paint(self.colors[hover], self.pbg)


class Card(tk.Canvas):
    """卡片：圆角 R_SURF，内边距统一；内容放在 self.inner 里"""

    def __init__(self, master, k, padx=16, pady=8):
        s = lambda v: int(round(v * k))
        super().__init__(master, bg=BG, highlightthickness=0, bd=0)
        self.k, self.px, self.py = k, s(padx), s(pady)
        self.shape = AAShape(self, 0, 0, 10, 10, s(R_SURF))
        self.inner = tk.Frame(self, bg=CARD)
        self.win = self.create_window(self.px, self.py, anchor="nw", window=self.inner)
        self.inner.bind("<Configure>", self._inner_cfg)
        self.bind("<Configure>", self._cfg)

    def _inner_cfg(self, _e):
        self.config(width=self.inner.winfo_reqwidth() + 2 * self.px,
                    height=self.inner.winfo_reqheight() + 2 * self.py)

    def _cfg(self, e):
        self.itemconfig(self.win, width=e.width - 2 * self.px)
        self.shape.paint(CARD, BG, CARD_BORDER, bw=max(1.0, self.k), w=e.width, h=e.height)


# ---------------------------------------------------------------- 对话框
class ThemedDialog(tk.Toplevel):
    """跟随主题的模态对话框基类。外边距 20，区块间距 16，按钮右对齐间距 8"""

    def __init__(self, master, k, title):
        super().__init__(master)
        self.withdraw()
        self.k, self.result, self._done = k, None, False
        self.tip = Tooltip(self, k)
        self.title(title)
        self.configure(bg=BG)
        self.resizable(False, False)
        self.attributes("-toolwindow", True)
        self.attributes("-topmost", True)
        self._menu = None              # 对话框里下拉框弹出的菜单
        self._menu_closed_at = 0.0
        self.body = tk.Frame(self, bg=BG)
        self.body.pack(padx=self.s(20), pady=self.s(20))
        self.bind("<Escape>", lambda e: self._escape())
        self.protocol("WM_DELETE_WINDOW", lambda: self.close(None))

    def s(self, v):
        return int(round(v * self.k))

    def _escape(self):
        if self._menu:          # 下拉菜单开着时，Esc 只关菜单
            self._menu.close()
        else:
            self.close(None)

    def buttons(self, specs, pady=16):
        """specs: [(文字, 回调, 是否主按钮)]，从左到右，整体右对齐"""
        foot = tk.Frame(self.body, bg=BG)
        foot.pack(fill="x", pady=(self.s(pady), 0))
        for text, cmd, primary in reversed(specs):
            FlatButton(foot, text, cmd, self.k, primary=primary).pack(side="right", padx=(self.s(8), 0))
        return foot

    def close(self, result):
        if self._done:
            return
        self._done = True
        self.result = result
        self.tip.hide()
        if self._menu:
            self._menu.close()
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.after_idle(self.destroy)  # 不在按钮的点击事件中途销毁窗口

    def run(self, focus=None):
        style_titlebar(self)
        self.update_idletasks()
        x = (self.winfo_screenwidth() - self.winfo_reqwidth()) // 2
        y = max(0, (self.winfo_screenheight() - self.winfo_reqheight()) // 3)
        self.geometry(f"+{x}+{y}")
        self.attributes("-alpha", 0.0)
        self.deiconify()
        fade_in(self, 1.0, 120)
        self.grab_set()
        set_foreground(self)
        (focus or self).focus_force()
        self.master.wait_window(self)
        return self.result


class MessageDialog(ThemedDialog):
    def __init__(self, master, k, title, message, icon=None, icon_color=None,
                 buttons=(("好", True, True),)):
        super().__init__(master, k, title)
        s = self.s
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x")
        if icon:
            tk.Label(row, text=icon, font=(ICON_FONT, 20), fg=icon_color or MUTED, bg=BG).pack(
                side="left", anchor="n", padx=(0, s(12)))
        tk.Label(row, text=message, font=(FONT_UI, 10), fg=TEXT, bg=BG, justify="left",
                 wraplength=s(280)).pack(side="left", anchor="w")
        self.buttons([(text, (lambda v=value: self.close(v)), primary)
                      for text, value, primary in buttons], pady=20)
        default = next((v for _t, v, p in buttons if p), None)
        self.bind("<Return>", lambda e: self.close(default))


class TimeDialog(ThemedDialog):
    """输入一个 HH:MM 时间，validate(text) 返回错误信息或 None"""

    def __init__(self, master, k, title, message, initial, validate):
        super().__init__(master, k, title)
        s = self.s
        self.validate = validate
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x")
        tk.Label(row, text=I.CLOCK, font=(ICON_FONT, 16), fg=MUTED, bg=BG).pack(side="left", padx=(0, s(12)))
        tk.Label(row, text=message, font=(FONT_UI, 10), fg=TEXT, bg=BG).pack(side="left")
        self.var = tk.StringVar(value=initial)
        self.field = Field(row, self.var, k, width=6, bg=BG)
        self.field.pack(side="left", padx=(s(12), 0))
        self.err = tk.Label(self.body, text="", fg=RED, bg=BG, font=(FONT_UI, 9))
        self.err.pack(anchor="w", pady=(s(8), 0))
        self.var.trace_add("write", lambda *_: self.err.config(text=""))
        self.buttons([("取消", lambda: self.close(None), False), ("确定", self.ok, True)], pady=8)
        self.bind("<Return>", lambda e: self.ok())

    def ok(self):
        msg = self.validate(self.var.get())
        if msg:
            self.err.config(text=msg)
            self.field.set_error()
            return
        self.close(self.var.get().strip())

    def run(self, focus=None):
        self.after(50, lambda: self.field.entry.select_range(0, "end"))
        return super().run(focus=self.field.entry)


class SettingsDialog(ThemedDialog):
    def __init__(self, app):
        super().__init__(app.root, app.k, "设置")
        self.app = app
        k, s = self.k, self.s
        st = app.store
        cfg = st.settings
        now = datetime.now()
        self.ym = (now.year, now.month)
        mk = month_key(*self.ym)
        mon = self.ym[1]

        self.v_salary = tk.StringVar(value=fmt_num(cfg["monthly_salary"]) if cfg["monthly_salary"] else "")
        self.v_std = tk.StringVar(value=fmt_num(cfg["daily_std_hours"]))
        self.v_days = [tk.BooleanVar(value=i in cfg["work_weekdays"]) for i in range(7)]
        self.v_hol = tk.BooleanVar(value=bool(cfg["jp_holidays"]))
        th = st.target_hours.get(mk)
        self.v_target = tk.StringVar(value=fmt_num(th) if th else "")
        self.v_lunch_on = tk.BooleanVar(value=bool(cfg["lunch_enabled"]))
        self.v_lunch_a = tk.StringVar(value=cfg["lunch_start"])
        self.v_lunch_b = tk.StringVar(value=cfg["lunch_end"])
        oh = st.offset_hours.get(mk, 0.0)
        self.v_offset = tk.StringVar(value=fmt_hm(oh * 3600) if oh else "")
        self._auto_info = ""
        cur = cfg.get("currency") if cfg.get("currency") in CURRENCIES else "JPY"
        self.v_currency = tk.StringVar(value=cur)

        # 薪资
        card = self._section(I.WALLET, "薪资", first=True)
        self.sel_currency = Select(
            card, self, self.v_currency,
            [(code, f"{code}　{info[2]}　{info[0]}") for code, info in CURRENCIES.items()],
            k, command=self._on_currency)
        self._row(card, "币种", self.sel_currency, "只改变单位和显示方式，不做汇率换算；\n切换后请按新币种填写月薪")
        self.f_salary = Field(card, self.v_salary, k, width=12, suffix=cur_info(cur)[3],
                              suffix_room="USD")
        self._row(card, "月薪", self.f_salary)

        # 工时
        card = self._section(I.CLOCK, "工时")
        self.f_std = Field(card, self.v_std, k, width=5, suffix="h")
        self._row(card, "标准工时/天", self.f_std, "用来自动推算每月所定工时")
        days = tk.Frame(card, bg=CARD)
        for i, v in enumerate(self.v_days):
            DayPill(days, v, WEEKDAY_NAMES[i], k, command=self._update_hint).pack(
                side="left", padx=(0, s(4) if i < 6 else 0))
        self._row(card, "上班日", days)
        self._row(card, "祝日休息", Switch(card, self.v_hol, k, CARD, command=self._update_hint),
                  "日本的法定节假日不算工作日")
        self.f_target = Field(card, self.v_target, k, width=7, suffix="h")
        self._row(card, f"{mon}月所定工时", self.f_target, lambda: self._auto_info)
        self.f_offset = Field(card, self.v_offset, k, width=7, suffix="h", placeholder="0:00")
        self._row(card, f"{mon}月补录工时", self.f_offset,
                  "开始用本工具之前，这个月已经工作的时长\n例如 98:30 或 98.5")

        # 午休
        card = self._section(I.CAFE, "午休")
        lunch = tk.Frame(card, bg=CARD)
        Switch(lunch, self.v_lunch_on, k, CARD, command=self._update_lunch).pack(side="left")
        self.f_la = Field(lunch, self.v_lunch_a, k, width=5)
        self.f_la.pack(side="left", padx=(s(16), 0))
        tk.Label(lunch, text="–", bg=CARD, fg=MUTED, font=(FONT_UI, 10)).pack(side="left", padx=s(8))
        self.f_lb = Field(lunch, self.v_lunch_b, k, width=5)
        self.f_lb.pack(side="left")
        self._row(card, "不计薪", lunch, "这段时间即使在上班状态也不计工资")

        # 预览：¥1,454/h  ¥24.2/min  ¥0.40/s
        pv_card = Card(self.body, k, padx=16, pady=12)
        pv_card.pack(fill="x", pady=(s(16), 0))
        pv = pv_card.inner
        self.pv = {}
        for i, (key, unit) in enumerate((("h", "/h"), ("m", "/min"), ("s", "/s"))):
            pv.columnconfigure(i, weight=1, uniform="pv")
            col = tk.Frame(pv, bg=CARD)
            col.grid(row=0, column=i, sticky="w")
            self.pv[key] = tk.Label(col, text="—", bg=CARD, fg=GOLD, font=(FONT_NUM, 15, "bold"))
            self.pv[key].pack(side="left", anchor="s")
            tk.Label(col, text=unit, bg=CARD, fg=MUTED, font=(FONT_NUM, 10)).pack(
                side="left", anchor="s", pady=(0, s(3)))

        self.lbl_err = tk.Label(self.body, text="", bg=BG, fg=RED, font=(FONT_UI, 9))
        self.lbl_err.pack(anchor="w", pady=(s(8), 0))
        self.buttons([("取消", lambda: self.close(None), False), ("保存", self.on_save, True)], pady=4)

        for v in (self.v_salary, self.v_std, self.v_target):
            v.trace_add("write", lambda *_: self._update_hint())
        for v in (self.v_salary, self.v_std, self.v_target, self.v_offset,
                  self.v_lunch_a, self.v_lunch_b, *self.v_days):
            v.trace_add("write", lambda *_: self.lbl_err.config(text=""))
        self._update_hint()
        self._update_lunch()
        self.bind("<Return>", lambda e: self.on_save())

    def run(self, focus=None):
        return super().run(focus=self.f_salary.entry)

    # ---- 布局：区块标题与卡片间距 8，区块之间 16，行间距 8
    def _section(self, icon, title, first=False):
        s = self.s
        head = tk.Frame(self.body, bg=BG)
        head.pack(anchor="w", pady=(0 if first else s(16), s(8)))
        tk.Label(head, text=icon, bg=BG, fg=SECTION, font=(ICON_FONT, 10)).pack(side="left", padx=(0, s(8)))
        tk.Label(head, text=title, bg=BG, fg=SECTION, font=(FONT_UI, 9, "bold")).pack(side="left")
        card = Card(self.body, self.k, padx=16, pady=8)
        card.pack(fill="x")
        inner = card.inner
        inner.columnconfigure(0, minsize=s(128))
        inner._row = 0
        return inner

    def _row(self, card, label, widget, info=None):
        s = self.s
        r = card._row
        lf = tk.Frame(card, bg=CARD)
        lf.grid(row=r, column=0, sticky="w", pady=s(4))
        tk.Label(lf, text=label, bg=CARD, fg=TEXT, font=(FONT_UI, 10)).pack(side="left")
        if info:
            ic = tk.Label(lf, text=I.INFO, bg=CARD, fg=PLACEHOLDER, font=(ICON_FONT, 9), cursor="question_arrow")
            ic.pack(side="left", padx=(s(6), 0))
            self.tip.bind_widget(ic, info)
        widget.grid(row=r, column=1, sticky="w", pady=s(4))
        card._row += 1

    def _weekdays(self):
        return [i for i, v in enumerate(self.v_days) if v.get()]

    def _update_lunch(self):
        on = self.v_lunch_on.get()
        self.f_la.set_enabled(on)
        self.f_lb.set_enabled(on)

    def _update_hint(self):
        st = self.app.store
        days = st.workdays(*self.ym, weekdays=self._weekdays(), use_hol=self.v_hol.get())
        try:
            std = float(self.v_std.get())
        except ValueError:
            std = 0
        auto = round(days * std, 2)
        self.f_target.set_placeholder(fmt_num(auto) if auto else "")
        self._auto_info = f"留空则自动计算：{days} 个工作日 × {fmt_num(std)}h = {fmt_num(auto)}h"
        try:
            salary = float(self.v_salary.get() or 0)
            per_hour = salary / (parse_hours(self.v_target.get()) or auto)
            code = self.v_currency.get()
            self.pv["h"].config(text=fmt_money(per_hour, code))
            self.pv["m"].config(text=fmt_rate(per_hour / 60, code))
            self.pv["s"].config(text=fmt_rate(per_hour / 3600, code))
        except (ValueError, ZeroDivisionError):
            for v in self.pv.values():
                v.config(text="—")

    def _on_currency(self):
        self.f_salary.set_suffix(cur_info(self.v_currency.get())[3])
        self._update_hint()

    def _err(self, msg, field=None):
        self.lbl_err.config(text=msg)
        if field:
            field.set_error()

    def on_save(self):
        self.lbl_err.config(text="")
        try:
            salary = float(self.v_salary.get() or 0)
            assert salary >= 0
        except (ValueError, AssertionError):
            return self._err("月薪请填一个不小于 0 的数字", self.f_salary)
        try:
            std = float(self.v_std.get())
            assert 0 < std <= 24
        except (ValueError, AssertionError):
            return self._err("标准工时请填 0~24 之间的数字", self.f_std)
        weekdays = self._weekdays()
        if not weekdays:
            return self._err("至少要选一个上班日")
        try:
            target = parse_hours(self.v_target.get())
            assert 0 <= target <= 744
        except (ValueError, AssertionError):
            return self._err("所定工时请填小时数，如 160 或 152:30", self.f_target)
        try:
            offset = parse_hours(self.v_offset.get())
            assert offset >= 0
        except (ValueError, AssertionError):
            return self._err("补录工时请填小时数，如 98:30 或 98.5", self.f_offset)
        lunch_on = self.v_lunch_on.get()
        try:
            la, lb = parse_hm(self.v_lunch_a.get()), parse_hm(self.v_lunch_b.get())
            assert lb > la
        except Exception:
            if lunch_on:
                return self._err("午休时间格式为 HH:MM，且结束要晚于开始", self.f_la)
            la, lb = parse_hm(DEFAULT_SETTINGS["lunch_start"]), parse_hm(DEFAULT_SETTINGS["lunch_end"])

        st = self.app.store
        mk = month_key(*self.ym)
        st.settings.update({
            "monthly_salary": salary,
            "daily_std_hours": std,
            "work_weekdays": weekdays,
            "jp_holidays": self.v_hol.get(),
            "lunch_enabled": lunch_on,
            "lunch_start": la.strftime("%H:%M"),
            "lunch_end": lb.strftime("%H:%M"),
            "currency": self.v_currency.get(),
        })
        set_currency(self.v_currency.get())
        for d, key, v in ((st.target_hours, mk, target), (st.offset_hours, mk, offset)):
            if v:
                d[key] = v
            else:
                d.pop(key, None)
        st.save()
        self.close(True)


# ---------------------------------------------------------------- 系统托盘图标（Windows）
if sys.platform == "win32":
    import ctypes.wintypes as wt

    _u32 = ctypes.WinDLL("user32", use_last_error=True)
    _g32 = ctypes.WinDLL("gdi32", use_last_error=True)
    _sh32 = ctypes.WinDLL("shell32", use_last_error=True)
    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
    H = ctypes.c_void_p

    class WNDCLASSW(ctypes.Structure):
        _fields_ = [("style", wt.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int), ("hInstance", H), ("hIcon", H), ("hCursor", H),
                    ("hbrBackground", H), ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR)]

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD), ("Data4", ctypes.c_ubyte * 8)]

    class NOTIFYICONDATAW(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT), ("uFlags", wt.UINT),
                    ("uCallbackMessage", wt.UINT), ("hIcon", H), ("szTip", wt.WCHAR * 128),
                    ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD), ("szInfo", wt.WCHAR * 256),
                    ("uVersion", wt.UINT), ("szInfoTitle", wt.WCHAR * 64), ("dwInfoFlags", wt.DWORD),
                    ("guidItem", GUID), ("hBalloonIcon", H)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                    ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                    ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                    ("biClrImportant", wt.DWORD)]

    class ICONINFO(ctypes.Structure):
        _fields_ = [("fIcon", wt.BOOL), ("xHotspot", wt.DWORD), ("yHotspot", wt.DWORD),
                    ("hbmMask", H), ("hbmColor", H)]

    def _sig(dll, name, res, *args):
        f = getattr(dll, name)
        f.restype, f.argtypes = res, list(args)
        return f

    DefWindowProcW = _sig(_u32, "DefWindowProcW", LRESULT, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
    RegisterClassW = _sig(_u32, "RegisterClassW", wt.ATOM, ctypes.POINTER(WNDCLASSW))
    CreateWindowExW = _sig(_u32, "CreateWindowExW", wt.HWND, wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                           ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.HWND, H, H, H)
    DestroyWindow = _sig(_u32, "DestroyWindow", wt.BOOL, wt.HWND)
    RegisterWindowMessageW = _sig(_u32, "RegisterWindowMessageW", wt.UINT, wt.LPCWSTR)
    GetCursorPos = _sig(_u32, "GetCursorPos", wt.BOOL, ctypes.POINTER(wt.POINT))
    GetSystemMetrics = _sig(_u32, "GetSystemMetrics", ctypes.c_int, ctypes.c_int)
    GetDC = _sig(_u32, "GetDC", H, wt.HWND)
    ReleaseDC = _sig(_u32, "ReleaseDC", ctypes.c_int, wt.HWND, H)
    DrawTextW = _sig(_u32, "DrawTextW", ctypes.c_int, H, wt.LPCWSTR, ctypes.c_int, ctypes.POINTER(wt.RECT), wt.UINT)
    CreateIconIndirect = _sig(_u32, "CreateIconIndirect", H, ctypes.POINTER(ICONINFO))
    DestroyIcon = _sig(_u32, "DestroyIcon", wt.BOOL, H)
    GetModuleHandleW = _sig(_k32, "GetModuleHandleW", H, wt.LPCWSTR)
    CreateCompatibleDC = _sig(_g32, "CreateCompatibleDC", H, H)
    DeleteDC = _sig(_g32, "DeleteDC", wt.BOOL, H)
    CreateDIBSection = _sig(_g32, "CreateDIBSection", H, H, ctypes.POINTER(BITMAPINFOHEADER), wt.UINT,
                            ctypes.POINTER(ctypes.c_void_p), H, wt.DWORD)
    CreateBitmap = _sig(_g32, "CreateBitmap", H, ctypes.c_int, ctypes.c_int, wt.UINT, wt.UINT, ctypes.c_void_p)
    SelectObject = _sig(_g32, "SelectObject", H, H, H)
    DeleteObject = _sig(_g32, "DeleteObject", wt.BOOL, H)
    CreateFontW = _sig(_g32, "CreateFontW", H, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                       ctypes.c_int, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD, wt.DWORD,
                       wt.DWORD, wt.DWORD, wt.LPCWSTR)
    SetTextColor = _sig(_g32, "SetTextColor", wt.DWORD, H, wt.DWORD)
    SetBkMode = _sig(_g32, "SetBkMode", ctypes.c_int, H, ctypes.c_int)
    GdiFlush = _sig(_g32, "GdiFlush", wt.BOOL)
    Shell_NotifyIconW = _sig(_sh32, "Shell_NotifyIconW", wt.BOOL, wt.DWORD, ctypes.POINTER(NOTIFYICONDATAW))

    def make_tray_icon(size, fill="#5b5fc7", glyph="¥", pixels_only=False):
        """画一个 Teams 紫圆角方块 + 白色 ¥ 的图标（抗锯齿，带透明通道）。
        pixels_only=True 时返回 BGRA 像素字节（打包时用来生成 .ico 文件）"""
        bmi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), size, -size, 1, 32, 0, 0, 0, 0, 0, 0)
        hdc = GetDC(None)
        mdc = CreateCompatibleDC(hdc)
        bits = ctypes.c_void_p()
        hbm = CreateDIBSection(mdc, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        old = SelectObject(mdc, hbm)
        # 先用 GDI 把白色文字画在黑底上，得到文字的灰度覆盖率
        font = CreateFontW(-int(size * 0.78), 0, 0, 0, 700, 0, 0, 0, 1, 0, 0, 4, 0, "Segoe UI")
        old_font = SelectObject(mdc, font)
        SetBkMode(mdc, 1)
        SetTextColor(mdc, 0x00FFFFFF)
        rc = wt.RECT(0, 0, size, size + max(1, size // 16))
        DrawTextW(mdc, glyph, -1, ctypes.byref(rc), 0x1 | 0x4 | 0x20)
        GdiFlush()
        buf = (ctypes.c_ubyte * (size * size * 4)).from_address(bits.value)
        F = _rgb(fill)
        half, rad = size / 2, size * 0.24
        for y in range(size):
            for x in range(size):
                i = (y * size + x) * 4
                t = buf[i + 1] / 255.0
                a = _cov(_sdf_rrect(x + 0.5 - half, y + 0.5 - half, half, half, rad))
                r, g, b = (F[j] + (255 - F[j]) * t for j in range(3))
                buf[i], buf[i + 1], buf[i + 2], buf[i + 3] = round(b), round(g), round(r), round(a * 255)
        SelectObject(mdc, old_font)
        DeleteObject(font)
        SelectObject(mdc, old)
        if pixels_only:
            data = bytes(buf)
            DeleteObject(hbm)
            DeleteDC(mdc)
            ReleaseDC(None, hdc)
            return data
        mask = CreateBitmap(size, size, 1, 1, None)
        info = ICONINFO(True, 0, 0, mask, hbm)
        hicon = CreateIconIndirect(ctypes.byref(info))
        DeleteObject(mask)
        DeleteObject(hbm)
        DeleteDC(mdc)
        ReleaseDC(None, hdc)
        return hicon

    class TrayIcon:
        """通知区域（右下角）图标。鼠标事件放进队列，由主循环处理，避免在窗口过程里直接操作 Tk"""
        WM_TRAY = 0x8000 + 1
        _cls_registered = False

        def __init__(self, tip):
            self.events = []
            self._proc = WNDPROC(self._wndproc)  # 必须持有引用
            self.taskbar_created = RegisterWindowMessageW("TaskbarCreated")
            hinst = GetModuleHandleW(None)
            cls_name = "SalaryTickerTrayWnd"
            if not TrayIcon._cls_registered:
                wc = WNDCLASSW()
                wc.lpfnWndProc = self._proc
                wc.hInstance = hinst
                wc.lpszClassName = cls_name
                RegisterClassW(ctypes.byref(wc))
                TrayIcon._cls_registered = True
            self.hwnd = CreateWindowExW(0, cls_name, APP_NAME, 0, 0, 0, 0, 0, None, None, hinst, None)
            self.hicon = make_tray_icon(GetSystemMetrics(49) or 16)  # SM_CXSMICON
            self.nid = NOTIFYICONDATAW()
            self.nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            self.nid.hWnd = self.hwnd
            self.nid.uID = 1
            self.nid.uFlags = 0x1 | 0x2 | 0x4  # NIF_MESSAGE | NIF_ICON | NIF_TIP
            self.nid.uCallbackMessage = self.WM_TRAY
            self.nid.hIcon = self.hicon
            self.nid.szTip = tip[:127]
            self.added = bool(Shell_NotifyIconW(0, ctypes.byref(self.nid)))  # NIM_ADD

        def _wndproc(self, hwnd, msg, wparam, lparam):
            if msg == self.WM_TRAY:
                ev = lparam & 0xFFFF
                if ev in (0x0205, 0x007B):     # WM_RBUTTONUP / WM_CONTEXTMENU
                    self.events.append("menu")
                elif ev == 0x0202:             # WM_LBUTTONUP
                    self.events.append("click")
                return 0
            if msg == self.taskbar_created and self.taskbar_created:   # 资源管理器重启后重新添加
                self.added = bool(Shell_NotifyIconW(0, ctypes.byref(self.nid)))
                return 0
            return DefWindowProcW(hwnd, msg, wparam, lparam)

        def set_tip(self, tip):
            tip = tip[:127]
            if tip != self.nid.szTip and self.added:
                self.nid.szTip = tip
                self.nid.uFlags = 0x4
                Shell_NotifyIconW(1, ctypes.byref(self.nid))  # NIM_MODIFY
                self.nid.uFlags = 0x1 | 0x2 | 0x4

        def remove(self):
            if self.added:
                Shell_NotifyIconW(2, ctypes.byref(self.nid))  # NIM_DELETE
                self.added = False
            if self.hicon:
                DestroyIcon(self.hicon)
                self.hicon = None
            if self.hwnd:
                DestroyWindow(self.hwnd)
                self.hwnd = None

    def cursor_pos():
        p = wt.POINT()
        GetCursorPos(ctypes.byref(p))
        return p.x, p.y
else:
    TrayIcon = None


# ---------------------------------------------------------------- 悬浮窗
class App:
    # 布局（逻辑像素）：外边距 12，图标按钮 24，主按钮 36，控件圆角 R_CTRL
    W, H = 264, 140
    PAD = 12
    THEME_ANIM_SEC = 0.45

    def __init__(self):
        self.store = Store()
        mode = self.store.settings.get("theme")
        self.mode = mode if mode in THEME_MODES else "dark"   # 浅色 / 深色 / 跟随系统
        self.eff = resolve_theme(self.mode)                   # 实际使用的配色
        apply_theme(self.eff)
        set_currency(self.store.settings.get("currency"))
        self._money_fit = (None, 24)   # (文字长度+币种, 字号)：大数字放不下时自动缩小
        self._closing = False
        self._menu = None
        self._modal = False
        self._anim = None          # 主题动画参数
        self._theme_e = None       # 动画进度：(旧模式, 新模式, 进度)
        self._last_sys_check = 0.0
        self._last_tray_tip = 0.0
        self._hover = set()
        self._drag = None
        self._menu_closed_at = 0.0
        self._last_toggle = 0.0
        self._last_refresh = 0.0
        self.visible = True

        self.root = root = tk.Tk()
        root.title(APP_NAME)
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.config(bg=BG)
        init_fonts(root)

        self.k = root.winfo_fpixels("1i") / 96.0  # 高分屏缩放
        self.tip = Tooltip(root, self.k)
        w, h = self.s(self.W), self.s(self.H)
        x, y = self._initial_pos(w, h)
        root.geometry(f"{w}x{h}+{x}+{y}")

        self.c = c = tk.Canvas(root, width=w, height=h, bg=BG, highlightthickness=0, bd=0)
        c.pack()
        self._build()
        self._paint()

        c.bind("<ButtonPress-1>", self._drag_start)
        c.bind("<B1-Motion>", self._drag_move)
        c.bind("<ButtonRelease-1>", self._drag_end)
        c.bind("<ButtonRelease-3>", lambda e: self.show_menu(e.x_root, e.y_root))

        self.tray = None
        if TrayIcon:
            try:
                self.tray = TrayIcon(APP_NAME)
            except Exception:
                self.tray = None

        root.after(300, self._startup_checks)
        self._tick()

    # ---- 布局
    def s(self, v):
        return int(round(v * self.k))

    def _initial_pos(self, w, h):
        pos = self.store.window_pos
        # 上次的位置还在某个显示器上就沿用（支持副屏）；否则放到主屏右上角
        if pos and work_area(self.root, pos[0] + w // 2, pos[1] + h // 2, nearest=False):
            left, top, right, bottom = work_area(self.root, pos[0] + w // 2, pos[1] + h // 2)
            return max(left, min(pos[0], right - w)), max(top, min(pos[1], bottom - h))
        left, top, right, bottom = work_area(self.root, 0, 0)
        return right - w - self.s(24), top + self.s(80)

    def _text(self, x, y, **kw):
        return self.c.create_text(self.s(x), self.s(y), **kw)

    def _reg(self, item, **colors):
        """登记一个文字的颜色（值是主题里的颜色名），换主题时统一重画"""
        self._colored.append((item, colors))
        return item

    def _build(self):
        c, s, W, P = self.c, self.s, self.W, self.PAD
        self._colored = []
        self._last = {}
        tip = self.tip.bind_canvas

        # 第 1 行（中心 y=24）：状态 + 图标按钮
        self.ring = AAShape(c, s(19), s(24), 8, 8, 4, anchor="center")
        self._ring_on = False
        self.dot = AAShape(c, s(19), s(24), s(8), s(8), s(4), anchor="center", tags=("status",))
        self.t_status = self._text(30, 24, anchor="w", font=(FONT_NUM, 10), tags=("status",))
        tip(c, "status", self._status_tip)
        self._icons = {}
        right = W - P
        for i, (name, glyphs, cmd, tip_text, size) in enumerate((
                ("close", (I.CLOSE,), self.quit, "退出", 8),
                ("more", (I.MORE,), self.show_menu_below, "更多", 10),
                ("gear", (I.SETTINGS,), self.open_settings, "设置", 10),
                ("theme", (I.SUN, I.MOON, I.SYSTEM), self.toggle_theme,
                 lambda: f"主题：{THEME_NAMES[self.mode]}（点击切换）", 10))):
            self._icon_btn(name, right - 12 - i * 26, 24, glyphs, cmd, tip_text, size)

        # 第 2 行（中心 y=58）：本月已赚 + 打卡按钮（36×36）
        self.t_money = self._reg(self._text(P, 58, anchor="w", font=(FONT_NUM, 24, "bold"),
                                            tags=("money",)), fill="GOLD")
        self.t_money_dec = self._reg(self._text(0, 62, anchor="w", font=(FONT_NUM, 12, "bold"),
                                                tags=("money",)), fill="GOLD")
        tip(c, "money", "本月已赚")
        self.btn = AAShape(c, s(right - 36), s(40), s(36), s(36), s(R_CTRL), tags=("btn", "main"))
        self.btn_glyph = self._text(right - 18, 58, font=(ICON_FONT, 13), fill="white", tags=("btn", "main"))
        c.tag_bind("main", "<Enter>", lambda e: self._set_hover("main", True))
        c.tag_bind("main", "<Leave>", lambda e: self._set_hover("main", False))
        c.tag_bind("main", "<ButtonRelease-1>", lambda e: self.toggle() if self._released_on("main", e) else None)
        tip(c, "main", lambda: "下班打卡" if self.store.active else "上班打卡")

        # 第 3 行（y=92）：今日工时 · 今日收入 · 每秒
        self._reg(self._text(19, 92, text=I.STOPWATCH, font=(ICON_FONT, 10), tags=("today_h",)), fill="MUTED")
        self.t_today_h = self._reg(self._text(31, 92, anchor="w", font=(FONT_NUM, 10), tags=("today_h",)),
                                   fill="TEXT")
        tip(c, "today_h", "今日工时")
        self.t_today_m = self._reg(self._text(0, 92, anchor="w", font=(FONT_NUM, 10), tags=("today_m",)),
                                   fill="GREEN")
        tip(c, "today_m", "今日收入")
        self.t_rate = self._reg(self._text(right, 92, anchor="e", font=(FONT_NUM, 9), tags=("rate",)),
                                fill="MUTED")
        tip(c, "rate", lambda: "每秒收入" if self.store.settings["monthly_salary"] > 0 else "设置月薪后开始计算")

        # 第 4 行（y=112）：本月工时 / 所定工时 · 剩余
        self._reg(self._text(19, 112, text=I.CALENDAR, font=(ICON_FONT, 10), tags=("month_h",)), fill="MUTED")
        self.t_month_h = self._reg(self._text(31, 112, anchor="w", font=(FONT_NUM, 10), tags=("month_h",)),
                                   fill="TEXT")
        tip(c, "month_h", "本月工时 / 所定工时")
        self.t_left = self._text(right, 112, anchor="e", font=(FONT_NUM, 10), tags=("left",))
        self.i_flag = self._text(0, 112, anchor="e", text=I.FLAG, font=(ICON_FONT, 9), tags=("left",))
        tip(c, "left", lambda: self._left_tip)
        self._left_tip = ""

        # 进度条（y=126，高 4，两端全圆角）
        self.track = AAShape(c, s(P), s(126), s(W - 2 * P), s(4), s(2))
        self.bar = AAShape(c, s(P), s(126), s(4), s(4), s(2))

    def _icon_btn(self, name, x, y, glyphs, cmd, tip_text, size=10):
        c, s = self.c, self.s
        tag = f"icon_{name}"
        bg = AAShape(c, s(x - 12), s(y - 12), s(24), s(24), s(R_CTRL), tags=("btn", tag))
        items = [self._text(x, y, text=g, font=(ICON_FONT, size), tags=("btn", tag)) for g in glyphs]
        self._icons[name] = {"bg": bg, "glyphs": items, "x": x, "y": y}
        c.tag_bind(tag, "<Enter>", lambda e: self._set_hover(name, True))
        c.tag_bind(tag, "<Leave>", lambda e: self._set_hover(name, False))
        c.tag_bind(tag, "<ButtonRelease-1>", lambda e: cmd() if self._released_on(tag, e) else None)
        self.tip.bind_canvas(c, tag, tip_text)

    def _released_on(self, tag, e):
        """松开鼠标时指针仍在按钮上才算点击（按下后移开再松开 = 取消）"""
        bb = self.c.bbox(tag)
        return bool(bb) and bb[0] <= e.x <= bb[2] and bb[1] <= e.y <= bb[3]

    def _cfg(self, item, **kw):
        """只在内容变化时才更新画布元素，减少无谓重绘"""
        if self._last.get(item) != kw:
            self._last[item] = kw
            self.c.itemconfig(item, **kw)

    def _xy(self, item, x, y):
        key = ("xy", item)
        if self._last.get(key) != (x, y):
            self._last[key] = (x, y)
            self.c.coords(item, x, y)

    def _set_hover(self, name, on):
        (self._hover.add if on else self._hover.discard)(name)
        if name == "main":
            self._paint_button()
        else:
            self._paint_icons()

    # ---- 着色
    def _paint(self):
        g = globals()
        self.root.config(bg=BG)
        self.c.config(bg=BG)
        for item, colors in self._colored:
            self.c.itemconfig(item, **{opt: g[key] for opt, key in colors.items()})
        self.track.paint(TRACK, BG)
        if sys.platform == "win32" and not getattr(self, "_root_hwnd", None):
            self._root_hwnd = _hwnd(self.root)
        style_popup(self.root, BORDER, getattr(self, "_root_hwnd", None))
        self._paint_icons()
        self._paint_button()

    def _paint_icons(self):
        c, s = self.c, self.s
        for name, ic in self._icons.items():
            hov = name in self._hover
            ic["bg"].paint(ICON_HOVER if hov else BG, BG)
            fg = TEXT if hov else MUTED
            if name != "theme":
                c.itemconfig(ic["glyphs"][0], fill=fg)
                continue
            # 主题按钮显示当前模式的图标：太阳=浅色，月亮=深色，显示器=跟随系统
            glyph = dict(zip(THEME_MODES, ic["glyphs"]))
            x, y = s(ic["x"]), s(ic["y"])
            for item in ic["glyphs"]:
                c.itemconfig(item, state="hidden")
            if self._theme_e is None or self._theme_e[0] == self._theme_e[1]:
                c.itemconfig(glyph[self.mode], fill=fg, state="normal")
                c.coords(glyph[self.mode], x, y)
            else:
                # 动画：旧图标往上淡出，新图标从下面淡入
                old_mode, new_mode, e = self._theme_e
                old, new = glyph[old_mode], glyph[new_mode]
                bg = ICON_HOVER if hov else BG
                c.itemconfig(old, state="normal", fill=mix(fg, bg, min(1.0, e * 2)))
                c.itemconfig(new, state="normal", fill=mix(bg, fg, max(0.0, e * 2 - 1)))
                c.coords(old, x, y - s(7) * e)
                c.coords(new, x, y + s(7) * (1 - e))

    def _paint_button(self):
        hov = "main" in self._hover
        if self.store.active:
            self.btn.paint(BTN_OUT_HOVER if hov else BTN_OUT, BG)
            self._cfg(self.btn_glyph, text=I.STOP)
        else:
            self.btn.paint(BTN_IN_HOVER if hov else BTN_IN, BG)
            self._cfg(self.btn_glyph, text=I.PLAY)

    # ---- 刷新
    def _tick(self):
        """数据每 0.1 秒刷新；计薪中的呼吸光圈 20 帧/秒；没在计薪时整体降到 10 次/秒"""
        if self._closing:
            return
        try:
            self._handle_tray()
            now = perf_counter()
            if now - self._last_refresh >= 0.095:
                self._last_refresh = now
                self.refresh()
            self._animate_ring()
            self._check_system_theme()
        finally:
            if not self._closing:
                self.root.after(50 if self._ring_on and self.visible else 100, self._tick)

    def _animate_ring(self):
        if not (self._ring_on and self.visible):
            self.ring.show(False)
            return
        # 光圈动画量化成 24 帧循环，图片进缓存后不再重复计算
        p = int((perf_counter() % 1.6) / 1.6 * 24) / 24
        s = self.s
        d = s(8) + round(s(12) * p)
        self.ring.paint(BG, BG, mix(GREEN, BG, p), bw=max(1.0, 1.4 * self.k), w=d, h=d, r=d / 2)
        self.ring.show(True)

    def _handle_tray(self):
        if not self.tray:
            return
        while self.tray.events:
            ev = self.tray.events.pop(0)
            if ev == "menu":
                self.show_menu(*cursor_pos())
            elif ev == "click":
                self.set_visible(not self.visible)
        now = perf_counter()
        if now - self._last_tray_tip > 2.0:
            self._last_tray_tip = now
            month_money, today_money, *_ = self.store.totals(datetime.now())
            self.tray.set_tip(f"{APP_NAME}\n本月 {fmt_money(month_money)}　今日 +{fmt_money(today_money)}")

    def _check_system_theme(self):
        """跟随系统模式下，每秒看一次 Windows 的浅色/深色设置，变了就渐变过去"""
        if self.mode != "system" or self._anim:
            return
        now = perf_counter()
        if now - self._last_sys_check < 1.0:
            return
        self._last_sys_check = now
        if system_theme() != self.eff:
            self._start_theme_anim("system")

    def _status_tip(self):
        act = self.store.active
        if act and self.store.in_lunch(datetime.now()):
            return "午休中，暂停计薪"
        if act:
            return f"{act[0].strftime('%H:%M')} 上班打卡，计薪中"
        return ""

    def _fit_money(self, txt):
        """本月金额大字的字号：默认 24，放不下（会碰到打卡按钮）时逐级缩小。只在位数/币种变化时重新计算"""
        key = (len(txt), CURRENCY)
        if self._money_fit[0] == key:
            return self._money_fit[1]
        limit = self.s(self.W - 2 * self.PAD - 36 - 8)   # 左边距到打卡按钮左侧留 8
        size = 24
        for size in (24, 22, 20, 18, 16, 14):
            w = (tkfont.Font(root=self.root, font=(FONT_NUM, size, "bold")).measure(txt)
                 + tkfont.Font(root=self.root, font=(FONT_NUM, round(size / 2), "bold")).measure(".00"))
            if w <= limit:
                break
        self._money_fit = (key, size)
        return size

    def refresh(self):
        if not self.visible and not self._anim:
            return
        now = datetime.now()
        st = self.store
        c, s, W, P = self.c, self.s, self.W, self.PAD
        month_money, today_money, today_secs, month_secs = st.totals(now)
        act = st.active
        lunch = bool(act and st.in_lunch(now))

        # 状态
        if lunch:
            status, color = "午休", AMBER
        elif act:
            status, color = act[0].strftime("%H:%M"), GREEN
        elif today_secs > 0:
            status, color = "已下班", GRAY
        else:
            status, color = "未上班", GRAY
        self.dot.paint(color, BG)
        self._cfg(self.t_status, text=status, fill=TEXT if act and not lunch else MUTED)
        self._ring_on = bool(act and not lunch)   # 计薪中：绿点向外扩散的呼吸光圈

        # 本月已赚：整数大字 + 两位小数小字
        money_txt = fmt_int(month_money)
        dec = int((month_money - math.floor(month_money + 1e-9)) * 100) % 100
        size = self._fit_money(money_txt)
        self._cfg(self.t_money, text=money_txt, font=(FONT_NUM, size, "bold"))
        self._cfg(self.t_money_dec, text=f".{dec:02d}", font=(FONT_NUM, round(size / 2), "bold"))
        bb = c.bbox(self.t_money)
        if bb:
            self._xy(self.t_money_dec, bb[2] + s(1), s(58 + 4 * size / 24))

        # 今日
        self._cfg(self.t_today_h, text=fmt_hms(today_secs))
        bb = c.bbox(self.t_today_h)
        self._cfg(self.t_today_m, text=f"+{fmt_money(today_money)}")
        if bb:
            self._xy(self.t_today_m, bb[2] + s(8), s(92))
        if st.settings["monthly_salary"] > 0:
            self._cfg(self.t_rate, text=f"{fmt_rate(st.rate(now.year, now.month))}/s")
        else:
            self._cfg(self.t_rate, text="未设置月薪")

        # 本月工时
        target = st.target(now.year, now.month)
        self._cfg(self.t_month_h, text=f"{fmt_hm(month_secs)} / {fmt_num(round(target, 2))}h")
        left = target * 3600 - month_secs
        over = left <= 0
        self._cfg(self.t_left, text=f"+{fmt_hm(-left)}" if over else fmt_hm(left),
                  fill=AMBER if over else MUTED)
        self._left_tip = "超出所定工时" if over else "距离所定工时还差"
        bb = c.bbox(self.t_left)
        if bb:
            self._xy(self.i_flag, bb[0] - s(4), s(112))
        self._cfg(self.i_flag, fill=AMBER if over else MUTED)
        frac = min(1.0, month_secs / (target * 3600))
        self.bar.paint(AMBER if over else ACCENT, TRACK, w=max(s(4), round(s(W - 2 * P) * frac)))

        self._paint_button()

    # ---- 主题切换（颜色渐变动画）
    def toggle_theme(self):
        """按钮循环切换：浅色 → 深色 → 跟随系统 → 浅色"""
        nxt = THEME_MODES[(THEME_MODES.index(self.mode) + 1) % len(THEME_MODES)]
        self.set_theme(nxt)

    def set_theme(self, mode):
        # 在点击事件处理完之后再开始动画
        self.root.after_idle(self._start_theme_anim, mode)

    def _start_theme_anim(self, mode):
        if self._closing or self._anim:
            return
        old_mode, old_eff = self.mode, self.eff
        new_eff = resolve_theme(mode)
        if mode != old_mode:
            self.mode = mode
            self.store.settings["theme"] = mode
            self.store.save()
        if mode == old_mode and new_eff == old_eff:
            return
        self.eff = new_eff
        self._anim = (old_eff, new_eff, old_mode, mode, perf_counter())
        self._anim_step()

    def _anim_step(self):
        if self._closing:
            return
        src, dst, old_mode, new_mode, t0 = self._anim
        t = min(1.0, (perf_counter() - t0) / self.THEME_ANIM_SEC)
        e = ease_in_out(t)
        a, b = THEMES[src], THEMES[dst]
        globals().update({key: mix(a[key], b[key], e) for key in a if key != "DARK"})
        self._theme_e = (old_mode, new_mode, e)
        self._paint()
        self.refresh()
        if t < 1.0:
            self.root.after(15, self._anim_step)
        else:
            apply_theme(dst)
            self._anim = self._theme_e = None
            self._paint()
            self.refresh()

    # ---- 动作
    def toggle(self):
        # 防抖：双击不会变成“上班后立刻下班”
        now = perf_counter()
        if now - self._last_toggle < 0.6:
            return
        self._last_toggle = now
        if self.store.active:
            self.store.clock_out()
        else:
            self.store.clock_in()
        self.refresh()

    def set_visible(self, on):
        if on == self.visible or self._closing:
            return
        self.visible = on
        self.tip.hide()
        if on:
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            self.refresh()
        else:
            self.root.withdraw()

    def _run_modal(self, dlg_factory):
        if self._modal or self._closing:
            return None
        self._modal = True
        self.tip.hide()
        try:
            return dlg_factory().run()
        finally:
            self._modal = False

    def open_settings(self):
        if self._anim:
            return
        self._run_modal(lambda: SettingsDialog(self))
        if not self._closing:
            self.refresh()

    def edit_clock_in(self):
        act = self.store.active
        if not act:
            return
        prev = self.store.sessions[-2] if len(self.store.sessions) > 1 else None

        def validate(text):
            try:
                new = datetime.combine(act[0].date(), parse_hm(text))
            except Exception:
                return "格式为 HH:MM，例如 09:00"
            if new > datetime.now():
                return "不能晚于现在"
            if prev and prev[1] and new < prev[1]:
                return f"不能早于上次下班 {prev[1].strftime('%H:%M')}"
            return None

        res = self._run_modal(lambda: TimeDialog(
            self.root, self.k, "修改上班时间", f"{act[0].strftime('%m/%d')} 上班",
            act[0].strftime("%H:%M"), validate))
        if res and self.store.active is act:
            act[0] = datetime.combine(act[0].date(), parse_hm(res))
            self.store.save()
            self.refresh()

    def _startup_checks(self):
        st = self.store
        if st.settings["monthly_salary"] <= 0:
            self.open_settings()
            if self._closing:
                return
        act = st.active
        if act and act[0].date() < date.today():
            guess = act[0] + timedelta(hours=float(st.settings["daily_std_hours"]),
                                       seconds=st.lunch_seconds())
            guess = min(guess, datetime.now()).replace(microsecond=0)
            ok = self._run_modal(lambda: MessageDialog(
                self.root, self.k, "忘记下班打卡？",
                f"{act[0].strftime('%m/%d %H:%M')} 上班后还没有下班打卡。",
                icon=I.CLOCK, icon_color=AMBER,
                buttons=(("继续计时", False, False),
                         (f"补记 {guess.strftime('%m/%d %H:%M')} 下班", True, True))))
            if ok:
                act[1] = guess
                st.save()
        if not self._closing:
            self.refresh()

    # ---- 拖动 & 菜单
    def _drag_start(self, e):
        if self._menu:
            self._menu.close()
        if "btn" in self.c.gettags("current"):
            self._drag = None
            return
        self.tip.hide()
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def _drag_move(self, e):
        if self._drag:
            dx, dy = self._drag
            self.root.geometry(f"+{e.x_root - dx}+{e.y_root - dy}")

    def _drag_end(self, e):
        if self._drag and not self._closing:
            self._drag = None
            self.store.window_pos = [self.root.winfo_x(), self.root.winfo_y()]
            self.store.save()

    def _open_folder(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        os.startfile(DATA_DIR)

    def _menu_items(self):
        items = [
            (I.SETTINGS, "设置", self.open_settings, True),
            (I.EDIT, "修改上班时间", self.edit_clock_in, bool(self.store.active)),
            None,
            *[(icon, THEME_NAMES[m], (lambda m=m: self.set_theme(m)), not self._anim, self.mode == m)
              for icon, m in ((I.SUN, "light"), (I.MOON, "dark"), (I.SYSTEM, "system"))],
            None,
        ]
        if self.tray:
            items.append((I.HIDE, "隐藏悬浮窗", lambda: self.set_visible(False), True) if self.visible
                         else (I.VIEW, "显示悬浮窗", lambda: self.set_visible(True), True))
        items += [(I.FOLDER, "数据文件夹", self._open_folder, True), None, (I.POWER, "退出", self.quit, True)]
        return items

    def show_menu(self, x, y, below=False):
        if self._modal or self._closing:
            return
        self.tip.hide()
        if self._menu:
            self._menu.close()
        self._menu = PopupMenu(self, self._menu_items(), x, y, below=below)

    def show_menu_below(self):
        """“更多”按钮：菜单贴着按钮下方弹出；菜单开着时再点一次就是关闭"""
        if perf_counter() - self._menu_closed_at < 0.3:
            return
        ic = self._icons["more"]
        x = self.root.winfo_rootx() + self.s(ic["x"] + 12)
        y = self.root.winfo_rooty() + self.s(ic["y"] + 16)
        self.root.after_idle(lambda: self.show_menu(x, y, below=True))

    def quit(self):
        if self._closing:
            return
        self._closing = True
        self.tip.hide()
        if self.tray:
            try:
                self.tray.remove()
            except Exception:
                pass
        try:
            self.store.window_pos = [self.root.winfo_x(), self.root.winfo_y()]
            self.store.save()
        except Exception:
            pass
        # 不能在点击事件处理中途销毁窗口（Tk 会直接崩溃），等事件处理完再关
        self.root.after_idle(self.root.destroy)

    def run(self):
        try:
            self.root.mainloop()
        finally:
            if self.tray:
                try:
                    self.tray.remove()
                except Exception:
                    pass


def main():
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        # 只允许开一个
        ctypes.windll.kernel32.CreateMutexW(None, False, "SalaryTicker_SingleInstance")
        if ctypes.windll.kernel32.GetLastError() == 183:
            apply_theme(resolve_theme(Store().settings.get("theme")))
            r = tk.Tk()
            r.withdraw()
            init_fonts(r)
            MessageDialog(r, r.winfo_fpixels("1i") / 96.0, APP_NAME, "已经在运行了，看看屏幕右下角的托盘图标。",
                          icon=I.INFO).run()
            r.destroy()
            return
    App().run()


if __name__ == "__main__":
    main()
