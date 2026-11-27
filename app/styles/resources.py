"""
颜色、字体、尺寸常量 — iOS Glassmorphism Pro Theme
亚克力毛玻璃 + 高对比文字
"""
import os

# ═══════════════════════════════════════════════════════════
#  玻璃核心 — 半透明暗色磨砂
# ═══════════════════════════════════════════════════════════
COLOR_GLASS_BG            = "rgba(28, 28, 30, 0.72)"
COLOR_GLASS_BG_LIGHTER    = "rgba(44, 44, 46, 0.65)"
COLOR_GLASS_BG_CONTROL    = "rgba(255, 255, 255, 0.12)"
COLOR_GLASS_BG_CONTROL_HOVER = "rgba(255, 255, 255, 0.20)"
COLOR_GLASS_BG_BUTTON     = "rgba(255, 255, 255, 0.10)"
COLOR_GLASS_BG_BUTTON_HOVER = "rgba(255, 255, 255, 0.18)"
COLOR_GLASS_BG_PRESS      = "rgba(255, 255, 255, 0.08)"

COLOR_GLASS_BORDER        = "rgba(255, 255, 255, 0.12)"
COLOR_GLASS_BORDER_HOVER  = "rgba(255, 255, 255, 0.28)"
COLOR_GLASS_BORDER_FOCUS  = "rgba(10, 132, 255, 0.55)"
COLOR_GLASS_BORDER_DASH   = "rgba(255, 255, 255, 0.18)"

# ═══════════════════════════════════════════════════════════
#  品牌色 — Apple Blue
# ═══════════════════════════════════════════════════════════
COLOR_ACCENT       = "#0A84FF"
COLOR_ACCENT_HOVER = "#409CFF"
COLOR_ACCENT_PRESS = "#0066CC"
COLOR_ACCENT_GLASS = "rgba(10, 132, 255, 0.85)"

COLOR_SUCCESS      = "#30D158"
COLOR_WARNING      = "#FF9F0A"
COLOR_ERROR        = "#FF453A"

# ═══════════════════════════════════════════════════════════
#  文字 — 高对比（玻璃背景上必须亮白）
# ═══════════════════════════════════════════════════════════
COLOR_TEXT_PRIMARY    = "#FFFFFF"
COLOR_TEXT_SECONDARY  = "#DCDCDC"
COLOR_TEXT_DIM        = "#B0B0B0"
COLOR_TEXT_PLACEHOLDER = "#888888"

# ═══════════════════════════════════════════════════════════
#  预览 / 进度
# ═══════════════════════════════════════════════════════════
COLOR_PREVIEW_BG       = "rgba(0, 0, 0, 0.35)"
COLOR_PREVIEW_BORDER   = "rgba(255, 255, 255, 0.10)"
COLOR_PROGRESS_BG      = "rgba(255, 255, 255, 0.08)"
COLOR_PROGRESS_CHUNK   = "#0A84FF"

# ═══════════════════════════════════════════════════════════
#  标题栏
# ═══════════════════════════════════════════════════════════
COLOR_TITLE_BAR_BG     = "rgba(20, 20, 22, 0.80)"
COLOR_TITLE_BAR_BORDER = "rgba(255, 255, 255, 0.08)"

# ═══════════════════════════════════════════════════════════
#  向后兼容别名
# ═══════════════════════════════════════════════════════════
COLOR_BG_DEEP      = COLOR_GLASS_BG
COLOR_BG_PANEL     = "rgba(28, 28, 30, 0.55)"
COLOR_BG_CARD      = COLOR_GLASS_BG
COLOR_BG_CONTROL   = COLOR_GLASS_BG_CONTROL
COLOR_BG_HOVER     = COLOR_GLASS_BG_LIGHTER

COLOR_BORDER       = COLOR_GLASS_BORDER
COLOR_BORDER_LIGHT = COLOR_GLASS_BORDER_HOVER
COLOR_BORDER_DASH  = COLOR_GLASS_BORDER_DASH

COLOR_ACCENT_YELLOW = COLOR_ACCENT
COLOR_ACCENT_RED    = COLOR_ERROR
COLOR_ACCENT_GREEN  = COLOR_SUCCESS
COLOR_ACCENT_CYAN   = COLOR_ACCENT
COLOR_ACCENT_ORANGE = COLOR_WARNING
COLOR_WARNING_STRIPE_DARK  = "rgba(0, 0, 0, 0.5)"
COLOR_WARNING_STRIPE_GOLD  = COLOR_ACCENT

# ═══════════════════════════════════════════════════════════
#  尺寸 — 16px 圆角（iOS 风格）
# ═══════════════════════════════════════════════════════════
WINDOW_WIDTH        = 1280
WINDOW_HEIGHT       = 820
WINDOW_MIN_WIDTH    = 1100
WINDOW_MIN_HEIGHT   = 750
TITLE_BAR_HEIGHT    = 44
DROP_ZONE_MIN_H     = 150
DROP_ZONE_MAX_H     = 220
MEGA_BTN_WIDTH      = 420
MEGA_BTN_HEIGHT     = 44
BORDER_RADIUS       = 16
THUMBNAIL_RADIUS    = 12
CHAMFER_SIZE        = 0
PANEL_PADDING       = 20
ADVANCED_PANEL_H    = 720
COMPARISON_PANEL_H  = 320
LIVE_THUMB_SIZE     = 120
LIVE_THUMB_H        = 80

# ═══════════════════════════════════════════════════════════
#  字体
# ═══════════════════════════════════════════════════════════
FONT_FAMILY          = "Microsoft YaHei"
FONT_SIZE_TITLE      = 16
FONT_SIZE_BODY       = 12
FONT_SIZE_SMALL      = 10
FONT_SIZE_MEGA_BTN   = 14

# ═══════════════════════════════════════════════════════════
#  系统
# ═══════════════════════════════════════════════════════════
MAX_CPU_CORES = os.cpu_count() or 8
