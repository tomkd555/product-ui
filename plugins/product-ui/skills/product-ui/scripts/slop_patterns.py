"""Regular expressions and word lists the S1 to S18 checks read."""

import re

SCOPE_SUFFIXES = (".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro", ".css")


SKIP_DIRS = {
    "node_modules",
    "vendor",
    "dist",
    "build",
    ".next",
    ".git",
    ".svelte-kit",
    "out",
}


SKIP_NAMES = {"theme.css", "tokens.css"}


SKIP_PATTERNS = (".min.css", ".test.", ".spec.")


HEX = re.compile(r"#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})\b")


FUNC_COLOR = re.compile(r"\b(?:rgba?|hsla?)\([^)]*\)", re.IGNORECASE)


OKLCH_CALL = re.compile(r"\boklch\([^)]*\)", re.IGNORECASE)


MODERN_COLOR = re.compile(
    r"\b(?:oklch|oklab|lab|lch)\((?:[^()]|\([^()]*\))*\)", re.IGNORECASE
)


# Arguments that read var() or the relative "from" syntax are built from tokens.
TOKEN_COLOR = re.compile(r"\bvar\(|^\w+\(\s*from\b", re.IGNORECASE)


# oklch(0% 0 0 / a), oklch(100% 0 0 / a) and the number forms 0 and 1: black and white shadows carry no hue to tokenise.
ACHROMATIC_SHADOW = re.compile(
    r"oklch\(\s*(?:0%|100%|0|1)\s+0\s+0\s*/(?:[^()]|\([^()]*\))*\)", re.IGNORECASE
)


# S1 - Tailwind's default palette: <utility>-<family>-<step>[/<opacity>].
TW_FAMILIES = (
    "slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|"
    "blue|indigo|violet|purple|fuchsia|pink|rose"
)


PALETTE_CLASS = re.compile(
    r"(?<![\w-])(?:bg|text|border|ring|outline|fill|stroke|from|via|to|divide|decoration|placeholder|"
    r"caret|accent|shadow)-("
    + TW_FAMILIES
    + r")-(50|100|200|300|400|500|600|700|800|900|950)(?![\w-])(?:/[\w.\[\]%]+)?"
)


THEME_COLOR_NAME = re.compile(r"--color-([a-z]+-\d+)\s*:")


CSS_IMPORT = re.compile(r"""@import\s+(?:url\(\s*)?["']([^"']+)["']""", re.IGNORECASE)


# [stroke='#ccc'] inside a class token selects on an attribute value; it sets no colour.
ATTRIBUTE_SELECTOR = re.compile(
    r"""\[[\w-]+\s*[~|^$*]?=\s*(?:'[^']*'|"[^"]*"|[^\]'"\s]*)\s*[is]?\]"""
)


FONT_FAMILY = re.compile(r"(?<![\w-])font-family\s*:\s*([^;}\n]+)", re.IGNORECASE)


FONT_ARBITRARY = re.compile(r"\bfont-\[([^\]]+)\]")


FONT_FACE_BLOCK = re.compile(r"@font-face\s*\{[^{}]*\}", re.IGNORECASE)


FORBIDDEN_FAMILIES = {"space grotesk", "poppins", "montserrat", "geist", "geist sans"}


MONOSPACE_HINTS = ("mono", "consolas", "menlo", "courier", "fira code", "source code")


# S4 counts type systems, so names that are no family of one are left out.
GENERIC_FAMILIES = {
    "serif",
    "sans-serif",
    "monospace",
    "cursive",
    "fantasy",
    "math",
    "emoji",
    "fangsong",
    "system-ui",
    "ui-sans-serif",
    "ui-serif",
    "ui-monospace",
    "ui-rounded",
    "-apple-system",
    "blinkmacsystemfont",
    "inherit",
    "initial",
    "unset",
    "revert",
    "null",
    "caption",
    "icon",
    "menu",
    "message-box",
    "small-caption",
    "status-bar",
}


ICON_FACE_HINTS = ("icon", "symbol", "awesome", "material", "glyph")


SCRIPT_FACE = re.compile(
    r"(?<![a-z0-9])(?:jp|sc|tc|kr|cjk)(?![a-z0-9])|hiragino|meiryo|メイリオ|yu gothic|游|ゴシック|明朝|mincho"
    r"|biz ud|yakuhan|ms pgothic"
)


GRADIENT_CALL = re.compile(r"\b(?:linear|radial|conic)-gradient\(", re.IGNORECASE)


STYLE_BLOCK = re.compile(r"<style\b[^>]*>.*?</style\s*>", re.DOTALL | re.IGNORECASE)


CLASS_SELECTOR = re.compile(r"\.(-?[A-Za-z_][\w-]*)")


TW_GRADIENT_STOP = re.compile(r"\b(?:from|via|to)-(\w+)-\d{2,3}\b")


