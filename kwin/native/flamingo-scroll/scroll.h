/*
    Flamingo Scroll, for KWin (Flamingo Plasma): what the scroll wheel
    needs from the compositor, which a script cannot do.

    Super + scroll wheel, through the windows: KWin's scripts and QML effects
    never hear the wheel; an effect can bind it (registerAxisShortcut, as
    KWin's own zoom binds Meta+Ctrl and its desktops Meta+Alt). Each notch
    with Meta held, and nothing else held, invokes the script's shortcut
    (FlamingoScrollPrevious, FlamingoScrollNext) through kglobalaccel, and
    the window under the pointer does not scroll. Up and left: the previous
    window; down and right: the next one.

    (It also cut the Scrolling layout's columns at their monitor's edges a
    while, by not drawing them on any other monitor: clicks still went to
    them there, and what was under them was not drawn again, the pointer
    trailing. flamingo-wm now cuts the windows themselves.)

    SPDX-FileCopyrightText: 2026 Flamingo
    SPDX-License-Identifier: GPL-3.0-or-later
*/
#pragma once

#include "effect/effect.h"

#include <QAction>

#include <memory>

namespace KWin
{

class ScrollEffect : public Effect
{
    Q_OBJECT

public:
    ScrollEffect();
    ~ScrollEffect() override;

    bool isActive() const override;
    int requestedEffectChainPosition() const override;

private:
    void bind(PointerAxisDirection axis, const QString &shortcut);
    std::vector<std::unique_ptr<QAction>> m_actions;
};

} // namespace KWin
