<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

type Vector = readonly [number, number, number]
type Point = { x: number; y: number; z: number }
type Projection = (point: Vector) => Point

const canvas = ref<HTMLCanvasElement>()
const ready = ref(false)
const tau = Math.PI * 2
const signs = [-1, 1]
const corners = signs.flatMap(x => signs.flatMap(y => signs.map(z => [x, y, z] as const)))
const edges = corners.flatMap((_, index) => [1, 2, 4]
  .map(axis => index ^ axis)
  .filter(other => other > index)
  .map(other => [index, other] as const))
const panels = [[0, 1, 3, 2], [4, 5, 7, 6], [0, 1, 5, 4], [2, 3, 7, 6], [0, 2, 6, 4], [1, 3, 7, 5]]
// Sizes and edge colors mirror the sidebar mark. Each layer is still a 3D cube.
const layers = [
  { radius: 1.12, color: '225,238,255', width: 2.3 },
  { radius: .68, color: '193,220,255', width: 1.65 },
  { radius: .37, color: '105,164,255', width: 1.45 },
]

const orbits = [
  { radius: 2.35, tilt: .96, roll: -.52, sway: .37, speed: .94, phase: .5, color: '99,218,255' },
  { radius: 2.60, tilt: 1.07, roll: .53, sway: .29, speed: -.79, phase: 2.15, color: '104,163,255' },
  { radius: 2.86, tilt: 1.14, roll: 1.58, sway: .31, speed: 1.14, phase: 4.83, color: '155,171,255' },
].map(orbit => ({
  ...orbit,
  points: Array.from({ length: 97 }, (_, index) => orbitPoint(orbit, index / 96 * tau)),
}))

let context: CanvasRenderingContext2D | null = null
let motion: MediaQueryList | undefined
let sizeObserver: ResizeObserver | undefined
let visibilityObserver: IntersectionObserver | undefined
let frame = 0, last = 0, elapsed = 0, width = 0, height = 0
let visible = true, targetX = 0, targetY = 0, pointerX = 0, pointerY = 0

function setPointer(x: number, y: number) {
  targetX = x
  targetY = y
}
defineExpose({ setPointer })

function orbitPoint(orbit: { radius: number; tilt: number; roll: number }, angle: number): Vector {
  const x = orbit.radius * Math.cos(angle)
  const y = orbit.radius * Math.sin(angle)
  const flatY = y * Math.cos(orbit.tilt)
  return [
    x * Math.cos(orbit.roll) - flatY * Math.sin(orbit.roll),
    x * Math.sin(orbit.roll) + flatY * Math.cos(orbit.roll),
    y * Math.sin(orbit.tilt),
  ]
}

function makeCamera(pitch: number, yaw: number, scale: number, distance = 7): Projection {
  const cosX = Math.cos(pitch), sinX = Math.sin(pitch), cosY = Math.cos(yaw), sinY = Math.sin(yaw)
  return ([x, y, z]) => {
    const horizontal = x * cosY + z * sinY
    const turnedDepth = -x * sinY + z * cosY
    const vertical = y * cosX - turnedDepth * sinX
    const depth = y * sinX + turnedDepth * cosX
    const perspective = distance / (distance - depth)
    return { x: width / 2 + horizontal * scale * perspective, y: height / 2 + vertical * scale * perspective, z: depth }
  }
}

function path(ctx: CanvasRenderingContext2D, points: Point[]) {
  ctx.beginPath()
  ctx.moveTo(points[0].x, points[0].y)
  for (const point of points.slice(1)) ctx.lineTo(point.x, point.y)
}

function glow(ctx: CanvasRenderingContext2D, x: number, y: number, radius: number, color: string, strength: number) {
  const light = ctx.createRadialGradient(x, y, 0, x, y, radius)
  light.addColorStop(0, `rgba(${color},${strength})`)
  light.addColorStop(1, `rgba(${color},0)`)
  ctx.fillStyle = light
  ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2)
}

