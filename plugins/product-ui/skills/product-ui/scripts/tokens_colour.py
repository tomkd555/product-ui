"""The checks of colours, the type scale, spacing, radius, shadow, motion and status words."""

import math
import re

import colour
from tokens_meta import (
    COLOR_KEYS,
    DECIDED_PREFIXES,
    EXTRA_COLOR_KEYS,
    JAPANESE_TEXT,
    MS,
    NEUTRAL_KEYS,
    NEUTRAL_MAX_CHROMA,
    NEUTRAL_MAX_HUE_GAP,
    NEUTRAL_TINT_CHROMA,
    OKLCH,
    RADIUS_STEPS,
    SHADOW_STEPS,
    clearing_hint,
    get,
    shadow_alpha,
)


def check_color(doc, rep):
    color = get(doc, "color")
    if not isinstance(color, dict):
        rep.error("T1", "color", "required field is missing")
        return

    for key in COLOR_KEYS:
        if key not in color:
            rep.error("T1", f"color.{key}", "required colour is missing")

    for key, value in color.items():
        if not isinstance(value, str) or not OKLCH.match(value.strip()):
            rep.error(
                "T2", f"color.{key}", f"expected oklch(...) notation, found {value!r}"
            )

    check_default_colours(doc, color, rep)
    check_neutrals(doc, rep)

    counted = len([key for key in color if key not in EXTRA_COLOR_KEYS])
    if counted > 12:
        rep.warn(
            "T9",
            "color",
            f"{counted} colours declared; twelve is the ceiling this skill recommends",
        )

    dark = get(doc, "color_dark")
    if dark is not None:
        if not isinstance(dark, dict):
            rep.error("T1", "color_dark", "must be an object")
            return
        for key, value in dark.items():
            if key not in color:
                rep.error("T3", f"color_dark.{key}", "has no counterpart in color")
            if not isinstance(value, str) or not OKLCH.match(value.strip()):
                rep.error(
                    "T2",
                    f"color_dark.{key}",
                    f"expected oklch(...) notation, found {value!r}",
                )


def check_default_colours(doc, color, rep):
    """T20 - a colour equal to a known default needs a recorded decision behind it. One finding per key:
    a warning for a Tailwind step, which production screens also paint, and an error for the other defaults."""
    data = colour.load_defaults()
    provenance = get(doc, "meta.provenance")
    provenance = provenance if isinstance(provenance, dict) else {}
    flagged = set()

    def undecided(key):
        return not str(provenance.get(f"color.{key}", "")).startswith(DECIDED_PREFIXES)

    def flag(key, message, warn=False):
        if key not in flagged:
            flagged.add(key)
            (rep.warn if warn else rep.error)("T20", f"color.{key}", message)

    for key in ("primary", "accent"):
        value = color.get(key)
        match = (
            colour.match_default(value, threshold=colour.THRESHOLD, data=data)
            if isinstance(value, str)
            else None
        )
        if match and undecided(key):
            tailwind = bool(re.search(r"-\d{2,3}\b", str(match)))
            flag(
                key,
                f"{value} matches the default {match}; take the colour from the brand, the reference or the user "
                "and record it as brand:, reference: or user: in meta.provenance"
                + (", or keep it with a ruling in the hand-over" if tailwind else "")
                + clearing_hint(
                    value,
                    colour.clearing_value(
                        value,
                        data=data,
                        text=color.get("primary_foreground")
                        if key == "primary"
                        and isinstance(color.get("primary_foreground"), str)
                        else None,
                    ),
                ),
                warn=tailwind,
            )
    background = color.get("background")
    if (
        isinstance(background, str)
        and colour.match_default(background, names=["cream"], data=data)
        and undecided("background")
    ):
        flag(
            "background",
            "matches the default cream ground; record a brand:, reference: or user: source in meta.provenance",
        )
    check_dark_ground(doc, background, data, color, undecided, flag)


def check_dark_ground(doc, background, data, color, undecided, flag):
    """T20 on a primary or accent of acid green, or of cyan beside purple, on a near-black ground."""
    dark = get(doc, "color_dark.background")
    ground = [g for g in (background, dark) if isinstance(g, str)]
    cyan = data.get("cyan_on_dark")
    palette = [
        v
        for table in (color, get(doc, "color_dark"))
        if isinstance(table, dict)
        for v in table.values()
        if isinstance(v, str)
    ]
    for key in ("primary", "accent"):
        value = color.get(key)
        if (
            isinstance(value, str)
            and undecided(key)
            and any(colour.match_acid_green(value, g, data=data) for g in ground)
        ):
            flag(
                key,
                f"{value} is acid green beside a near-black ground, a default of generated screens; "
                "record a brand:, reference: or user: source in meta.provenance",
            )
        if (
            cyan
            and isinstance(value, str)
            and undecided(key)
            and any(match_cyan_on_dark(value, g, cyan, palette) for g in ground)
        ):
            flag(
                key,
                f"{value} is cyan beside a near-black ground with a purple in the palette, the pairing of generated screens; "
                "record a brand:, reference: or user: source in meta.provenance",
            )


