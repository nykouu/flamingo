"""Amazon's look for adapt-apps.py's Websites (the owner's, 2027-01-01).

Amazon's style sheets (its "AUI", read from its pages and their CSS) take
nearly every colour from variables, each with the light colour as what to use
when it is not set: names that say what they are for (--aok-sfs-color-page-
primary-normal-bg) and short ones (--__dChNmAmGoMXsPxT: what ends in PxT is a
background, w4B a text, Txp a border; MXs is the normal state, fIs hovered,
loe pressed; mSq is fixed whatever the mode, for what is over a picture).
Its phone app sets them for a dark mode; here they are the style's. The rest
is what the pages paint without them: the bars at the top and the bottom,
the home page's cards, pictures laid over their card by multiplying.
"""
SITES = (r'regexp("https?://((www|smile)\\.)?amazon\\.(com|ca|com\\.mx|com\\.br|co\\.uk|de|fr|it|es|nl|se|pl|ie|com\\.be|com\\.tr'
         r'|ae|sa|eg|in|co\\.jp|sg|com\\.au|co\\.za)(:[0-9]+)?/.*")')

# the short names (less their --__dCh), by what each is given
SHORT = {
    "acc": ("F3j3MxPxT Fn118uMXsPxT Fn118uMXsTxp Fn118ufIsPxT Fn118ufIsTxp Fn118uloePxT Fn118uloeTxp "
            "Wb2BicPxT Wb2BicTxp sbGMXsTxp w-LQy8W2GMXsPxT w-LQy8W2GMXsTxp w-LQy8W2GfIsTxp w-LQy8W2GloeTxp "
            "w-LQy8mGoMXsPxT w-LQy8mGoMXsTxp w-LQy8mGofIsTxp w-LQy8mGoloeTxp w-LQy8wPaMXsPxT w-LQy8wPaMXsTxp "
            "w-LQy8wPafIsTxp w-LQy8wPaloeTxp w-LmGoMXsPxT w-LmGoMXsTxp w-LmGofIsTxp w-LmGoloeTxp "
            "w-LwPaloeTxp"),
    "acc_active": ("w-LQy8W2GloePxT w-LQy8mGoloePxT w-LQy8wPaloePxT w-LmGoloePxT"),
    "acc_fg": ("w-LQy8W2GMXsw4B w-LQy8W2GfIsw4B w-LQy8W2Gloew4B w-LQy8mGoMXsw4B w-LQy8mGofIsw4B w-LQy8mGoloew4B "
            "w-LQy8wPaMXsw4B w-LQy8wPafIsw4B w-LQy8wPaloew4B w-LmGoMXsw4B w-LmGofIsw4B w-LmGoloew4B"),
    "acc_hover": ("w-LQy8W2GfIsPxT w-LQy8mGofIsPxT w-LQy8wPafIsPxT w-LmGofIsPxT"),
    "base": ("NmAmGoMXsPxT"),
    "button": ("w-LwPaMXsPxT"),
    "button_hover": ("w-LwPafIsPxT"),
    "chosen": ("Fn118u7XAMXsPxT Fn1OGN7XAfIsPxT Fn1OGN7XAloePxT w-LwPaloePxT"),
    "faint": ("Fn1F-sw4B Fn1OGNMXsw4B Fn1OGNfIsw4B Fn1OGNloew4B"),
    "field": ("F3jRP9PxT Fn118u7XAfIsPxT Fn118u7XAloePxT Fn1OGN7XAMXsPxT iAXW2GPxT"),
    "green": ("F3jRbOPxT F3jRbOTxp F3jRbOw4B Wb2ruQPxT Wb2ruQTxp Wb2ruQw4B"),
    "grey": ("F3jwwr45LOGNPxT Fn1OGNMXsPxT Fn1OGNfIsPxT Fn1OGNloePxT iAXwPaPxT w-LJBkloePxT"),
    "inverse": ("F3jwwr45L18uPxT iAXmGoPxT w-LJBkMXsPxT w-LJBkfIsPxT"),
    "label": ("F3jRP9w4B F3jlI2w4B F3jrbhw4B F3jyXrMXsw4B F3jyXrfIsw4B F3jyXrloew4B iAXW2Gw4B"),
    "line": ("Fn1F-sTxp NmAmGoMXsTxp NmAwPaMXsTxp"),
    "line_strong": ("F3jyXrMXsTxp Fn1OGNMXsTxp Fn1OGNfIsTxp Fn1OGNloeTxp w-LwPaMXsTxp w-LwPafIsTxp"),
    "link": ("F3j3Mxw4B Fn118uMXsw4B Fn118ufIsw4B Fn118uloew4B Wb2Bicw4B sbGMXsw4B sbGqWpw4B"),
    "link_hover": ("sbGfIsw4B sbGloew4B"),
    "muted": ("Fn1F-s7XAw4B NmAwPaMXsw4B"),
    "orange": ("F3jO2MCfBw4B F3jyXrMXsPxT F3jyXrfIsPxT F3jyXrfIsTxp F3jyXrloePxT F3jyXrloeTxp F3jyXrw4B "
            "Wb2S9kPxT Wb2S9kTxp Wb2S9kw4B iAX4M1PxT iAX4M1Txp"),
    "red": ("F3j-WyPxT F3j-WyTxp F3j-Wyw4B F3jKG1w4B Wb2ygDPxT Wb2ygDTxp Wb2ygDw4B"),
    "surface": ("Fn1F-s7XAPxT Fn1F-sPxT NmAwPaMXsPxT"),
    "text": ("Fn118u7XAMXsw4B Fn118u7XAfIsw4B Fn118u7XAloew4B Fn1OGN7XAMXsw4B Fn1OGN7XAfIsw4B Fn1OGN7XAloew4B "
            "NmAmGoMXsw4B w-LwPaMXsw4B w-LwPafIsw4B w-LwPaloew4B"),
}

