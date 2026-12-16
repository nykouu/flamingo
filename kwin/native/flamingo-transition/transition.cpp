/*
    Flamingo's screen transition for KWin (transition.h says what it does).

    Forked from KWin 6.8.4's screentransform effect
    (src/plugins/screentransform/screentransform.cpp):
    SPDX-FileCopyrightText: 2021 Aleix Pol Gonzalez <aleixpol@kde.org>
    Flamingo's changes: SPDX-FileCopyrightText: 2026 Flamingo

    SPDX-License-Identifier: GPL-2.0-or-later
*/
#include "transition.h"
#include "core/colorspace.h"
#include "core/rendertarget.h"
#include "core/renderviewport.h"
#include "effect/effecthandler.h"
#include "opengl/eglcontext.h"
#include "opengl/glutils.h"
#include "scene/scene.h"

#include <QDBusConnection>
#include <QLoggingCategory>

using namespace std::chrono_literals;

Q_LOGGING_CATEGORY(FLAMINGO_TRANSITION, "flamingo_transition", QtWarningMsg)

static void ensureResources()
{
    Q_INIT_RESOURCE(transition);
}

namespace KWin
{

TransitionEffect::TransitionEffect()
    : Effect()
{
    ensureResources();

    m_shader = ShaderManager::instance()->generateShaderFromFile(
        ShaderTrait::MapTexture,
        QStringLiteral(":/effects/flamingo_transition/shaders/crossfade.vert"),
        QStringLiteral(":/effects/flamingo_transition/shaders/crossfade.frag"));
    if (!m_shader) {
        qCCritical(FLAMINGO_TRANSITION) << "Failed to load the crossfade shader.";
        return;
    }

    m_modelViewProjectioMatrixLocation = m_shader->uniformLocation("modelViewProjectionMatrix");
    m_blendFactorLocation = m_shader->uniformLocation("blendFactor");
    m_previousTextureLocation = m_shader->uniformLocation("previousTexture");
    m_currentTextureLocation = m_shader->uniformLocation("currentTexture");

    connect(effects, &EffectsHandler::screenRemoved, this, &TransitionEffect::removeScreen);

    connect(effects, &EffectsHandler::cursorShapeChanged, this, [this]() {
        if (m_pointerHeld) {
            readPointer();
        }
    });

    m_hold.setSingleShot(true);
    connect(&m_hold, &QTimer::timeout, this, [this]() {
        startFade(m_fadeMs);
    });
    // (a freeze nobody lets go of: the screen never stays a picture)
    m_safety.setSingleShot(true);
    m_safety.setInterval(8000);
    connect(&m_safety, &QTimer::timeout, this, [this]() {
        startFade(400);
    });

    QDBusConnection::sessionBus().registerObject(QStringLiteral("/org/flamingo/Transition"), this, QDBusConnection::ExportScriptableSlots);
}

TransitionEffect::~TransitionEffect()
{
    QDBusConnection::sessionBus().unregisterObject(QStringLiteral("/org/flamingo/Transition"));
    letPointerGo();
    effects->makeOpenGLContextCurrent();
    m_states.clear();
    m_pointerTextures.clear();
}

bool TransitionEffect::supported()
{
    return effects->compositingType() == OpenGLCompositing && effects->animationsSupported();
}

void TransitionEffect::Freeze()
{
    if (!m_shader) {
        return;
    }
    m_hold.stop();
    holdPointer();
    const QList<LogicalOutput *> screens = effects->screens();
    for (auto screen : screens) {
        // (a picture still fading: taken again, of what the screen shows now)
        auto &state = m_states[screen];
        state.phase = Phase::Capture;
    }
    m_safety.start();
    qCDebug(FLAMINGO_TRANSITION) << "freeze:" << m_states.size() << "screens";
    effects->addRepaintFull();
}

void TransitionEffect::Release(int holdMs, int fadeMs)
{
    if (m_states.isEmpty()) {
        return;
    }
    m_safety.stop();
    m_fadeMs = std::clamp(fadeMs, 0, 5000);
    m_hold.start(std::clamp(holdMs, 0, 5000));
}

// KWin's pointer out of the frame, its picture read for ours
void TransitionEffect::holdPointer()
{
    if (m_pointerHeld) {
        return;
    }
    m_pointerHeld = true;
    effects->hideCursor();
    readPointer();
}

void TransitionEffect::letPointerGo()
{
    if (!m_pointerHeld) {
        return;
    }
    m_pointerHeld = false;
    effects->showCursor();
    effects->addRepaintFull();
}

void TransitionEffect::readPointer()
{
    // (a program's own cursor is read by drawing KWin's cursor item, which
    // draws nothing while it is hidden)
    effects->showCursor();
    const PlatformCursorImage pointer = effects->cursorImage();
    effects->hideCursor();
    m_pointer = pointer.image();
    m_pointerHotspot = pointer.hotSpot();
    ++m_pointerSerial;
}

void TransitionEffect::drawPointer(const RenderTarget &renderTarget, const RenderViewport &viewport)
{
    if (!m_pointerHeld || m_pointer.isNull()) {
        return;
    }
    const QPointF at = effects->cursorPos() - m_pointerHotspot;
    const QSizeF size = m_pointer.deviceIndependentSize();
    if (!viewport.renderRect().intersects(RectF(at, size))) {
        return;
    }
    PointerTexture &mine = m_pointerTextures[EglContext::currentContext()];
    if (mine.serial != m_pointerSerial) {
        mine.texture = GLTexture::upload(m_pointer);
        mine.serial = m_pointerSerial;
        if (mine.texture) {
            mine.texture->setFilter(GL_LINEAR);
            mine.texture->setWrapMode(GL_CLAMP_TO_EDGE);
        }
    }
    if (!mine.texture) {
        return;
    }
    const qreal scale = viewport.scale();
    QMatrix4x4 mvp = viewport.projectionMatrix();
    mvp.translate(std::round(at.x() * scale), std::round(at.y() * scale));
    GLShader *shader = ShaderManager::instance()->pushShader(ShaderTrait::MapTexture | ShaderTrait::TransformColorspace);
    shader->setUniform(GLShader::Mat4Uniform::ModelViewProjectionMatrix, mvp);
    shader->setColorspaceUniforms(ColorDescription::sRGB, renderTarget.colorDescription(), RenderingIntent::Perceptual);
    glEnable(GL_BLEND);
    glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);
    mine.texture->render(size * scale);
    glDisable(GL_BLEND);
    ShaderManager::instance()->popShader();
}

