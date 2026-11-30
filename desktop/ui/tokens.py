"""Semantic light-theme colors and Qt logical dimensions."""

COLORS = {
    "navy": "#041E42",
    "nav_hover": "#153558",
    "nav_selected": "#214467",
    "nav_secondary": "#BECDE1",
    "accent": "#FF8200",
    "canvas": "#F5F7FA",
    "surface": "#FFFFFF",
    "text": "#1F2937",
    "muted": "#4D5E73",
    "border": "#D9E1EB",
    "control_border": "#7B899B",
    "hover": "#EDF2F8",
    "pressed": "#DCE6F2",
    "focus": "#215EB1",
    "disabled": "#E9EDF3",
    "disabled_text": "#526174",
    "success": "#17603E",
    "success_bg": "#DEF4E8",
    "warning": "#774600",
    "warning_bg": "#FFF0D8",
    "error": "#A32230",
    "error_bg": "#FCE8EA",
    "info": "#224D80",
    "info_bg": "#E7F0FC",
    "danger_pressed": "#6E1520",
}

XS, SM, MD, LG, XL, XXL, XXXL = 4, 8, 12, 16, 24, 32, 48
BORDER, FOCUS_WIDTH, SELECTION_WIDTH = 1, 2, 3
BODY, SMALL, SECTION, TITLE = 14, 12, 16, 25
RADIUS, CARD_RADIUS = 6, 10
ICON, ROW = 16, 38
SIDEBAR_WIDTH = 208
SIDEBAR_MAXIMUM = 240
WINDOW_MINIMUM = (760, 420)
WINDOW_DEFAULT = (1100, 740)
DIALOG_WIDTH, AUTH_WIDTH = 460, 480
DESCRIPTION_HEIGHT = 88

STYLE_VALUES = {
    **COLORS, "xs": XS, "sm": SM, "md": MD, "lg": LG, "xl": XL,
    "border_width": BORDER, "focus_width": FOCUS_WIDTH, "radius": RADIUS,
    "card_radius": CARD_RADIUS, "selection_width": SELECTION_WIDTH,
    "focus_padding": SM - FOCUS_WIDTH + BORDER, "small": SMALL, "section": SECTION, "title": TITLE,
}
