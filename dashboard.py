"""Modern desktop dashboard with a live password strength meter.

The password field is masked by default (bullet characters), with an inline
Show/Hide toggle to double-check what you typed and a Clear button (or Esc).
Nothing typed here is written to disk, logged, or sent anywhere.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from auditor import audit_password

# --- Color Palette (Modern Graphite / Neutral Dark Theme) --------------------
BG = "#111214"
CARD_BG = "#18191c"
SUB_BG = "#222428"
INPUT_BG = "#121316"
BORDER = "#2d3036"
BORDER_HOVER = "#3f434b"
ACCENT = "#d4d4d8"
ACCENT_BG = "#2b2e35"

TEXT = "#f4f4f5"
TEXT_SUB = "#a1a1aa"
TEXT_MUTED = "#71717a"

TRACK = "#2a2d33"
OK = "#10b981"
OK_BG = "#14261f"
OK_TEXT = "#6ee7b7"
OK_BORDER = "#1e4234"

ERROR = "#f87171"
ERROR_BG = "#2a1719"
ERROR_BORDER = "#522529"

LEVEL_STYLES: dict[str, tuple[str, str]] = {
    "VERY WEAK": ("#ef4444", "#2b1618"),
    "WEAK": ("#f97316", "#2b1d12"),
    "MODERATE": ("#eab308", "#2a2411"),
    "STRONG": ("#84cc16", "#1d2812"),
    "VERY STRONG": ("#10b981", "#14261f"),
}
DEFAULT_LEVEL_STYLE = ("#d4d4d8", "#2b2e35")
IDLE_LEVEL_STYLE = ("#71717a", "#2a2d33")


# --- Helpers -----------------------------------------------------------------
def _enable_hidpi_windows() -> None:
    """Keep text crisp on High-DPI Windows displays (safe no-op elsewhere)."""
    try:
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def _pick_font(candidates: tuple[str, ...], fallback: str = "TkDefaultFont") -> str:
    available = set(tkfont.families())
    for name in candidates:
        if name in available:
            return name
    return fallback


def _lerp_color(hex_a: str, hex_b: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    a = tuple(int(hex_a[i : i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(hex_b[i : i + 2], 16) for i in (1, 3, 5))
    r, g, bl = (round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return f"#{r:02x}{g:02x}{bl:02x}"


def _create_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    r: float = 10,
    **kwargs,
) -> int:
    if x2 <= x1 or y2 <= y1:
        return canvas.create_rectangle(0, 0, 0, 0, width=0)
    r = max(0.0, min(float(r), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    points = [
        x1 + r, y1,
        x1 + r, y1,
        x2 - r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)


# --- Custom Modern Widgets ---------------------------------------------------
class ShieldLogo(tk.Canvas):
    """Minimal vector shield badge drawn cleanly with Canvas polygons."""

    def __init__(self, parent: tk.Widget, size: int = 42, parent_bg: str = BG):
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
        )
        _create_rounded_rect(
            self,
            1,
            1,
            size - 1,
            size - 1,
            r=11,
            fill=ACCENT_BG,
            outline="#3f434b",
            width=1,
        )
        cx, cy = size / 2, size / 2
        s = size / 42
        shield_pts = [
            cx, cy - 11.5 * s,
            cx + 9.5 * s, cy - 7.8 * s,
            cx + 8.5 * s, cy + 2.2 * s,
            cx, cy + 11.2 * s,
            cx - 8.5 * s, cy + 2.2 * s,
            cx - 9.5 * s, cy - 7.8 * s,
        ]
        self.create_polygon(
            shield_pts,
            fill="#1c1e22",
            outline=ACCENT,
            width=1.8,
            joinstyle="round",
        )
        # Keyhole / lock glyph
        self.create_oval(
            cx - 2.3 * s,
            cy - 3.6 * s,
            cx + 2.3 * s,
            cy + 1.0 * s,
            fill=ACCENT,
            outline="",
        )
        self.create_polygon(
            [
                cx - 1.4 * s, cy + 0.4 * s,
                cx + 1.4 * s, cy + 0.4 * s,
                cx + 2.1 * s, cy + 5.0 * s,
                cx - 2.1 * s, cy + 5.0 * s,
            ],
            fill=ACCENT,
            outline="",
        )


class PillBadge(tk.Canvas):
    """Cross-platform rounded pill badge with optional leading status dot."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        font_tuple: tuple,
        fg: str = TEXT_SUB,
        bg: str = SUB_BG,
        parent_bg: str = BG,
        dot_color: str | None = None,
        outline: str = "",
        pad_x: int = 10,
        pad_y: int = 4,
    ):
        self._font_obj = tkfont.Font(font=font_tuple)
        self._pad_x = pad_x
        self._pad_y = pad_y
        self._state: tuple | None = None
        super().__init__(
            parent,
            bg=parent_bg,
            highlightthickness=0,
            bd=0,
            width=40,
            height=22,
        )
        self.set(text, fg=fg, bg=bg, dot_color=dot_color, outline=outline)

    def set(
        self,
        text: str,
        fg: str = TEXT_SUB,
        bg: str = SUB_BG,
        dot_color: str | None = None,
        outline: str = "",
    ) -> None:
        state = (text, fg, bg, dot_color, outline)
        if state == self._state:
            return
        self._state = state

        self.delete("all")
        text_w = self._font_obj.measure(text)
        text_h = self._font_obj.metrics("linespace")
        dot_space = 12 if dot_color else 0
        width = max(36, text_w + dot_space + self._pad_x * 2)
        height = max(20, text_h + self._pad_y * 2)
        self.configure(width=width, height=height)

        _create_rounded_rect(
            self,
            1,
            1,
            width - 1,
            height - 1,
            r=(height - 2) / 2,
            fill=bg,
            outline=outline if outline else "",
            width=1 if outline else 0,
        )
        cy = height / 2
        if dot_color:
            dx = self._pad_x + 3
            self.create_oval(dx - 3, cy - 3, dx + 3, cy + 3, fill=dot_color, outline="")
        self.create_text(
            self._pad_x + dot_space,
            cy,
            text=text,
            fill=fg,
            font=self._font_obj,
            anchor="w",
        )


