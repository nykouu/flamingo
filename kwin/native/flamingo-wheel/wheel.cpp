/*
    Flamingo's Super + scroll wheel for KWin (wheel.h)
    SPDX-FileCopyrightText: 2026 Flamingo
    SPDX-License-Identifier: GPL-3.0-or-later
*/
#include "wheel.h"

#include "effect/effecthandler.h"

#include <QDBusConnection>
#include <QDBusMessage>

namespace KWin
{

WheelEffect::WheelEffect()
{
    bind(PointerAxisUp, QStringLiteral("FlamingoScrollPrevious"));
    bind(PointerAxisLeft, QStringLiteral("FlamingoScrollPrevious"));
    bind(PointerAxisDown, QStringLiteral("FlamingoScrollNext"));
    bind(PointerAxisRight, QStringLiteral("FlamingoScrollNext"));
}

// (the shortcuts go with their actions: KWin forgets a shortcut whose
// action is destroyed)
WheelEffect::~WheelEffect() = default;

void WheelEffect::bind(PointerAxisDirection axis, const QString &shortcut)
{
    auto action = std::make_unique<QAction>();
    connect(action.get(), &QAction::triggered, this, [shortcut]() {
        // (kglobalaccel lives in KWin: sent, no answer waited for)
        QDBusMessage call = QDBusMessage::createMethodCall(QStringLiteral("org.kde.kglobalaccel"),
                                                           QStringLiteral("/component/kwin"),
                                                           QStringLiteral("org.kde.kglobalaccel.Component"),
                                                           QStringLiteral("invokeShortcut"));
        call << shortcut;
        QDBusConnection::sessionBus().send(call);
    });
    effects->registerAxisShortcut(Qt::MetaModifier, axis, action.get());
    m_actions.push_back(std::move(action));
}

// (it draws nothing)
bool WheelEffect::isActive() const
{
    return false;
}

int WheelEffect::requestedEffectChainPosition() const
{
    return 99;
}

} // namespace KWin
