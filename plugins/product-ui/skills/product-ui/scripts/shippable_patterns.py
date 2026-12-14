"""Regular expressions and word lists the ST checks read."""

import re

# .scss joins the scope for ST10 only, read as plain CSS: a nested rule contributes
# its own declarations but not its parent's selector, which ST10 does not need.
STYLESHEET_SUFFIXES = {".css", ".scss"}


SCOPE_SUFFIXES = {
    ".html",
    ".htm",
    ".jsx",
    ".tsx",
    ".vue",
    ".svelte",
    ".astro",
} | STYLESHEET_SUFFIXES


SKIP_DIRS = {
    "node_modules",
    "dist",
    "build",
    ".next",
    ".git",
    ".svelte-kit",
    "out",
    "coverage",
    "fixtures",
    "vendor",
}


SKIP_PATTERNS = (".min.", ".test.", ".spec.")


# Script and catalog files: their strings are read through ts_strings.py, the one rule
# check_copy.py uses too. Only ST1-ST6, ST8 and ST9 run on them.
SCRIPT_SUFFIXES = {".ts", ".js", ".mjs"}


CATALOG_SUFFIXES = {".json", ".ts"}


CATALOG_DIRS = {"locales", "locale", "i18n", "messages", "lang"}


SCRIPT_SKIP = re.compile(
    r"\.d\.ts$|\.config\.|\.min\.|\.test\.|\.spec\.", re.IGNORECASE
)


# ST3 allows a capability sentence on a promotional surface. meta.surface in the
# nearest tokens.json settles it; the path heuristics are the fallback when no
# tokens.json and no --surface are available.
LANDING_SURFACES = {"lp"}


LANDING_DIRS = {"marketing", "landing", "lp"}


LANDING_NAMES = ("landing", "hero")


ST1 = [
    re.compile(
        r"(?:この|本)(?:画面|ページ|ダッシュボード|タブ|セクション|アプリ|サービス|機能)(?:では|から|で|には)"
    ),
    re.compile(r"^\s*ここでは"),
    re.compile(
        r"\b(?:This|The)\s+(?:page|screen|dashboard|view|section|tab|app)\s+"
        r"(?:lets|allows|enables|shows|displays|helps)\b",
        re.IGNORECASE,
    ),
]


JA_POSITION = re.compile(
    r"(?:下記|上記|以下|左記|右記|下|上|右|左)の"
    r"(?:フォーム|入力欄|ボタン|欄|メニュー|タブ|カード|リンク|チェックボックス|プルダウン)"
)


JA_INSTRUCTION = re.compile(r"ください|入力|選択|押|クリック|タップ|参照|ご覧")


EN_POSITION = [
    re.compile(
        r"\b(?:enter|fill|select|choose|click|tap|see|use|complete|review)\b"
        r"[^.!?]{0,60}\b(?:form|field|button|table|list|menu|section|input|box|link)\b"
        r"[^.!?]{0,20}\b(?:below|above)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bthe\s+(?:form|field|button|table|list|menu|section|input|box|link)\s+"
        r"(?:below|above)\b",
        re.IGNORECASE,
    ),
    # The end anchor keeps "Enter a value above 10" a comparison.
    re.compile(
        r"\b(?:enter|fill|select|choose|click|tap|see|use|complete|review)\b"
        r"[^.!?<>]{0,60}\b(?:below|above)\s*[.:!]?\s*(?:$|<)",
        re.IGNORECASE,
    ),
]


ST3_JA = re.compile(
    r"(?:でき|出来)ます。?\s*$|が表示されます。?\s*$|をご覧いただけます。?\s*$"
)


ST3_EN = re.compile(
    r"^\s*(?:You can|You'll be able to|You are able to)\b", re.IGNORECASE
)


ST3_MAX_CHARS = 80


EMPTY_STATE = re.compile(
    r"empty|no-?data|nodata|zero|no-?results?|not-?found|cannot|"
    r"空|ありません|ございません|0件",
    re.IGNORECASE,
)


# A tooltip states what a control does; that is the whole job of a tooltip. Alt text
# is never on screen as a string.
TOOLTIP_SOURCES = {"title", "tooltip"}


ST3_SKIP_SOURCES = TOOLTIP_SOURCES | {"alt"}


# ST3 reads the string that follows a heading. Not visible strings: attributes that
# only a tooltip, a screen reader or an image carries.
HIDDEN_SOURCES = ST3_SKIP_SOURCES | {"aria-label"}