# impeccable ai-color-palette: TW_FROM_PURPLE with TW_TO_PURPLE (crates/core/src/checks/rules.rs).
TW_FROM_PURPLE = re.compile(r"\bfrom-(?:purple|violet|indigo)-\d+\b")


TW_TO_PURPLE = re.compile(r"\bto-(?:purple|violet|indigo|blue|cyan|pink|fuchsia)-\d+\b")


BLUE_WORDS = {"blue", "indigo", "sky", "cyan"}


PURPLE_WORDS = {"purple", "violet", "fuchsia"}


PINK_WORDS = {"pink", "rose"}


# OKLCH hue bands; 286 sits between Tailwind's indigo (max 281) and violet (min 291).
BLUE_HUES = (200, 286)


PURPLE_HUES = (286, 330)


MIN_CHROMA = 0.12


RADIUS_DECL = re.compile(r"border-radius\s*:\s*([^;}\n]+)", re.IGNORECASE)


TW_ROUNDED = re.compile(
    r"\brounded(?:-(?:t|b|l|r|tl|tr|bl|br|s|e|ss|se|es|ee))?-([\w.\[\]/%-]+)\b"
)


NEUTRAL_RADII = {"0", "0px", "none", "9999px", "full", "50%"}


SHADOW_DECL = re.compile(r"box-shadow\s*:\s*([^;}\n]+)", re.IGNORECASE)


SHADOW_COLOR = re.compile(
    r"\b(?:rgba?|hsla?|oklch|oklab|lab|lch|hwb)\(((?:[^()]|\([^()]*\))*)\)",
    re.IGNORECASE,
)


# An emoji: an astral pictograph or flag; a BMP code point with Emoji_Presentation=Yes; a symbol
# followed by U+FE0F, keycaps included. Arrows, stars and ticks without U+FE0F are text glyphs.
_EMOJI_BMP = (
    "\u231a\u231b\u23e9-\u23ec\u23f0\u23f3\u25fd\u25fe\u2614\u2615\u2648-\u2653\u267f\u2693\u26a1"
    "\u26aa\u26ab\u26bd\u26be\u26c4\u26c5\u26ce\u26d4\u26ea\u26f2\u26f3\u26f5\u26fa\u26fd\u2705"
    "\u270a\u270b\u2728\u274c\u274e\u2753-\u2755\u2757\u2795-\u2797\u27b0\u27bf\u2b1b\u2b1c\u2b50"
    "\u2b55"
)


EMOJI = re.compile(
    "(?:(?:[\U0001f300-\U0001faff\U0001f1e6-\U0001f1ff" + _EMOJI_BMP + "]"
    "|[#*0-9]\ufe0f?\u20e3"
    "|[\u00a9\u00ae\u203c\u2049\u2122\u2139\u2190-\u2bff\u3030\u303d\u3297\u3299]\ufe0f)"
    "\ufe0f?[\U000e0020-\U000e007f]*|\u200d)+"
)


EM_DASH = "—"


# S12-S18 patterns.
BG_CLIP_TEXT = re.compile(
    r"(?<![\w-])(?:-webkit-)?background-clip\s*:\s*text\b", re.IGNORECASE
)


BACKDROP_CLASS = re.compile(r"(?<![\w-])backdrop-blur(?:-[\w\[\]./%-]+)?(?![\w-])")


BACKDROP_DECL = re.compile(
    r"(?<![\w-])(?:-webkit-)?backdrop-filter\s*:\s*[^;}\n]*blur\(", re.IGNORECASE
)


# Loops and state animations; a class behind a variant prefix (data-[open]:animate-x) marks a state change.
STATIC_ANIMATIONS = ("spin", "ping", "pulse", "bounce", "marquee", "none")


ENTRANCE_CLASS = re.compile(r"(?<![\w:-])animate-([\w\[\]./-]+)")


PULSE_CLASS = re.compile(r"(?<![\w-])animate-(?:pulse|ping)(?![\w-])")


PULSE_TEXT = re.compile(r"\s*(?:new|live|新着)\s*</", re.IGNORECASE)


AOS_ATTR = re.compile(r"""\bdata-aos\s*=\s*["']([^"']*)["']""")


INITIAL_HIDDEN = re.compile(r"\binitial\s*=\s*\{\{[^}]*\bopacity\s*:\s*0\b")


TRACKING_ARBITRARY = re.compile(r"(?<![\w-])tracking-\[([\d.]+)(em|px|rem)\]")


UPPERCASE_DECL = re.compile(r"text-transform\s*:\s*uppercase", re.IGNORECASE)


LETTER_SPACING_DECL = re.compile(
    r"letter-spacing\s*:\s*([\d.]+)(em|px|rem)", re.IGNORECASE
)


EYEBROW_EM = 0.05


EYEBROW_NEXT = {"h1", "h2", "h3"}


ARROW_LINK = re.compile(
    r"<(?:a|button|Link|Button)\b([^>]*)>([^<>{}]*?)(\u2192|\u2197|\u203a|\u00bb|->)\s*</"
)


