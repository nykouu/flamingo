/*
    Flamingo's screen transition for KWin (Flamingo Plasma): what Flamingo
    Desktop does with a picture of the screen (parts/wm/transition.plm,
    gnome-shell's ScreenTransition), which a shell can't take on KWin. Over
    D-Bus (org.kde.KWin, /org/flamingo/Transition, org.flamingo.Transition):
      Freeze()                  each monitor's picture is taken at its next
                                frame and shown in its place from then on;
                                what is under it goes on (windows still get
                                their frames)
      Release(holdMs, fadeMs)   after holdMs, it fades into what is there now
                                in fadeMs, ease-out-quad
    The pointer is not in the picture: KWin paints it into the frame while an
    effect runs, so it stayed in the picture, still, until the fade. It is
    hidden meanwhile (EffectsHandler::hideCursor) and drawn over it all where
    it is now.
    A freeze nobody releases is let go by itself after 8 s (fading 400 ms).
    Used by the Style tiles and Dark Style (logic/transition.luau, through
    tools/lite-windows.py) and by tools/flamingo-lite.sh restart (a layout
    change: the shell starts again under the picture, logic/litemain.luau
    releases it once it is up).

    Forked from KWin 6.8.4's screentransform effect
    (src/plugins/screentransform/screentransform.h):
    SPDX-FileCopyrightText: 2021 Aleix Pol Gonzalez <aleixpol@kde.org>
    Flamingo's changes: SPDX-FileCopyrightText: 2026 Flamingo

    SPDX-License-Identifier: GPL-2.0-or-later
*/
#pragma once

#include "core/output.h"
#include "effect/effect.h"
#include "effect/timeline.h"

#include <QHash>
#include <QImage>
#include <QTimer>

#include <memory>

namespace KWin
{

class EglContext;
class GLFramebuffer;
class GLShader;
class GLTexture;

class TransitionEffect : public Effect
{
    Q_OBJECT
    Q_CLASSINFO("D-Bus Interface", "org.flamingo.Transition")

public:
    TransitionEffect();
    ~TransitionEffect() override;

    void prePaintScreen(ScreenPrePaintData &data) override;
    bool paintScreen(const RenderTarget &renderTarget, const RenderViewport &viewport, int mask, const Region &deviceRegion, LogicalOutput *screen) override;

    bool isActive() const override;

    int requestedEffectChainPosition() const override
    {
        // (over every other effect, the overview's included: the picture is
        // of the whole screen)
        return 98;
    }
    static bool supported();

public Q_SLOTS:
    Q_SCRIPTABLE void Freeze();
    Q_SCRIPTABLE void Release(int holdMs, int fadeMs);

private:
    struct Snapshot
    {
        std::shared_ptr<GLTexture> texture;
        std::shared_ptr<GLFramebuffer> framebuffer;
    };

    enum class Phase {
        Capture, // the picture is taken at the next frame
        Held, // the picture is shown
        Fading, // it fades into what is there now
    };

    struct ScreenState
    {
        Phase phase = Phase::Capture;
        TimeLine timeLine;
        Snapshot prev;
        Snapshot current;
    };

    void removeScreen(LogicalOutput *screen);
    void startFade(int fadeMs);
    void holdPointer();
    void letPointerGo();
    void readPointer();
    void drawPointer(const RenderTarget &renderTarget, const RenderViewport &viewport);
    bool ensure(Snapshot &snapshot, const QSize &size, unsigned int format);

    QHash<LogicalOutput *, ScreenState> m_states;
    QTimer m_hold;
    QTimer m_safety;
    int m_fadeMs = 400;
    // the pointer, drawn here while KWin's own is hidden: its picture, and
    // that as a texture in each graphics context that paints
    struct PointerTexture
    {
        int serial = 0;
        std::shared_ptr<GLTexture> texture;
    };
    bool m_pointerHeld = false;
    QImage m_pointer;
    QPointF m_pointerHotspot;
    int m_pointerSerial = 0;
    QHash<EglContext *, PointerTexture> m_pointerTextures;

    std::unique_ptr<GLShader> m_shader;
    int m_previousTextureLocation = -1;
    int m_currentTextureLocation = -1;
    int m_modelViewProjectioMatrixLocation = -1;
    int m_blendFactorLocation = -1;
    RenderView *m_currentView = nullptr;
};

} // namespace KWin
