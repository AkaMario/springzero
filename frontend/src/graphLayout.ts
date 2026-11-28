import type { Memory } from './memory'

export interface GraphNode {
  memory: Memory
  x: number
  y: number
}

export interface GraphEdge {
  from: GraphNode
  to: GraphNode
}

export function layoutMemories(memories: Memory[]) {
  const byId = new Map(memories.map((memory, index) => [memory.id, index]))
  const parent = memories.map((_, index) => index)

  function root(index: number): number {
    while (parent[index] !== index) {
      parent[index] = parent[parent[index]]
      index = parent[index]
    }
    return index
  }

  let missingLinks = 0
  for (const [index, memory] of memories.entries()) {
    if (memory.superseded_by === null) continue
    const target = byId.get(memory.superseded_by)
    if (target === undefined) {
      missingLinks++
    } else {
      parent[root(index)] = root(target)
    }
  }

  const groups = new Map<number, Memory[]>()
  for (const [index, memory] of memories.entries()) {
    const key = root(index)
    const group = groups.get(key) ?? []
    group.push(memory)
    groups.set(key, group)
  }
  const compare = (a: Memory, b: Memory) => a.valid_from.localeCompare(b.valid_from) || a.id.localeCompare(b.id)
  const sortedGroups = [...groups.values()].map((group) => group.sort(compare))
    .sort((a, b) => compare(a[0], b[0]))
  const rows: Memory[][] = []
  let row: Memory[] = []
  for (const group of sortedGroups) {
    if (group.length <= 3 && row.length + group.length > 3) {
      rows.push(row)
      row = []
    }
    for (const memory of group) {
      row.push(memory)
      if (row.length === 3) {
        rows.push(row)
        row = []
      }
    }
  }
  if (row.length > 0) rows.push(row)
  const width = 740
  const height = Math.max(410, rows.length * 170 + 90)
  const startY = (height - (rows.length - 1) * 170) / 2 - 30
  const nodes = rows.flatMap((row, rowIndex) => row.map((memory, column) => ({
    memory,
    x: width / 2 + (column - (row.length - 1) / 2) * 230,
    y: startY + rowIndex * 170,
  })))
  const positioned = new Map(nodes.map((node) => [node.memory.id, node]))
  const edges: GraphEdge[] = []
  for (const node of nodes) {
    const target = node.memory.superseded_by === null ? undefined : positioned.get(node.memory.superseded_by)
    if (target) edges.push({ from: node, to: target })
  }
  return { nodes, edges, width, height, missingLinks }
}
