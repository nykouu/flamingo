/*
    Flamingo's Window Effect for KWin: Blur and Liquid Glass.

    Forked from KWin 6.8.3's blur effect (src/plugins/blur/blur.cpp), whose
    dual Kawase blur it keeps as it is. What Flamingo changed:
      - with Settings › Appearance › Effect set to Blur or Liquid Glass, every
        see-through program window and dialog is blurred whole (its title bar
        too), as Flamingo Desktop does, not only the ones that ask for it;
        those that ask (the blur protocol, a decoration's blur region) are
        blurred as KWin's blur does, so this effect takes its place (KWin's own
        blur is turned off where this one is on: a window blurred twice)
      - its settings are Flamingo's, from kwinrc [Effect-flamingo_glass]
        (Mode, Strength, Tint, TintColor, Curvature, Radius), which the shell
        writes (logic/litewin.luau) and tells the effect to read again
      - the last pass (shaders/onscreen_glass.frag) cuts the blur to the
        window's rounded corners (its Radius where the program
        gives none; none for the programs Settings › Appearance › Advanced
        Layout Settings › Windows › Square Corners names, SquareWindows), lays the style's tint over it and, for Liquid Glass,
        bends what is behind near the edge, splits its colours a little and
        draws a rim of light: mainline's parts/wm/geometry.plm wm.fx_*
      - no X11 blur property, no noise (Flamingo's blur has none)

    SPDX-FileCopyrightText: 2010 Fredrik Höglund <fredrik@kde.org>
    SPDX-FileCopyrightText: 2011 Philipp Knechtges <philipp-dev@knechtges.com>
    SPDX-FileCopyrightText: 2018 Alex Nemeth <alex.nemeth329@gmail.com>
    Flamingo's changes: SPDX-FileCopyrightText: 2026 Flamingo

    SPDX-License-Identifier: GPL-2.0-or-later
*/

#include "glass.h"

#include "core/rendertarget.h"
#include "core/renderviewport.h"
#include "effect/effecthandler.h"
#include "opengl/glplatform.h"
#include "scene/backgroundeffectitem.h"
#include "scene/surfaceitem.h"
#include "scene/windowitem.h"
#include "wayland/backgroundeffect_v1.h"
#include "wayland/surface.h"
#include "wayland_server.h"
#include "window.h"

#include <QFileInfo>
#include <QMatrix4x4>
#include <QStandardPaths>
#include <QPointer>
#include <QTimer>
#include <QWindow>
#include <cmath>

#include <KConfigGroup>
#include <KSharedConfig>

#include <KDecoration3/Decoration>

Q_LOGGING_CATEGORY(FLAMINGO_GLASS, "flamingo_glass", QtWarningMsg)

static void ensureResources()
{
    Q_INIT_RESOURCE(glass);
}

