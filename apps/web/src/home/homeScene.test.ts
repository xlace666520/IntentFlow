import { describe, expect, it } from 'vitest'
import { buildHomeScene, sceneSize } from './homeScene'

const entries = (prefix: string, count: number) => Array.from({ length: count }, (_, index) => ({
  id: prefix + (index + 1),
  title: prefix + (index + 1),
  summary: '',
  input: '',
  task: '',
  output: '',
}))

function contains(polygon: readonly (readonly [number, number])[], point: readonly [number, number]) {
  return polygon.every(([startX, startY], index) => {
    const [endX, endY] = polygon[(index + 1) % polygon.length]
    return (endX - startX) * (point[1] - startY) - (endY - startY) * (point[0] - startX) >= -0.001
  })
}

describe('homepage glass model', () => {
  const rounds = entries('round-', 4)
  const stages = entries('stage-', 8)
  const scene = () => buildHomeScene(rounds, stages)

  it('contains exactly four round slabs and eight separately operable stage cubes', () => {
    const pieces = scene()
    expect(pieces.filter(piece => piece.kind === 'round').map(piece => piece.item.id)).toEqual(rounds.map(item => item.id))
    expect(pieces.filter(piece => piece.kind === 'stage').map(piece => piece.item.id)).toEqual(stages.map(item => item.id))
    expect(new Set(pieces.map(piece => piece.item.id)).size).toBe(12)
  })

  it('keeps every visible label inside the scene and clickable above overlapping pieces', () => {
    const pieces = scene()
    for (const [index, piece] of pieces.entries()) {
      const { left, top, width, height } = piece.bounds
      expect(left).toBeGreaterThanOrEqual(0)
      expect(top).toBeGreaterThanOrEqual(0)
      expect(left + width).toBeLessThanOrEqual(sceneSize.width)
      expect(top + height).toBeLessThanOrEqual(sceneSize.height)
      expect(contains(piece.hit, piece.label)).toBe(true)
      expect(pieces.slice(index + 1).some(next => contains(next.hit, piece.label))).toBe(false)
    }
  })

  it('places the eight teaching stages counter-clockwise from the top', () => {
    const stageIds = [
      'project-context',
      'problem-evidence',
      'specification',
      'engineering-intent',
      'software-change',
      'verification',
      'runtime-outcome',
      'next-change',
    ]
    const namedStages = stageIds.map(id => ({ id, title: id }))
    const stagePieces = buildHomeScene(rounds, namedStages)
      .filter(piece => piece.kind === 'stage')
      .sort((left, right) => stageIds.indexOf(left.item.id) - stageIds.indexOf(right.item.id))
    const positions = Object.fromEntries(stagePieces.map(piece => [
      piece.item.id,
      [Number(piece.label[0].toFixed(1)), Number(piece.label[1].toFixed(1))],
    ]))

    expect(positions).toEqual({
      'project-context': [360, 172],
      'problem-evidence': [275.5, 225],
      specification: [190.9, 278],
      'engineering-intent': [275.5, 331],
      'software-change': [360, 384],
      verification: [444.6, 331],
      'runtime-outcome': [529.1, 278],
      'next-change': [444.6, 225],
    })
  })
})
