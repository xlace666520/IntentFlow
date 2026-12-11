<script setup lang="ts">
import {computed} from 'vue'
import MarkdownText from './MarkdownText.vue'
import {parseMarkdown,type MarkdownInline} from './markdown'

const props=defineProps<{source:string;documentTitle?:string;materialMetadata?:string}>()
const inlineText=(line?:MarkdownInline[])=>line?.map(part=>part.text).join('')
const blocks=computed(()=>{
 const parsed=parseMarkdown(props.source)
 const opening=parsed[0]
 const hasTitle=opening?.kind==='heading'&&opening.level===1
 const firstParagraph=parsed[hasTitle?1:0]
 if(props.materialMetadata&&firstParagraph?.kind==='paragraph'&&inlineText(firstParagraph.lines?.[0])===props.materialMetadata){
  firstParagraph.lines=firstParagraph.lines?.slice(1)
  if(!firstParagraph.lines?.length)parsed.splice(hasTitle?1:0,1)
 }
 if(hasTitle&&props.documentTitle===inlineText(opening.lines?.[0]))parsed.shift()
 return parsed
})
const heading=(level?:number)=>'h'+Math.min(6,Math.max(1,level||2))
function tableLabel(index:number){
 const previous=blocks.value[index-1]
 return previous?.kind==='heading'?inlineText(previous.lines?.[0])||'资料表格':'资料表格'
}
</script>

<template>
 <div class="markdown-content">
  <template v-for="(block,index) in blocks" :key="index">
   <component :is="heading(block.level)" v-if="block.kind==='heading'">
    <MarkdownText :parts="block.lines?.[0]"/>
   </component>
   <component :is="block.kind==='quote'?'blockquote':'p'" v-else-if="block.kind==='paragraph'||block.kind==='quote'" :class="{quote:block.kind==='quote'}">
    <span v-for="(line,i) in block.lines" :key="i" class="markdown-line"><MarkdownText :parts="line"/></span>
   </component>
   <component :is="block.kind==='ordered'?'ol':'ul'" v-else-if="block.kind==='ordered'||block.kind==='unordered'">
    <li v-for="(line,i) in block.lines" :key="i"><MarkdownText :parts="line"/></li>
   </component>
   <div v-else-if="block.kind==='table'&&block.table" class="markdown-table" tabindex="0" role="region" :aria-label="tableLabel(index)">
    <table :aria-label="tableLabel(index)">
     <thead>
      <tr><th v-for="(cell,col) in block.table.head" :key="col" scope="col" :style="{textAlign:block.table.align[col]}"><MarkdownText :parts="cell"/></th></tr>
     </thead>
     <tbody>
      <tr v-for="(row,i) in block.table.rows" :key="i">
       <td v-for="(cell,col) in row" :key="col" :style="{textAlign:block.table.align[col]}"><MarkdownText :parts="cell"/></td>
      </tr>
     </tbody>
    </table>
   </div>
   <pre v-else-if="block.kind==='code'" tabindex="0"><code>{{block.text}}</code></pre>
   <hr v-else-if="block.kind==='rule'"/>
  </template>
 </div>
</template>
