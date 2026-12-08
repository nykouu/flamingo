/*
    Flamingo's Window Effect for KWin: the plugin (KWin's blur's main.cpp).
    SPDX-FileCopyrightText: 2021 Vlad Zahorodnii <vlad.zahorodnii@kde.org>
    SPDX-License-Identifier: GPL-2.0-or-later
*/

#include "glass.h"

namespace KWin
{

KWIN_EFFECT_FACTORY_SUPPORTED_ENABLED(GlassEffect,
                                      "metadata.json",
                                      return GlassEffect::supported();
                                      ,
                                      return GlassEffect::enabledByDefault();)

} // namespace KWin

#include "main.moc"
