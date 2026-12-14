"""The report, and the checks of meta, its provenance, profile and users."""

import re

import conventions

OKLCH = re.compile(r"^oklch\(\s*[^)]+\)$", re.IGNORECASE)


MS = re.compile(r"^(\d+(?:\.\d+)?)ms$")


JAPANESE_TEXT = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


# T8: permitted surface/renderer pairings, from references/stack-defaults.md.
PAIRINGS = {
    ("saas", "vite-react"),
    ("saas", "next-react"),
    ("lp", "astro-react"),
    ("lp", "next-react"),
    ("lp", "html"),
    ("desktop", "electron-vite"),
}


# T8 raises a warning for these: an existing project the skill did not
# choose the stack for. See the pairing table in references/stack-defaults.md.
WARNED_PAIRINGS = {
    ("saas", "server-templates"),
    ("lp", "vite-react"),
}


COLOR_KEYS = [
    "background",
    "foreground",
    "primary",
    "primary_foreground",
    "muted",
    "muted_foreground",
    "border",
    "destructive",
    "accent",
]


# Optional colour keys that the T9 count leaves out.
EXTRA_COLOR_KEYS = ("input", "success", "warning", "info")


GENERICS = ("sans-serif", "serif", "monospace")


RADIUS_STEPS = ["sm", "md", "lg"]


SHADOW_STEPS = ["sm", "md", "lg"]


NUMBER = r"(\d*\.?\d+)(%?)"


ALPHA_SLASH = re.compile(r"/\s*" + NUMBER + r"\s*\)")


ALPHA_FUNC = re.compile(
    r"(?:rgba|hsla)\(\s*[^,()]+,[^,()]+,[^,()]+,\s*" + NUMBER + r"\s*\)", re.IGNORECASE
)


ALPHA_HEX = re.compile(
    r"#(?:[0-9a-f]{6}([0-9a-f]{2})|[0-9a-f]{3}([0-9a-f]))(?![0-9a-f])", re.IGNORECASE
)


# T18: the sets a meta.users entry draws from. See references/tokens-format.md.
USER_SETS = {
    "frequency": ("daily", "weekly", "occasional", "first"),
    "expertise": ("novice", "intermediate", "expert"),
    "basis": ("observed", "reported", "assumed"),
}


# T18: basis may also be an object that maps these fields to one of these values.
BASIS_FIELDS = ("role", "frequency", "expertise", "job")


BASIS_FIELD_VALUES = ("reported", "assumed")


# T19: the visible choices whose source meta.provenance records, and the
# prefixes a source starts with. T20 accepts the first three as a decision.
PROVENANCE_KEYS = (
    "color.primary",
    "color.accent",
    "typography.display",
    "typography.body",
)


PROVENANCE_PREFIXES = ("brand:", "reference:", "user:", "lookup:", "derived:")


DECIDED_PREFIXES = ("brand:", "reference:", "user:")


# T21: the neutrals that share the primary hue at low chroma (tokens-format.md, rule 1).
NEUTRAL_KEYS = ("background", "muted", "muted_foreground", "border")


NEUTRAL_MAX_CHROMA = 0.012


NEUTRAL_TINT_CHROMA = 0.004


NEUTRAL_MAX_HUE_GAP = 15


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, check_id, path, message):
        self.errors.append({"id": check_id, "path": path, "message": message})

    def warn(self, check_id, path, message):
        self.warnings.append({"id": check_id, "path": path, "message": message})


def get(obj, path):
    """Walk a dotted path, returning None when any segment is missing."""
    node = obj
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def shadow_alpha(text):
    """Return the alpha of the first colour in a shadow value as a float, or None."""
    found = ALPHA_SLASH.search(text) or ALPHA_FUNC.search(text)
    if found:
        value = float(found.group(1))
        return round(value / 100 if found.group(2) else value, 2)
    found = ALPHA_HEX.search(text)
    if found:
        byte = found.group(1) or found.group(2) * 2
        return round(int(byte, 16) / 255, 2)
    return None


