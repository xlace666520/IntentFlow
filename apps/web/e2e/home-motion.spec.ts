import { expect, test } from '@playwright/test'

test('the introductory copy lifts and lights the model, then lets it settle', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.goto('/')

  const model = page.locator('.if-home-model')
  const heading = page.locator('#home-title')
  const glow = () => model.evaluate(el => getComputedStyle(el, '::before').opacity)
  await heading.hover()
  const stage = page.locator('.home-model__piece[data-model-kind="stage"]').first()
  const hit = page.locator('.home-model__hit[data-model-kind="stage"]').first()
  for (const piece of [stage, hit]) {
    await expect(piece).toHaveCSS('animation-name', 'home-stage-breath')
    const travel = await piece.evaluate(el => {
      const motion = el.getAnimations().find(animation => animation instanceof CSSAnimation && animation.animationName === 'home-stage-breath')
      if (!motion) return 0
      motion.pause()
      motion.currentTime = 980 * .42
      const offset = getComputedStyle(el).translate.split(' ').map(parseFloat)
      motion.play()
      return Math.hypot(...offset)
    })
    expect(travel).toBeGreaterThan(1)
  }
  await expect(model).toHaveCSS('transform', 'matrix(1.035, 0, 0, 1.035, 0, -3)')
  await expect.poll(glow).toBe('0.78')
  const intro = (await page.locator('.if-home-intro').boundingBox())!
  const lightPosition = () => model.evaluate(el => new DOMMatrix(getComputedStyle(el, '::before').transform).m41)
  await page.mouse.move(intro.x + intro.width * 0.2, intro.y + intro.height * 0.25)
  await expect.poll(lightPosition).toBeLessThan(-10)
  await page.mouse.move(intro.x + intro.width * 0.8, intro.y + intro.height * 0.75)
  await expect.poll(lightPosition).toBeGreaterThan(10)
  const light = await model.evaluate(el => {
    const style = getComputedStyle(el, '::before')
    return { shape: style.clipPath, background: style.backgroundImage, layer: style.zIndex }
  })
  expect(light.shape).toBe('none')
  expect(light.background).toMatch(/^radial-gradient/)
  expect(light.layer).toBe('-1')
  await page.mouse.move(1, 1)
  await expect(model).toHaveCSS('transform', 'none')
  await expect.poll(glow).toBe('0')

  await page.emulateMedia({ reducedMotion: 'reduce' })
  await heading.hover()
  await expect(model).toHaveCSS('transform', 'none')
  await expect(stage).toHaveCSS('animation-name', 'none')
})

test('home hover state bridges short gaps and keeps the inspector stable', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.goto('/')

  const project = page.locator('button[data-model-id="project-context"]')
  const verification = page.locator('button[data-model-id="verification"]')
  const details = page.locator('#home-model-description')
  const initialHeight = (await details.boundingBox())?.height ?? 0

  await verification.hover()
  await expect(verification).toHaveClass(/home-model__hit--active/)
  await page.mouse.move(680, 18)
  await page.waitForTimeout(50)
  expect(await verification.evaluate(element => element.classList.contains('home-model__hit--active'))).toBe(true)
  await page.waitForTimeout(110)
  await expect(project).toHaveClass(/home-model__hit--active/)

  await verification.hover()
  await page.waitForTimeout(350)
  const nextHeight = (await details.boundingBox())?.height ?? 0
  expect(Math.abs(nextHeight - initialHeight)).toBeLessThanOrEqual(1)
})

test('the teaching route uses one moving highlight and a fixed click state', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.goto('/')

  const stageIndicator = page.locator('.route-indicator').nth(1)
  const verificationRoute = page.locator('button[data-route-id="verification"]')
  const verificationModel = page.locator('button[data-model-id="verification"]')
  const before = await stageIndicator.evaluate(element => getComputedStyle(element).transform)

  await verificationRoute.hover()
  await expect(verificationRoute).toHaveClass(/is-active/)
  await page.waitForTimeout(320)
  expect(await stageIndicator.evaluate(element => getComputedStyle(element).opacity)).toBe('1')
  expect(await stageIndicator.evaluate(element => getComputedStyle(element).transform)).not.toBe(before)

  await verificationRoute.click()
  await page.mouse.move(680, 18)
  await page.waitForTimeout(160)
  await expect(verificationModel).toHaveAttribute('aria-pressed', 'true')
  await expect(verificationRoute).toHaveAttribute('aria-pressed', 'true')
  await expect(verificationRoute).toHaveClass(/is-active/)
})
