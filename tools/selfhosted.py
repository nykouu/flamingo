"""Self-hosted apps, for adapt-apps.py's Websites: which address of the
user's is which app, in two ways that work together (the owner's, 2027-01-01).

  The page check: each app's own mark in its page (a <meta> or <link> only it
  has, read from its source), asked in the style itself:
      @scope (html:has(> head > meta[…])) { the app's rules }
  on every address of a home network (private addresses, names without a dot,
  .local, .lan, .home, .internal, .home.arpa, Tailscale's .ts.net). No list
  of ports, nothing asked of a server: the browser sees what the page is.

  The browser's history: an address outside those (a domain of the user's
  behind a proxy), and which address Settings names beside an app. Only where
  Settings › Style Applications › Websites › From Browser History is on
  (settings.conf websites_history). Read on this computer, read only, never
  copied: pages whose title is an app's or whose address starts with its
  name; only the addresses of those are kept, and only in the style sheet.
  The page check holds there too: a title alone styles nothing, unless the
  app's page has no mark of its own.

  selfhosted.py FILE…    what those places.sqlite files name (to look at)
"""
import ipaddress
import json
import os
import re
import sqlite3
import sys
from urllib.parse import quote, urlsplit


def meta(name, content, op="="):
    return 'head > meta[name="%s"][content%s"%s" i]' % (name, op, content)


def arr(name):
    return meta("description", name, "^=")


# id: (name, the page's mark or None, the title of its pages, its styles)
# styles: theme.park's base files [(file, mark of that version or None)],
# OWN for one Flamingo writes itself (adapt-apps.py's method of that id), or
# None for one of Catppuccin's (the id is its folder)
OWN = "own"
def park(f, mark=None):
    return [(f, mark)]


APPS = {
    "radarr": ("Radarr", arr("Radarr"), r"(.+ - )?Radarr", park("radarr")),
    # (version 5 has another page: its own style, by its colour)
    "sonarr": ("Sonarr", arr("Sonarr"), r"(.+ - )?Sonarr", [
        ("sonarr", ':not(:has(> head > meta[name="msapplication-navbutton-color"][content="#1b1f26"]))'),
        ("sonarr/sonarr-v5", ':has(> head > meta[name="msapplication-navbutton-color"][content="#1b1f26"])')]),
    "prowlarr": ("Prowlarr", arr("Prowlarr"), r"(.+ - )?Prowlarr", park("prowlarr")),
    "lidarr": ("Lidarr", arr("Lidarr"), r"(.+ - )?Lidarr", park("lidarr")),
    "readarr": ("Readarr", arr("Readarr"), r"(.+ - )?Readarr", park("readarr")),
    "whisparr": ("Whisparr", arr("Whisparr"), r"(.+ - )?Whisparr", park("whisparr")),
    "bazarr": ("Bazarr", meta("description", "Bazarr is a companion", "^="), r"(.+ - )?Bazarr( \(.+\))?", park("bazarr")),
    "overseerr": ("Seerr", meta("description", "Request and Media Discovery Application"),
                  r"(.+ - )?(Over|Jelly)?[Ss]eerr", park("overseerr")),
    "tautulli": ("Tautulli", 'head > :is(meta[name="application-name"][content="Tautulli"], link[href*="css/tautulli.css"])',
                 r"(.+\| )?Tautulli - .+", park("tautulli")),
    "jellyfin": ("Jellyfin", meta("application-name", "Jellyfin"), r"Jellyfin", park("jellyfin")),
    "qbittorrent": ("qBittorrent", 'head > :is(meta[name="description"][content="qBittorrent WebUI"], link[href*="images/qbittorrent"])',
                    r"(.+ )?qBittorrent( v[\d.]+\w*)? WebUI", park("qbittorrent")),
    "vuetorrent": ("VueTorrent", meta("description", "VueTorrent"), r"(.* )?VueTorrent", park("vuetorrent")),
    "sabnzbd": ("SABnzbd", meta("application-name", "SABnzbd"), r"(.+ )?SABnzbd", park("sabnzbd")),
    "transmission": ("Transmission", 'head > link[href$="transmission-app.css"]', r"Transmission Web Interface", park("transmission")),
    "jackett": ("Jackett", 'head > link[href$="jackett_medium.png"]', r"Jackett", park("jackett")),
    "portainer": ("Portainer", None, r"(.+ \| )?Portainer", park("portainer")),
    "uptime-kuma": ("Uptime Kuma", meta("description", "Uptime Kuma monitoring tool"), r"Uptime Kuma", park("uptime-kuma")),
    "adguard": ("AdGuard Home", None, r"AdGuard Home", park("adguard")),
    "pihole": ("Pi-hole", 'head > link[href*="style/pi-hole.css"]', r"(.+ - )?Pi-hole( - .+)?", park("pihole")),
    "audiobookshelf": ("Audiobookshelf", None, r"Audiobookshelf", park("audiobookshelf")),
    "bitwarden": ("Vaultwarden", 'head > link[rel="mask-icon"][color="#175DDC" i]', r"(.+ \| )?Vaultwarden Web", park("bitwarden")),
    "grafana": ("Grafana", 'head > link[href*="grafana_mask_icon"]', r"(.+ - )?Grafana", park("grafana")),
    "gitea": ("Gitea", 'head > meta[name="keywords"][content*="gitea" i]', r"(.+ - )?Gitea: Git with a cup of tea", park("gitea")),
    "nginx-proxy-manager": ("Nginx Proxy Manager", meta("description", "Manage Nginx hosts with a simple, powerful interface"),
                            r"Nginx Proxy Manager", park("nginx-proxy-manager")),
    "filebrowser": ("File Browser", meta("apple-mobile-web-app-title", "File Browser"), r"(.+ - )?File Browser", park("filebrowser")),
    "jetkvm": ("JetKVM", meta("apple-mobile-web-app-title", "JetKVM"), r"(.+ - )?JetKVM", OWN),
    # Catppuccin's, made for an example's address or the public ones only
    "syncthing": (None, None, r".+ \| Syncthing", None),
    "searxng": (None, meta("generator", "searxng/", "^="), r"(.+ - )?SearXNG", None),
    "vikunja": (None, meta("description", "Vikunja", "^="), r"(.+ \| )?Vikunja", None),
    "openmediavault": (None, None, r"(.+ [-|] )?openmediavault( Workbench| [-|] .+)?", None),
    "homepage": (None, 'head > link[href="/homepage.ico"]', None, None),
    "invokeai": (None, 'head > link[href$="invoke-icon.svg"]', r"Invoke(AI| Workbench| - Community Edition)", None),
    "invidious": (None, 'head > link[rel="search"][title="Invidious"]', r"(.+ - )?Invidious", None),
    "nitter": (None, 'head > meta[property="og:site_name"][content="Nitter"]', r"(.+ \| )?[Nn]itter", None),
    "libreddit": (None, 'head > meta[name="description"][content*="private front-end to Reddit" i]', r"(.+ - )?(Redlib|Libreddit)", None),
    "cinny": (None, meta("application-name", "Cinny"), r"Cinny", None),
}
# marks that are not in the page's head
ROOT = {"syncthing": 'html[ng-app="syncthing"]', "portainer": 'html[ng-app="portainer"]',
        "openmediavault": "html:has(> body > omv-root)"}