HEADING_OPEN = re.compile(
    r"<(?P<tag>[hH][1-3]|(?:[A-Z][\w.]*)?(?:Heading|Title))\b[^<>]*>"
)


HELPER_PROPS = {"helpertext", "helptext", "hint", "description", "caption", "subtitle"}


LABEL_PROPS = {"label", "aria-label"}


HELPER_CLASS = re.compile(
    r"<(?P<tag>[A-Za-z][\w.-]*)\b(?P<attrs>[^<>]*\bclass(?:Name)?\s*=\s*[\"'](?:[^\"']*\s)?"
    r"(?:[\w-]*__)?(?:help|hint|description|caption|form-text|field-note"
    r"|(?:help|helper|hint|caption|note|description)-(?:text|message|form|field)"
    r"|(?:form|field)-(?:help|helper|hint|caption|note|description))(?:\s[^\"']*)?[\"'][^<>]*)>"
    r"(?P<text>[^<>{}]+)<"
)


LABEL_TAG = re.compile(r"<(?:label|FormLabel|Label)\b[^<>]*>(?P<text>[^<>{}]+)<")


CONSTRAINT = re.compile(
    r"[0-9０-９]|半角|全角|文字|以内|以上|以下|必須|任意|形式|拡張子|桁|バイト|@|"
    r"\b(?:format|max|min|maximum|minimum|required|optional|characters?|digits?|"
    r"must|at least|up to|MB|KB)\b",
    re.IGNORECASE,
)


ST4_OVERLAP = 0.6


ST4_WINDOW = 600


ST5_JA = re.compile(
    r"(?:色|アイコン|マーク|バッジ|印|ラベル)[^。]{0,20}?(?:示し|表し|意味し)ます"
)


ST5_EN = re.compile(
    r"\b(?:red|green|amber|yellow|orange|grey|gray|blue)\b[^.]{0,30}"
    r"\b(?:means|indicates|shows|denotes)\b",
    re.IGNORECASE,
)


ST6_FIRST = re.compile(r"まず|最初に|はじめに")


ST6_NEXT = re.compile(r"次に|その後|続いて|最後に")


ST6_IMPERATIVE = re.compile(r"してください|して下さい")


ST6_EN = re.compile(r"\bFirst,")


ST6_EN_NEXT = re.compile(r"\bThen\b")


# Markup-only signals: the bare word "steps" in visible prose is how onboarding prose reads.
WIZARD = re.compile(
    r"stepper|wizard|role\s*=\s*[\"']tablist[\"']|aria-current\s*=\s*[\"']step[\"']"
    r"|<ol\b|<Steps?\b|[\"']steps?[\"']",
    re.IGNORECASE,
)


# Japanese glyphs lose their strokes where Latin letters still read, so the Latin
# allowance does not extend to a run holding a single CJK character.
CJK = re.compile(r"[぀-ヿ一-鿿]")


MIN_PX = 14.0


LATIN_MIN_PX = 12.0


LATIN_MAX_RUN = 24


ST10_ROOT_PX = 16.0  # ST10 judges a declaration on its own, so rem is 16px there.


CSS_KEYWORDS = {
    "xx-small": 9.0,
    "x-small": 10.0,
    "small": 13.0,
    "medium": 16.0,
    "large": 18.0,
    "x-large": 24.0,
    "xx-large": 32.0,
}


CSS_RELATIVE = {"smaller": 0.83, "larger": 1.2}


ABSOLUTE_UNITS = {"px": 1.0, "pt": 4.0 / 3.0}


TW_SCALE = {
    "xs": 12.0,
    "sm": 14.0,
    "base": 16.0,
    "lg": 18.0,
    "xl": 20.0,
    "2xl": 24.0,
    "3xl": 30.0,
    "4xl": 36.0,
    "5xl": 48.0,
    "6xl": 60.0,
    "7xl": 72.0,
    "8xl": 96.0,
    "9xl": 128.0,
}


LENGTH = re.compile(r"^(-?\d*\.?\d+)\s*(px|rem|em|pt|%)?$", re.IGNORECASE)


PX_LITERAL = re.compile(r"(\d*\.?\d+)\s*px", re.IGNORECASE)


VAR_CALL = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,([^()]*))?\)", re.IGNORECASE)


