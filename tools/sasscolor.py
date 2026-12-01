import colorsys
def h2r(h): h=h.lstrip('#'); return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))
def r2h(c): return '#'+''.join('%02x'%round(max(0,min(1,v))*255) for v in c)
def light(h, amt):  # sass lighten: +amt to HSL lightness
    r,g,b=h2r(h); hh,l,s=colorsys.rgb_to_hls(r,g,b); l=max(0,min(1,l+amt)); return r2h(colorsys.hls_to_rgb(hh,l,s))
def dark(h, amt): return light(h,-amt)
def mix(c1,c2,w):  # sass mix(c1,c2,w): w of c1 (opaque)
    a=h2r(c1); b=h2r(c2); return r2h(tuple(x*w+y*(1-w) for x,y in zip(a,b)))
def shell(variant, accent='#3584e4', accent_fg='#ffffff'):
    L = variant=='light'
    fg = '#222226' if L else '#ffffff'
    bg = '#fafafb' if L else '#36363a'
    adj = (lambda c,a: dark(c,a)) if L else (lambda c,a: light(c,a))
    f = 0.12 if L else 0.09
    out = {}
    out['bg']=bg; out['fg']=fg
    out['card_bg'] = '#ffffff' if L else light(bg,0.07)
    btn = mix(fg,bg,f); out['button']=btn; out['button_hover']=adj(btn,.04); out['button_active']=adj(btn,.09); out['button_active_hover']=adj(adj(btn,.09),.04)
    out['outer_border'] = dark(bg,.07) if L else light(bg,.05)
    out['accent_hover']=adj(accent,.04); out['accent_active']=adj(accent,.09)
    mb = dark(bg,.05) if L else light(bg,.08); mbb=mix(fg,mb,f)
    out['menubtn']=mbb; out['menubtn_hover']=adj(mbb,.04); out['menubtn_active']=adj(mbb,.09)
    mc = mix(accent, fg, .92 if L else .85); out['menubtn_checked']=mc; out['menubtn_checked_hover']=adj(mc,.04)
    out['sep_checked']=mix(accent_fg, accent, .2 if L else .3)
    out['menuitem_hover'] = dark(bg,.05) if L else light(bg,.05)
    out['submenu'] = dark(bg,.17) if L else light(bg,.13)
    return out
if __name__=='__main__':
    for v in ('light','dark'):
        print(v, shell(v))