function depthLight(depth: number) {
  const t = Math.min(1, Math.max(0, (depth + 1.8) / 3.6))
  return t * t * (3 - 2 * t)
}

function drawOrbit(ctx: CanvasRenderingContext2D, project: Projection, front: boolean, time: number) {
  for (const orbit of orbits) {
    // Shared rotation preserves the spacing between planes while each orbit drifts gently.
    const rotation = time * .12 + Math.sin(time * orbit.sway + orbit.phase) * .065
    const cos = Math.cos(rotation), sin = Math.sin(rotation)
    const projectOrbit: Projection = ([x, y, z]) => project([x * cos - y * sin, x * sin + y * cos, z])
    const points = orbit.points.map(projectOrbit)
    ctx.beginPath()
    let drawing = false
    for (let i = 1; i < points.length; i++) {
      const a = points[i - 1], b = points[i]
      if ((a.z + b.z >= 0) === front) {
        if (!drawing) ctx.moveTo(a.x, a.y)
        ctx.lineTo(b.x, b.y)
        drawing = true
      } else {
        drawing = false
      }
    }
    const nearAngle = Math.atan2(projectOrbit(orbitPoint(orbit, Math.PI / 2)).z, points[0].z)
    const near = projectOrbit(orbitPoint(orbit, nearAngle))
    const far = projectOrbit(orbitPoint(orbit, nearAngle + Math.PI))
    const track = ctx.createLinearGradient(near.x, near.y, far.x, far.y)
    track.addColorStop(0, `rgba(${orbit.color},.66)`)
    track.addColorStop(1, `rgba(${orbit.color},.36)`)
    ctx.lineWidth = 2.7
    ctx.strokeStyle = `rgba(${orbit.color},.1)`
    ctx.stroke()
    ctx.lineWidth = .95
    ctx.strokeStyle = track
    ctx.stroke()

    const angle = orbit.phase + time * orbit.speed
    const trail = Array.from({ length: 15 }, (_, index) =>
      projectOrbit(orbitPoint(orbit, angle - index * Math.sign(orbit.speed) * .044)))
    for (let i = trail.length - 1; i > 0; i--) {
      const a = trail[i], b = trail[i - 1]
      const depth = (a.z + b.z) / 2
      if ((depth >= 0) !== front) continue
      const intensity = 1 - i / trail.length
      path(ctx, [a, b])
      ctx.strokeStyle = `rgba(${orbit.color},${intensity * (.48 + depthLight(depth) * .38)})`
      ctx.lineWidth = 1.1 + intensity * 2.2
      ctx.stroke()
    }
    const head = trail[0]
    if ((head.z >= 0) === front) {
      const light = depthLight(head.z)
      glow(ctx, head.x, head.y, 10 + light * 3, orbit.color, .47 + light * .23)
      ctx.fillStyle = `rgba(240,250,255,${.64 + light * .31})`
      ctx.beginPath()
      ctx.arc(head.x, head.y, 2.3 + light * .65, 0, tau)
      ctx.fill()
    }
  }
}