def check_meta(doc, rep):
    for path in (
        "meta.name",
        "meta.surface",
        "meta.stack.renderer",
        "meta.stack.tailwind",
        "meta.stack.base",
        "meta.defaults_applied",
    ):
        html_without_tailwind = (
            path == "meta.stack.tailwind" and get(doc, "meta.stack.renderer") == "html"
        )
        if (
            get(doc, path) is None
            and path != "meta.stack.base"
            and not html_without_tailwind
        ):
            rep.error("T1", path, "required field is missing")
    if "reference" not in (get(doc, "meta") or {}):
        rep.error(
            "T1",
            "meta.reference",
            "required field is missing (write null when nothing is referenced)",
        )
    name = get(doc, "meta.name")
    if name is not None and not (isinstance(name, str) and name.strip()):
        rep.error("T1", "meta.name", "must be a non-empty string")

    surface = get(doc, "meta.surface")
    if surface is not None and surface not in ("saas", "lp", "desktop"):
        rep.error(
            "T1",
            "meta.surface",
            f"expected 'saas', 'lp' or 'desktop', found {surface!r}",
        )

    structure = get(doc, "meta.structure")
    if structure is not None and structure not in ("ooui", "task"):
        rep.error(
            "T1", "meta.structure", f"expected 'ooui' or 'task', found {structure!r}"
        )

    tailwind = get(doc, "meta.stack.tailwind")
    if tailwind is not None and str(tailwind) != "4":
        rep.error(
            "T7",
            "meta.stack.tailwind",
            f"expected '4' (null is allowed when renderer is 'html'), found {tailwind!r}; version 3 is out of scope",
        )

    check_stack(doc, surface, rep)

    applied = get(doc, "meta.defaults_applied")
    if applied is not None and not isinstance(applied, list):
        rep.error("T1", "meta.defaults_applied", "must be an array of strings")


def check_stack(doc, surface, rep):
    """T8 and T1 on meta.stack."""
    renderer = get(doc, "meta.stack.renderer")
    if surface and renderer:
        if (surface, renderer) in WARNED_PAIRINGS:
            rep.warn(
                "T8",
                "meta.stack",
                f"pairing {surface}/{renderer} is admitted for an existing project only; "
                "record the project's stack in defaults_applied",
            )
        elif (surface, renderer) not in PAIRINGS:
            rep.error(
                "T8",
                "meta.stack",
                f"pairing {surface}/{renderer} is not in the table in stack-defaults.md",
            )
    astryx_base = get(doc, "meta.stack.base") == "astryx"
    if astryx_base and renderer != "vite-react":
        rep.error(
            "T8",
            "meta.stack",
            f"base astryx needs renderer vite-react, found {renderer!r} (references/astryx.md)",
        )
    if astryx_base != (get(doc, "meta.reference") == "astryx"):
        rep.error(
            "T8",
            "meta.stack",
            "meta.reference astryx and meta.stack.base astryx go together (references/astryx.md)",
        )

    base = get(doc, "meta.stack.base")
    if renderer in ("html", "server-templates"):
        if base is not None:
            rep.error(
                "T1", "meta.stack.base", f"must be null when renderer is {renderer!r}"
            )
    elif base not in ("base-ui", "radix", "react-aria", "smarthr-ui", "astryx"):
        rep.error(
            "T1",
            "meta.stack.base",
            f"expected base-ui, radix, react-aria, smarthr-ui or astryx, found {base!r}",
        )


def check_provenance(doc, rep):
    """T19 - meta.provenance: where each visible choice came from."""
    provenance = get(doc, "meta.provenance")
    if not isinstance(provenance, dict):
        rep.warn(
            "T19",
            "meta.provenance",
            "missing; record the source of "
            + ", ".join(PROVENANCE_KEYS)
            + " (references/tokens-format.md)",
        )
        return
    for key in PROVENANCE_KEYS:
        value = provenance.get(key)
        if value is None:
            rep.warn(
                "T19",
                f"meta.provenance.{key}",
                "missing; record where this choice came from",
            )
        elif not (isinstance(value, str) and value.startswith(PROVENANCE_PREFIXES)):
            rep.warn(
                "T19",
                f"meta.provenance.{key}",
                f"expected a source starting with {', '.join(PROVENANCE_PREFIXES)}, found {value!r}",
            )