void TransitionEffect::startFade(int fadeMs)
{
    qCDebug(FLAMINGO_TRANSITION) << "fade:" << fadeMs << "ms";
    m_safety.stop();
    // (a screen whose picture was never taken: nothing to fade from)
    for (auto it = m_states.begin(); it != m_states.end();) {
        if (it->phase == Phase::Capture) {
            it = m_states.erase(it);
        } else {
            ++it;
        }
    }
    if (m_states.isEmpty()) {
        letPointerGo();
    }
    for (auto &state : m_states) {
        if (state.phase == Phase::Fading) {
            continue;
        }
        state.phase = Phase::Fading;
        state.timeLine.setDuration(std::chrono::milliseconds(std::max(fadeMs, 1)));
        state.timeLine.setEasingCurve(QEasingCurve::OutQuad);
        state.timeLine.reset();
    }
    effects->addRepaintFull();
}

void TransitionEffect::removeScreen(LogicalOutput *screen)
{
    if (auto it = m_states.find(screen); it != m_states.end()) {
        effects->makeOpenGLContextCurrent();
        m_states.erase(it);
    }
    if (m_states.isEmpty()) {
        letPointerGo();
    }
}

void TransitionEffect::prePaintScreen(ScreenPrePaintData &data)
{
    m_currentView = data.view;
    auto it = m_states.find(data.screen);
    if (it != m_states.end() && it->phase == Phase::Fading) {
        it->timeLine.advance(data.view);
        if (it->timeLine.done()) {
            qCDebug(FLAMINGO_TRANSITION) << "faded:" << data.screen->name();
            m_states.remove(data.screen);
            // (not in the middle of a frame)
            if (m_states.isEmpty()) {
                QMetaObject::invokeMethod(this, [this]() {
                    if (m_states.isEmpty()) {
                        letPointerGo();
                    }
                }, Qt::QueuedConnection);
            }
        }
    }

    effects->prePaintScreen(data);
}

static GLVertexBuffer *texturedRectVbo(const RectF &geometry, qreal scale)
{
    GLVertexBuffer *vbo = GLVertexBuffer::streamingBuffer();
    vbo->reset();
    vbo->setAttribLayout(std::span(GLVertexBuffer::GLVertex2DLayout), sizeof(GLVertex2D));

    const auto opt = vbo->map<GLVertex2D>(6);
    if (!opt) {
        return nullptr;
    }
    const auto map = *opt;

    auto deviceGeometry = geometry.scaled(scale);

    // first triangle
    map[0] = GLVertex2D{
        .position = QVector2D(deviceGeometry.left(), deviceGeometry.top()),
        .texcoord = QVector2D(0.0, 1.0),
    };
    map[1] = GLVertex2D{
        .position = QVector2D(deviceGeometry.right(), deviceGeometry.bottom()),
        .texcoord = QVector2D(1.0, 0.0),
    };
    map[2] = GLVertex2D{
        .position = QVector2D(deviceGeometry.left(), deviceGeometry.bottom()),
        .texcoord = QVector2D(0.0, 0.0),
    };

    // second triangle
    map[3] = GLVertex2D{
        .position = QVector2D(deviceGeometry.left(), deviceGeometry.top()),
        .texcoord = QVector2D(0.0, 1.0),
    };
    map[4] = GLVertex2D{
        .position = QVector2D(deviceGeometry.right(), deviceGeometry.top()),
        .texcoord = QVector2D(1.0, 1.0),
    };
    map[5] = GLVertex2D{
        .position = QVector2D(deviceGeometry.right(), deviceGeometry.bottom()),
        .texcoord = QVector2D(1.0, 0.0),
    };

    vbo->unmap();
    return vbo;
}

