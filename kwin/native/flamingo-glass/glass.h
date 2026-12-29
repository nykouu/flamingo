/*
    Flamingo's Window Effect for KWin: Blur and Liquid Glass (Settings ›
    Appearance › Effect), as Flamingo Desktop draws them behind its windows.

    Forked from KWin 6.8.3's blur effect (src/plugins/blur/blur.h):
    SPDX-FileCopyrightText: 2010 Fredrik Höglund <fredrik@kde.org>
    SPDX-FileCopyrightText: 2018 Alex Nemeth <alex.nemeth329@gmail.com>
    Flamingo's changes: SPDX-FileCopyrightText: 2026 Flamingo

    SPDX-License-Identifier: GPL-2.0-or-later
*/

#pragma once

#include "effect/effect.h"
#include "effect/offscreeneffect.h"
#include "opengl/glutils.h"
#include "scene/item.h"
#include "scene/outlinedborderitem.h"

#include <QColor>
#include <QImage>
#include <QList>
#include <QSet>
#include <QStringList>

#include <unordered_map>

namespace KWin
{

class BackgroundEffectItem;

struct GlassRenderData
{
    std::vector<std::unique_ptr<GLTexture>> textures;
    std::vector<std::unique_ptr<GLFramebuffer>> framebuffers;
};

struct GlassWindowData
{
    std::optional<RegionF> content;
    std::optional<RegionF> frame;
    // the whole window, by Flamingo's Window Effect (not asked by the program)
    bool forced = false;
    std::unordered_map<RenderView *, GlassRenderData> render;
    std::unique_ptr<BackgroundEffectItem> blurItem;
};

class GlassEffect : public KWin::OffscreenEffect
{
    Q_OBJECT

public:
    GlassEffect();
    ~GlassEffect() override;

    static bool supported();
    static bool enabledByDefault();

    void reconfigure(ReconfigureFlags flags) override;
    void prePaintScreen(ScreenPrePaintData &data) override;
    bool drawWindow(const RenderTarget &renderTarget, const RenderViewport &viewport, EffectWindow *w, int mask, const Region &deviceRegion, WindowPaintData &data) override;

    bool provides(Feature feature) override;
    bool isActive() const override;

    int requestedEffectChainPosition() const override
    {
        return 20;
    }

    bool eventFilter(QObject *watched, QEvent *event) override;
    bool blocksDirectScanout() const override;

public Q_SLOTS:
    void slotWindowAdded(KWin::EffectWindow *w);
    void slotWindowDeleted(KWin::EffectWindow *w);
    void slotViewRemoved(KWin::RenderView *view);
    void setupDecorationConnections(EffectWindow *w);

private:
    void initBlurStrengthValues();
    bool wantsForce(const EffectWindow *w) const;
    RegionF blurRegion(EffectWindow *w) const;
    RegionF decorationBlurRegion(const EffectWindow *w) const;
    bool decorationSupportsBlurBehind(const EffectWindow *w) const;
    bool shouldBlur(const EffectWindow *w, int mask, const WindowPaintData &data) const;
    void updateBlurRegion(EffectWindow *w);
    void updateSoon(EffectWindow *w);
    BorderRadius radiusOf(const EffectWindow *w) const;
    bool wantsCorners(const EffectWindow *w) const;
    bool keptSquare(const EffectWindow *w) const;
    void updateCorners(EffectWindow *w);
    void dropCorners(EffectWindow *w);
    void updateOutline();
    void giveTitleBar(EffectWindow *w);
    void blur(const RenderTarget &renderTarget, const RenderViewport &viewport, EffectWindow *w, int mask, const Region &deviceRegion, WindowPaintData &data);

private:
    struct
    {
        std::unique_ptr<GLShader> shader;
        int mvpMatrixLocation;
        int colorMatrixLocation;
        int offsetLocation;
        int halfpixelLocation;
        int boxLocation;
        int cornerRadiusLocation;
        int opacityLocation;
        int tintLocation;
        int texSizeLocation;
        int refractionLocation;
        int bandLocation;
        int dispersionLocation;
        int highlightLocation;
        int scaleLocation;
    } m_glassPass;

    struct
    {
        std::unique_ptr<GLShader> shader;
        int mvpMatrixLocation;
        int offsetLocation;
        int halfpixelLocation;
    } m_downsamplePass;

    struct
    {
        std::unique_ptr<GLShader> shader;
        int mvpMatrixLocation;
        int offsetLocation;
        int halfpixelLocation;
    } m_upsamplePass;

    bool m_valid = false;
    RenderView *m_currentView = nullptr;

    QMatrix4x4 m_colorMatrix;
    size_t m_iterationCount;
    int m_offset;
    int m_expandSize;

    // Flamingo's Window Effect (kwinrc [Effect-flamingo_glass], written by
    // the shell: logic/litewin.luau)
    int m_mode = 0;          // 0 none, 1 Blur, 2 Liquid Glass
    QColor m_tintColor;
    float m_tint = 0.18;     // Glass Tint, 0 to 0.4
    float m_curve = 1.6;     // Glass Curvature, 0 to 2
    float m_radius = 15;     // the windows' corners (Radius; mainline's $window_radius)
    QSet<QString> m_square;  // the programs left square (SquareWindows: the names their windows go by, lower case)
    // The rounded corners (glass.cpp updateCorners): KWin's own rounding
    // (Window::borderRadius) for a window whose picture is its frame, the
    // corners shader for one that draws its own shadow around it
    std::unique_ptr<GLShader> m_cornerShader;
    QSet<EffectWindow *> m_rounded;     // the ones KWin rounds because we said so
    QSet<EffectWindow *> m_redirected;  // the ones the shader does
    QSet<EffectWindow *> m_wobbling;    // of those, the ones Wobbly Windows bends (Jelly Mode)
    bool m_setting = false;             // (borderRadius is being set by us)
    // Settings › Multitasking › Tiling › Focused Window Border
    float m_outlineWidth = 0;
    QColor m_outlineColor;
    std::unique_ptr<OutlinedBorderItem> m_outline;
    EffectWindow *m_outlined = nullptr;
    // Blur Windows Behind off: only the wallpaper behind the glass (mainline's
    // `lens` picture: tools/lens-wall.py's ~/.cache/flamingo/lens.png), laid
    // on each monitor as the wallpaper is (WallFit: 0 cover, 1 fit, 2 stretch)
    bool m_behind = true;
    int m_wallFit = 0;
    QImage m_wallImage;
    qint64 m_wallStamp = -1;
    std::unique_ptr<GLTexture> m_wallTexture;
    bool fillWithWallpaper(GlassRenderData &renderInfo, const Rect &backgroundRect, const RenderViewport &viewport);

    struct OffsetStruct
    {
        float minOffset;
        float maxOffset;
        int expandSize;
    };
    QList<OffsetStruct> blurOffsets;

    struct BlurValuesStruct
    {
        int iteration;
        float offset;
    };
    QList<BlurValuesStruct> blurStrengthValues;

    QMap<EffectWindow *, QMetaObject::Connection> windowBlurChangedConnections;
    std::unordered_map<EffectWindow *, GlassWindowData> m_windows;
};

inline bool GlassEffect::provides(Effect::Feature feature)
{
    if (feature == Blur) {
        return true;
    }
    return KWin::OffscreenEffect::provides(feature);
}

} // namespace KWin