def check_logo(doc, rep):
    logo = get(doc, "meta.logo")
    if (
        "logo" in (get(doc, "meta") or {})
        and logo is not None
        and not (isinstance(logo, str) and logo.strip())
    ):
        rep.error("T1", "meta.logo", "must be a path to the logo file, or null")


def check_profile(doc, rep):
    """T24 - meta.profile and meta.profile_product name a profile of profiles/ and one of its products."""
    profile, product = get(doc, "meta.profile"), get(doc, "meta.profile_product")
    if profile is None:
        if product is not None:
            rep.error(
                "T24",
                "meta.profile_product",
                "set while meta.profile is null; name the profile, or write null",
            )
        return
    if not isinstance(profile, str) or not (
        product is None or isinstance(product, str)
    ):
        rep.error(
            "T24",
            "meta.profile",
            "meta.profile and meta.profile_product are each a string or null",
        )
        return
    profiles = conventions.load_profiles()
    if profile not in profiles:
        rep.error(
            "T24",
            "meta.profile",
            f"{profile!r} has no file under profiles/; the profiles are "
            f"{', '.join(sorted(profiles)) or 'none'} (references/profiles.md)",
        )
    elif product is not None and product not in (
        profiles[profile].get("products") or {}
    ):
        rep.error(
            "T24",
            "meta.profile_product",
            f"{product!r} is outside the products of {profile!r}: "
            f"{', '.join(sorted(profiles[profile].get('products') or {})) or 'none'}",
        )


def check_basis_object(basis, where, rep):
    """T18 - basis as an object: field name -> reported or assumed."""
    if not basis:
        rep.error(
            "T18", where, f"empty; name at least one of {', '.join(BASIS_FIELDS)}"
        )
    for field, value in basis.items():
        if field not in BASIS_FIELDS:
            rep.error(
                "T18",
                f"{where}.{field}",
                f"expected one of {', '.join(BASIS_FIELDS)}, found {field!r}",
            )
        elif value not in BASIS_FIELD_VALUES:
            rep.error(
                "T18",
                f"{where}.{field}",
                f"expected one of {', '.join(BASIS_FIELD_VALUES)}, found {value!r}",
            )


def check_users(doc, rep):
    """T18 - meta.users: required on saas and desktop, validated wherever it is present."""
    users = get(doc, "meta.users")
    if users is None or users == []:
        surface = get(doc, "meta.surface")
        if surface in ("saas", "desktop"):
            rep.error(
                "T18",
                "meta.users",
                f"required and non-empty when surface is {surface!r}; "
                "name each user group (role, frequency, expertise, job, basis)",
            )
        return
    if not isinstance(users, list):
        rep.error("T18", "meta.users", "must be an array of user groups")
        return
    for index, entry in enumerate(users):
        where = f"meta.users[{index}]"
        if not isinstance(entry, dict):
            rep.error("T18", where, "must be an object")
            continue
        for field in ("role", "job"):
            value = entry.get(field)
            if not (isinstance(value, str) and value.strip()):
                rep.error("T18", f"{where}.{field}", "required, a non-empty string")
        for field, allowed in USER_SETS.items():
            value = entry.get(field)
            if field not in entry:
                rep.error("T18", f"{where}.{field}", "required field is missing")
            elif field == "basis" and isinstance(value, dict):
                check_basis_object(value, f"{where}.basis", rep)
            elif value not in allowed:
                rep.error(
                    "T18",
                    f"{where}.{field}",
                    f"expected one of {', '.join(allowed)}, found {value!r}",
                )


def clearing_hint(value, clearing):
    """The T20 message tail that names the nearest value clearing every default."""
    if clearing is None:
        return ""
    return f"; or keep the hue and take {clearing}, the nearest darker lightness that matches no default"
