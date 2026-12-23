/*
    Flamingo Scroll, for KWin (Flamingo Plasma): what the Scrolling layout
    and the scroll wheel need from the compositor, which a script cannot do.

    The strip cut at its monitor's edges: KWin's monitors are one plane, so a
    column of the Scrolling layout scrolled past one monitor's edge showed on
    the monitor beside it. kwin/scripts/flamingo-wm says which monitor each
    of the strip's windows is on, over D-Bus (org.kde.KWin,
    /org/flamingo/Scroll, org.flamingo.Scroll):
      Home(window, output)   the window (its internalId) is drawn on that
                             monitor only (its name); "" draws it anywhere
    and such a window is not drawn on any other monitor.

    Super + scroll wheel, through the windows: KWin's scripts and QML effects
    never hear the wheel; an effect can bind it (registerAxisShortcut, as
    KWin's own zoom binds Meta+Ctrl and its desktops Meta+Alt). Each notch
    with Meta held, and nothing else held, invokes the script's shortcut
    (FlamingoScrollPrevious, FlamingoScrollNext) through kglobalaccel, and
    the window under the pointer does not scroll. Up and left: the previous
    window; down and right: the next one.

    SPDX-FileCopyrightText: 2026 Flamingo
    SPDX-License-Identifier: GPL-3.0-or-later
*/
#pragma once

#include "effect/effect.h"

#include <QAction>
#include <QHash>
#include <QUuid>

#include <memory>

namespace KWin
{

class ScrollEffect : public Effect
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.flamingo.Scroll")

public:
    ScrollEffect();
    ~ScrollEffect() override;

    bool isActive() const override;
    int requestedEffectChainPosition() const override;
    bool paintScreen(const RenderTarget &renderTarget, const RenderViewport &viewport, int mask, const Region &deviceRegion, LogicalOutput *screen) override;
    bool paintWindow(const RenderTarget &renderTarget, const RenderViewport &viewport, EffectWindow *w, int mask, const Region &deviceRegion, WindowPaintData &data) override;

public Q_SLOTS:
    Q_SCRIPTABLE void Home(const QString &window, const QString &output);

private:
    void bind(PointerAxisDirection axis, const QString &shortcut);
    std::vector<std::unique_ptr<QAction>> m_actions;
    // each cut window's monitor (its name)
    QHash<QUuid, QString> m_homes;
    // the monitor being painted now
    LogicalOutput *m_screen = nullptr;
};

} // namespace KWin
