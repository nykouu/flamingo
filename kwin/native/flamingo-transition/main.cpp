/*
    Flamingo's screen transition for KWin: the plugin (KWin's screentransform's main.cpp).
    SPDX-FileCopyrightText: 2021 Vlad Zahorodnii <vlad.zahorodnii@kde.org>
    SPDX-License-Identifier: GPL-2.0-or-later
*/

#include "transition.h"

namespace KWin
{

KWIN_EFFECT_FACTORY_SUPPORTED_ENABLED(TransitionEffect,
                                      "metadata.json",
                                      return TransitionEffect::supported();
                                      ,
                                      return true;)

} // namespace KWin

#include "main.moc"
