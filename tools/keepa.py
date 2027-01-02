"""Keepa's look for adapt-apps.py's Websites (the owner's, 2027-01-01): the
price history its add-on puts in Amazon's pages, and keepa.com.

The add-on's box is a frame of keepa.com/keepaBox.html: a page of its own,
which a style for Amazon does not reach. Keepa's style sheet paints with
variables (on :root, on .knav, its bar, and on .kc), which are the style's
here.

The box is another matter: what is in it comes only inside Amazon's pages,
after Keepa's check, and could not be read here. So it is not named piece by
piece but turned as a whole, chart and all: light for dark with each hue kept
(invert, then half the colour wheel back), laid by `screen` on the style's
background, where black adds nothing: its white is exactly that background.
Its accent is set to what comes out of that as the style's. On a light style
it is laid by `multiply`, where white takes nothing.
"""
SITES = r'domain("keepa.com")'

VARS = {
    "ink": "text", "ink-2": "text", "muted": "muted", "faint": "muted", "line": "line", "line-2": "line", "tint": "surface", "tint-2": "button",
    "acc": "acc", "acc-dk": "link_hover", "acc-ink": "link", "acc-soft": "chosen", "acc-line": "acc",
    "red": "red", "red-dk": "red", "red-soft": "red_tint", "green": "green", "green-soft": "green_tint", "amber": "orange", "amber-soft": "orange_tint",
    "dialog-title": "text", "dialog-ink": "text",
    "slate-50": "surface", "slate-100": "surface", "slate-200": "line", "slate-300": "line_strong", "slate-400": "muted", "slate-500": "muted",
    "color-pro-50": "surface", "color-pro-100": "button", "color-pro-300": "line_strong", "color-pro-400": "link", "color-pro-500": "link",
    "color-pro-link": "link", "color-pro-link-hover": "link_hover", "color-pro-link-visited": "muted", "color-pro-border": "line_strong",
    "color-track-link": "red", "color-track-link-hover": "red", "color-track-border": "red", "color-apps-link": "green", "color-apps-link-hover": "green",
    "color-resources-link": "orange", "color-resources-link-hover": "orange", "color-resources-border": "orange",
    "knav-ink": "text", "knav-ink-2": "muted", "knav-ink-3": "faint", "knav-brand": "link", "knav-brand-soft": "chosen", "knav-surface": "base",
    "knav-raised": "surface", "knav-line": "line", "knav-line-2": "line", "knav-bar": "bar", "knav-sec": "link", "knav-sec-ink": "link", "knav-green": "green",
    "kc-ground": "base", "kc-strip": "base",
}


def turned(want, ground, rgb):
    """The colour that, inverted, its hue turned half round and laid by
    `screen` on the ground, comes out as `want`"""
    # (hue-rotate(180deg)'s matrix, from the Filter Effects specification)
    a, b, c = 0.213, 0.715, 0.072
    m = ((2 * a - 1, 2 * b, 2 * c), (2 * a, 2 * b - 1, 2 * c), (2 * a, 2 * b, 2 * c - 1))
    w, g = [x / 255 for x in rgb(want)], [x / 255 for x in rgb(ground)]
    o = [max(0, 1 - (1 - x) / (1 - y)) for x, y in zip(w, g)]
    # (half round twice is where it was: the matrix is its own inverse)
    return "#%02x%02x%02x" % tuple(round(255 * (1 - min(1, max(0, sum(k * x for k, x in zip(row, o)))))) for row in m)


def css(p, c, mix, rgba):
    """The rules, for a palette (adapt-apps.py's p, its 26 colours c)"""
    from amazon import roles
    r, dark = roles(p, c, mix, rgba), p["dark"]
    rgb = lambda h: [int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    v = "".join("  --%s: %s;\n" % (k, r[x]) for k, x in VARS.items())
    v += "  --acc-ring: %s;\n  --backdrop: %s;\n" % (rgba(p["accent"], 0.4), rgba("#000000", 0.55))
    acc = turned(p["accent"], c["base"], rgb) if dark else p["accent"]
    r["box_acc"], r["box_link"] = acc, turned(r["link"], c["base"], rgb) if dark else r["link"]
    site = 'html:not([data-page="box"])'
    return (RULES % r + (BOX_DARK if dark else BOX_LIGHT) % r
            + ":is(%s, %s :is(body, .knav, .kc, .knav__item, .knav-sub, .knav-sheet__sec)) {\n%s}\n" % (site, site, v)
            + "\n".join("%s %s" % (site, x) for x in (SITE % r).strip().split("\n")) + "\n"
            + (("%s canvas { filter: invert(1) hue-rotate(180deg); }\n" % site) if dark else ""))


RULES = """
html { --font: "Adwaita Sans", Roboto, sans-serif; }
body, body :not(i, svg, canvas, code, pre, [class*="icon"]) { font-family: "Adwaita Sans", Roboto, sans-serif; }
"""
# the add-on's box, in Amazon's page
BOX_DARK = """
html[data-page="box"] { background: %(base)s; --acc: %(box_acc)s; --acc-ink: %(box_link)s; --acc-dk: %(box_link)s; }
html[data-page="box"] body { background: #ffffff; min-height: 100vh; margin: 0; filter: invert(1) hue-rotate(180deg); mix-blend-mode: screen; }
html[data-page="box"] :is(img, video) { filter: invert(1) hue-rotate(180deg); }
"""
BOX_LIGHT = """
html[data-page="box"] { background: %(base)s; --acc: %(box_acc)s; --acc-ink: %(box_link)s; --acc-dk: %(box_link)s; }
html[data-page="box"] body { mix-blend-mode: multiply; }
"""
# keepa.com: what its sheet paints without its variables (a rule a line)
SITE = """
:is(body, #content) { background-color: %(base)s; color: %(text)s; }
:is(.detailProductPage, .card, .kc-card, .kc-idcard, .graphPane, .graphCard, .hero-graph, .checkout-card, #loginOverlayBox, .kp-dialog__card, .vdlg, .knav-drop, .knav-alerts__card, .kc-rseg, .ctable-wrap.-scroll th) { background: %(menu)s; border-color: %(line)s; color: %(text)s; }
:is(.filter-input, .setting-field__input, .vdlg__input, .field, .hero-graph .chip, .hero-graph .chips, .card-action, .ctl-btn--line, .ctl-btn--danger, .panelButton.-secondary, .vdlg__btn) { background: %(field)s; border-color: %(line)s; color: %(text)s; }
:is(.card .card-title, .hero-graph .tip .d, .hero-graph .val, .checkout-card .card-heading, #loginTab, #registerTab) { color: %(text)s; }
:is(.card .card-subtitle, .card .card-desc, .checkout-card .card-footer, .hero-graph .tip .row, #loginTab.inactive, #registerTab.inactive) { color: %(muted)s; }
.hero-graph :is(.tip, .callout) { background: %(menu)s; border-color: %(line)s; }
:is(.button, .submitButton, .ctl-btn:not(.ctl-btn--line, .ctl-btn--danger, .ctl-btn--red), .panelButton:not(.-secondary), .vdlg__btn.-primary, .card-cta, .knav-btn--register, .knav-auth__submit) { background: %(acc)s; border-color: %(acc)s; }
:is(.button, .submitButton, .ctl-btn:not(.ctl-btn--line, .ctl-btn--danger, .ctl-btn--red), .panelButton:not(.-secondary), .vdlg__btn.-primary, .card a.card-cta, .knav .knav-btn--register, .knav-auth__submit) { color: %(acc_fg)s; }
"""
