export const sceneSize = { width: 720, height: 620 }

type Point = readonly [x: number, y: number]
type Volume = readonly [xMin: number, xMax: number, yMin: number, yMax: number, bottom: number, top: number]
type Side = 'left' | 'right'

const groundLevel = 361
const xScale = 0.95
const yScale = 0.46

const roundVolumes: readonly { volume: Volume; labelSide: Side }[] = [
  { volume: [-170, -149, -101, 167, 90, 210], labelSide: 'right' },
  { volume: [-101, 167, -170, -149, 90, 210], labelSide: 'left' },
  { volume: [-164, 83, 149, 170, -106, 16], labelSide: 'left' },
  { volume: [149, 170, -164, 83, -106, 16], labelSide: 'right' },
]

const stagePositions: readonly Point[] = [
  [-89, -89], [-89, 0], [-89, 89], [0, 89],
  [89, 89], [89, 0], [89, -89], [0, -89],
]

function project(x: number, y: number, height: number): Point {
  return [
    sceneSize.width / 2 + (x - y) * xScale,
    groundLevel + (x + y) * yScale - height,
  ]
}

function describeVolume([xMin, xMax, yMin, yMax, bottom, top]: Volume) {
  const a = project(xMin, yMin, top)
  const b = project(xMax, yMin, top)
  const c = project(xMax, yMax, top)
  const d = project(xMin, yMax, top)
  const e = project(xMax, yMin, bottom)
  const f = project(xMax, yMax, bottom)
  const g = project(xMin, yMax, bottom)
  const hit = [a, b, e, f, g, d]
  const left = Math.min(...hit.map(point => point[0]))
  const topEdge = Math.min(...hit.map(point => point[1]))
  const width = Math.max(...hit.map(point => point[0])) - left
  const height = Math.max(...hit.map(point => point[1])) - topEdge

  return {
    faces: { top: [a, b, c, d], left: [d, c, f, g], right: [b, e, f, c] },
    edges: { top: [d, c, b], lower: [g, f, e], corner: [c, f] },
    feet: [g, f, e],
    hit,
    bounds: { left, top: topEdge, width, height },
  }
}

function makePiece<T extends { id: string }>(
  item: T,
  index: number,
  kind: 'round' | 'stage',
  volume: Volume,
  labelSide?: Side,
) {
  const shape = describeVolume(volume)
  const face = labelSide ? shape.faces[labelSide] : shape.faces.top
  const label: Point = [
    face.reduce((sum, point) => sum + point[0], 0) / face.length,
    face.reduce((sum, point) => sum + point[1], 0) / face.length,
  ]
  return {
    item,
    index,
    kind,
    ...shape,
    label,
    labelAngle: labelSide ? Math.atan(yScale / xScale) * (labelSide === 'left' ? 180 : -180) / Math.PI : 0,
  }
}

export function buildHomeScene<T extends { id: string }>(rounds: readonly T[], stages: readonly T[]) {
  const slabs = rounds.slice(0, roundVolumes.length).map((item, index) => {
    const { volume, labelSide } = roundVolumes[index]
    return makePiece(item, index, 'round', volume, labelSide)
  })
  const cubes = stages.slice(0, stagePositions.length).map((item, index) => {
    const [x, y] = stagePositions[index]
    const top = groundLevel - 278 + (x + y) * (yScale - 53 / 89)
    return makePiece(item, index, 'stage', [x - 27, x + 27, y - 27, y + 27, top - 55, top])
  })

  // Back slabs, then cubes, then foreground slabs match the scene's depth order.
  return [...slabs.slice(0, 2), ...cubes, ...slabs.slice(2)]
}