# the long ones (less --aok-sfs-color-), by the same roles
LONG = {
    "page-primary-normal-bg": "base", "page-primary-normal-fg": "text", "page-primary-normal-border": "line",
    "page-secondary-normal-bg": "surface", "page-secondary-normal-fg": "muted", "page-secondary-normal-border": "line",
    "page-inverse-normal-bg": "inverse", "page-inverse-normal-fg": "text", "page-inverse-normal-border": "line", "bg-secondary": "surface",
    "text-success": "green", "link-normal-fg": "link", "link-normal-border": "link", "link-hover-fg": "link_hover", "link-active-fg": "link_hover",
    "button-primary-normal-bg": "acc", "button-primary-normal-border": "acc", "button-primary-normal-fg": "acc_fg",
    "button-callToAction-secondary-normal-border": "acc",
    "button-callToAction-tertiary-normal-bg": "acc", "button-callToAction-tertiary-normal-border": "acc", "button-callToAction-tertiary-normal-fg": "acc_fg",
    "button-callToAction-tertiary-hover-bg": "acc_hover", "button-callToAction-tertiary-hover-fg": "acc_fg",
    "button-callToAction-tertiary-active-bg": "acc_active", "button-callToAction-tertiary-active-border": "acc_active",
    "button-search-active-bg": "grey", "button-search-active-border": "grey",
    "button-secondary-normal-bg": "button", "button-secondary-normal-border": "line", "button-secondary-normal-fg": "text",
    "button-secondary-hover-bg": "button_hover", "button-secondary-hover-border": "line_strong",
    "button-secondary-active-bg": "chosen", "button-secondary-active-border": "acc", "button-secondary-active-fg": "text",
    "badge-primary-bg": "inverse", "badge-primary-border": "inverse", "badge-primary-fg": "text",
    "badge-prominent-bg": "orange", "badge-prominent-border": "orange", "badge-prominent-fg": "label",
    "badge-secondary-bg": "grey", "badge-secondary-border": "grey", "badge-secondary-fg": "text",
    "badge-tertiary-bg": "surface", "badge-tertiary-border": "line_strong", "badge-tertiary-fg": "text",
    "feedback-error-bg": "red_tint", "feedback-error-border": "red", "feedback-error-fg": "red",
    "feedback-info-bg": "chosen", "feedback-info-border": "acc", "feedback-info-fg": "link",
    "feedback-success-bg": "green_tint", "feedback-success-border": "green", "feedback-success-fg": "green",
    "feedback-warning-bg": "orange_tint", "feedback-warning-border": "orange", "feedback-warning-fg": "orange",
    "interaction-disabled-bg": "surface", "interaction-disabled-border": "line", "interaction-disabled-content-bg": "surface",
    "interaction-disabled-content-fg": "faint", "interaction-focus-outline": "acc",
    "interaction-selected-normal-bg": "acc", "interaction-selected-normal-border": "acc", "interaction-selected-normal-fg": "link",
    "interaction-selected-hover-bg": "acc_hover", "interaction-selected-hover-border": "acc", "interaction-selected-hover-fg": "link",
    "interaction-selected-active-bg": "acc_active", "interaction-selected-active-border": "acc", "interaction-selected-active-fg": "link",
    "interaction-selected-content-normal-bg": "chosen", "interaction-selected-content-hover-bg": "chosen",
    "interaction-unselected-normal-bg": "grey", "interaction-unselected-normal-border": "line_strong", "interaction-unselected-normal-fg": "muted",
    "interaction-unselected-hover-bg": "button_hover", "interaction-unselected-hover-border": "line_strong",
    "interaction-unselected-active-bg": "surface", "interaction-unselected-active-border": "line_strong",
    "interaction-unselected-content-normal-bg": "surface", "interaction-unselected-content-normal-fg": "text",
    "interaction-unselected-content-hover-bg": "button_hover",
    "retail-aspects-negative-fg": "orange", "retail-deal-bg": "red_solid", "retail-deal-border": "red", "retail-deal-fg": "red", "retail-savings-fg": "red",
    "retail-pagination-dot-selected-bg": "text", "retail-pagination-dot-unselected-bg": "grey",
    "retail-prime-bg": "acc", "retail-prime-fg": "link", "retail-promotion-bg": "green_tint", "retail-window-bg": "surface",
    "retail-review-fg": "orange", "retail-review-hover-border": "orange",
}