bool TransitionEffect::ensure(Snapshot &snapshot, const QSize &size, unsigned int format)
{
    if (!snapshot.texture || snapshot.texture->size() != size || snapshot.texture->internalFormat() != format) {
        snapshot.texture = GLTexture::allocate(format, size);
        if (!snapshot.texture) {
            return false;
        }
        snapshot.framebuffer = std::make_unique<GLFramebuffer>(snapshot.texture.get());
    }
    return true;
}

bool TransitionEffect::paintScreen(const RenderTarget &renderTarget, const RenderViewport &viewport, int mask, const Region &deviceRegion, LogicalOutput *screen)
{
    auto it = m_states.find(screen);
    if (it == m_states.end() || m_currentView->backendOutput() != screen->backendOutput()) {
        // (done here, another monitor's still fading: the pointer drawn all the same)
        const bool ok = effects->paintScreen(renderTarget, viewport, mask, deviceRegion, screen);
        if (ok && m_currentView->backendOutput() == screen->backendOutput()) {
            drawPointer(renderTarget, viewport);
        }
        return ok;
    }

    if (it->phase != Phase::Capture && !it->prev.texture) {
        m_states.erase(it);
        return effects->paintScreen(renderTarget, viewport, mask, deviceRegion, screen);
    }

    // Render the screen in an offscreen texture (the picture's, the first
    // time: what the screen showed before the change)
    const QSize nativeSize = screen->geometry().size() * screen->scale();
    const unsigned int format = renderTarget.texture()->internalFormat();
    if (!ensure(it->current, nativeSize, format)) {
        m_states.remove(screen);
        EglContext::currentContext()->setFailed();
        return false;
    }
    if (it->phase == Phase::Capture) {
        if (!ensure(it->prev, nativeSize, format)) {
            m_states.remove(screen);
            EglContext::currentContext()->setFailed();
            return false;
        }
        RenderTarget prevTarget(it->prev.framebuffer.get(), renderTarget.colorDescription());
        RenderViewport prevViewport(viewport.renderRect(), viewport.scale(), prevTarget, QPoint());
        GLFramebuffer::pushFramebuffer(it->prev.framebuffer.get());
        if (!effects->paintScreen(prevTarget, prevViewport, mask, Region::infinite(), screen)) {
            return false;
        }
        GLFramebuffer::popFramebuffer();
        it->phase = Phase::Held;
        qCDebug(FLAMINGO_TRANSITION) << "picture taken:" << screen->name() << nativeSize;
    }

    RenderTarget fboRenderTarget(it->current.framebuffer.get(), renderTarget.colorDescription());
    RenderViewport fboViewport(viewport.renderRect(), viewport.scale(), fboRenderTarget, QPoint());

    GLFramebuffer::pushFramebuffer(it->current.framebuffer.get());
    if (!effects->paintScreen(fboRenderTarget, fboViewport, mask, deviceRegion, screen)) {
        return false;
    }
    GLFramebuffer::popFramebuffer();

    const qreal blendFactor = it->phase == Phase::Fading ? it->timeLine.value() : 0.0;
    const RectF screenRect = screen->geometry();
    const auto scale = viewport.scale();
    const QMatrix4x4 modelViewProjectionMatrix(viewport.projectionMatrix());

    glActiveTexture(GL_TEXTURE1);
    it->prev.texture->bind();
    glActiveTexture(GL_TEXTURE0);
    it->current.texture->bind();

    glClearColor(0, 0, 0, 0);
    glClear(GL_COLOR_BUFFER_BIT);

    GLVertexBuffer *vbo = texturedRectVbo(screenRect, scale);
    if (!vbo) {
        EglContext::currentContext()->setFailed();
        return false;
    }

    ShaderManager *sm = ShaderManager::instance();
    sm->pushShader(m_shader.get());
    m_shader->setUniform(m_modelViewProjectioMatrixLocation, modelViewProjectionMatrix);
    m_shader->setUniform(m_blendFactorLocation, float(blendFactor));
    m_shader->setUniform(m_currentTextureLocation, 0);
    m_shader->setUniform(m_previousTextureLocation, 1);

    vbo->bindArrays();
    vbo->draw(GL_TRIANGLES, 0, 6);
    vbo->unbindArrays();
    sm->popShader();

    glActiveTexture(GL_TEXTURE1);
    it->prev.texture->unbind();
    glActiveTexture(GL_TEXTURE0);
    it->current.texture->unbind();

    drawPointer(renderTarget, viewport);

    effects->addRepaintFull();
    return true;
}

bool TransitionEffect::isActive() const
{
    return !m_states.isEmpty() || m_pointerHeld;
}

} // namespace KWin

#include "moc_transition.cpp"
