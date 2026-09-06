export function encodeField(value: unknown, schema: any): string {
  if(schema.type !== 'array') return String(value ?? '')
  return ((value ?? []) as unknown[]).map(v=> schema.items.type === 'array' ? JSON.stringify(v) : String(v)).join('\n')
}
export function decodeField(value: string, schema: any): unknown {
  if(schema.type !== 'array') return value.trim()
  const lines = value.split('\n').map(s=>s.trim()).filter(Boolean)
  return schema.items.type === 'array' ? lines.map(s=>JSON.parse(s)) : lines
}
