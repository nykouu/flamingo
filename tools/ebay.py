"""eBay's look for adapt-apps.py's Websites (the owner's, 2027-01-01).

eBay's design system, Skin (github.com/eBay/skin, MIT), paints with
variables named for what they are for; its own dark set (dist/tokens/
evo-dark.css), which ebay.com does not send, names the same ones. Here they
are the style's. What the older pages (Daily Deals) and the header paint
without them has rules of its own.
"""
SITES = (r'regexp("https?://((www|m|cart|order|pages|feedback|contact|signin|my|messages?|offer|pay|mesh)\\.)?ebay\\.(com|ca|co\\.uk|de|fr|it|es|nl|pl|ie|at|ch|be'
         r'|com\\.au|com\\.hk|com\\.my|com\\.sg|ph)(:[0-9]+)?/.*")')

TOKENS = {
    "background-primary": "base", "background-secondary": "surface", "background-tertiary": "button_hover", "background-faint": "surface",
    "background-elevated": "menu", "background-disabled": "grey", "background-inverse": "inverse", "background-strong": "text",
    "background-accent": "acc", "background-information": "acc", "background-attention": "red", "background-invalid": "red_tint",
    "background-confirmation": "green", "background-success": "green", "background-warning": "orange", "background-education": "chosen",
    "foreground-primary": "text", "foreground-secondary": "muted", "foreground-disabled": "faint", "foreground-ghost": "faint",
    "foreground-accent": "link", "foreground-information": "link", "foreground-attention": "red", "foreground-confirmation": "green",
    "foreground-success": "green", "foreground-warning": "orange", "foreground-visited": "muted",
    "foreground-link-primary": "text", "foreground-link-legal": "link", "foreground-link-visited": "muted",
    "foreground-on-primary": "text", "foreground-on-secondary": "text", "foreground-on-disabled": "faint", "foreground-on-inverse": "text",
    "foreground-on-strong": "base", "foreground-on-accent": "acc_fg", "foreground-on-information": "acc_fg", "foreground-on-attention": "label",
    "foreground-on-confirmation": "label", "foreground-on-success": "label", "foreground-on-warning": "label",
    "border-subtle": "line", "border-medium": "line_strong", "border-strong": "grey", "border-disabled": "line", "border-inverse": "base",
    "border-accent": "acc", "border-attention": "red", "border-success": "green", "border-on-accent": "acc_fg", "border-on-attention": "label", "border-on-success": "label",
    "stroke-default": "line_strong", "stroke-subtle": "line", "stroke-strong": "text", "stroke-inverse": "base", "stroke-disabled": "line",
    "stroke-accent": "acc", "stroke-information": "acc", "stroke-attention": "red", "stroke-confirmation": "green",
    "stroke-on-accent": "acc_fg", "stroke-on-attention": "label", "stroke-on-confirmation": "label", "stroke-on-disabled": "faint",
    "state-primary-hover": "button", "state-primary-active": "button_hover", "state-secondary-hover": "button_hover", "state-secondary-active": "inverse",
    "state-inverse-hover": "grey", "state-inverse-active": "grey", "state-accent-hover": "acc_hover", "state-accent-active": "acc_active",
    "state-hover-foreground-on-secondary": "link_hover", "state-active-foreground-on-secondary": "link_hover", "state-visited": "muted", "state-focus-stroke": "acc",
    "loading-fill": "button", "loading-fill-on-secondary": "button_hover", "core-blue": "link", "core-white": "base",
    "star-rating-filled": "text", "star-rating-filled-stroke": "text", "star-rating-unfilled": "base",
    "ai-solid-green-subtle": "green_tint", "ai-solid-blue-subtle": "chosen", "ai-solid-purple-subtle": "chosen", "ai-solid-red-subtle": "red_tint",
}


