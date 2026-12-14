"""Regular expressions and word lists the C checks read, the report and the string record."""

import re

from ts_strings import line_of

MARKUP_EXT = {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro"}


COMPONENT_EXT = {".jsx", ".tsx", ".vue", ".svelte", ".astro"}


CATALOG_EXT = {".json", ".ts"}


SCRIPT_EXT = {".ts", ".js", ".mjs"}


SCRIPT_SKIP = re.compile(r"\.d\.ts$|\.config\.", re.IGNORECASE)


CATALOG_DIRS = {"locales", "locale", "i18n", "messages", "lang"}


EXCLUDE_DIRS = {
    "node_modules",
    "dist",
    "build",
    ".next",
    ".git",
    ".svelte-kit",
    "coverage",
    "vendor",
}


EXCLUDE_FILE = re.compile(r"\.(test|spec|min)\.", re.IGNORECASE)


# Consent, statute and regulated copy keeps the register it was drafted in.
# See "The carve-out" in references/ui-copy.md.
CARVE_OUT = {"legal", "terms", "privacy", "policy"}


# C6 allows machine-facing precision on these surfaces.
PRECISION_DIRS = {"admin", "debug", "audit", "devtools"}


# C11 allows an exclamation mark where the copy is promotional.
PROMOTIONAL_DIRS = {"marketing", "landing", "lp"}


# C10 skips script and catalog files that hold sample data.
SAMPLE_NAMES = {
    "mock",
    "mocks",
    "sample",
    "samples",
    "fixture",
    "fixtures",
    "seed",
    "data",
}


JAPANESE = re.compile(r"[぀-ヿ一-鿿]")


TAG_KIND = {
    "button": "button",
    "a": "link",
    "label": "label",
    "h1": "heading",
    "h2": "heading",
    "h3": "heading",
    "h4": "heading",
    "h5": "heading",
    "h6": "heading",
    "th": "label",
    "dt": "label",
}


COMPONENT_KIND = {
    "Button": "button",
    "AlertDialogAction": "button",
    "AlertDialogCancel": "button",
    "MenuItem": "button",
    "DropdownMenuItem": "button",
    "Label": "label",
    "FormLabel": "label",
    "CardTitle": "heading",
    "DialogTitle": "heading",
    "AlertDialogTitle": "heading",
    "SheetTitle": "heading",
    "DrawerTitle": "heading",
    "FormMessage": "error",
    "AlertTitle": "error",
    "TooltipContent": "tooltip",
    "Link": "link",
    "NavLink": "link",
    "TableHead": "label",
    "Heading": "heading",
    "TableHeaderCell": "label",
}


LABEL_KINDS = {"button", "label", "heading", "error", "tooltip", "placeholder", "link"}


# One <svg>...</svg> up to its own closing tag. prepare_markup shrinks each to `<svg/>`, so the
# leading icon of TEXT_ELEMENT is a self-closing tag and cannot run past a later </svg>.
SVG_BLOCK = re.compile(r"<svg\b[^<>]*>(?s:.*?)</svg\s*>")


TEXT_ELEMENT = re.compile(
    r"<(?P<tag>[A-Za-z][A-Za-z0-9]*)(?P<attrs>[^<>]*)>"
    r"(?:\s*<[A-Za-z][^<>]*/>)*"  # a leading icon child
    r"(?P<text>[^<>{}]+)"
    r"(?P<hidden>(?:<span\b[^<>]*(?:sr-only|visually-hidden)[^<>]*>[^<>]*</span>)*)"  # text read aloud only
    r"</",
)


INLINE_TAGS = {"span", "b", "strong", "em", "i", "small", "mark", "sub", "sup", "abbr"}


# Text between two `<` of script code (`i<n`, a generic) is code, not copy.
SCRIPT_TEXT = re.compile(r"=>|\)\s*\{|;\s*\n|\s=\s")


HEADING = re.compile(
    r"<(?P<tag>h[1-6])\b[^<>]*>(?P<inner>(?s:.{0,2000}?))</(?P=tag)\s*>", re.IGNORECASE
)


TAG = re.compile(r"<[^<>]*>")


# A paragraph whose text runs across inline children (a link, an emphasis) is read as one sentence.
PARAGRAPH = re.compile(
    r"<(?P<tag>p|li|dd)\b[^<>]*>(?P<inner>(?s:.{0,2000}?))</(?P=tag)\s*>", re.IGNORECASE
)


PARAGRAPH_CHILD = re.compile(
    r"</?(?:a|br|code|kbd|" + "|".join(sorted(INLINE_TAGS)) + r")\b[^<>]*>",
    re.IGNORECASE,
)


ATTR_TEXT = re.compile(
    r"(?<![\w-])(?P<name>aria-label|placeholder|title|alt)\s*=\s*[\"'](?P<text>[^\"']+)[\"']",
)


ATTR_KIND = {
    "aria-label": "aria",
    "placeholder": "placeholder",
    "title": "tooltip",
    "alt": "alt",
}


ARIA_LABEL = re.compile(r"(?<![\w-])aria-label\s*=\s*[\"'](?P<text>[^\"']+)[\"']")


DISCLOSURE = re.compile(r"(?<![\w-])aria-(?:expanded|controls)\b")


LABEL_FOR = re.compile(r"(?<![\w-])(?:for|htmlFor)\s*=\s*[\"'](?P<id>[^\"']+)[\"']")


OPTION_CONTROL = re.compile(
    r"<(?P<tag>input|Checkbox|RadioGroupItem|Switch)\b(?P<attrs>[^<>]*)>"
)


OPTION_TYPE = re.compile(r"type\s*=\s*[\"'](?:checkbox|radio)[\"']")


ELEMENT_ID = re.compile(r"(?<![\w-])id\s*=\s*[\"'](?P<id>[^\"']+)[\"']")


BLOCK_EDGE = re.compile(
    r"</?(?:p|li|div|dd|dt|td|th|tr|ul|ol|section|article|nav|header|footer|main|form|table|h[1-6])\b",
    re.IGNORECASE,
)


# Blanked before extraction. A .vue file keeps its <template>: that is its markup.
HIDDEN_BLOCKS = [
    re.compile(pattern, re.DOTALL)
    for pattern in (
        r"<script\b.*?</script\s*>",
        r"<style\b.*?</style\s*>",
        r"<head(?=[\s>]).*?</head\s*>",
        r"<(?:noscript|title)(?=[\s>]).*?</(?:noscript|title)\s*>",
    )
]


TEMPLATE_BLOCK = re.compile(r"<template(?=[\s>]).*?</template\s*>", re.DOTALL)


# A capitalised component's text props, and the first string a toast call shows.
PROP = re.compile(
    r"(?<![\w-])(?P<name>title|heading|subtitle|description|label|text|message|caption"
    r"|emptyText|helperText)\s*=\s*"
    r"(?:\"(?P<d>[^\"]*)\"|'(?P<s>[^']*)'|\{\s*(?:\"(?P<jd>[^\"]*)\"|'(?P<js>[^']*)')\s*\})"
)


PROP_KIND = {"title": "heading", "heading": "heading", "label": "label"}


# Components whose `label` prop is the button's visible text, as Astryx's Button has it.
BUTTON_LABEL = {"Button"}


TOAST = re.compile(
    r"\btoast(?:\.(?:success|error))?\(\s*(?:\"(?P<d>[^\"]*)\"|'(?P<s>[^']*)'|`(?P<t>[^`$]*)`)"
)


# C27 reads the text inside these blocks as a testimonial.
TESTIMONIAL_OPEN = re.compile(
    r"<(?P<tag>blockquote)\b[^<>]*>"
    r"|<(?P<role>[A-Za-z][A-Za-z0-9]*)\b[^<>]*(?:class|className|id|data-[\w-]+)\s*=\s*[\"'{][^<>]*testimonial[^<>]*>",
    re.IGNORECASE,
)


# A // after a scheme (https://), a word or inside an attribute value (href="//cdn") stays.
COMMENT = re.compile(r"/\*.*?\*/|(?<![:\w\"'=])//[^\n]*|<!--.*?-->", re.DOTALL)


# Containers whose headings the reader does not meet on the screen (C20); prepare_markup blanks `<template>` outside .vue files.
EXCLUDED_TAGS = {"nav", "header", "footer", "aside", "menu", "dialog"}


EXCLUDED_ROLES = re.compile(
    r"role\s*=\s*[\"'](?:navigation|menu|dialog|alertdialog|tabpanel)[\"']"
)


ARIA_HIDDEN = re.compile(r"aria-hidden\s*=\s*(?:[\"']true[\"']|\{\s*true\s*\})")


CLASS_ATTR = re.compile(
    r"(?:class|className)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|\{`([^`]*)`\})"
)


HIDDEN_CLASS = re.compile(
    r"hidden|[\w-]+:hidden|d-none|d-\w+-none|sr-only|slick-cloned|swiper-slide-duplicate"
)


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
    "source",
    "track",
    "wbr",
}