function drawCore(ctx: CanvasRenderingContext2D, project: Projection, breath: number) {
  const origin = project([0, 0, 0])
  const shells = layers.map(layer => ({
    ...layer,
    points: corners.map(([x, y, z]) => project([x * layer.radius, y * layer.radius, z * layer.radius])),
  }))
  const outer = shells[0].points
  const inner = shells[2].points

  for (const panel of panels) {
    const points = panel.map(index => outer[index])
    const depth = points.reduce((sum, point) => sum + point.z, 0) / points.length
    path(ctx, points)
    ctx.closePath()
    ctx.fillStyle = `rgba(92,164,247,${.018 + depthLight(depth) * .045})`
    ctx.fill()
  }

  glow(ctx, origin.x, origin.y, 48, '79,157,255', .33 + breath * .12)
  for (let index = 0; index < outer.length; index++) {
    path(ctx, [outer[index], inner[index], origin])
    ctx.strokeStyle = `rgba(145,186,244,${depthLight(outer[index].z) * .23})`
    ctx.lineWidth = 1
    ctx.stroke()
  }

  for (const { points, color, width: lineWidth } of shells) {
    for (const [start, end] of edges) {
      const a = points[start], b = points[end]
      const light = depthLight((a.z + b.z) / 2)
      path(ctx, [a, b])
      ctx.lineWidth = lineWidth + 4
      ctx.strokeStyle = `rgba(${color},${.045 + light * .06})`
      ctx.stroke()
      ctx.lineWidth = lineWidth
      ctx.strokeStyle = `rgba(${color},${.51 + light * .43})`
      ctx.stroke()
    }
  }

  glow(ctx, origin.x, origin.y, 19, '155,209,255', .54 + breath * .15)
  ctx.fillStyle = '#edf5ff'
  ctx.beginPath()
  ctx.arc(origin.x, origin.y, 4.2 + breath * .9, 0, tau)
  ctx.fill()
}

function render() {
  if (!context || !width || !height) return
  const scale = Math.min(width, height) * .141
  const breath = (Math.sin(elapsed * .65 - .9) + 1) / 2
  context.clearRect(0, 0, width, height)
  context.lineJoin = context.lineCap = 'round'
  glow(context, width * .48, height * .51, scale * 3.18, '30,113,235', .22 + breath * .09)
  glow(context, width * .59, height * .54, scale * 2.42, '97,85,238', .12 + breath * .06)
  const orbitCamera = makeCamera(pointerY * -.18, pointerX * .23, scale)
  drawOrbit(context, orbitCamera, false, elapsed)
  drawCore(context, makeCamera(-.615 - pointerY * .22, Math.PI / 4 + pointerX * .35, scale, 15), breath)
  drawOrbit(context, orbitCamera, true, elapsed)
}

function tick(now: number) {
  if (!visible || motion?.matches) return
  if (!last || now - last >= 24) {
    const delta = last ? Math.min((now - last) / 1000, .064) : 0
    last = now
    elapsed += delta
    const approach = 1 - Math.exp(-delta * 7.5)
    pointerX += (targetX - pointerX) * approach
    pointerY += (targetY - pointerY) * approach
    render()
  }
  frame = requestAnimationFrame(tick)
}

function updateAnimation() {
  cancelAnimationFrame(frame)
  last = 0
  if (motion?.matches) {
    elapsed = pointerX = pointerY = targetX = targetY = 0
    render()
  } else if (visible) {
    frame = requestAnimationFrame(tick)
  }
}

function resize() {
  const element = canvas.value
  if (!element || !context) return
  width = element.clientWidth
  height = element.clientHeight
  if (!width || !height) return
  const pixelRatio = Math.min(window.devicePixelRatio || 1, 2)
  element.width = Math.round(width * pixelRatio)
  element.height = Math.round(height * pixelRatio)
  context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0)
  render()
}

onMounted(() => {
  const element = canvas.value
  if (!element) return
  context = element.getContext('2d')
  if (!context) return
  ready.value = true
  motion = window.matchMedia('(prefers-reduced-motion: reduce)')
  motion.addEventListener('change', updateAnimation)
  sizeObserver = new ResizeObserver(resize)
  sizeObserver.observe(element)
  visibilityObserver = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting
    updateAnimation()
  })
  visibilityObserver.observe(element)
  resize()
  updateAnimation()
})

onBeforeUnmount(() => {
  cancelAnimationFrame(frame)
  motion?.removeEventListener('change', updateAnimation)
  sizeObserver?.disconnect()
  visibilityObserver?.disconnect()
})
</script>

<template>
  <div class="workspace-core-visual" aria-hidden="true">
    <canvas ref="canvas"></canvas>
    <img v-if="!ready" src="/intentflow-mark.svg" alt="">
  </div>
</template>