def roles(p, c, mix, rgba):
    """What a shop's page is painted with, of the style's (tools/ebay.py's too)"""
    dark, acc, bg, fg = p["dark"], p["accent"], c["base"], c["text"]
    # a red white text can be read on (a deal's label keeps Amazon's white)
    red_solid = mix(c["red"], "#000000", 0.42 if dark else 0.1)
    r = {"base": bg, "text": fg, "muted": c["subtext0"], "faint": c["overlay1"], "surface": mix(bg, fg, 0.06),
         "field": mix(bg, fg, 0.07), "button": mix(bg, fg, 0.10), "button_hover": mix(bg, fg, 0.15), "inverse": mix(bg, fg, 0.20),
         "grey": mix(bg, fg, 0.32), "line": mix(bg, fg, 0.15), "line_strong": mix(bg, fg, 0.3), "chosen": mix(bg, acc, 0.22),
         "acc": acc, "acc_hover": mix(acc, "#ffffff" if dark else "#000000", 0.12), "acc_active": mix(acc, "#000000", 0.18), "acc_fg": p["accent_fg"],
         "link": mix(acc, fg, 0.1) if dark else mix(acc, fg, 0.3), "link_hover": mix(acc, fg, 0.45), "label": c["crust"] if dark else "#ffffff",
         "red": c["red"], "green": c["green"], "orange": c["peach"], "red_solid": red_solid,
         "red_tint": mix(bg, c["red"], 0.2), "green_tint": mix(bg, c["green"], 0.25), "orange_tint": mix(bg, c["peach"], 0.2)}
    # the bars: Amazon's words and icons in them are white pictures, so they
    # stay dark on a light style
    r.update(check="%23" + p["accent_fg"].lstrip("#"), well="#ffffff" if dark else "#f7f7f7",
             bar=c["crust"] if dark else mix(fg, "#000000", 0.25), bar2=c["mantle"] if dark else mix(fg, "#000000", 0.05),
             bar_fg=fg if dark else "#ffffff", menu=mix(bg, fg, 0.08) if dark else bg,
             foot=c["mantle"] if dark else mix(bg, fg, 0.06), shade=rgba("#000000", 0.35 if dark else 0.15))
    return r