OCT = r"[0-9]+"
LAN = ("https?://("
       r"localhost|127(\\.OCT){3}|10(\\.OCT){3}|192\\.168(\\.OCT){2}|172\\.(1[6-9]|2[0-9]|3[01])(\\.OCT){2}"
       r"|100\\.(6[4-9]|[7-9][0-9]|1[01][0-9]|12[0-7])(\\.OCT){2}|\\[f[cde][0-9a-f:]*\\]|\\[::1\\]"
       r"|[^/.:@]+|[^/:@]+\\.(local|lan|home|internal|home\\.arpa|ts\\.net)"
       ")(:[0-9]+)?/.*").replace("OCT", OCT)


def lan(host):
    """A home network's address (what LAN matches, for the history)"""
    try:
        a = ipaddress.ip_address(host)
        return a.is_private or a in ipaddress.ip_network("100.64.0.0/10") if a.version == 4 else a.is_private
    except ValueError:
        return "." not in host or host.endswith((".local", ".lan", ".home", ".internal", ".home.arpa", ".ts.net"))


def found(files):
    """{id: [origin, …]}: the addresses in these histories whose page's title
    is an app's, or whose name starts with it (jellyfin.example.com). An app's
    own site (jellyfin.org, demo.jellyfin.org) is none."""
    pats = {i: re.compile(a[2]) for i, a in APPS.items() if a[2]}
    words = {i: (a[0] or i).replace("Vaultwarden", "vaultwarden").lower() for i, a in APPS.items()}
    origins = {}
    for f in files:
        try:
            # (immutable: read as it lies, no lock taken on a running
            # browser's history, nothing written beside it)
            c = sqlite3.connect("file:%s?mode=ro&immutable=1" % quote(f), uri=True, timeout=2)
        except sqlite3.Error:
            continue
        try:
            for i, w in words.items():
                # (only the rows that name the app are asked for)
                q = ("select url, title, last_visit_date from moz_places where visit_count > 0 and url like 'http%' "
                     "and (title like ? or url like ? or url like ?) order by last_visit_date desc limit 4000")
                for url, title, when in c.execute(q, ("%" + w + "%", "http://%s.%%" % i, "https://%s.%%" % i)):
                    try:
                        s = urlsplit(url)
                        host, _ = (s.hostname or "").lower(), s.port
                    except ValueError:
                        continue
                    if not host or not re.fullmatch(r"[\w.:\[\]-]+", s.netloc):
                        continue
                    labels = host.split(".")
                    named = len(labels) > 2 and labels[0] == i
                    if not named and not (i in pats and pats[i].fullmatch((title or "").strip())):
                        continue
                    own = re.sub(r"\W", "", i)
                    if not lan(host) and len(labels) >= 2 and re.sub(r"\W", "", labels[-2]) in (own, words[i].replace(" ", "")):
                        continue
                    o = "%s://%s/" % (s.scheme, s.netloc)
                    if (when or 0) > origins.get(o, ("", -1))[1]:
                        origins[o] = (i, when or 0)
        except sqlite3.Error:
            pass
        finally:
            c.close()
    out = {}
    for o, (i, when) in sorted(origins.items(), key=lambda kv: -kv[1][1]):
        out.setdefault(i, []).append(o)
    return out