HIDDEN_CLASS = re.compile(r"sr-only|visually-hidden", re.IGNORECASE)


HEAD_BLOCK = re.compile(
    r"<(title|head|script|style)\b.*?</\1\s*>", re.DOTALL | re.IGNORECASE
)


DOT_JOINED = re.compile(r">[^<>{}]*\u00b7[^<>{}]*\u00b7[^<>{}]*<")


MAP_RENDERS = re.compile(
    r"\.map\(\s*(?:async\s*)?(?:\([^()]*\)|\w+)\s*=>\s*(?:\(\s*|\{[^{}]{0,200}?return\s*\(?\s*)?<[A-Za-z>]"
)


FETCH_CALL = re.compile(r"\bfetch\(|\buseQuery\b|\buseSWR\b|\baxios\b")


EMPTY_BRANCH = re.compile(
    r"\.length\s*===?\s*0|!\s*[\w.?\[\]]+\.length\b|\.length\s*\?|\bisEmpty\b|\bEmpty(?:[A-Z]\w*)?\b"
)


LOADING_BRANCH = re.compile(
    r"\b(?:loading(?!\s*=\s*[\"'])|sending|submitting|saving|pending|isLoading|isPending|isSubmitting|isFetching"
    r"|Skeleton|Spinner|Suspense)\b"
)


CONST_ARRAY = r"\bconst\s+{name}\s*(?::(?:[^=]|=>){{1,300}}?)?=\s*(?:\[|Array\.from\(\s*\{{\s*length\b)"


ERROR_BRANCH = re.compile(r"\b(?:error|isError|ErrorBoundary|catch)\b")


IMPORT_STMT = re.compile(r"(?ms)^[ \t]*import\b.*?[\"'][^\"'\n]+[\"'][ \t]*;?")


CSS_MEMBER = re.compile(r"\b(?:styles|classes|css|cls)\.\w+")


SHORT_STRING = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'")


TEMPLATE_STRING = re.compile(r"`[^`]*`")


TOAST_HANDLER = re.compile(
    r"\bon(?:Click|Select|Submit)\s*=\s*\{\s*(?:async\s*)?(?:\([^()]*\)|\w+)\s*=>\s*(\{\s*)?"
    r"(?:toast(?:\.(?:success|error|info|warning|message))?|alert)\s*\("
)


FORM_TAG = re.compile(r"<form\b", re.IGNORECASE)


FORM_LIB = re.compile(r"\b(?:useForm|react-hook-form|Formik|zodResolver)\b")


STATE_SIGNALS = (
    "required",
    "aria-required",
    "aria-invalid",
    "aria-describedby",
    "pattern=",
    'role="alert"',
    "role='alert'",
    "errors.",
    "errorMessage",
    "helperText",
    "FormMessage",
)


# S10 - a form that holds an entry field a reader fills in, and is no search, filter or lookup.
FORM_END = re.compile(r"</form\s*>|<form\b", re.IGNORECASE)


ENTRY_INPUT = re.compile(
    r"""<input\b[^>]*?\btype\s*=\s*["']?(?:email|password|tel|url|file)\b""",
    re.IGNORECASE,
)


ENTRY_TEXTAREA = re.compile(r"<textarea\b", re.IGNORECASE)


FIELD_TAG = re.compile(r"<(?:input|textarea|select)\b[^>]*>", re.IGNORECASE)


FORM_SEARCH_ROLE = re.compile(r"""(?<![\w-])role\s*=\s*["']?search\b""", re.IGNORECASE)


FORM_VALUE_ATTR = re.compile(
    r"""(?<![\w-])(?:action|id|class(?:Name)?)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""",
    re.IGNORECASE,
)


FORM_SEARCH_WORDS = {"search", "filter", "sort", "lookup", "track"}


SEARCH_FIELD = re.compile(
    r"""\btype\s*=\s*["']?search\b|\bname\s*=\s*["']?(?:q|query|keyword|kw|search)\b""",
    re.IGNORECASE,
)


# S11 - a card element opening inside another card element.
TAG_OPEN = re.compile(r"<(/?)([A-Za-z][\w.:-]*)")


RAW_BLOCK = re.compile(r"<(script|style|pre)\b.*?</\1\s*>", re.DOTALL | re.IGNORECASE)


CLASS_ATTR = re.compile(r"(?<![\w:-])(?:class|className)\s*=\s*")


STRING_LITERAL = re.compile(r"\"([^\"]*)\"|'([^']*)'|`([^`]*)`")


CARD_TOKEN = re.compile(r"(?:^|[-_])(?:card|panel)$")


# A colour utility on the card colour (bg-card, hover:border-card) paints an element and draws no card.
CARD_UTILITY = re.compile(
    r"^(?:[\w\[\]=&.-]+:)*(?:bg|text|border|ring|outline|fill|stroke|from|via|to|divide|decoration|placeholder|caret|accent|shadow)-(?:card|panel)$"
)