TAG_TOKEN = re.compile(
    r"<(?P<close>/?)(?P<tag>[A-Za-z][A-Za-z0-9.:_-]*)(?P<attrs>(?:[^<>\"']|\"[^\"<>]*\"|'[^'<>]*')*?)(?P<self>/?)>"
)


# C17 reads the element text inside these blocks as navigation items.
NAV_OPEN = re.compile(
    r"<(?P<tag>nav|NavigationMenu|SidebarMenu)\b[^<>]*>"
    r"|<(?P<role>[A-Za-z][A-Za-z0-9]*)\b[^<>]*role\s*=\s*[\"']navigation[\"'][^<>]*>",
)


NAV_KEYS = {"nav", "navigation", "sidebar"}


# A search field inside the navigation keeps its placeholder and its tooltip.
NAV_SKIP_KINDS = {"placeholder", "tooltip"}


# A breadcrumb names where the reader is, and its last item may be a task.
BREADCRUMB = re.compile(r"breadcrumb|パンくず", re.IGNORECASE)


SUPPRESS = re.compile(
    r"product-ui:\s*ignore(?P<file>-file)?\s+(?P<id>[SC]\d+)(?P<rest>[^\n]*)"
)


def parse_suppressions(text):
    """Return (by_line, by_file, bare): line->ids, ids, and lines of reason-less forms."""
    by_line, by_file, bare = {}, set(), []
    for match in SUPPRESS.finditer(text):
        line = line_of(text, match.start())
        reason = re.sub(r"(\*/\}?|-->)\s*$", "", match.group("rest")).strip()
        if not reason:
            bare.append(line)
            continue
        check_id = match.group("id")
        if match.group("file"):
            by_file.add(check_id)
        else:
            by_line.setdefault(line, set()).add(check_id)
            by_line.setdefault(line + 1, set()).add(check_id)
    return by_line, by_file, bare