def css(p, c, mix, rgba):
    """The rules, for a palette (adapt-apps.py's p, its 26 colours c)"""
    dark, r = p["dark"], roles(p, c, mix, rgba)
    v = ["  --__dCh%s: %s;" % (n, r[k]) for k, names in SHORT.items() for n in names.split()]
    v += ["  --aok-sfs-color-%s: %s;" % (n, r[k]) for n, k in LONG.items()]
    if dark:
        # (its dark icons and words drawn as pictures, white)
        v.append("  --aok-sfs-effect-mode-dark-color-silhouette-white: brightness(0) invert(1);")
    return ":root, body {\n" + "\n".join(v) + "\n}\n" + RULES % r + (DARK % r if dark else "")


RULES = """
html, body, #a-page { background-color: %(base)s; color: %(text)s; }
body, body :not(i, code, pre, kbd, [class*="icon"], .gwm-window-tile *) { font-family: "Adwaita Sans", "Amazon Ember", Arial, sans-serif; }
::selection { background-color: %(chosen)s; }

/* the bars at the top */
#navbar, #nav-belt, #nav-top { background-color: %(bar)s; }
#nav-main, #nav-subnav, #nav-subnav[class] { background-color: %(bar2)s; }
#nav-main .nav-a, #nav-belt .nav-a, #nav-belt .nav-line-1, #nav-belt .nav-line-2, #nav-subnav .nav-a, #nav-subnav .nav-a-content { color: %(bar_fg)s; }
#nav-search-bar-form { border-radius: 9px; overflow: hidden; }
#nav-search-bar-form, #navbar #nav-search .nav-search-field, #twotabsearchtextbox, #navbar #nav-search .nav-search-scope,
#navbar #nav-search .nav-search-scope.nav-focus, #navbar #nav-search .nav-search-scope:hover, .nav-search-facade { background-color: %(field)s; color: %(text)s; border-color: %(line)s; }
#nav-search-label-id, .nav-search-facade, #twotabsearchtextbox::placeholder { color: %(muted)s; }
#navbar #nav-search .nav-search-submit { background-color: %(acc)s; }
#navbar #nav-search .nav-search-submit:hover { background-color: %(acc_hover)s; }
.nav-cart-count, #nav-cart-count { color: %(acc)s; }
select, #searchDropdownBox { background-color: %(field)s; color: %(text)s; }

/* its menus: what opens under the bars, the side menu, the suggestions */
.nav-flyout, .nav-flyout-body, .nav-flyout-head, .nav-flyout-sidePanel, .nav-coreFlyout, .icp-flyout-bottom, #nav-flyout-ewc .nav-flyout-body, #nav-flyout-ewc .nav-flyout-head,
#nav-flyout-accountListRedesign #nav-al-bottomsection, #nav-flyout-automotiveFlyout, .nav-automotive-flyout-tile, #nav-flyout-rufus, .nav-rufus-content,
#nav-notification, #nav-noti-all, .nav-feed-carousel-control, .nav-timeline-item, .nav-timeline-img-holder, .nav-timeline-dummy, .nav-asin-subnav-divider,
#hmenu-canvas, #hmenu-content, #accountMenu-canvas, #accountMenu-content, .autocomplete-results-container, .left-pane-results-container, .right-pane-results-container,
.s-suggestion-container, .s-suggestion, .suggest_link, #srch_sggst, #srch_sggst .main-suggestions, #srch_sggst .xcat-suggestions, #shortcut-menu, .glow-toaster, .glow-toaster-slot-subnav { background-color: %(menu)s; background-image: none; color: %(text)s; }
.nav-flyout { border: 1px solid %(line)s; border-radius: 12px; }
.nav-flyout .nav-arrow { opacity: 0; }
.nav-flyout :is(.nav-text, .nav-title, .nav-panel, .nav-subtext, .nav-content, .nav-item, .nav-column, .nav-cart-content, .nav-cart-item-title, .nav-dynamic-empty, h2, h3, label),
#hmenu-content .hmenu-item, #hmenu-content .hmenu-title, #accountMenu-content .hmenu-item, #accountMenu-content .hmenu-title, .s-suggestion, .s-suggestion *, .nav-signin-tooltip-footer,
.nav-timeline-title, .shortcut-help-text, .nav-assistant-headers-font { color: %(text)s; }
.nav-flyout a:not(.nav-action-button, .a-button-text), .nav-flyout .nav-a, .nav-flyout .nav-link { color: %(link)s; }
#nav-al-container a .nav-text, #nav-flyout-accountList a .nav-text { color: %(text)s; }
#hmenu-content a.hmenu-item:hover, #accountMenu-content a.hmenu-item:hover, .s-suggestion:hover, .s-suggestion-container:hover, .s-suggestion-container-selected, .suggest_link_over,
#nav-al-links-container a:hover, .nav-flyout .nav-item:is(a):hover { background-color: %(button_hover)s; }
#hmenu-content li.hmenu-separator, .hmenu-separator, .nav-flyout .nav-divider { border-color: %(line)s; background-color: %(line)s; }
#hmenu-customer-profile, #hmenu-customer-avatar-icon, #hmenu-customer-name { background-color: %(bar2)s; color: %(bar_fg)s; }
.nav-action-button, .nav-action-button:link, .nav-action-signin-button, .nav-action-signin-button:link, .nav-join-prime-button { background: %(acc)s; border-color: %(acc)s; box-shadow: none; }
.nav-action-button .nav-action-inner, .nav-action-signin-button .nav-action-inner, .nav-join-prime-button, .nav-action-button, .nav-flyout .nav-action-signin-button { color: %(acc_fg)s; background: %(acc)s; }

/* the pages' frames, which are white whatever the variables say */
#gwm-Deck { background: %(base)s; box-shadow: 0 0 0 100vw %(base)s; }
#gw-desktop-herotator .a-carousel-viewport::before { background: linear-gradient(transparent 45%%, %(base)s 100%%); }
.gwm-LoadingIndicator, .gwm-group-loading-indicator, .gwm-group-container-loading-indicator, .s-desktop-content, .s-desktop-toolbar, .a-global-nav-wrapper,
.s-sbs-widget-content, .sbs-refinement-bin-header, .s-saint-keystone-bia-widget, #dp, #ppd, #dp-container, #centerCol, #rightCol, #leftCol { background-color: %(base)s; }
.s-desktop-toolbar { box-shadow: none; border-color: %(line)s; }
[data-sbtc-carousel-item], #navFooter .navFooterCardContent::before { border-color: %(line)s; }
.a-cardui, .a-cardui-header, .a-cardui-body, .a-cardui-footer { background-color: transparent; }
.a-cardui { background-color: %(surface)s; border-color: %(line)s; }
.a-cardui .a-cardui { background-color: transparent; }
.a-popover-wrapper, .a-popover-header, .a-popover-footer, .a-popover-inner, .a-dropdown-common, .a-dropdown-common .a-popover-wrapper { background: %(menu)s; border-color: %(line)s; }
.a-popover-modal .a-popover-footer::before, .a-popover-modal .a-popover-wrapper::after { background: none; }
.a-dropdown-common .a-dropdown-link { color: %(text)s; }
.a-dropdown-common .a-dropdown-link:hover, .a-dropdown-common .a-dropdown-link.a-active { background-color: %(chosen)s; border-color: %(acc)s; }
/* the home page's big banners: light pictures with dark words, as they are */
.gwm-window-tile { --aok-sfs-color-page-primary-normal-bg: initial; --aok-sfs-color-page-primary-normal-fg: initial; --__dChNmAmGoMXsPxT: initial; --__dChNmAmGoMXsw4B: initial; }
.gwm-window-tile .a-cardui { background-color: transparent; }
.ies-desktop-nav-button-left, .ies-desktop-nav-button-right { background-color: %(button)s; border-color: %(line)s; }
hr, .a-divider-normal, .a-divider.a-divider-section .a-divider-inner { border-color: %(line)s; background-color: %(line)s; background-image: none; }
.s-confirmed-fit-info, .s-stream-prelude, .s-stream-prelude-infobar, .s-stream-prelude-left, .s-stream-prelude-widget, .s-vs-hero, .s-widget-stream-skel, .s-product-card-atc,
.s-stream-asin-skel-image, .s-stream-asin-skel-line, .sbs-loading-bin-cell, .scx-tile-afs-grey-panel, .scx-stt-tile-container, .amzn-ss-wrap { background: %(surface)s; }
.puis-status-badge-container, [class*="status-badge-grid-gray"], .s-image-elevated-grid-grey-overlay { background-color: %(well)s; }
.a-color-price, .a-color-error, .a-color-state { color: %(red)s; }
.a-color-success { color: %(green)s; }
.a-badge-label, .rio-badge-label { border-radius: 6px; }
[class*="rio-badge-style"], [class*="rio-badge-style"] * { color: %(label)s; }

/* buttons, fields and boxes: Adwaita's corners, no shade under them */
.a-button, .a-button .a-button-inner, .a-button .a-button-text { border-radius: 9px; }
.a-button, .a-button-inner { box-shadow: none; }
.a-button-primary .a-button-inner, .a-button-oneclick .a-button-inner { background: transparent; }
.a-input-text, textarea, input[type="text"], input[type="search"], input[type="email"], input[type="password"], input[type="number"], input[type="tel"] { background-color: %(field)s; color: %(text)s; border-color: %(line)s; border-radius: 9px; box-shadow: none; }
#twotabsearchtextbox { border-radius: 0; }
.a-box, .a-alert { border-radius: 12px; }
/* the tiles a colour or a size is chosen with (a tile's own sample, a
   picture or a colour written in the page, stays) */
.a-button-toggle, .a-button-toggle .a-button-inner, :is([id*="twister"], [class*="twister"]) :is(.a-button, .a-button-inner, .a-button-text, [class*="swatch"], [class*="Swatch"]):not([style*="background"], img, [class*="img"], [class*="image"], [class*="color-chip"]) { background-color: %(field)s; background-image: none; }
:is(.a-button-toggle, :is([id*="twister"], [class*="twister"]) .a-button) :is(.a-button-text, p, span, div):not(.a-price *, [class*="color-price"], [class*="strike"], [class*="secondary"]) { color: %(text)s; }
.a-button-toggle:hover, .a-button-toggle:hover .a-button-inner { background-color: %(button_hover)s; }
.a-button-toggle.a-button-selected { border-color: %(acc)s; }
.a-button-toggle.a-button-selected .a-button-inner { background-color: %(chosen)s; box-shadow: inset 0 0 0 2px %(acc)s; }

/* check boxes and radios: Adwaita's, in place of Amazon's pictures of them */
.a-checkbox-fancy .a-icon.a-icon-checkbox, .a-radio-fancy .a-icon.a-icon-radio, .a-icon.a-accordion-radio { background: %(field)s; border: 2px solid %(line_strong)s; border-radius: 5px; box-sizing: border-box; filter: none; }
.a-radio-fancy .a-icon.a-icon-radio, .a-icon.a-accordion-radio { border-radius: 50%%; }
.a-checkbox-fancy:hover .a-icon.a-icon-checkbox, .a-radio-fancy:hover .a-icon.a-icon-radio { border-color: %(acc)s; }
.a-checkbox-fancy :checked + .a-icon.a-icon-checkbox { background: %(acc)s url("data:image/svg+xml,%%3csvg viewBox='0 0 16 16' fill='%(check)s' xmlns='http://www.w3.org/2000/svg'%%3e%%3cpath d='M12.207 4.793a1 1 0 010 1.414l-5 5a1 1 0 01-1.414 0l-2-2a1 1 0 011.414-1.414L6.5 9.086l4.293-4.293a1 1 0 011.414 0z'/%%3e%%3c/svg%%3e") center / 16px no-repeat; border-color: %(acc)s; }
.a-radio-fancy :checked + .a-icon.a-icon-radio, .a-accordion-active .a-icon.a-accordion-radio { background: %(acc_fg)s; border: 5px solid %(acc)s; }
/* the price range */
.sf-range-input-container .sf-range-input, .sf-slider-container .sf-upper-bound .sf-range-input { background: %(acc)s; color: %(acc)s; }
.sf-slider-container .sf-lower-bound .sf-range-input { background: transparent; }
.sf-range-input-container .sf-range-input::-moz-range-thumb { background-color: %(acc_fg)s; box-shadow: inset 0 0 0 8px %(acc)s, 0 0 6px 0 %(shade)s; }
input[type="checkbox"], input[type="radio"], input[type="range"], progress { accent-color: %(acc)s; }

/* the chat panel (Rufus) and what it puts between the results */
.rufus-panel-container, .rufus-panel-header-container, .rufus-panel-header-content-row, .rufus-panel-content, .rufus-overflow-menu-container, .rufus-container,
.conversational-experience-ingress-pill .a-button-inner, .nile-ingress-pill-button, .nile-ingress-pill-button .a-button-inner, .nile-inline-pill-button .a-button-inner,
.rufus-FAQs-ingress-button, .scx-tile-afs-pill-button, .scx-tile-afs-pill-button .a-button-inner { background: %(surface)s; color: %(text)s; border-color: %(line)s; }

/* a product's page: its headings, prices, comparison tables (the seller's
   own part, "A+"), the videos' frame (what holds both a video and a row of
   products: never what lies over the video), the arrows drawn as two borders */
:is(h1, h2, h3, h4, h5, h6):not(.gwm-window-tile *, [class*="overlay"] *) { color: %(text)s; }
.a-price:is(:not([data-a-color]), [data-a-color="base"]):not(.gwm-window-tile *) { color: %(text)s; }
.a-price:not(.gwm-window-tile *) :is(.a-price-symbol, .a-price-whole, .a-price-fraction, .a-price-decimal) { color: inherit; }
#aplus td, .aplus-v2 td, [class*="aplus"] :is(td, th).selected, .apm-tablemodule-valuecell.selected, .apm-tablemodule-imagerows > .selected { background-color: %(base)s; color: %(text)s; }
#aplus th, .aplus-v2 th, .apm-tablemodule-keyhead, .apm-sidemodule { background-color: %(surface)s; color: %(text)s; }
#aplus :is(td, th) :is(p, span, a, li):not(.a-icon), .aplus-v2 :is(td, th) :is(p, span, a, li):not(.a-icon) { color: %(text)s; }
#dp div:has(video):has(.a-carousel, [class*="carousel"]), [id*="vse"]:has(video):has([class*="carousel"]) { background-color: %(base)s; border-color: %(line)s; }
.a-expander-container .a-icon-extender-expand, .a-expander-container .a-icon-extender-collapse { border-color: %(text)s; filter: none; }
/* orders: when it comes */
.delivery-box__primary-text, .yohtmlc-shipment-status-primaryText, [class*="shipment-status"] h3, [class*="shipment-status"] h4 { color: %(green)s; }

/* what stands on the accent: its own foreground, whatever holds it */
#a-page :is(.a-button-primary, .a-button-oneclick):not(.a-button-disabled) :is(.a-button-text, .a-button-text *, button, input, a), :is(.a-button-primary, .a-button-oneclick):not(.a-button-disabled) :is(.a-button-text, .a-button-text *) { color: %(acc_fg)s; }

/* the foot */
#navFooter, #navFooter.navLeftFooter[class], #navFooter .navFooterCardContent, #navFooter .navFooterDescLine, #navFooter .navFooterEasterEgg, .navFooterMobileStripe { background-color: %(foot)s; background-image: none; }
#navFooter #navBackToTop, #navFooter #navBackToTop .navFooterBackToTop, #navFooter #navBackToTop .navFooterBackToTopText { background-color: %(surface)s; color: %(text)s; background-image: none; }
#navFooter, #navFooter :is(a, span, div, li, td, h2) { color: %(muted)s; }
#navFooter .navFooterColHead { color: %(text)s; }
#navFooter a:hover { color: %(text)s; }
"""
DARK = """
/* pictures are laid on their white card by multiplying, which on a dark one
   blackens them: as they are, on a card of their own white */
img, .s-image, picture { mix-blend-mode: normal; }
.s-product-image-container, .puis-image-overlay-grey, .s-image-overlay-grey { background-color: #ffffff; }
:is(.s-product-image-container, .puis-image-overlay-grey, .s-image-overlay-grey)::after { background: transparent; }
/* black pictures of arrows and crosses */
/* Alexa's (Rufus's) questions, whose words are dark blue or black on pale
   blue: a button's ground and words, both, never the words alone (the page's
   body carries a "rufus" class too: not it, nor the page's own parts) */
:is([class*="rufus"], [class*="alexa"], [class*="nile"], [id*="rufus"], [id*="alexa"], [id*="nile"], [class*="dpx-"], [id*="dpx-"]):not(html, body, #a-page, #dp, #ppd) :is(button, [role="button"], .a-button, [class*="pill"]):not(.a-button-primary, .a-button-oneclick, .a-button-primary *, .a-button-oneclick *), :is([class*="ingress-pill"], [class*="ingress"][class*="rufus"], [class*="ingress"][class*="alexa"], [class*="small-widget-pill"], button[class*="pill"], a[class*="pill"]) { background: %(button)s; color: %(text)s; border-color: %(line_strong)s; }
:is([class*="rufus"], [class*="alexa"], [class*="nile"], [id*="rufus"], [id*="alexa"], [id*="nile"], [class*="dpx-"], [id*="dpx-"]):not(html, body, #a-page, #dp, #ppd) :is(button, [role="button"], .a-button, [class*="pill"]):not(.a-button-primary, .a-button-oneclick, .a-button-primary *, .a-button-oneclick *) *, :is([class*="ingress-pill"], [class*="ingress"][class*="rufus"], [class*="ingress"][class*="alexa"], [class*="small-widget-pill"], button[class*="pill"], a[class*="pill"]) * { background-color: transparent; background-image: none; color: %(text)s; }
:is([class*="ingress-pill"], [class*="ingress"][class*="rufus"], [class*="ingress"][class*="alexa"], [class*="small-widget-pill"], button[class*="pill"], a[class*="pill"]):hover { background: %(button_hover)s; }
.a-icon-chevron-down, .a-icon-chevron-up, .a-icon-stepper-chevron, .a-icon-extender-expand:not(.a-expander-container *), .a-icon-extender-collapse:not(.a-expander-container *), .a-icon-popover, .a-icon-dropdown, .a-icon-next, .a-icon-previous, .a-icon-close, .a-icon-arrow,
.a-icon-section-expand, .a-icon-section-collapse, .a-icon-touch-link, .hmenu-arrow-next, .hmenu-close-icon { filter: brightness(0) invert(0.85); }
.a-icon-logo, .a-logo, img[alt="Amazon"] { filter: invert(1) hue-rotate(180deg); }
/* (these two draw theirs themselves: a light button under it) */
.gwm-navigation-right-button, .gwm-navigation-left-button { background-color: %(text)s; border-color: %(text)s; }
"""