def oklch_to_rgb(text):
    """(r, g, b) in 0-255, clipped to sRGB, for an oklch(...) string; None when it does not parse."""
    parsed = colour.parse_oklch(text)
    if parsed is None:
        return None
    lightness, chroma, hue = parsed
    a, b = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
    l_, m_, s_ = (
        (lightness + x) ** 3
        for x in (
            0.3963377774 * a + 0.2158037573 * b,
            -0.1055613458 * a - 0.0638541728 * b,
            -0.0894841775 * a - 1.2914855480 * b,
        )
    )
    linear = (
        4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
        -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
        -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_,
    )
    return tuple(
        255
        * min(
            1.0,
            max(0.0, 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055),
        )
        for v in linear
    )


def hsl_hue_saturation(rgb):
    """(hue in degrees, saturation 0-1) of an (r, g, b) in 0-255, as CSS hsl() reads it."""
    r, g, b = (c / 255 for c in rgb)
    high, low = max(r, g, b), min(r, g, b)
    if high == low:
        return 0.0, 0.0
    delta = high - low
    hue = (
        60 * ((g - b) / delta % 6)
        if high == r
        else 60 * ((b - r) / delta + 2)
        if high == g
        else 60 * ((r - g) / delta + 4)
    )
    return hue, delta / (1 - abs(high + low - 1))