class Report:
    def __init__(self):
        self.findings = []
        self.suppress = {}  # path -> (by_line, by_file)

    def add(self, severity, check_id, path, line, message):
        by_line, by_file = self.suppress.get(path, ({}, set()))
        if check_id in by_file or check_id in by_line.get(line, ()):
            return
        self.findings.append(
            {
                "severity": severity,
                "id": check_id,
                "file": path,
                "line": line,
                "message": message,
            }
        )

    @property
    def errors(self):
        return [f for f in self.findings if f["severity"] == "ERROR"]

    @property
    def warnings(self):
        return [f for f in self.findings if f["severity"] == "WARN"]


class Str:
    """One string a user will see, with everything the checks need to judge it."""

    def __init__(
        self,
        text,
        kind,
        path,
        line,
        key=None,
        nav=False,
        offset=0,
        testimonial=False,
        name=None,
        hidden=False,
        option=False,
        disclosure=False,
        alone=None,
    ):
        self.text = text.strip()
        self.kind = kind
        self.path = path
        self.line = line
        self.key = key
        self.nav = nav
        self.offset = offset
        self.testimonial = testimonial
        self.name = (
            name or self.text
        ).strip()  # the accessible name: aria-label, else the text read aloud
        self.hidden = hidden  # inside a container the reader does not meet (C20)
        self.option = option  # a label that names no text field: a checkbox or radio option, a table header (C14)
        self.disclosure = disclosure  # a button that opens or closes a panel (C14)
        self.alone = alone  # a link that is all the text of its block (C5)
        self.sample = False  # from a sample-data file (C10)

    @property
    def japanese(self):
        return bool(JAPANESE.search(self.text))


def nav_key(key):
    return bool(set(re.split(r"[._\-/]", key.lower())) & NAV_KEYS)
