export function encodeField(value: unknown, schema: any): string {
  if(schema.type !== 'array') return String(value ?? '')
  return ((value ?? []) as unknown[]).map(v=> schema.items.type === 'array' ? JSON.stringify(v) : String(v)).join('\n')
}
export function decodeField(value: string, schema: any): unknown {
  if(schema.type !== 'array') return value.trim()
  const lines = value.split('\n').map(s=>s.trim()).filter(Boolean)
  return schema.items.type === 'array' ? lines.map(s=>JSON.parse(s)) : lines
}

// A required JSON property may still accept an empty string or empty list.
export function needsValue(schema: any): boolean {
  return schema.minLength > 0 || schema.minItems > 0 || !!schema.enum?.length
}

export function editableFields(schema: any): [string, any][] {
  // The API normalizes the legacy acceptance field into acceptance_criteria.
  // Present this single concept once instead of requiring duplicate student input.
  return Object.entries(schema?.properties || {}).filter(([key]) =>
    key !== 'acceptance_criteria' || !schema.properties.acceptance)
}

// Saved blanks are intentional. Candidate text is only copied on explicit request.
export function restoreFields(entries: [string, any][], saved?: Record<string,string>): Record<string,string> {
  return Object.fromEntries(entries.map(([key])=>[key,saved?.[key] ?? '']))
}

export function supplementFields(entries: [string, any][], fields: Record<string,string>, suggestion: any, references: Record<string,string>) {
  const next={...fields}, provenance={...references}
  for(const [key,schema] of entries) if(!next[key]?.trim()) {
    const value=encodeField(suggestion?.[key],schema)
    if(value.trim()){next[key]=value;provenance[key]=value}
  }
  return {fields:next,references:provenance}
}

export function undoSupplement(fields: Record<string,string>, references: Record<string,string>) {
  const next={...fields};let cleared=0,kept=0
  for(const [key,value] of Object.entries(references)) {
    if(next[key]===value){next[key]='';cleared++}else kept++
  }
  return {fields:next,cleared,kept}
}

export function commandErrors(value:string): string[] {
  return value.split('\n').flatMap((line,index)=>{
    if(!line.trim())return []
    try {
      const args=JSON.parse(line)
      if(!Array.isArray(args)||!args.length||args.some(arg=>typeof arg!=='string'))throw new Error()
      return []
    } catch {return [`第 ${index+1} 行：请填写非空 JSON 字符串参数数组。`]}
  })
}