def relative_luminance(rgb):
    def linear(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * linear(rgb[0]) + 0.7152 * linear(rgb[1]) + 0.0722 * linear(rgb[2])


def in_tell_band(rgb, low, high, rule):
    """A neon colour (channels spread by 80 or more) whose HSL hue lies in [low, high]."""
    hue, _ = hsl_hue_saturation(rgb)
    return (
        max(rgb) - min(rgb) >= rule["min_channel_spread"]
        and low - 1e-6 <= hue <= high + 1e-6
    )


def match_cyan_on_dark(value, background, rule, palette):
    """impeccable ai-color-palette (core/src/checks/element_checks.rs:4233-4243): a cyan beside a near-black ground,
    reported once a second tell hue (a purple) sits in the palette.

    The cyan lies at HSL hue 170-197 and saturation 0.4 or more; the purple at HSL hue 260-310; the ground has a
    relative luminance under 0.1. palette holds every colour of the token set.
    """
    ink, ground = oklch_to_rgb(value), oklch_to_rgb(background)
    if ink is None or ground is None:
        return False
    hue, saturation = hsl_hue_saturation(ink)
    if saturation < rule["min_saturation"] or not in_tell_band(
        ink, rule["hsl_hue_min"], rule["hsl_hue_max"], rule
    ):
        return False
    if relative_luminance(ground) >= rule["background_max_luminance"]:
        return False
    second = rule["second_tell"]
    return any(
        rgb is not None
        and in_tell_band(rgb, second["hsl_hue_min"], second["hsl_hue_max"], rule)
        for rgb in (oklch_to_rgb(other) for other in palette)
    )


def check_neutrals(doc, rep):
    """T21 - rule 1 of "Deriving the colours": neutrals share the primary hue at low chroma."""
    primary = colour.parse_oklch(get(doc, "color.primary") or "")
    for mode in ("color", "color_dark"):
        palette = get(doc, mode)
        if not isinstance(palette, dict):
            continue
        for key in NEUTRAL_KEYS:
            parsed = colour.parse_oklch(palette.get(key) or "")
            if parsed is None:
                continue
            _, chroma, hue = parsed
            gap = None
            if primary and chroma > NEUTRAL_TINT_CHROMA:
                gap = abs((hue - primary[2] + 180) % 360 - 180)
            if chroma > NEUTRAL_MAX_CHROMA:
                reason = f"chroma {chroma:.3g} is above {NEUTRAL_MAX_CHROMA}"
            elif gap is not None and gap > NEUTRAL_MAX_HUE_GAP:
                reason = f"hue is {gap:.0f} degrees from the primary hue"
            else:
                continue
            rep.warn(
                "T21",
                f"{mode}.{key}",
                f"{reason}; neutrals share the primary hue at chroma {NEUTRAL_MAX_CHROMA} or less",
            )


def check_scale(doc, rep):
    """T1 and T12 on typography.scale."""
    ratio = get(doc, "typography.scale.ratio")
    if ratio is None:
        rep.error("T1", "typography.scale.ratio", "required field is missing")
    elif not isinstance(ratio, (int, float)) or not (1.067 <= ratio <= 1.618):
        rep.warn("T12", "typography.scale.ratio", f"{ratio} falls outside 1.067-1.618")

    base_px = get(doc, "typography.scale.base_px")
    if base_px is None:
        rep.error("T1", "typography.scale.base_px", "required field is missing")
    elif not isinstance(base_px, (int, float)) or not (16 <= base_px <= 18):
        rep.error(
            "T1",
            "typography.scale.base_px",
            f"{base_px} falls outside 16-18; 16px is the standard body size",
        )


def check_spacing(doc, rep):
    base_px = get(doc, "spacing.base_px")
    if base_px is None:
        rep.error("T1", "spacing.base_px", "required field is missing")
    elif base_px not in (4, 8):
        rep.error("T1", "spacing.base_px", f"expected 4 or 8, found {base_px!r}")

    steps = get(doc, "spacing.steps")
    if not isinstance(steps, list):
        rep.error("T1", "spacing.steps", "required field is missing")
    elif len(steps) < 5:
        rep.error("T1", "spacing.steps", f"{len(steps)} steps; five is the minimum")
    elif steps != sorted(steps):
        rep.error("T1", "spacing.steps", "must be in ascending order")


def check_radius(doc, rep):
    radius = get(doc, "radius")
    if not isinstance(radius, dict):
        rep.error("T1", "radius", "required field is missing")
        return

    missing = [s for s in RADIUS_STEPS if s not in radius]
    if missing:
        rep.error("T6", "radius", f"missing step(s): {', '.join(missing)}")
        return

    scale = [str(radius[s]).strip() for s in RADIUS_STEPS]
    if len(set(scale)) == 1:
        rep.error(
            "T6",
            "radius",
            f"all three steps carry {scale[0]!r}; a single radius flattens the hierarchy",
        )


def check_shadow(doc, rep):
    shadow = get(doc, "shadow")
    if not isinstance(shadow, dict):
        rep.error("T1", "shadow", "required field is missing")
        return

    missing = [s for s in SHADOW_STEPS if s not in shadow]
    if missing:
        rep.error("T1", "shadow", f"missing step(s): {', '.join(missing)}")
        return

    alphas = [shadow_alpha(str(shadow[step])) for step in SHADOW_STEPS]
    if None not in alphas and len(set(alphas)) == 1:
        rep.warn("T10", "shadow", f"every step uses alpha {alphas[0]:g}")


def check_motion(doc, rep):
    for name in ("fast", "base", "slow"):
        value = get(doc, f"motion.duration.{name}")
        if value is None:
            rep.error("T1", f"motion.duration.{name}", "required field is missing")
        elif not MS.match(str(value).strip()):
            rep.error(
                "T1",
                f"motion.duration.{name}",
                f"expected a value in ms, found {value!r}",
            )

    base = get(doc, "motion.duration.base")
    found = MS.match(str(base).strip()) if base else None
    if found:
        ms = float(found.group(1))
        if not (120 <= ms <= 400):
            rep.warn("T11", "motion.duration.base", f"{ms:g}ms falls outside 120-400ms")

    if get(doc, "motion.easing.standard") is None:
        rep.error("T1", "motion.easing.standard", "required field is missing")


def check_status(voice, rep):
    """T23 - voice.status: the fixed words for each object's states (references/patterns.md, status.badge)."""
    status = voice.get("status")
    if status is None:
        return
    if not isinstance(status, dict):
        rep.error(
            "T23",
            "voice.status",
            "must be an object mapping an object's name to the list of its state words",
        )
        return
    for obj, words in status.items():
        where = f"voice.status.{obj}"
        if (
            not isinstance(words, list)
            or not words
            or not all(isinstance(w, str) and w.strip() for w in words)
        ):
            rep.error("T23", where, "must be a non-empty array of state words")
            continue
        if len(set(words)) != len(words):
            rep.error("T23", where, "names one state twice")
        for word in words:
            latin = not JAPANESE_TEXT.search(word)
            if (latin and len(word.split()) > 2) or (not latin and len(word) > 8):
                rep.warn(
                    "T23",
                    where,
                    f"{word!r} is long for a status; one word, two for a compound state "
                    "(Polaris, Badge), 8 characters at most in Japanese",
                )