namespace KWin
{

static QMatrix4x4 colorTransformMatrix(qreal saturation)
{
    QMatrix4x4 saturationMatrix;
    if (!qFuzzyCompare(saturation, 1.0)) {
        const qreal rval = (1.0 - saturation) * 0.2126;
        const qreal gval = (1.0 - saturation) * 0.7152;
        const qreal bval = (1.0 - saturation) * 0.0722;
        saturationMatrix = QMatrix4x4(rval + saturation, rval, rval, 0.0,
                                      gval, gval + saturation, gval, 0.0,
                                      bval, bval, bval + saturation, 0.0,
                                      0.0, 0.0, 0.0, 1.0);
    }
    return saturationMatrix;
}

GlassEffect::GlassEffect()
{
    ensureResources();

    m_glassPass.shader = ShaderManager::instance()->generateShaderFromFile(ShaderTrait::MapTexture,
                                                                           QStringLiteral(":/effects/flamingo_glass/shaders/onscreen_rounded.vert"),
                                                                           QStringLiteral(":/effects/flamingo_glass/shaders/onscreen_glass.frag"));
    if (!m_glassPass.shader) {
        qCWarning(FLAMINGO_GLASS) << "Failed to load the glass shader";
        return;
    }
    {
        GLShader *s = m_glassPass.shader.get();
        m_glassPass.mvpMatrixLocation = s->uniformLocation("modelViewProjectionMatrix");
        m_glassPass.colorMatrixLocation = s->uniformLocation("colorMatrix");
        m_glassPass.offsetLocation = s->uniformLocation("offset");
        m_glassPass.halfpixelLocation = s->uniformLocation("halfpixel");
        m_glassPass.boxLocation = s->uniformLocation("box");
        m_glassPass.cornerRadiusLocation = s->uniformLocation("cornerRadius");
        m_glassPass.opacityLocation = s->uniformLocation("opacity");
        m_glassPass.tintLocation = s->uniformLocation("tint");
        m_glassPass.texSizeLocation = s->uniformLocation("texSize");
        m_glassPass.refractionLocation = s->uniformLocation("refraction");
        m_glassPass.bandLocation = s->uniformLocation("band");
        m_glassPass.dispersionLocation = s->uniformLocation("dispersion");
        m_glassPass.highlightLocation = s->uniformLocation("highlight");
        m_glassPass.scaleLocation = s->uniformLocation("scale");
    }

    m_downsamplePass.shader = ShaderManager::instance()->generateShaderFromFile(ShaderTrait::MapTexture,
                                                                                QStringLiteral(":/effects/flamingo_glass/shaders/vertex.vert"),
                                                                                QStringLiteral(":/effects/flamingo_glass/shaders/downsample.frag"));
    if (!m_downsamplePass.shader) {
        qCWarning(FLAMINGO_GLASS) << "Failed to load the downsampling shader";
        return;
    }
    m_downsamplePass.mvpMatrixLocation = m_downsamplePass.shader->uniformLocation("modelViewProjectionMatrix");
    m_downsamplePass.offsetLocation = m_downsamplePass.shader->uniformLocation("offset");
    m_downsamplePass.halfpixelLocation = m_downsamplePass.shader->uniformLocation("halfpixel");

    m_upsamplePass.shader = ShaderManager::instance()->generateShaderFromFile(ShaderTrait::MapTexture,
                                                                              QStringLiteral(":/effects/flamingo_glass/shaders/vertex.vert"),
                                                                              QStringLiteral(":/effects/flamingo_glass/shaders/upsample.frag"));
    if (!m_upsamplePass.shader) {
        qCWarning(FLAMINGO_GLASS) << "Failed to load the upsampling shader";
        return;
    }
    m_upsamplePass.mvpMatrixLocation = m_upsamplePass.shader->uniformLocation("modelViewProjectionMatrix");
    m_upsamplePass.offsetLocation = m_upsamplePass.shader->uniformLocation("offset");
    m_upsamplePass.halfpixelLocation = m_upsamplePass.shader->uniformLocation("halfpixel");

    // the corners of the windows that draw their own shadow (KWin's base.vert)
    m_cornerShader = ShaderManager::instance()->generateShaderFromFile(
        ShaderTrait::MapTexture | ShaderTrait::RoundedCorners | ShaderTrait::Modulate | ShaderTrait::AdjustSaturation | ShaderTrait::TransformColorspace,
        QString(), QStringLiteral(":/effects/flamingo_glass/shaders/corners.frag"));
    if (!m_cornerShader) {
        qCWarning(FLAMINGO_GLASS) << "Failed to load the corners' shader: windows with their own shadow keep their corners";
    }

    initBlurStrengthValues();
    reconfigure(ReconfigureAll);

    waylandServer()->backgroundEffectManager()->addBlurCapability();

    connect(effects, &EffectsHandler::windowAdded, this, &GlassEffect::slotWindowAdded);
    connect(effects, &EffectsHandler::windowDeleted, this, &GlassEffect::slotWindowDeleted);
    connect(effects, &EffectsHandler::viewRemoved, this, &GlassEffect::slotViewRemoved);
    connect(effects, &EffectsHandler::windowActivated, this, &GlassEffect::updateOutline);

    const auto stackingOrder = effects->stackingOrder();
    for (EffectWindow *window : stackingOrder) {
        slotWindowAdded(window);
    }

    m_valid = true;
}

GlassEffect::~GlassEffect()
{
    m_outline.reset();
    const auto stackingOrder = effects->stackingOrder();
    for (EffectWindow *window : stackingOrder) {
        dropCorners(window);
    }
    waylandServer()->backgroundEffectManager()->removeBlurCapability();
}

void GlassEffect::initBlurStrengthValues()
{
    // (KWin's: 15 steps of strength, each a number of halvings and an
    // offset between the ones that leave no artifacts)
    int numOfBlurSteps = 15;
    int remainingSteps = numOfBlurSteps;

    blurOffsets.append({1.0, 2.0, 10});
    blurOffsets.append({2.0, 3.0, 20});
    blurOffsets.append({2.0, 5.0, 50});
    blurOffsets.append({3.0, 8.0, 150});

    float offsetSum = 0;
    for (int i = 0; i < blurOffsets.size(); i++) {
        offsetSum += blurOffsets[i].maxOffset - blurOffsets[i].minOffset;
    }
    for (int i = 0; i < blurOffsets.size(); i++) {
        int iterationNumber = std::ceil((blurOffsets[i].maxOffset - blurOffsets[i].minOffset) / offsetSum * numOfBlurSteps);
        remainingSteps -= iterationNumber;
        if (remainingSteps < 0) {
            iterationNumber += remainingSteps;
        }
        float offsetDifference = blurOffsets[i].maxOffset - blurOffsets[i].minOffset;
        for (int j = 1; j <= iterationNumber; j++) {
            blurStrengthValues.append({i + 1, blurOffsets[i].minOffset + (offsetDifference / iterationNumber) * j});
        }
    }
}

void GlassEffect::reconfigure(ReconfigureFlags flags)
{
    Q_UNUSED(flags)
    // (read from the file again: the shell writes kwinrc from outside, and
    // KWin's own copy is read again only by its full reconfigure, which comes
    // later than the shell's call to this one; without it a change in
    // Settings' Effect dialog showed only at the next login)
    effects->config()->reparseConfiguration();
    const KConfigGroup group(effects->config(), QStringLiteral("Effect-flamingo_glass"));
    // Blur Strength (1 to 15, KWin's steps; the shell maps Flamingo's to them)
    int strength = std::clamp(group.readEntry("Strength", 6), 1, int(blurStrengthValues.size()));
    m_mode = std::clamp(group.readEntry("Mode", 0), 0, 2);
    // (Liquid Glass is less frosted: mainline's wm.fx_frost, 45 %)
    if (m_mode == 2) {
        strength = std::max(1, int(std::lround(strength * 0.45)));
    }
    m_iterationCount = blurStrengthValues[strength - 1].iteration;
    m_offset = blurStrengthValues[strength - 1].offset;
    m_expandSize = blurOffsets[m_iterationCount - 1].expandSize;
    m_tint = std::clamp(group.readEntry("Tint", 0.18), 0.0, 1.0);
    m_tintColor = QColor(group.readEntry("TintColor", QStringLiteral("#222226")));
    if (!m_tintColor.isValid()) {
        m_tintColor = QColor(0x22, 0x22, 0x26);
    }
    m_curve = std::clamp(group.readEntry("Curvature", 1.6), 0.0, 2.0);
    m_radius = std::clamp(group.readEntry("Radius", 15.0), 0.0, 64.0);
    // (Settings › … › Windows › Square Corners: logic/litewin.luau, "-" for none)
    m_square.clear();
    for (const QString &k : group.readEntry("SquareWindows", QString()).split(QLatin1Char(','), Qt::SkipEmptyParts)) {
        const QString name = k.trimmed().toLower();
        if (!name.isEmpty() && name != QLatin1String("-")) {
            m_square.insert(name);
        }
    }
    m_outlineWidth = std::clamp(group.readEntry("OutlineWidth", 0.0), 0.0, 16.0);
    m_outlineColor = QColor(group.readEntry("OutlineColor", QStringLiteral("#3584e4")));
    m_behind = group.readEntry("Behind", true);
    m_wallFit = std::clamp(group.readEntry("WallFit", 0), 0, 2);
    // (the wallpaper's picture, read again when it changed)
    if (!m_behind) {
        const QString path = QStandardPaths::writableLocation(QStandardPaths::GenericCacheLocation) + QStringLiteral("/flamingo/lens.png");
        const QFileInfo info(path);
        const qint64 stamp = info.exists() ? info.lastModified().toMSecsSinceEpoch() ^ info.size() : -1;
        if (stamp != m_wallStamp) {
            m_wallStamp = stamp;
            m_wallImage = stamp == -1 ? QImage() : QImage(path).convertToFormat(QImage::Format_RGBA8888_Premultiplied);
            effects->makeOpenGLContextCurrent();
            m_wallTexture.reset();
        }
    }
    // (a little more colour behind the glass, as KWin's blur keeps)
    m_colorMatrix = colorTransformMatrix(group.readEntry("Saturation", 140) / 100.0);

    // which windows are forced may have changed
    const auto stackingOrder = effects->stackingOrder();
    for (EffectWindow *window : stackingOrder) {
        updateBlurRegion(window);
        updateCorners(window);
    }
    updateOutline();
    for (auto &[window, data] : m_windows) {
        if (data.blurItem) {
            data.blurItem->setPixelsToExpandRepaintsBelowOpaqueRegions(m_expandSize);
        }
    }
    effects->addRepaintFull();
}

// Flamingo's Window Effect: a program's window or dialog that can be seen
// through (its own background made see-through: tools/gtk-extras.py), not
// fullscreen (a game gets nothing behind it, as mainline's Immersive
// Workspace), not the desktop, a dock or the shell's own surfaces
bool GlassEffect::wantsForce(const EffectWindow *w) const
{
    if (w->isDeleted()) {
        return false;
    }
    // (no program is told apart by its name: a browser made see-through by
    // its own flag, Settings' Transparent Browsers, is any such window)
    if (m_mode == 0) {
        return false;
    }
    if (!(w->isNormalWindow() || w->isDialog()) || w->isFullScreen() || w->isDesktop()) {
        return false;
    }
    // (a program's own window only, as kwin/scripts/flamingo-wm's ours():
    // the shell's layer surfaces count as normal windows to KWin, full
    // screen and see-through, but keep out of the taskbar and the switcher)
    if (w->isSkipSwitcher() || w->isPopupWindow()) {
        return false;
    }
    if (const Window *win = w->window(); win && win->skipTaskbar()) {
        return false;
    }
    if (w->decorationHasAlpha()) {
        return true;
    }
    // (an alpha channel, and some of it not declared opaque)
    const SurfaceItem *si = w->windowItem() ? w->windowItem()->surfaceItem() : nullptr;
    if (!si || !si->hasAlphaChannel()) {
        return false;
    }
    return !(RegionF(si->rect()) - si->opaque()).isEmpty();
}

void GlassEffect::updateBlurRegion(EffectWindow *w)
{
    std::optional<RegionF> content;
    std::optional<RegionF> frame;

    if (SurfaceInterface *surface = w->surface()) {
        if (!surface->blurRegion().isEmpty()) {
            content = surface->blurRegion();
        }
    }
    if (auto internal = w->internalWindow()) {
        const auto property = internal->property("kwin_blur");
        if (property.isValid()) {
            content = property.value<RegionF>();
        }
    }
    if (w->decorationHasAlpha() && decorationSupportsBlurBehind(w)) {
        frame = decorationBlurRegion(w);
    }

    const bool forced = wantsForce(w);
    if (forced) {
        // the whole window: its contents and its title bar
        content = RegionF();
        if (w->decoration()) {
            frame = RegionF(w->decoration()->rect()) - w->contentsRect();
        }
    }

    if (content.has_value() || frame.has_value()) {
        GlassWindowData &data = m_windows[w];
        data.content = content;
        data.frame = frame;
        data.forced = forced;
        if (!data.blurItem) {
            data.blurItem = std::make_unique<BackgroundEffectItem>(w->windowItem());
        }
        data.blurItem->setPixelsToExpandRepaintsBelowOpaqueRegions(m_expandSize);
        data.blurItem->setEffectBoundingRect(blurRegion(w).boundingRect());
    } else {
        if (auto it = m_windows.find(w); it != m_windows.end()) {
            effects->makeOpenGLContextCurrent();
            m_windows.erase(it);
        }
    }
}

// (outside painting: the scene's items are not changed while it paints)
void GlassEffect::updateSoon(EffectWindow *w)
{
    QPointer<EffectWindow> guard(w);
    QTimer::singleShot(0, this, [this, guard]() {
        if (guard) {
            updateBlurRegion(guard);
        }
    });
}

void GlassEffect::slotWindowAdded(EffectWindow *w)
{
    if (SurfaceInterface *surf = w->surface()) {
        windowBlurChangedConnections[w] = connect(surf, &SurfaceInterface::blurChanged, this, [this, w]() {
            if (w) {
                updateBlurRegion(w);
            }
        });
    }
    if (auto internal = w->internalWindow()) {
        internal->installEventFilter(this);
    }

    setupDecorationConnections(w);
    connect(w, &EffectWindow::windowDecorationChanged, this, [this, w]() {
        setupDecorationConnections(w);
        updateBlurRegion(w);
        updateCorners(w);
    });
    // (a forced window's box follows its size; fullscreen takes it out)
    connect(w, &EffectWindow::windowFrameGeometryChanged, this, [this, w]() {
        if (auto it = m_windows.find(w); it != m_windows.end() && it->second.forced) {
            updateBlurRegion(w);
        }
        updateCorners(w);
        if (w == m_outlined) {
            updateOutline();
        }
    });
    connect(w, &EffectWindow::windowFullScreenChanged, this, [this, w]() {
        updateBlurRegion(w);
        updateCorners(w);
        updateOutline();
    });
    giveTitleBar(w);
    if (Window *win = w->window()) {
        // (this effect's, so they end with it: the window lives on when the
        // effect is unloaded; and its EffectWindow can go before it)
        QPointer<EffectWindow> guard(w);
        // (a program's shadow comes and goes: Firefox has none maximized)
        connect(win, &Window::bufferGeometryChanged, this, [this, guard]() {
            if (guard) {
                updateCorners(guard);
            }
        });
        const auto state = [this, guard]() {
            if (guard) {
                updateCorners(guard);
                updateOutline();
            }
        };
        connect(win, &Window::maximizedChanged, this, state);
        connect(w, &EffectWindow::windowStartUserMovedResized, this, [this](EffectWindow *moved) {
            if (m_redirected.contains(moved) && effects->isEffectLoaded(QStringLiteral("wobblywindows"))) {
                m_wobbling.insert(moved);
            }
        });
        connect(win, &Window::quickTileModeChanged, this, state);
        // (KWin sets it again with the title bar's)
        connect(win, &Window::borderRadiusChanged, this, [this, guard]() {
            if (guard && !m_setting) {
                m_rounded.remove(guard);
                updateCorners(guard);
            }
        });
    }

    updateBlurRegion(w);
    updateCorners(w);
}

// DaVinci Resolve asks for no title bar (the Motif hint) and draws none of
// its own, so there was nothing to move, minimize or close it by: its main
// windows get KWin's (the owner's exception to following the hint,
// 2026-12-16; logic/wm.luau does it on Flamingo Desktop). KWin's scripts
// cannot: to them "no border" off means what the program asks. The user's own
// "No Titlebar" and the tiling layout's stay (DecorationPolicy::None).
void GlassEffect::giveTitleBar(EffectWindow *w)
{
    const Window *win = w->window();
    if (!win || !w->isNormalWindow() || win->isTransient()
        || (win->resourceClass().compare(QLatin1String("resolve"), Qt::CaseInsensitive) != 0
            && win->resourceName().compare(QLatin1String("resolve"), Qt::CaseInsensitive) != 0)) {
        return;
    }
    const auto give = [guard = QPointer<EffectWindow>(w)]() {
        if (guard && guard->window() && !guard->isDeleted() && guard->window()->decorationPolicy() == DecorationPolicy::ClientPreference) {
            guard->window()->setDecorationPolicy(DecorationPolicy::Server);
        }
    };
    connect(win, &Window::decorationPolicyChanged, this, give, Qt::QueuedConnection);
    QTimer::singleShot(0, this, give);
}

// ---- The rounded corners: every program's window and dialog, all four
// corners, as Flamingo Desktop's (libadwaita's: square when maximized, tiled
// to an edge or fullscreen). The shell's own windows round themselves.
// a program chosen to keep square corners, by any name its window goes by:
// its app id (the .desktop file KWin matched), its resource class or name
bool GlassEffect::keptSquare(const EffectWindow *w) const
{
    const Window *win = w->window();
    if (m_square.isEmpty() || !win) {
        return false;
    }
    for (const QString &n : {win->desktopFileName(), win->resourceClass(), win->resourceName()}) {
        if (!n.isEmpty() && m_square.contains(n.toLower())) {
            return true;
        }
    }
    return false;
}

bool GlassEffect::wantsCorners(const EffectWindow *w) const
{
    if (m_radius <= 0 || !w->window() || w->isDeleted() || w->isFullScreen() || w->isPopupWindow() || w->isDesktop() || w->isDock()) {
        return false;
    }
    if (keptSquare(w)) {
        return false;
    }
    if (!(w->isNormalWindow() || w->isDialog() || w->isUtility())) {
        return false;
    }
    const Window *win = w->window();
    // (a layer surface counts as a normal window to KWin)
    if (w->windowClass().contains(QLatin1String("pleamar")) || (w->isNormalWindow() && win->skipTaskbar() && w->isSkipSwitcher())) {
        return false;
    }
    return win->maximizeMode() != MaximizeFull && win->quickTileMode() == QuickTileMode(QuickTileFlag::None);
}

void GlassEffect::dropCorners(EffectWindow *w)
{
    if (m_rounded.remove(w) && w->window()) {
        m_setting = true;
        w->window()->setBorderRadius(BorderRadius());
        m_setting = false;
    }
    if (m_redirected.remove(w)) {
        unredirect(w);
        w->addRepaintFull();
    }
}

void GlassEffect::updateCorners(EffectWindow *w)
{
    Window *win = w->window();
    if (!win || w->isDeleted()) {
        return;     // (one being closed keeps what it had)
    }
    if (!wantsCorners(w)) {
        dropCorners(w);
        return;
    }
    // (a title bar that rounds its window itself: its own radius)
    if (!m_rounded.contains(w) && !win->borderRadius().isNull()) {
        return;
    }
    const bool shadow = !w->decoration() && win->bufferGeometry() != win->frameGeometry()
        && win->bufferGeometry().contains(win->frameGeometry());
    if (shadow) {
        if (m_rounded.contains(w)) {
            dropCorners(w);
        }
        if (m_cornerShader && !m_redirected.contains(w)) {
            m_redirected.insert(w);
            redirect(w);
            setShader(w, m_cornerShader.get());
            w->addRepaintFull();
        }
        return;
    }
    if (m_redirected.contains(w)) {
        dropCorners(w);
    }
    m_rounded.insert(w);
    m_setting = true;
    win->setBorderRadius(BorderRadius(m_radius));
    m_setting = false;
}

// the focused window's border while Tiling is on: inside its edge, as
// mainline draws it (parts/wm/windows.plm)
void GlassEffect::updateOutline()
{
    EffectWindow *w = m_outlineWidth > 0 && m_outlineColor.isValid() ? effects->activeWindow() : nullptr;
    if (w && !wantsCorners(w)) {
        w = nullptr;
    }
    if (w != m_outlined) {
        m_outline.reset();
        m_outlined = w;
    }
    if (!w) {
        return;
    }
    const qreal t = m_outlineWidth;
    const RectF inner(t, t, w->frameGeometry().width() - 2 * t, w->frameGeometry().height() - 2 * t);
    const BorderOutline line(t, m_outlineColor, BorderRadius(std::max(0.0, double(m_radius - t))));
    if (inner.width() <= 0 || inner.height() <= 0) {
        m_outline.reset();
        return;
    }
    if (!m_outline) {
        m_outline = std::make_unique<OutlinedBorderItem>(inner, line, w->windowItem());
        m_outline->setZ(1);
    } else {
        m_outline->setInnerRect(inner);
        m_outline->setOutline(line);
    }
}

void GlassEffect::slotWindowDeleted(EffectWindow *w)
{
    if (w == m_outlined) {
        m_outline.reset();
        m_outlined = nullptr;
    }
    m_rounded.remove(w);
    m_redirected.remove(w);     // (OffscreenEffect lets go of it itself)
    m_wobbling.remove(w);
    if (auto it = m_windows.find(w); it != m_windows.end()) {
        effects->makeOpenGLContextCurrent();
        m_windows.erase(it);
    }
    if (auto it = windowBlurChangedConnections.find(w); it != windowBlurChangedConnections.end()) {
        disconnect(*it);
        windowBlurChangedConnections.erase(it);
    }
}

void GlassEffect::slotViewRemoved(KWin::RenderView *view)
{
    for (auto &[window, data] : m_windows) {
        if (auto it = data.render.find(view); it != data.render.end()) {
            effects->makeOpenGLContextCurrent();
            data.render.erase(it);
        }
    }
}

void GlassEffect::setupDecorationConnections(EffectWindow *w)
{
    if (!w->decoration()) {
        return;
    }
    connect(w->decoration(), &KDecoration3::Decoration::blurRegionChanged, this, [this, w]() {
        updateBlurRegion(w);
    });
}

bool GlassEffect::eventFilter(QObject *watched, QEvent *event)
{
    auto internal = qobject_cast<QWindow *>(watched);
    if (internal && event->type() == QEvent::DynamicPropertyChange) {
        QDynamicPropertyChangeEvent *pe = static_cast<QDynamicPropertyChangeEvent *>(event);
        if (pe->propertyName() == "kwin_blur") {
            if (auto w = effects->findWindow(internal)) {
                updateBlurRegion(w);
            }
        }
    }
    return false;
}

bool GlassEffect::enabledByDefault()
{
    return false;
}

bool GlassEffect::supported()
{
    return effects->isOpenGLCompositing();
}

bool GlassEffect::decorationSupportsBlurBehind(const EffectWindow *w) const
{
    return w->decoration() && !w->decoration()->blurRegion().isNull();
}

RegionF GlassEffect::decorationBlurRegion(const EffectWindow *w) const
{
    if (!decorationSupportsBlurBehind(w)) {
        return RegionF();
    }
    RegionF decorationRegion = RegionF(w->decoration()->rect()) - w->contentsRect();
    return decorationRegion.intersected(RegionF(w->decoration()->blurRegion()));
}

RegionF GlassEffect::blurRegion(EffectWindow *w) const
{
    RegionF region;
    if (auto it = m_windows.find(w); it != m_windows.end()) {
        const std::optional<RegionF> &content = it->second.content;
        const std::optional<RegionF> &frame = it->second.frame;
        if (content.has_value()) {
            if (content->isEmpty()) {
                region = w->contentsRect();
            } else if (w->decoration()) {
                region = content->translated(w->contentsRect().topLeft()) & w->contentsRect();
            } else {
                region = *content & w->contentsRect();
            }
            if (frame.has_value()) {
                region += frame.value();
            }
        } else if (frame.has_value()) {
            region = frame.value();
        }
    }
    return region;
}

// the corners: KWin's for this window (borderRadius: ours, updateCorners, or
// its title bar's), else ours for a window Flamingo blurs, square when
// maximized or tiled to an edge
BorderRadius GlassEffect::radiusOf(const EffectWindow *w) const
{
    const BorderRadius own = w->window()->borderRadius();
    if (!own.isNull()) {
        return own;
    }
    auto it = m_windows.find(const_cast<EffectWindow *>(w));
    if (it == m_windows.end() || !it->second.forced || m_radius <= 0 || keptSquare(w)) {
        return own;
    }
    const Window *win = w->window();
    if (win->maximizeMode() == MaximizeFull || win->quickTileMode() != QuickTileMode(QuickTileFlag::None)) {
        return own;
    }
    return BorderRadius(m_radius);
}

void GlassEffect::prePaintScreen(ScreenPrePaintData &data)
{
    m_currentView = data.view;
    effects->prePaintScreen(data);
}

bool GlassEffect::shouldBlur(const EffectWindow *w, int mask, const WindowPaintData &data) const
{
    if (effects->activeFullScreenEffect() && !w->data(WindowForceBlurRole).toBool()) {
        return false;
    }
    if (w->isDesktop()) {
        return false;
    }
    bool scaled = !qFuzzyCompare(data.xScale(), 1.0) && !qFuzzyCompare(data.yScale(), 1.0);
    bool translated = data.xTranslation() || data.yTranslation();
    if ((scaled || (translated || (mask & PAINT_WINDOW_TRANSFORMED))) && !w->data(WindowForceBlurRole).toBool()) {
        return false;
    }
    return true;
}

bool GlassEffect::drawWindow(const RenderTarget &renderTarget, const RenderViewport &viewport, EffectWindow *w, int mask, const Region &deviceRegion, WindowPaintData &data)
{
    // (a window that became see-through, or stopped being: looked at again)
    const bool want = wantsForce(w);
    auto it = m_windows.find(w);
    if (want != (it != m_windows.end() && it->second.forced)) {
        updateSoon(w);
    }
    blur(renderTarget, viewport, w, mask, deviceRegion, data);
    // Jelly Mode (KWin's Wobbly Windows, Settings › Appearance › More): it
    // bends the window further down the chain, into the picture kept here for
    // the corners, which is only drawn again when the program draws: the
    // window stayed stiff. Left to it, from its first bent frame to its last
    // (the program's own corners meanwhile).
    if (m_wobbling.contains(w)) {
        if (mask & PAINT_WINDOW_TRANSFORMED) {
            return effects->drawWindow(renderTarget, viewport, w, mask, deviceRegion, data);
        }
        if (!w->isUserMove() && !w->isUserResize()) {
            m_wobbling.remove(w);
        }
    }
    if (m_redirected.contains(w)) {
        // the frame, in device pixels from its own corner (as
        // OffscreenEffect's vertices are)
        const qreal scale = viewport.scale();
        const float hw = std::round(w->width() * scale) / 2, hh = std::round(w->height() * scale) / 2;
        const float r = m_radius * scale;
        ShaderBinder binder(m_cornerShader.get());
        m_cornerShader->setUniform(GLShader::Vec4Uniform::Box, QVector4D(hw, hh, hw, hh));
        m_cornerShader->setUniform(GLShader::Vec4Uniform::CornerRadius, QVector4D(r, r, r, r));
    }
    return OffscreenEffect::drawWindow(renderTarget, viewport, w, mask, deviceRegion, data);
}

void GlassEffect::blur(const RenderTarget &renderTarget, const RenderViewport &viewport, EffectWindow *w, int mask, const Region &deviceRegion, WindowPaintData &data)
{
    auto it = m_windows.find(w);
    if (it == m_windows.end()) {
        return;
    }

    GlassWindowData &blurInfo = it->second;
    GlassRenderData &renderInfo = blurInfo.render[m_currentView];
    if (!shouldBlur(w, mask, data)) {
        return;
    }

    RegionF blurShape = blurRegion(w);
    if (data.xScale() != 1 || data.yScale() != 1) {
        blurShape.scale(data.xScale(), data.yScale());
    }
    if (data.xTranslation() || data.yTranslation()) {
        blurShape.translate(data.xTranslation(), data.yTranslation());
    }
    blurShape.translate(w->pos());

    const Rect backgroundRect = blurShape.boundingRect().rounded();
    if (backgroundRect.isEmpty()) {
        return;
    }
    const Rect scaledBackgroundRect = backgroundRect.scaled(viewport.scale()).rounded();
    const Rect deviceBackgroundRect = viewport.mapToDeviceCoordinates(backgroundRect).rounded();
    const auto opacity = w->opacity() * data.opacity();

    QList<RectF> effectiveShape;
    effectiveShape.reserve(blurShape.rects().size());
    if (deviceRegion != Region::infinite()) {
        for (const Rect &clipRect : deviceRegion.rects()) {
            const RectF deviceClipRect = clipRect.translated(-deviceBackgroundRect.topLeft());
            for (const RectF &shapeRect : blurShape.rects()) {
                const RectF deviceShapeRect = shapeRect.translated(-backgroundRect.topLeft()).scaled(viewport.scale()).rounded();
                if (const RectF intersected = deviceClipRect.intersected(deviceShapeRect); !intersected.isEmpty()) {
                    effectiveShape.append(intersected);
                }
            }
        }
    } else {
        for (const RectF &rect : blurShape.rects()) {
            effectiveShape.append(rect.translated(-backgroundRect.topLeft()).scaled(viewport.scale()).rounded());
        }
    }
    if (effectiveShape.isEmpty()) {
        return;
    }

    GLenum textureFormat = GL_RGBA8;
    if (renderTarget.texture()) {
        textureFormat = renderTarget.texture()->internalFormat();
    }

    if (renderInfo.framebuffers.size() != (m_iterationCount + 1) || renderInfo.textures[0]->size() != backgroundRect.size() || renderInfo.textures[0]->internalFormat() != textureFormat) {
        renderInfo.framebuffers.clear();
        renderInfo.textures.clear();

        glClearColor(0, 0, 0, 0);
        for (size_t i = 0; i <= m_iterationCount; ++i) {
            auto texture = GLTexture::allocate(textureFormat, backgroundRect.size() / (1 << i));
            if (!texture) {
                qCWarning(FLAMINGO_GLASS) << "Failed to allocate an offscreen texture";
                return;
            }
            texture->setFilter(GL_LINEAR);
            texture->setWrapMode(GL_CLAMP_TO_EDGE);

            auto framebuffer = std::make_unique<GLFramebuffer>(texture.get());
            if (!framebuffer->valid()) {
                qCWarning(FLAMINGO_GLASS) << "Failed to create an offscreen framebuffer";
                return;
            }
            EglContext::currentContext()->pushFramebuffer(framebuffer.get());
            glClear(GL_COLOR_BUFFER_BIT);
            EglContext::currentContext()->popFramebuffer();
            renderInfo.textures.push_back(std::move(texture));
            renderInfo.framebuffers.push_back(std::move(framebuffer));
        }
    }

    // what is behind: the screen as painted so far, or (Blur Windows Behind
    // off, Flamingo's own glass) the wallpaper alone
    if (m_behind || !blurInfo.forced || !fillWithWallpaper(renderInfo, backgroundRect, viewport)) {
        const Region dirtyRegion = viewport.mapFromDeviceCoordinatesContained(deviceRegion) & backgroundRect;
        for (const Rect &dirtyRect : dirtyRegion.rects()) {
            renderInfo.framebuffers[0]->blitFromRenderTarget(renderTarget, viewport, dirtyRect, dirtyRect.translated(-backgroundRect.topLeft()));
        }
    }

    GLVertexBuffer *vbo = GLVertexBuffer::streamingBuffer();
    vbo->reset();
    vbo->setAttribLayout(std::span(GLVertexBuffer::GLVertex2DLayout), sizeof(GLVertex2D));

    const int vertexCount = effectiveShape.size() * 6;
    if (auto result = vbo->map<GLVertex2D>(6 + vertexCount)) {
        auto map = *result;
        size_t vboIndex = 0;
        auto quad = [&](float x0, float y0, float x1, float y1, float w, float h) {
            const float u0 = x0 / w;
            const float v0 = 1.0f - y0 / h;
            const float u1 = x1 / w;
            const float v1 = 1.0f - y1 / h;
            map[vboIndex++] = GLVertex2D{.position = QVector2D(x0, y0), .texcoord = QVector2D(u0, v0)};
            map[vboIndex++] = GLVertex2D{.position = QVector2D(x1, y1), .texcoord = QVector2D(u1, v1)};
            map[vboIndex++] = GLVertex2D{.position = QVector2D(x0, y1), .texcoord = QVector2D(u0, v1)};
            map[vboIndex++] = GLVertex2D{.position = QVector2D(x0, y0), .texcoord = QVector2D(u0, v0)};
            map[vboIndex++] = GLVertex2D{.position = QVector2D(x1, y0), .texcoord = QVector2D(u1, v0)};
            map[vboIndex++] = GLVertex2D{.position = QVector2D(x1, y1), .texcoord = QVector2D(u1, v1)};
        };
        // offscreen, in logical pixels; then on screen, in device pixels
        quad(0, 0, backgroundRect.width(), backgroundRect.height(), backgroundRect.width(), backgroundRect.height());
        for (const RectF &rect : effectiveShape) {
            quad(rect.left(), rect.top(), rect.right(), rect.bottom(), scaledBackgroundRect.width(), scaledBackgroundRect.height());
        }
        vbo->unmap();
    } else {
        qCWarning(FLAMINGO_GLASS) << "Failed to map vertex buffer";
        return;
    }

    vbo->bindArrays();

    // the dual Kawase blur: down, halving each time
    {
        ShaderManager::instance()->pushShader(m_downsamplePass.shader.get());
        QMatrix4x4 projectionMatrix;
        projectionMatrix.ortho(QRectF(0.0, 0.0, backgroundRect.width(), backgroundRect.height()));
        m_downsamplePass.shader->setUniform(m_downsamplePass.mvpMatrixLocation, projectionMatrix);
        m_downsamplePass.shader->setUniform(m_downsamplePass.offsetLocation, float(m_offset));
        for (size_t i = 1; i < renderInfo.framebuffers.size(); ++i) {
            const auto &read = renderInfo.framebuffers[i - 1];
            const auto &draw = renderInfo.framebuffers[i];
            const QVector2D halfpixel(0.5 / read->colorAttachment()->width(), 0.5 / read->colorAttachment()->height());
            m_downsamplePass.shader->setUniform(m_downsamplePass.halfpixelLocation, halfpixel);
            read->colorAttachment()->bind();
            GLFramebuffer::pushFramebuffer(draw.get());
            vbo->draw(GL_TRIANGLES, 0, 6);
        }
        ShaderManager::instance()->popShader();
    }

    // and up, doubling, to the second level (the last step is on screen)
    {
        ShaderManager::instance()->pushShader(m_upsamplePass.shader.get());
        QMatrix4x4 projectionMatrix;
        projectionMatrix.ortho(QRectF(0.0, 0.0, backgroundRect.width(), backgroundRect.height()));
        m_upsamplePass.shader->setUniform(m_upsamplePass.mvpMatrixLocation, projectionMatrix);
        m_upsamplePass.shader->setUniform(m_upsamplePass.offsetLocation, float(m_offset));
        for (size_t i = renderInfo.framebuffers.size() - 1; i > 1; --i) {
            GLFramebuffer::popFramebuffer();
            const auto &read = renderInfo.framebuffers[i];
            const QVector2D halfpixel(0.5 / read->colorAttachment()->width(), 0.5 / read->colorAttachment()->height());
            m_upsamplePass.shader->setUniform(m_upsamplePass.halfpixelLocation, halfpixel);
            read->colorAttachment()->bind();
            vbo->draw(GL_TRIANGLES, 0, 6);
        }
        ShaderManager::instance()->popShader();
    }

    // on screen: Flamingo's glass
    const float modulation = opacity * opacity;
    {
        ShaderManager::instance()->pushShader(m_glassPass.shader.get());

        QMatrix4x4 projectionMatrix = viewport.projectionMatrix();
        projectionMatrix.translate(scaledBackgroundRect.x(), scaledBackgroundRect.y());

        GLFramebuffer::popFramebuffer();
        const auto &read = renderInfo.framebuffers[1];
        const QVector2D halfpixel(0.5 / read->colorAttachment()->width(), 0.5 / read->colorAttachment()->height());

        const RectF transformedRect = RectF{
            w->frameGeometry().x() + data.xTranslation(),
            w->frameGeometry().y() + data.yTranslation(),
            w->frameGeometry().width() * data.xScale(),
            w->frameGeometry().height() * data.yScale(),
        };
        const RectF nativeBox = transformedRect.scaled(viewport.scale()).rounded().translated(-scaledBackgroundRect.topLeft());
        const BorderRadius nativeCornerRadius = radiusOf(w).scaled(viewport.scale()).rounded();

        // Blur: a flat frosted glass, the tint and a faint rim; Liquid
        // Glass: less tint, the edge bent and a bright rim (geometry.plm
        // wm.fx_tint, wm.fx_refr, wm.fx_disp, wm.fx_hi). Only the windows
        // Flamingo blurs get its look; a program's own blur stays plain.
        const bool ours = blurInfo.forced;
        const bool glass = ours && m_mode == 2;
        const float scale = viewport.scale();
        const float tintAmount = ours ? (glass ? m_tint * 0.66f : m_tint) : 0.0f;
        const float band = std::min<float>(36.0f * scale, std::min(nativeBox.width(), nativeBox.height()) * 0.5f);

        GLShader *s = m_glassPass.shader.get();
        s->setUniform(m_glassPass.mvpMatrixLocation, projectionMatrix);
        s->setUniform(m_glassPass.colorMatrixLocation, m_colorMatrix);
        s->setUniform(m_glassPass.halfpixelLocation, halfpixel);
        s->setUniform(m_glassPass.offsetLocation, float(m_offset));
        s->setUniform(m_glassPass.boxLocation, QVector4D(nativeBox.horizontalCenter(), nativeBox.verticalCenter(), nativeBox.width() * 0.5, nativeBox.height() * 0.5));
        s->setUniform(m_glassPass.cornerRadiusLocation, nativeCornerRadius.toVector());
        s->setUniform(m_glassPass.opacityLocation, modulation);
        s->setUniform(m_glassPass.tintLocation, QVector4D(m_tintColor.redF(), m_tintColor.greenF(), m_tintColor.blueF(), tintAmount));
        s->setUniform(m_glassPass.texSizeLocation, QVector2D(scaledBackgroundRect.width(), scaledBackgroundRect.height()));
        s->setUniform(m_glassPass.refractionLocation, glass ? float(m_curve * 14.0 * scale) : 0.0f);
        s->setUniform(m_glassPass.bandLocation, band);
        s->setUniform(m_glassPass.dispersionLocation, glass ? 0.6f : 0.0f);
        s->setUniform(m_glassPass.highlightLocation, ours ? (glass ? 1.0f : 0.25f) : 0.0f);
        s->setUniform(m_glassPass.scaleLocation, scale);

        read->colorAttachment()->bind();

        glEnable(GL_BLEND);
        glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
        vbo->draw(GL_TRIANGLES, 6, vertexCount);
        glDisable(GL_BLEND);

        ShaderManager::instance()->popShader();
    }

    vbo->unbindArrays();
}

// the wallpaper's picture under backgroundRect, as the wallpaper lies on the
// monitor being painted (viewport.renderRect), into the first render target
bool GlassEffect::fillWithWallpaper(GlassRenderData &renderInfo, const Rect &backgroundRect, const RenderViewport &viewport)
{
    if (m_wallImage.isNull()) {
        return false;
    }
    if (!m_wallTexture) {
        m_wallTexture = GLTexture::upload(m_wallImage);
        if (!m_wallTexture) {
            return false;
        }
        m_wallTexture->setFilter(GL_LINEAR);
        m_wallTexture->setWrapMode(GL_CLAMP_TO_EDGE);
    }
    const RectF out = viewport.renderRect();
    const double iw = m_wallImage.width(), ih = m_wallImage.height();
    double sx, sy;
    if (m_wallFit == 2) {
        sx = out.width() / iw;
        sy = out.height() / ih;
    } else {
        sx = sy = m_wallFit == 1 ? std::min(out.width() / iw, out.height() / ih) : std::max(out.width() / iw, out.height() / ih);
    }
    const double dx = (out.width() - iw * sx) / 2, dy = (out.height() - ih * sy) / 2;
    const RectF source((backgroundRect.x() - out.x() - dx) / sx, (backgroundRect.y() - out.y() - dy) / sy,
                       backgroundRect.width() / sx, backgroundRect.height() / sy);

    GLFramebuffer::pushFramebuffer(renderInfo.framebuffers[0].get());
    GLShader *shader = ShaderManager::instance()->pushShader(ShaderTrait::MapTexture);
    QMatrix4x4 projection;
    projection.ortho(QRectF(0.0, 0.0, backgroundRect.width(), backgroundRect.height()));
    shader->setUniform(GLShader::Mat4Uniform::ModelViewProjectionMatrix, projection);
    m_wallTexture->render(source, Region::infinite(), QSizeF(backgroundRect.width(), backgroundRect.height()));
    ShaderManager::instance()->popShader();
    GLFramebuffer::popFramebuffer();
    return true;
}

bool GlassEffect::isActive() const
{
    return m_valid && !effects->isScreenLocked();
}

bool GlassEffect::blocksDirectScanout() const
{
    return false;
}

} // namespace KWin

#include "moc_glass.cpp"