def css(p, c, mix, rgba):
    """The rules, for a palette (adapt-apps.py's p, its 26 colours c)"""
    from amazon import roles
    r, dark, fg = roles(p, c, mix, rgba), p["dark"], c["text"]
    v = {"color-" + k: r[x] for k, x in TOKENS.items()}
    for n, a in (("hover", 0.07), ("focus", 0.07), ("pressed", 0.12), ("drag", 0.16)):
        v["color-state-layer-" + n] = v["state-layer-" + n] = rgba(fg, a)
    v.update({"color-scrim-background": rgba("#000000", 0.64), "dialog-scrim-color-show": rgba("#000000", 0.6),
              "color-loading-shimmer": "linear-gradient(270deg, %(button)s 0%%, %(button)s 34%%, %(surface)s 50%%, %(button)s 66%%, %(button)s 100%%)" % r,
              "color-loading-shimmer-on-secondary": "linear-gradient(270deg, %(button_hover)s 0%%, %(button_hover)s 34%%, %(button)s 50%%, %(button_hover)s 66%%, %(button_hover)s 100%%)" % r})
    return ":root, body {\n" + "".join("  --%s: %s;\n" % kv for kv in v.items()) + "}\n" + RULES % r + (DARK % r if dark else "")


RULES = """
html, body, body[class] { background: %(base)s; color: %(text)s; }
.ghw, .pagecontainer, #mainContent, .pagewidth { background-image: none; }
body, body :not(i, svg, code, pre, kbd, [class*="icon"], [class*="dp-banner"] *) { font-family: "Adwaita Sans", "Market Sans", Arial, sans-serif; }
::selection { background-color: %(chosen)s; }
select, input[type="text"], input[type="search"], textarea { color: %(text)s; }
option { background-color: %(menu)s; color: %(text)s; }

/* the header: written in plain colours, not the variables */
.ghw, .ghw .gh-header, .ghw .gh-header__main, .ghw.ghw .gh-header__main.gh-header__main-sticky::before { background-color: %(base)s; border-color: %(line)s; }
.ghw :is(a, button, span, h3, li, p, div, label):not(.gh-search-button *, .btn--primary, .btn--primary *, [class*="badge"], [class*="live-event"] *, [class*="sandbox"] *, [class*="avatar"] *) { color: %(text)s; }
.ghw :is(.gh-categories a, .gh-categories__title, .gh-search-button__advanced-link, .gh-identity-signed-in__user-ratings, .gh-sell-link__subheading, .gh-sell-link__footer, .gh-sell-link__live-description, .gh-watchlist__signin, .gh-notifications__signin, .gh-notifications__error, .gh-watchlist__err) { color: %(muted)s; }
.ghw :is(.gh-identity-signed-out-unrecognized a, .gh-identity-signed-out-recognized > a, .gh-identity__dialog--signin a, .gh-watchlist__signin > a, .gh-notifications__signin > a, .gh-ship-to__menu-link, a.legal-link) { color: %(link)s; }
.ghw a:hover { color: %(text)s; }
.ghw svg:not([class*="logo"], [class*="logo"] *, .gh-search-button *, [class*="colored"]) { color: %(text)s; fill: currentColor; }
.ghw .gh-search__wrap { border: 2px solid %(line_strong)s; background-color: %(field)s; border-radius: 9999px; }
.ghw .gh-search__wrap:focus-within { border-color: %(acc)s; }
.ghw :is(.gh-search-input, .gh-search-input:focus, .gh-search-categories, .gh-search-input__wrap, .gh-search-categories__wrap) { background-color: transparent; color: %(text)s; border-color: %(line)s; }
.ghw .gh-search-input::placeholder { color: %(muted)s; }
.ghw .gh-search-button.btn, .ghw .gh-search-button.btn.btn--secondary { background-color: %(acc)s; border-color: %(acc)s; }
.ghw .gh-search-button.btn:hover { background-color: %(acc_hover)s; border-color: %(acc_hover)s; }
.ghw .gh-search-button, .ghw .gh-search-button * { color: %(acc_fg)s; }
.ghw .gh-search-webassistant .btn { background: %(surface)s; }
.ghw :is(.gh-flyout__box, .gh-flyout__dialog, .gh-flyout__target-a11y-btn, .gh-a11y-skip-button__link, .gh-ship-to__menu.btn, .gh-sell-link__live-heading, .gh-sell-link__live-row, .gh-my-ebay__list-item a, .gf-flag__overlay), .ui-autocomplete, [class*="gh-autocomplete"], [class*="ghAC"] { background-color: %(menu)s; color: %(text)s; border-color: %(line)s; }
.ghw :is(.gh-my-ebay__list-item a, .gh-identity-signed-in__link a, .gh-categories a, .gh-sell-link__live-row):hover, .ui-autocomplete .ui-state-focus, .ui-autocomplete li:hover { background-color: %(button_hover)s; }
.ghw :is(.gh-my-ebay a.flybus, .gh-my-ebay a.nectar, .gh-my-ebay__list-divider, .gh-user-profile-divider, .gh-categories__foot, .gh-sch-prom) { border-color: %(line)s; }
.ghw .gh-nav, .gh-sch-prom, [class*="vl-flyout-nav"] { border-color: %(line)s; }
.vl-flyout-nav a, .vl-flyout-nav__more-label, [class*="vl-flyout-nav"] span { color: %(text)s; }
.gh-btt-button.gh-btt-button, .gh-btt-button.gh-btt-button:is(:hover, :focus), #gh-feedback, [class*="gh-help"] button { background-color: %(button)s; border-color: %(line)s; color: %(text)s; }

/* the footer */
.ghw .gf-big-links, .ghw .gf-small-links, .ghw .gf-legal, .bg-neutral-200 { background-color: %(foot)s; border-color: %(line)s; }
.ghw :is(.gf-big-links a, .gf-big-links__list-item-icon, .gf-small-links__link a:not(.legal-link), .gf-legal, .gf-flag__column li a) { color: %(muted)s; }
.ghw .gf-flag__button { background-color: %(button)s; border-color: %(line)s; color: %(text)s; }

/* Daily Deals: eBay's older design */
.dne-itemtile, .ebayui-dne-summary-card, .ebayui-dne-event-banner, .ebayui-dne-event-banner:not(.no-description-timer), .ebayui-dne-carousel, .card.ebayui-dne-item-featured-card--topDeals, .ebayui-dne-banner-text, .merch-module,
.navigation-desktop ul li.active.navigation-desktop-with-flyout, .navigation-desktop ul li .navigation-desktop-menu-link, .navigation-desktop ul li .navigation-desktop-flyout { background-color: %(surface)s; border-color: %(line)s; }
.ebayui-dne-event-banner { border-radius: 12px; overflow: hidden; }
.navigation-desktop ul li .navigation-desktop-menu-link, .navigation-desktop-menu-linkexp { background-color: transparent; }
.navigation-desktop ul, [class*="ebayui-dne"] :is(h2, .row, .col, .item, .dne-itemtile), .ebayui-dne-carousel > div.navigation-menu, .dne-image-previews, .dne-image-previews-container { border-color: %(line)s; }
[class*="ebayui-dne"] > h2, .ebayui-dne-carousel h2.ebayui-dne-carousel-heading { background-color: transparent; }
.navigation-desktop :is(h1, h1 a, a, span), [class*="ebayui-dne"] :is(h2, h3), .ebayui-dne-event-banner-content-title a, .merch-carousel__title, .navigation-items > a,
.dne-itemtile :is(a, a:link, a:visited, .dne-itemtile-title, .dne-itemtile-price span, .itemtile-price-bold, .dne-itemcard-badge-text, .dne-itemtile-permalink-title, .dne-show-more-text, .dne-itemtile-bid-count) { color: %(text)s; }
.dne-itemtile :is(.dne-itemtile-delivery, .dne-itemtile-original-price, .itemtile-price-strikethrough, .itemtile-price-default, .dne-itemtile-unitprice, .dne-itemtile-sponsored, .dne-itemtile-eek, .dne-itemtile-ended-text, .dne-see-more-type-text, .dne-see-more-type-text-span), .ebayui-dne-event-banner-content p { color: %(muted)s; }
.dne-itemtile .dne-itemtile-price__see-all:is(:link, :visited), .dne-itemtile-display-price-message, .dne-see-more-count-text.emphasis, .ebayui-dne-carousel-heading > a, .ebayui-dne-carousel ul > li > a { color: %(link)s; }
.dne-itemcard-hotness.itemcard-hotness-red, .dne-itemcard-hotness-icon::before, .sh-neg { color: %(red)s; }
.sh-pos { color: %(green)s; }

/* an item's page */
.x-item-title, .x-item-title :is(h1, span), h1.x-item-title__mainTitle .ux-textspans { color: %(text)s; }
.vim.x-shop-with-confidence, .vim.d-shopping-list, .vim .details__expander, .ux-navigator__container, .tabs__content { background-color: transparent; }
.vim .bor-top, .vim .bor-bottom, .vim, .vim hr { border-color: %(line)s; }
/* (words given a colour of their own in the page) */
.vim .ux-textspans[style*="color"], .vim .ux-textspans--BOLD, .vim .ux-section-icon-with-details .ux-textspans { color: %(text)s; }
.tabs__item[aria-selected="true"], .tabs__item[aria-selected="true"] span { color: %(link)s; }
.ux-image-carousel-buttons svg, .ux-image-carousel-container button svg { color: %(text)s; fill: currentColor; }
.vim .ux-section, .vim .ux-layout-section__item { color: %(text)s; }
.vim .ux-textspans--PSEUDOLINK:hover, .vim button.fake-link { color: %(link)s; }
.x-evo-btf-seller-card-river__wrapper { background-color: %(surface)s; }
.share-button-ep, .share-button-ep * { color: %(text)s; }
/* the rows of other items ("Similar Items", "You may also like"): their
   classes change with each build, so they are found by what they are: a
   heading, or what is beside a link to an item. Not the words on buttons,
   tabs, banners and badges, whose ground is their own; nor a search's
   results, which use the variables and hide words by their colour */
:is([data-slot^="PLACEMENT"], [id^="placement"], [id*="PLACEMENT"]) :is(h2, h3, h4, a, b, p, div, span:not([class]), .sh-bold, .sh-primary, .BOLD):not(.srp-results *, [class*="s-card"] *, [class*="dp-banner"], [class*="dp-banner"] *, .ghw *, [class*="live-event"] *, [class*="tabs"] *, button *, [class*="btn"], [class*="btn"] *, [class*="su-"], [class*="signal"], [class*="badge"], [class*="negative"], [class*="positive"], [class*="dne-"], [class*="avatar"], [class*="avatar"] *),
:is(h2, h3, h4):not(.srp-results *, [class*="s-card"] *, [class*="dp-banner"], [class*="dp-banner"] *, .ghw *, [class*="live-event"] *, [class*="tabs"] *, button *, [class*="btn"], [class*="btn"] *, [class*="su-"], [class*="signal"], [class*="badge"], [class*="negative"], [class*="positive"], [class*="dne-"], [class*="avatar"], [class*="avatar"] *), :is(h2, h3, h4) :is(a, span):not(.srp-results *, [class*="s-card"] *, [class*="dp-banner"], [class*="dp-banner"] *, .ghw *, [class*="live-event"] *, [class*="tabs"] *, button *, [class*="btn"], [class*="btn"] *, [class*="su-"], [class*="signal"], [class*="badge"], [class*="negative"], [class*="positive"], [class*="dne-"], [class*="avatar"], [class*="avatar"] *), span[role="text"]:not(.srp-results *, [class*="s-card"] *, [class*="dp-banner"], [class*="dp-banner"] *, .ghw *, [class*="live-event"] *, [class*="tabs"] *, button *, [class*="btn"], [class*="btn"] *, [class*="su-"], [class*="signal"], [class*="badge"], [class*="negative"], [class*="positive"], [class*="dne-"], [class*="avatar"], [class*="avatar"] *),
:is(li, div):has(> a[href*="/itm/"], > div > a[href*="/itm/"], > :is(h2, h3) a[href*="/itm/"]) :is(a, span, div, p):not(.srp-results *, [class*="s-card"] *, [class*="dp-banner"], [class*="dp-banner"] *, .ghw *, [class*="live-event"] *, [class*="tabs"] *, button *, [class*="btn"], [class*="btn"] *, [class*="su-"], [class*="signal"], [class*="badge"], [class*="negative"], [class*="positive"], [class*="dne-"], [class*="avatar"], [class*="avatar"] *) { color: %(text)s; }
.sh-secondary, .sh-strikethrough, .SECONDARY { color: %(muted)s; }
/* the seller's own description comes in a frame, black words with nothing
   under them: a white sheet, as its seller saw it */
#desc_ifr, iframe[src*="ebaydesc"], iframe[id*="desc"] { background-color: #ffffff; border-radius: 12px; }

/* prices that are red, green, what a coupon gives */
.su-styled-text.negative, .negative { color: %(red)s; }
.su-styled-text.positive, .positive { color: %(green)s; }
.vim button.icon-btn svg, .vim [class*="expand"] svg { color: %(text)s; fill: currentColor; }
.su-category-item--selected b, .srp-refine__category__item :is(span, a, b), [class*="refine"] :is(b, strong, [class*="BOLD"]), .details__label { color: %(text)s; }
"""
DARK = """
img[src*="logo"][src*="paypal" i], img[alt*="PayPal Credit" i] { background-color: #ffffff; border-radius: 4px; }
"""