# ---- the style sheets

def rules(css):
    """A sheet's top rules: [(head, body or None)] (strings, url()s and
    comments passed over; body None for a statement such as @import)"""
    out, i, n, start = [], 0, len(css), 0
    tok = re.compile(r'/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|url\(\s*[^"\'\s)][^)]*\)|[{};]', re.S)
    depth, head, at = 0, "", 0
    for m in tok.finditer(css):
        t = m.group(0)
        if t == "{":
            if depth == 0:
                head, at = css[start:m.start()], m.end()
            depth += 1
        elif t == "}":
            depth = max(0, depth - 1)
            if depth == 0 and at:
                out.append((head.strip(), css[at:m.start()]))
                start, at = m.end(), 0
        elif t == ";" and depth == 0:
            out.append((css[start:m.start()].strip(), None))
            start = m.end()
    return out


# (what only stands at a sheet's top, or takes no !important)
APART = re.compile(r"@(-\w+-)?(keyframes|font-face|property|counter-style)\b")


def split(css):
    """(the rules that go under the page check, those that stay beside it)"""
    inner, apart = [], []
    for head, body in rules(css):
        if body is None:
            continue
        h = re.sub(r"/\*.*?\*/", "", head, flags=re.S).strip()
        (apart if APART.match(h) else inner).append("%s {%s}" % (h, body))
    return "\n".join(inner), "\n".join(apart)


def parts(sel, seps):
    """A selector cut at these characters, outside (), [] and strings"""
    out, depth, at, q, i = [], 0, 0, "", 0
    while i < len(sel):
        ch = sel[i]
        if ch == "\\":
            i += 2
            continue
        if q:
            q = "" if ch == q else q
        elif ch in "\"'":
            q = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif depth == 0 and ch in seps:
            out.append((at, i))
            at = i + 1
        i += 1
    return out + [(at, len(sel))]


def with_root(sel):
    """A selector, and the same with its first part the page's root: inside
    @scope a selector is matched under the scope's root only, never on it
    (seen in Firefox 162), and :root, html and .dark are the root itself"""
    out = []
    for a, b in parts(sel, ","):
        s = sel[a:b].strip()
        if not s:
            continue
        out.append(s)
        if s[0] in ">+~&" or ":scope" in s:
            continue
        end = parts(s, " \t\n>+~")[0][1]
        pe = re.search(r"::|:(before|after|first-line|first-letter)\b", s[:end])
        end = pe.start() if pe else end
        out.append((s[:end] if s[:end] != "*" else "") + ":where(:scope)" + s[end:])
    return ", ".join(out)


def rooted(css):
    """Every rule's selector through with_root(), in @media and @supports too"""
    out = []
    for head, body in rules(css):
        if body is None:
            continue
        head = re.sub(r"/\*.*?\*/", "", head, flags=re.S).strip()
        if head.startswith("@"):
            out.append("%s {%s}" % (head, rooted(body) if re.match(r"@(media|supports|container|layer)\b", head) else body))
        else:
            out.append("%s {%s}" % (with_root(head), body))
    return "\n".join(out)


def mark(i):
    m = APPS[i][1]
    return ROOT.get(i) or ("html:has(> %s)" % m if m else None)


def block(i, css, origins, more="", sites=()):
    """An app's rules on a home network's addresses and the origins found,
    where the page is the app's; "" when there is nowhere to put them (no
    mark of its own and no address)."""
    m = mark(i)
    where = list(sites) + (['regexp("%s")' % LAN] if m else [])
    where += ['url-prefix("%s")' % o for o in origins if not (m and lan(urlsplit(o).hostname or ""))]
    if not where:
        return ""
    inner, apart = split(css)
    if m:
        inner = "@scope (%s%s) {\n%s\n}" % (m, more or "", rooted(inner))
    return "\n@-moz-document %s {\n%s\n%s\n}\n" % (", ".join(where), apart, inner)


def documents(css):
    """The insides of a compiled style's @-moz-document blocks, together"""
    return "\n".join(b for h, b in rules(css) if b is not None and "@-moz-document" in h)


if __name__ == "__main__":
    print(json.dumps(found([os.path.expanduser(f) for f in sys.argv[1:]]), indent=1))
