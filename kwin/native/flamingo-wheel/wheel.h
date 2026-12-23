/*
    Flamingo's Super + scroll wheel for KWin (Flamingo Plasma): through the
    windows. KWin's scripts and QML effects never hear the wheel; an effect
    can bind it (EffectsHandler::registerAxisShortcut, as KWin's own zoom
    binds Meta+Ctrl and its desktops Meta+Alt). Each notch with Meta held,
    and nothing else held, invokes the window manager script's shortcut
    (kwin/scripts/flamingo-wm: FlamingoScrollPrevious, FlamingoScrollNext)
    through kglobalaccel, and the window under the pointer does not scroll.
    Up and left: the previous window; down and right: the next one.

    SPDX-FileCopyrightText: 2026 Flamingo
    SPDX-License-Identifier: GPL-3.0-or-later
*/
#pragma once

#include "effect/effect.h"

#include <QAction>

#include <memory>

namespace KWin
{

class WheelEffect : public Effect
{
    Q_OBJECT

public:
    WheelEffect();
    ~WheelEffect() override;

    bool isActive() const override;
    int requestedEffectChainPosition() const override;

private:
    void bind(PointerAxisDirection axis, const QString &shortcut);
    std::vector<std::unique_ptr<QAction>> m_actions;
};

} // namespace KWin
