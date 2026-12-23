/*
    Flamingo Scroll, for KWin (scroll.h)
    SPDX-FileCopyrightText: 2026 Flamingo
    SPDX-License-Identifier: GPL-3.0-or-later
*/
#include "scroll.h"

#include "core/output.h"
#include "effect/effecthandler.h"
#include "effect/effectwindow.h"

#include <QDBusConnection>
#include <QDBusMessage>

namespace KWin
{

ScrollEffect::ScrollEffect()
{
    bind(PointerAxisUp, QStringLiteral("FlamingoScrollPrevious"));
    bind(PointerAxisLeft, QStringLiteral("FlamingoScrollPrevious"));
    bind(PointerAxisDown, QStringLiteral("FlamingoScrollNext"));
    bind(PointerAxisRight, QStringLiteral("FlamingoScrollNext"));
    QDBusConnection::sessionBus().registerObject(QStringLiteral("/org/flamingo/Scroll"), this, QDBusConnection::ExportScriptableSlots);
    // (a window gone: forgotten)
    connect(effects, &EffectsHandler::windowClosed, this, [this](EffectWindow *w) {
        if (m_homes.remove(w->internalId()) && m_homes.isEmpty()) {
            effects->addRepaintFull();
        }
    });
}

// (the shortcuts go with their actions: KWin forgets a shortcut whose
// action is destroyed)
ScrollEffect::~ScrollEffect()
{
    QDBusConnection::sessionBus().unregisterObject(QStringLiteral("/org/flamingo/Scroll"));
}

void ScrollEffect::bind(PointerAxisDirection axis, const QString &shortcut)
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

void ScrollEffect::Home(const QString &window, const QString &output)
{
    const QUuid id = QUuid::fromString(window);
    if (id.isNull()) {
        return;
    }
    const bool changed = output.isEmpty() ? m_homes.remove(id) : m_homes.value(id) != output;
    if (!output.isEmpty()) {
        m_homes.insert(id, output);
    }
    if (changed) {
        effects->addRepaintFull();
    }
}

// (in the chain only while a window is cut: it draws nothing of its own)
bool ScrollEffect::isActive() const
{
    return !m_homes.isEmpty();
}

// (before the others: a window left out here is not blurred behind either)
int ScrollEffect::requestedEffectChainPosition() const
{
    return 1;
}

bool ScrollEffect::paintScreen(const RenderTarget &renderTarget, const RenderViewport &viewport, int mask, const Region &deviceRegion, LogicalOutput *screen)
{
    m_screen = screen;
    const bool ok = effects->paintScreen(renderTarget, viewport, mask, deviceRegion, screen);
    m_screen = nullptr;
    return ok;
}

bool ScrollEffect::paintWindow(const RenderTarget &renderTarget, const RenderViewport &viewport, EffectWindow *w, int mask, const Region &deviceRegion, WindowPaintData &data)
{
    // (a cut window, on a monitor that is not its own: not drawn there; a
    // picture of it drawn elsewhere, as a thumbnail, is no monitor's)
    if (m_screen) {
        const auto it = m_homes.constFind(w->internalId());
        if (it != m_homes.constEnd() && *it != m_screen->name()) {
            return true;
        }
    }
    return effects->paintWindow(renderTarget, viewport, w, mask, deviceRegion, data);
}

} // namespace KWin