MATH_CALL = re.compile(r"\b(?:clamp|min|max)\s*\(", re.IGNORECASE)


IMPORTANT = re.compile(r"!\s*important", re.IGNORECASE)


# Stylesheets.
CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)


FONT_SIZE_DECL = re.compile(r"(?<![\w-])font-size\s*:\s*([^;{}]+)", re.IGNORECASE)


CUSTOM_DECL = re.compile(r"(--[\w-]+)\s*:\s*([^;{}]+)")


MEDIA_PRELUDE = re.compile(r"@media\b(.*)", re.IGNORECASE | re.DOTALL)


PRINT_TYPE = re.compile(r"\bprint\b", re.IGNORECASE)


# A combinator, a pseudo-class, a pseudo-element and an attribute selector are all
# out of reach (ban-list.md, "Out of reach"), so a selector carrying one is skipped.
UNREADABLE_SELECTOR = re.compile(r"[:\[\]*,>+~]")


COMPOUND = re.compile(r"^(?P<tag>[A-Za-z][\w-]*)?(?P<rest>(?:[#.][\w.-]*)*)$")


ROOT_SELECTORS = {"html", ":root"}


THEME_NAMES = ("theme.css", "tokens.css")


LINK_OR_STYLE = re.compile(
    r"<link\b[^<>]*>|<style\b[^<>]*>.*?</style>", re.DOTALL | re.IGNORECASE
)


STYLE_BODY = re.compile(r"<style\b[^<>]*>(.*?)</style>", re.DOTALL | re.IGNORECASE)


REL_STYLESHEET = re.compile(r"\brel\s*=\s*[\"']?stylesheet\b", re.IGNORECASE)


HREF = re.compile(r"\bhref\s*=\s*(?:[\"']([^\"']+)[\"']|([^\s\"'<>]+))", re.IGNORECASE)


# Markup.
HIDDEN_TAGS = {"script", "style", "template", "noscript", "title"}


VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}


ATTR_CLASS = re.compile(
    r"\bclass(?:Name)?\s*=\s*(?:[\"']([^\"']*)[\"']|([^\s\"'<>/=]+))"
)


ATTR_ID = re.compile(r"\bid\s*=\s*(?:[\"']([^\"']*)[\"']|([^\s\"'<>/=]+))")


STYLE_SIZE = re.compile(r"(?<![\w-])font-size\s*:\s*([^;\"'}]+)", re.IGNORECASE)


JSX_SIZE = re.compile(r"\bfontSize\s*:\s*[\"']?([^,}\"']+)[\"']?")


SVG_SIZE = re.compile(
    r"(?<![\w-])font-size\s*=\s*[\"']?([\w.%-]+)[\"']?", re.IGNORECASE
)


# A variant prefix - md:text-xs, hover:text-lg - is not read: the size it sets is
# conditional, and the unprefixed class on the same element is the one that always lands.
TW_SIZE = re.compile(r"\btext-(xs|sm|base|lg|xl|[2-9]xl)\b")


TW_ARBITRARY_SIZE = re.compile(r"\btext-\[(\d*\.?\d+)(px|rem|pt)\]")


# A JSX expression standing alone is code.
JSX_ONLY = re.compile(r"^\{[^{}]*\}$", re.DOTALL)


HAS_RUN = re.compile(r"[0-9A-Za-z぀-ヿ一-鿿]")


ST8 = re.compile(
    r"説明テキスト|ダミーテキスト|サンプルテキスト|テキストが入ります|ここにテキスト|"
    r"lorem ipsum|description goes here|placeholder text|^\s*TODO[:：]",
    re.IGNORECASE,
)


ST9_JA_METHOD = re.compile(
    r"検定|仮説|p値|有意|偽陽性|信頼区間|記述統計|標準誤差|パラメータ|パラメーター|補正|調整|推定|"
    r"集計|標本|サンプル|ベンチマーク|閾値|しきい値|最適化|統計"
)


ST9_JA_NEGATION = re.compile(
    r"[てで]いない|[てで]いません|[てで]いなかった|ではない|ではなく|ではありません|しない|しません|せず"
)


ST9_EN_METHOD = re.compile(
    r"\b(?:tests?|tested|hypothesis|p-values?|significan\w*|false positives?|confidence intervals?|"
    r"parameters?|tuned|fitted|adjusted|optimi[sz]ed|samples?|benchmarks?|models?|statistics?)\b",
    re.IGNORECASE,
)