class FlatButton(tk.Label):
    """Dark-mode-safe clickable button (avoids macOS native tk.Button white fill)."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        command,
        font_tuple: tuple,
        bg: str = SUB_BG,
        hover_bg: str = BORDER_HOVER,
        fg: str = TEXT_SUB,
        hover_fg: str = TEXT,
        padx: int = 10,
        pady: int = 4,
    ):
        self._command = command
        self._bg = bg
        self._hover_bg = hover_bg
        self._fg = fg
        self._hover_fg = hover_fg
        self._enabled = True

        super().__init__(
            parent,
            text=text,
            font=font_tuple,
            bg=bg,
            fg=fg,
            padx=padx,
            pady=pady,
            cursor="hand2",
            takefocus=1,
            highlightthickness=1,
            highlightbackground=bg,
            highlightcolor=ACCENT,
        )
        self.bind("<Button-1>", self._on_click)
        self.bind("<Return>", self._on_click)
        self.bind("<space>", self._on_click)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        self.configure(
            cursor="hand2" if enabled else "arrow",
            fg=self._fg if enabled else "#52525b",
            bg=self._bg,
            highlightbackground=self._bg,
        )

    def _on_click(self, _event=None) -> None:
        if self._enabled and self._command:
            self._command()

    def _on_enter(self, _event=None) -> None:
        if self._enabled:
            self.configure(
                bg=self._hover_bg,
                fg=self._hover_fg,
                highlightbackground=self._hover_bg,
            )

    def _on_leave(self, _event=None) -> None:
        self.configure(
            bg=self._bg,
            fg=self._fg if self._enabled else "#52525b",
            highlightbackground=self._bg,
        )


class StrengthMeter(tk.Canvas):
    """Animated rounded 5-segment password strength bar."""

    BAR_H = 14

    def __init__(self, parent: tk.Widget, bg: str = CARD_BG):
        super().__init__(
            parent,
            height=self.BAR_H + 2,
            bg=bg,
            highlightthickness=0,
            bd=0,
        )
        self._width = 0
        self._current_score = 0.0
        self._target_score = 0.0
        self._current_color = TRACK
        self._target_color = TRACK
        self._anim_job: str | None = None
        self.bind("<Configure>", self._on_configure)

    def set_target(self, score: float, color: str) -> None:
        score = max(0.0, min(100.0, float(score)))
        if self._current_score <= 0.5 and score > 0:
            self._current_color = color
        self._target_score = score
        self._target_color = color
        if self._anim_job is None:
            self._animate()

    def _animate(self) -> None:
        self._anim_job = None
        diff = self._target_score - self._current_score
        if abs(diff) < 0.35:
            self._current_score = self._target_score
            self._current_color = self._target_color
            self._draw()
            return
        self._current_score += diff * 0.28
        self._current_color = _lerp_color(self._current_color, self._target_color, 0.25)
        self._draw()
        self._anim_job = self.after(16, self._animate)

    def _on_configure(self, event: tk.Event) -> None:
        if event.width != self._width:
            self._width = event.width
            self._draw()

    def _draw(self) -> None:
        w = self._width or self.winfo_width()
        if w < 10:
            return
        self.delete("all")
        y1 = 1
        y2 = 1 + self.BAR_H
        r = self.BAR_H / 2

        # Track
        _create_rounded_rect(self, 0, y1, w, y2, r=r, fill=TRACK, outline="")

        # Animated filled bar
        fill_w = w * (self._current_score / 100.0)
        if fill_w >= 2:
            bar_r = min(r, fill_w / 2.0)
            _create_rounded_rect(
                self, 0, y1, fill_w, y2, r=bar_r, fill=self._current_color, outline=""
            )
            # Subtle upper sheen for depth
            if fill_w > 18 and self._current_color != TRACK:
                sheen = _lerp_color(self._current_color, "#ffffff", 0.22)
                _create_rounded_rect(
                    self,
                    4,
                    y1 + 2,
                    fill_w - 4,
                    y1 + 5.5,
                    r=2,
                    fill=sheen,
                    outline="",
                )

        # 5-tier segment notches (at 20%, 40%, 60%, 80%)
        card_bg = self.cget("bg")
        for pct in (0.2, 0.4, 0.6, 0.8):
            x = round(w * pct)
            self.create_rectangle(x - 1, y1, x + 1, y2, fill=card_bg, outline="")


class ScrollableFrame(tk.Frame):
    """Vertical scroll region with an auto-hiding minimal scrollbar."""

    def __init__(self, parent: tk.Widget, bg: str = BG):
        super().__init__(parent, bg=bg)
        self._canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self._scrollbar = ttk.Scrollbar(
            self,
            orient="vertical",
            command=self._canvas.yview,
            style="Modern.Vertical.TScrollbar",
        )
        self._canvas.configure(yscrollcommand=self._scrollbar.set)
        self._canvas.pack(side="left", fill="both", expand=True)

        self.inner = tk.Frame(self._canvas, bg=bg)
        self._win_id = self._canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self._last_w = 0
        self._sb_visible = False

        self.inner.bind("<Configure>", lambda _e: self._sync_scroll())
        self._canvas.bind("<Configure>", self._sync_width)

        self._is_macos = self.tk.call("tk", "windowingsystem") == "aqua"
        self.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        self.bind_all("<Button-4>", self._on_linux_scroll, add="+")
        self.bind_all("<Button-5>", self._on_linux_scroll, add="+")

    def _pointer_inside(self, widget: tk.Widget) -> bool:
        if widget is None:
            return False
        base = str(self)
        name = str(widget)
        return name == base or name.startswith(base + ".")

    def _sync_width(self, event: tk.Event) -> None:
        if event.width != self._last_w:
            self._last_w = event.width
            self._canvas.itemconfigure(self._win_id, width=event.width)
            self._update_scrollbar()

    def _sync_scroll(self) -> None:
        bbox = self._canvas.bbox("all")
        if bbox:
            self._canvas.configure(scrollregion=bbox)
        self._update_scrollbar()

    def _update_scrollbar(self) -> None:
        bbox = self._canvas.bbox("all")
        view_h = self._canvas.winfo_height()
        if not bbox or view_h < 20:
            return
        overflow = (bbox[3] - bbox[1]) > view_h + 2
        if overflow and not self._sb_visible:
            self._scrollbar.pack(side="right", fill="y", padx=(4, 0))
            self._sb_visible = True
        elif not overflow and self._sb_visible:
            self._scrollbar.pack_forget()
            self._canvas.yview_moveto(0.0)
            self._sb_visible = False

    def _on_mousewheel(self, event: tk.Event) -> None:
        if not self._sb_visible or not self._pointer_inside(event.widget):
            return
        if self._is_macos:
            delta = -int(event.delta)
        else:
            delta = -1 if event.delta > 0 else 1
        self._canvas.yview_scroll(delta, "units")

    def _on_linux_scroll(self, event: tk.Event) -> None:
        if not self._sb_visible or not self._pointer_inside(event.widget):
            return
        self._canvas.yview_scroll(-1 if event.num == 4 else 1, "units")


# --- Main Dashboard Application ----------------------------------------------
class PasswordAuditorApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Password Strength Auditor")
        self.geometry("800x860")
        self.minsize(680, 680)
        self.configure(bg=BG)

        self._init_fonts()
        self._init_styles()

        self._show_pw = False
        self._audit_job: str | None = None
        self._findings_labels: list[tk.Label] = []
        self._last_findings_state: tuple | None = None
        self._last_crack_state: tuple | None = None
        self._chip_states: dict[str, bool] = {}

        self._build_ui()
        self._bind_events()

        self.pw_entry.focus_set()

    def _init_fonts(self) -> None:
        ui = _pick_font(
            (
                "Segoe UI",
                "SF Pro Display",
                "SF Pro Text",
                "Inter",
                "Ubuntu",
                "DejaVu Sans",
                "Helvetica",
            )
        )
        mono = _pick_font(
            (
                "Cascadia Code",
                "JetBrains Mono",
                "SF Mono",
                "Consolas",
                "Menlo",
                "DejaVu Sans Mono",
                "Courier New",
            )
        )
        self.f_title = (ui, 22, "bold")
        self.f_subtitle = (ui, 12)
        self.f_section = (ui, 10, "bold")
        self.f_body = (ui, 13)
        self.f_body_bold = (ui, 13, "bold")
        self.f_small = (ui, 10)
        self.f_small_bold = (ui, 10, "bold")
        self.f_score = (ui, 31, "bold")
        self.f_entropy = (ui, 21, "bold")
        self.f_metric_val = (ui, 14, "bold")
        self.f_mono_lg = (mono, 17)
        self.f_mono = (mono, 13)

    def _init_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.layout(
            "Modern.Vertical.TScrollbar",
            [
                (
                    "Vertical.Scrollbar.trough",
                    {
                        "children": [
                            (
                                "Vertical.Scrollbar.thumb",
                                {"expand": "1", "sticky": "nswe"},
                            )
                        ],
                        "sticky": "ns",
                    },
                )
            ],
        )
        style.configure(
            "Modern.Vertical.TScrollbar",
            background="#32353c",
            troughcolor=BG,
            bordercolor=BG,
            lightcolor="#32353c",
            darkcolor="#32353c",
            arrowsize=0,
            width=7,
        )
        style.map(
            "Modern.Vertical.TScrollbar",
            background=[("active", "#484c55"), ("pressed", ACCENT)],
        )

    def _make_card(self, parent: tk.Widget, pady: tuple[int, int] = (0, 12)) -> tk.Frame:
        card = tk.Frame(
            parent,
            bg=CARD_BG,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=BORDER,
            padx=18,
            pady=15,
        )
        card.pack(fill="x", pady=pady)
        return card

    def _build_ui(self) -> None:
        outer = tk.Frame(self, bg=BG, padx=20, pady=18)
        outer.pack(fill="both", expand=True)

        self._build_header(outer)

        # Fixed input + meter cards stay visible; results scroll gracefully if needed
        self._build_input_card(outer)
        self._build_strength_card(outer)

        # Scrollable results area
        scroll = ScrollableFrame(outer, bg=BG)
        scroll.pack(fill="both", expand=True)
        self._build_findings_card(scroll.inner)
        self._build_crack_card(scroll.inner)

        self._build_footer(outer)

    def _build_header(self, parent: tk.Widget) -> None:
        header = tk.Frame(parent, bg=BG)
        header.pack(fill="x", pady=(0, 16))

        left = tk.Frame(header, bg=BG)
        left.pack(side="left", fill="x", expand=True)

        ShieldLogo(left, size=42, parent_bg=BG).pack(side="left", padx=(0, 12))

        title_box = tk.Frame(left, bg=BG)
        title_box.pack(side="left")
        tk.Label(
            title_box,
            text="Password Strength Auditor",
            font=self.f_title,
            bg=BG,
            fg=TEXT,
        ).pack(anchor="w")
        tk.Label(
            title_box,
            text="Live entropy, weakness detection & offline crack-time estimates",
            font=self.f_subtitle,
            bg=BG,
            fg=TEXT_SUB,
        ).pack(anchor="w", pady=(1, 0))

        PillBadge(
            header,
            text="LOCAL ONLY",
            font_tuple=self.f_small_bold,
            fg=OK_TEXT,
            bg=OK_BG,
            parent_bg=BG,
            dot_color=OK,
            outline=OK_BORDER,
            pad_x=10,
            pad_y=5,
        ).pack(side="right", anchor="n", pady=(4, 0))

    def _build_input_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent)

        # Password label row
        pw_hdr = tk.Frame(card, bg=CARD_BG)
        pw_hdr.pack(fill="x", pady=(0, 6))
        tk.Label(
            pw_hdr,
            text="PASSWORD",
            font=self.f_section,
            bg=CARD_BG,
            fg=TEXT_SUB,
        ).pack(side="left")
        self.char_count_pill = PillBadge(
            pw_hdr,
            text="0 chars",
            font_tuple=self.f_small_bold,
            fg=TEXT_SUB,
            bg=SUB_BG,
            parent_bg=CARD_BG,
            pad_x=8,
            pad_y=2,
        )
        self.char_count_pill.pack(side="right")

        # Styled password input box with focus glow
        self.pw_box = tk.Frame(
            card,
            bg=INPUT_BG,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            padx=12,
            pady=7,
        )
        self.pw_box.pack(fill="x")

        self.pw_entry = tk.Entry(
            self.pw_box,
            font=self.f_mono_lg,
            show="\u2022",
            bg=INPUT_BG,
            fg=TEXT,
            insertbackground=ACCENT,
            selectbackground=ACCENT_BG,
            selectforeground=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=0,
        )
        self.pw_entry.pack(side="left", fill="x", expand=True, ipady=2)

        self.clear_btn = FlatButton(
            self.pw_box,
            text="Clear",
            command=self._clear_password,
            font_tuple=self.f_small_bold,
            bg=INPUT_BG,
            hover_bg=SUB_BG,
            fg=TEXT_SUB,
            hover_fg=TEXT,
            padx=8,
            pady=3,
        )
        self.clear_btn.pack(side="right", padx=(6, 0))
        self.clear_btn.set_enabled(False)

        self.toggle_btn = FlatButton(
            self.pw_box,
            text="Show",
            command=self._toggle_show,
            font_tuple=self.f_small_bold,
            bg=SUB_BG,
            hover_bg=BORDER_HOVER,
            fg=ACCENT,
            hover_fg=TEXT,
            padx=10,
            pady=3,
        )
        self.toggle_btn.pack(side="right", padx=(10, 0))

        # Live character-composition chips
        chips_row = tk.Frame(card, bg=CARD_BG)
        chips_row.pack(fill="x", pady=(10, 12))
        self._chips: dict[str, PillBadge] = {}
        for key, label in (
            ("lower", "a-z Lower"),
            ("upper", "A-Z Upper"),
            ("digit", "0-9 Digits"),
            ("symbol", "#! Symbols"),
            ("len12", "12+ Chars"),
        ):
            chip = PillBadge(
                chips_row,
                text=label,
                font_tuple=self.f_small,
                fg=TEXT_MUTED,
                bg=SUB_BG,
                parent_bg=CARD_BG,
                dot_color="#52525b",
                pad_x=8,
                pad_y=3,
            )
            chip.pack(side="left", padx=(0, 6))
            self._chips[key] = chip
            self._chip_states[key] = False

        # Divider
        tk.Frame(card, bg=BORDER, height=1).pack(fill="x", pady=(0, 11))

        # Optional personal context input
        info_hdr = tk.Frame(card, bg=CARD_BG)
        info_hdr.pack(fill="x", pady=(0, 5))
        tk.Label(
            info_hdr,
            text="PERSONAL CONTEXT",
            font=self.f_section,
            bg=CARD_BG,
            fg=TEXT_SUB,
        ).pack(side="left")
        tk.Label(
            info_hdr,
            text="Optional — name, username, birth year (comma-separated)",
            font=self.f_small,
            bg=CARD_BG,
            fg=TEXT_MUTED,
        ).pack(side="right")

        self.info_box = tk.Frame(
            card,
            bg=INPUT_BG,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            padx=12,
            pady=6,
        )
        self.info_box.pack(fill="x")

        self.info_entry = tk.Entry(
            self.info_box,
            font=self.f_body,
            bg=INPUT_BG,
            fg=TEXT,
            insertbackground=ACCENT,
            selectbackground=ACCENT_BG,
            selectforeground=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=0,
        )
        self.info_entry.pack(fill="x", ipady=2)

    def _build_strength_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent)

        top = tk.Frame(card, bg=CARD_BG)
        top.pack(fill="x", pady=(0, 12))

        # Left: Level badge + status text
        left = tk.Frame(top, bg=CARD_BG)
        left.pack(side="left", fill="x", expand=True)

        self.level_pill = PillBadge(
            left,
            text="WAITING",
            font_tuple=self.f_small_bold,
            fg=TEXT_SUB,
            bg=TRACK,
            parent_bg=CARD_BG,
            dot_color=TEXT_MUTED,
            pad_x=11,
            pad_y=4,
        )
        self.level_pill.pack(anchor="w")

        self.status_hint = tk.Label(
            left,
            text="Start typing to inspect password strength",
            font=self.f_subtitle,
            bg=CARD_BG,
            fg=TEXT_MUTED,
        )
        self.status_hint.pack(anchor="w", pady=(5, 0))

        # Right: KPI Readouts (Entropy + Score)
        kpis = tk.Frame(top, bg=CARD_BG)
        kpis.pack(side="right")

        entropy_col = tk.Frame(kpis, bg=CARD_BG)
        entropy_col.pack(side="left", padx=(0, 22))
        tk.Label(
            entropy_col,
            text="ENTROPY",
            font=self.f_section,
            bg=CARD_BG,
            fg=TEXT_MUTED,
        ).pack(anchor="e")
        ent_val_row = tk.Frame(entropy_col, bg=CARD_BG)
        ent_val_row.pack(anchor="e")
        self.entropy_val = tk.Label(
            ent_val_row,
            text="\u2014",
            font=self.f_entropy,
            bg=CARD_BG,
            fg=TEXT_SUB,
        )
        self.entropy_val.pack(side="left")
        tk.Label(
            ent_val_row,
            text=" bits",
            font=self.f_small,
            bg=CARD_BG,
            fg=TEXT_MUTED,
        ).pack(side="left", pady=(5, 0))

        score_col = tk.Frame(kpis, bg=CARD_BG)
        score_col.pack(side="left")
        tk.Label(
            score_col,
            text="SCORE",
            font=self.f_section,
            bg=CARD_BG,
            fg=TEXT_MUTED,
        ).pack(anchor="e")
        score_val_row = tk.Frame(score_col, bg=CARD_BG)
        score_val_row.pack(anchor="e")
        self.score_val = tk.Label(
            score_val_row,
            text="0",
            font=self.f_score,
            bg=CARD_BG,
            fg=TEXT_SUB,
        )
        self.score_val.pack(side="left")
        tk.Label(
            score_val_row,
            text="/100",
            font=self.f_subtitle,
            bg=CARD_BG,
            fg=TEXT_MUTED,
        ).pack(side="left", pady=(8, 0))

        # Animated segmented bar
        self.meter = StrengthMeter(card, bg=CARD_BG)
        self.meter.pack(fill="x")

        # Scale markers
        scale = tk.Frame(card, bg=CARD_BG)
        scale.pack(fill="x", pady=(4, 0))
        for text, side, expand in (
            ("0", "left", False),
            ("Weak", "left", True),
            ("Moderate", "left", True),
            ("Strong", "left", True),
            ("100", "right", False),
        ):
            tk.Label(
                scale,
                text=text,
                font=self.f_small,
                bg=CARD_BG,
                fg=TEXT_MUTED,
            ).pack(side=side, expand=expand)

        # Inline error banner (shown only when audit_password raises ValueError)
        self.error_banner = tk.Frame(
            card,
            bg=ERROR_BG,
            highlightthickness=1,
            highlightbackground=ERROR_BORDER,
            padx=12,
            pady=8,
        )
        self.error_label = tk.Label(
            self.error_banner,
            text="",
            font=self.f_small_bold,
            bg=ERROR_BG,
            fg=ERROR,
            anchor="w",
            justify="left",
        )
        self.error_label.pack(fill="x")

    def _build_findings_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent)

        hdr = tk.Frame(card, bg=CARD_BG)
        hdr.pack(fill="x", pady=(0, 10))
        tk.Label(
            hdr,
            text="SECURITY FINDINGS",
            font=self.f_section,
            bg=CARD_BG,
            fg=TEXT_SUB,
        ).pack(side="left")
        self.findings_count = PillBadge(
            hdr,
            text="0",
            font_tuple=self.f_small_bold,
            fg=TEXT_MUTED,
            bg=SUB_BG,
            parent_bg=CARD_BG,
            pad_x=8,
            pad_y=2,
        )
        self.findings_count.pack(side="right")

        self.findings_body = tk.Frame(card, bg=CARD_BG)
        self.findings_body.pack(fill="x")
        self.findings_body.bind("<Configure>", self._update_findings_wrap)
        self._render_findings_state("idle", [], TEXT_MUTED)

    def _build_crack_card(self, parent: tk.Widget) -> None:
        card = self._make_card(parent, pady=(0, 6))

        hdr = tk.Frame(card, bg=CARD_BG)
        hdr.pack(fill="x", pady=(0, 10))
        tk.Label(
            hdr,
            text="ESTIMATED OFFLINE CRACK TIME",
            font=self.f_section,
            bg=CARD_BG,
            fg=TEXT_SUB,
        ).pack(side="left")
        tk.Label(
            hdr,
            text="By hashing algorithm",
            font=self.f_small,
            bg=CARD_BG,
            fg=TEXT_MUTED,
        ).pack(side="right")

        self.crack_body = tk.Frame(card, bg=CARD_BG)
        self.crack_body.pack(fill="x")
        self.crack_body.columnconfigure(0, weight=1, uniform="crack")
        self.crack_body.columnconfigure(1, weight=1, uniform="crack")
        self._render_crack_state("idle", [], TEXT_MUTED)

    def _build_footer(self, parent: tk.Widget) -> None:
        footer = tk.Frame(parent, bg=BG)
        footer.pack(fill="x", pady=(8, 0))
        tk.Label(
            footer,
            text="Nothing you type is logged, saved to disk, or sent over the network.",
            font=self.f_small,
            bg=BG,
            fg=TEXT_MUTED,
        ).pack(side="left")
        PillBadge(
            footer,
            text="Esc to clear",
            font_tuple=self.f_small,
            fg=TEXT_MUTED,
            bg=CARD_BG,
            parent_bg=BG,
            outline=BORDER,
            pad_x=8,
            pad_y=2,
        ).pack(side="right")

    # --- Event Wiring --------------------------------------------------------
    def _bind_events(self) -> None:
        for entry, box in ((self.pw_entry, self.pw_box), (self.info_entry, self.info_box)):
            entry.bind("<FocusIn>", lambda _e, b=box: b.configure(highlightbackground=ACCENT))
            entry.bind("<FocusOut>", lambda _e, b=box: b.configure(highlightbackground=BORDER))
            entry.bind("<KeyRelease>", self._schedule_audit)
            entry.bind("<<Paste>>", lambda _e: self.after_idle(self._schedule_audit))
            entry.bind("<<Cut>>", lambda _e: self.after_idle(self._schedule_audit))

        self.bind("<Escape>", lambda _e: self._clear_password())

    # --- Interactive Actions -------------------------------------------------
    def _toggle_show(self) -> None:
        self._show_pw = not self._show_pw
        self.pw_entry.configure(show="" if self._show_pw else "\u2022")
        self.toggle_btn.configure(text="Hide" if self._show_pw else "Show")

    def _clear_password(self) -> None:
        if not self.pw_entry.get():
            return
        self.pw_entry.delete(0, "end")
        self._cancel_pending_audit()
        self._run_audit()
        self.pw_entry.focus_set()

    def _cancel_pending_audit(self) -> None:
        if self._audit_job is not None:
            self.after_cancel(self._audit_job)
            self._audit_job = None

    def _schedule_audit(self, _event=None) -> None:
        self._cancel_pending_audit()
        # Run immediately on clear; tiny 20ms debounce while typing rapidly
        if not self.pw_entry.get():
            self._run_audit()
        else:
            self._audit_job = self.after(20, self._run_audit)

    # --- UI State Updates ----------------------------------------------------
    def _update_chips(self, password: str) -> None:
        checks = {
            "lower": any(c.islower() for c in password),
            "upper": any(c.isupper() for c in password),
            "digit": any(c.isdigit() for c in password),
            "symbol": any(not c.isalnum() and not c.isspace() for c in password),
            "len12": len(password) >= 12,
        }
        labels = {
            "lower": "a-z Lower",
            "upper": "A-Z Upper",
            "digit": "0-9 Digits",
            "symbol": "#! Symbols",
            "len12": "12+ Chars",
        }
        for key, active in checks.items():
            if self._chip_states[key] == active:
                continue
            self._chip_states[key] = active
            if active:
                self._chips[key].set(
                    labels[key],
                    fg=OK_TEXT,
                    bg=OK_BG,
                    dot_color=OK,
                    outline=OK_BORDER,
                )
            else:
                self._chips[key].set(
                    labels[key],
                    fg=TEXT_MUTED,
                    bg=SUB_BG,
                    dot_color="#52525b",
                    outline="",
                )

    def _show_error(self, message: str) -> None:
        self.error_label.configure(text=message)
        if not self.error_banner.winfo_ismapped():
            self.error_banner.pack(fill="x", pady=(10, 0))

    def _hide_error(self) -> None:
        if self.error_banner.winfo_ismapped():
            self.error_banner.pack_forget()

    def _update_findings_wrap(self, event: tk.Event) -> None:
        wrap = max(220, event.width - 42)
        for lbl in self._findings_labels:
            lbl.configure(wraplength=wrap)

    def _render_findings_state(self, mode: str, items: list[str], dot_color: str) -> None:
        state = (mode, tuple(items), dot_color)
        if state == self._last_findings_state:
            return
        self._last_findings_state = state

        for child in self.findings_body.winfo_children():
            child.destroy()
        self._findings_labels.clear()

        if mode == "idle":
            self.findings_count.set("0", fg=TEXT_MUTED, bg=SUB_BG)
            tk.Label(
                self.findings_body,
                text="Actionable findings and suggestions will appear as you type.",
                font=self.f_body,
                bg=CARD_BG,
                fg=TEXT_MUTED,
                anchor="w",
            ).pack(fill="x", pady=2)
            return

        if mode == "error":
            self.findings_count.set("!", fg=ERROR, bg=ERROR_BG)
            tk.Label(
                self.findings_body,
                text="Unable to analyze input. Review the message above.",
                font=self.f_body,
                bg=CARD_BG,
                fg=TEXT_SUB,
                anchor="w",
            ).pack(fill="x", pady=2)
            return

        if not items:
            self.findings_count.set("0", fg=OK_TEXT, bg=OK_BG)
            row = tk.Frame(self.findings_body, bg=OK_BG, padx=12, pady=9)
            row.pack(fill="x")
            tk.Label(
                row,
                text="\u2713  No weaknesses flagged.",
                font=self.f_body,
                bg=OK_BG,
                fg=OK_TEXT,
                anchor="w",
            ).pack(fill="x")
            return

        self.findings_count.set(
            f"{len(items)} item{'s' if len(items) != 1 else ''}",
            fg=TEXT_SUB,
            bg=SUB_BG,
        )
        wrap_w = max(220, self.findings_body.winfo_width() - 42)
        for idx, text in enumerate(items):
            row = tk.Frame(
                self.findings_body,
                bg=SUB_BG,
                highlightthickness=1,
                highlightbackground=BORDER,
                padx=12,
                pady=8,
            )
            row.pack(fill="x", pady=(0 if idx == 0 else 6, 0))

            dot = tk.Canvas(row, width=10, height=16, bg=SUB_BG, highlightthickness=0, bd=0)
            dot.pack(side="left", anchor="n", padx=(0, 8), pady=(2, 0))
            dot.create_oval(1, 5, 7, 11, fill=dot_color, outline="")

            lbl = tk.Label(
                row,
                text=text,
                font=self.f_body,
                bg=SUB_BG,
                fg=TEXT,
                anchor="w",
                justify="left",
                wraplength=wrap_w,
            )
            lbl.pack(side="left", fill="x", expand=True)
            self._findings_labels.append(lbl)

    def _render_crack_state(
        self,
        mode: str,
        entries: list[tuple[str, str]],
        accent_color: str,
    ) -> None:
        state = (mode, tuple(entries), accent_color)
        if state == self._last_crack_state:
            return
        self._last_crack_state = state

        for child in self.crack_body.winfo_children():
            child.destroy()

        if mode == "idle":
            tk.Label(
                self.crack_body,
                text="Crack-time estimates will appear once you enter a password.",
                font=self.f_body,
                bg=CARD_BG,
                fg=TEXT_MUTED,
                anchor="w",
            ).grid(row=0, column=0, columnspan=2, sticky="w", pady=2)
            return

        if mode == "error" or not entries:
            tk.Label(
                self.crack_body,
                text="No estimates available.",
                font=self.f_body,
                bg=CARD_BG,
                fg=TEXT_MUTED,
                anchor="w",
            ).grid(row=0, column=0, columnspan=2, sticky="w", pady=2)
            return

        total = len(entries)
        for idx, (hash_name, duration) in enumerate(entries):
            r, c = divmod(idx, 2)
            span = 2 if (idx == total - 1 and total % 2 == 1) else 1
            pad_left = 0 if c == 0 else 5
            pad_right = 0 if (c == 1 or span == 2) else 5

            tile = tk.Frame(
                self.crack_body,
                bg=SUB_BG,
                highlightthickness=1,
                highlightbackground=BORDER,
                padx=12,
                pady=10,
            )
            tile.grid(
                row=r,
                column=c,
                columnspan=span,
                sticky="ew",
                padx=(pad_left, pad_right),
                pady=(0 if r == 0 else 8, 0),
            )

            top = tk.Frame(tile, bg=SUB_BG)
            top.pack(fill="x")
            dot = tk.Canvas(top, width=8, height=12, bg=SUB_BG, highlightthickness=0, bd=0)
            dot.pack(side="left", padx=(0, 6))
            dot.create_oval(1, 3, 7, 9, fill=accent_color, outline="")
            tk.Label(
                top,
                text=str(hash_name).upper(),
                font=self.f_section,
                bg=SUB_BG,
                fg=TEXT_SUB,
            ).pack(side="left")

            tk.Label(
                tile,
                text=str(duration),
                font=self.f_metric_val,
                bg=SUB_BG,
                fg=TEXT,
                anchor="w",
            ).pack(anchor="w", pady=(4, 0))

    def _run_audit(self) -> None:
        self._audit_job = None
        password = self.pw_entry.get()
        pw_len = len(password)

        self.char_count_pill.set(
            f"{pw_len} char{'s' if pw_len != 1 else ''}",
            fg=TEXT_SUB if pw_len else TEXT_MUTED,
            bg=SUB_BG,
        )
        self.clear_btn.set_enabled(pw_len > 0)
        self._update_chips(password)

        if not password:
            self._hide_error()
            fg_idle, bg_idle = IDLE_LEVEL_STYLE
            self.level_pill.set("WAITING", fg=TEXT_SUB, bg=bg_idle, dot_color=fg_idle)
            self.status_hint.configure(
                text="Start typing to inspect password strength",
                fg=TEXT_MUTED,
            )
            self.score_val.configure(text="0", fg=TEXT_SUB)
            self.entropy_val.configure(text="\u2014", fg=TEXT_SUB)
            self.meter.set_target(0, TRACK)
            self._render_findings_state("idle", [], TEXT_MUTED)
            self._render_crack_state("idle", [], TEXT_MUTED)
            return

        info_raw = self.info_entry.get().strip()
        personal_info = [p.strip() for p in info_raw.split(",") if p.strip()] if info_raw else []

        try:
            result = audit_password(password, personal_info)
        except ValueError as err:
            self._show_error(str(err))
            self.level_pill.set("ERROR", fg=ERROR, bg=ERROR_BG, dot_color=ERROR)
            self.status_hint.configure(text="Could not score current input", fg=ERROR)
            self.score_val.configure(text="\u2014", fg=ERROR)
            self.entropy_val.configure(text="\u2014", fg=TEXT_SUB)
            self.meter.set_target(0, TRACK)
            self._render_findings_state("error", [], ERROR)
            self._render_crack_state("error", [], ERROR)
            return

        self._hide_error()

        level = str(result["level"])
        fg_color, bg_color = LEVEL_STYLES.get(level, DEFAULT_LEVEL_STYLE)
        score = max(0.0, min(100.0, float(result["score"])))
        entropy = result["entropy_bits"]
        entropy_str = f"{entropy:g}" if isinstance(entropy, (int, float)) else str(entropy)
        score_str = f"{round(score)}" if abs(score - round(score)) < 1e-6 else f"{score:.1f}"

        self.level_pill.set(
            level,
            fg=fg_color,
            bg=bg_color,
            dot_color=fg_color,
            outline=_lerp_color(bg_color, fg_color, 0.35),
        )
        self.status_hint.configure(
            text=f"Evaluated against {len(personal_info)} personal term(s)"
            if personal_info
            else "Add personal context above for stricter checks",
            fg=TEXT_SUB,
        )
        self.score_val.configure(text=score_str, fg=fg_color)
        self.entropy_val.configure(text=entropy_str, fg=TEXT)
        self.meter.set_target(score, fg_color)

        findings = [str(f) for f in result["findings"]]
        crack_entries = [(str(k), str(v)) for k, v in result["crack_times"].items()]
        self._render_findings_state("data", findings, fg_color)
        self._render_crack_state("data", crack_entries, fg_color)


def main() -> None:
    _enable_hidpi_windows()
    app = PasswordAuditorApp()
    app.mainloop()


if __name__ == "__main__":
    main()