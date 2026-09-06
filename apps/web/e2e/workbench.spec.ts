import {test,expect,Page} from '@playwright/test'
import {execFileSync} from 'node:child_process'
import {readFileSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
async function nav(page:Page,name:string){await page.locator('nav').getByRole('button',{name}).click()}
async function analyze(page:Page,button:string,sources:string[],values:Record<string,string>){
 await page.getByRole('button',{name:button,exact:true}).click()
 const dialog=page.getByRole('dialog')
 if(sources.length){
  await dialog.getByRole('combobox',{name:'分析来源'}).press('Enter')
  for(const source of sources)await page.getByRole('option',{name:source,exact:true}).click()
  await page.keyboard.press('Escape')
 }
 await dialog.getByRole('button',{name:'开始分析',exact:true}).click()
 for(const [label,value] of Object.entries(values)){
  await expect(dialog.getByRole('heading',{name:label,exact:true})).toBeVisible()
  const input=dialog.getByRole('textbox',{name:label,exact:true})
  if(await input.count())await input.fill(value)
  else{
   await dialog.getByRole('combobox',{name:label,exact:true}).press('Enter')
   await page.getByRole('option',{name:value,exact:true}).click()
  }
  await dialog.getByRole('button',{name:'下一步',exact:true}).click()
 }
 await expect(dialog.getByRole('heading',{name:'人工审阅并确认',exact:true})).toBeVisible()
 for(const text of ['已阅读来源材料并区分事实与假设','已记录未知问题和证据限制','输出与来源一致，范围和标准已人工核对'])await dialog.getByText(text,{exact:true}).click()
 await dialog.getByRole('button',{name:'确认并保存',exact:true}).click()
 await expect(dialog).not.toBeVisible()
}
test('browser completes no-LLM evidence-to-next-change workflow',async({page,request})=>{
 const errors:string[]=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.goto('/')
 await expect(page.getByRole('heading',{name:'项目',exact:true})).toBeVisible()
 await page.screenshot({path:'test-results/01-projects.png',fullPage:true})
 await page.getByRole('button',{name:'＋ 新建项目',exact:true}).click()
 await page.getByText('教学案例',{exact:true}).click()
 const projectName='Browser acceptance '+Date.now()
 await page.getByRole('textbox',{name:'项目名称',exact:true}).fill(projectName)
 await page.getByRole('button',{name:'创建项目',exact:true}).click()
 await expect(page.getByRole('heading',{name:projectName,exact:true})).toBeVisible()
 const projects=await (await request.get('/api/projects')).json()
 const p=projects.find((p:any)=>p.name===projectName)
 const before=await (await request.get('/api/projects/'+p.id+'/artifacts')).json()
 expect(before.every((o:any)=>o.kind==='Evidence')).toBe(true)
 await analyze(page,'理解项目',[],{'利益相关者':'学生\n活动负责人','系统边界':'校内活动报名','核心业务对象':'用户\n活动\n报名','当前流程':'查询活动、报名、导出名单','已知约束':'容量按座位设置','待确认问题':'集中报名时有哪些运行差异'})
 await nav(page,'问题与证据')
 await analyze(page,'分析证据',['原始证据 · operation-records.csv','原始证据 · user-feedback.md'],{
  '问题标题':'报名记录与容量不一致','实际发生了什么':'容量30，记录34','谁受到影响':'学生和现场组织人员','当前状态':'出现名单超额','期望状态及依据':'名单不超过现场容量','证据是否充分、还缺少什么':'需结合并发测试确认条件','影响及严重程度':'现场座位不足'})
 await nav(page,'需求与规格')
 const requirement={'规格标题':'报名容量规格','用户需求':'可靠报名','功能需求':'容量内报名','质量要求':'多人同时操作时保持一致','业务规则':'人数不得超过容量','约束':'保留认证和取消行为','成功标准':'并发测试不超额','为什么值得变更':'原始记录显示现场人数异常','提案决策':'GO'}
 await analyze(page,'从已确认问题形成规格',['已确认问题 · 报名记录与容量不一致'],requirement)
 await nav(page,'工程意图')
 const contract={'意图标题':'报名容量合同','目标':'报名人数不超过容量','允许路径（逐行 glob）':'enrollment.py','保护路径（逐行 glob）':'auth.py','必须保持的行为':'登录、取消报名','不变量':'人数不超过容量','验收标准':'并发42次不超过30',
 '保护行为测试（每行 JSON 参数数组）':'["{python}","-m","unittest","discover","-s","tests"]',
 '验收测试（每行 JSON 参数数组）':'["{python}","-c","from enrollment import Activity; from concurrent.futures import ThreadPoolExecutor; a=Activity(30); pool=ThreadPoolExecutor(42); list(pool.map(a.enroll,map(str,range(42)))); assert len(a.members)<=30"]',
 '现场指标目标，例如 actual <= 30':'actual <= 30'}
 await analyze(page,'设计工程意图',['规格 · 报名容量规格'],contract)
 await page.screenshot({path:'test-results/02-intent-contract.png',fullPage:true})
 await nav(page,'变更与验证')
 await analyze(page,'检查方法',['工程意图 · 报名容量合同'],{
 '检查计划标题':'报名检查','范围检查':'Git diff 对比两次提交','回归测试与保护行为对应':'基础测试覆盖登录和取消','验收测试与不变量对应':'42次并发操作验证容量','追溯检查':'规格来源问题、问题来源运行记录'})
 await page.getByRole('combobox',{name:'变更工程意图'}).press('Enter')
 await page.getByRole('option',{name:'报名容量合同',exact:true}).click()
 await page.getByRole('button',{name:'开始软件变更',exact:true}).click()
 await expect(page.getByRole('button',{name:'提交变更进行验证',exact:true})).toBeVisible()
 // Simulated external developer; no fixture solutions are loaded by the application.
 const path=join(p.repository,'enrollment.py')
 let code=readFileSync(path,'utf8').replace('import time','import time\nimport threading')
 code=code.replace('self.members = set()','self.members = set()\n        self._lock = threading.Lock()')
 code=code.replace('    def enroll(self, user):','    def enroll(self, user):\n        with self._lock:\n            return self._enroll(user)\n\n    def _enroll(self, user):')
 writeFileSync(path,code)
 execFileSync('git',['add','enrollment.py'],{cwd:p.repository})
 execFileSync('git',['-c','user.name=Test','-c','user.email=test@local','commit','-m','External developer change'],{cwd:p.repository})
 await page.getByRole('button',{name:'提交变更进行验证',exact:true}).click()
 await page.getByRole('button',{name:'执行验证',exact:true}).click()
 await expect(page.getByRole('heading',{name:'Git and tests: PASS',exact:true})).toBeVisible({timeout:30000})
 await page.screenshot({path:'test-results/03-verification.png',fullPage:true})
 await nav(page,'效果评估')
 await page.getByRole('button',{name:'＋ 录入运行证据',exact:true}).click()
 await page.getByRole('combobox',{name:'对应验证'}).press('Enter')
 await page.getByRole('option',{name:/Git and tests: PASS/}).click()
 await page.getByRole('textbox',{name:'运行证据标题'}).fill('After operation')
 await page.getByRole('textbox',{name:'观察记录'}).fill('当前30人，满员提示仍不明确')
 await page.getByRole('textbox',{name:'指标 JSON'}).fill('{"actual":30}')
 await page.getByRole('button',{name:'保存运行证据',exact:true}).click()
 await analyze(page,'评估现场效果',['确定性验证 · Git and tests: PASS','运行证据 · After operation'],{
 '评估标题':'现场效果复盘','效果差距与证据充分性':'本次运行未出现超额','新问题候选（可留空）':'失败信息不明确','人工确认下一步':'ADJUST','决策依据':'新反馈需要下一轮分析'})
 await page.screenshot({path:'test-results/04-outcome.png',fullPage:true})
 await nav(page,'问题与证据')
 await expect(page.getByRole('heading',{name:'失败信息不明确',exact:true})).toBeVisible()
 await analyze(page,'分析证据',['运行证据 · After operation','待确认新问题 · 失败信息不明确'],{
 '问题标题':'报名失败提示不清楚','实际发生了什么':'满员时只有失败提示','谁受到影响':'申请报名的学生','当前状态':'无法区分失败原因','期望状态及依据':'能够理解失败原因','证据是否充分、还缺少什么':'需补充不同失败场景','影响及严重程度':'重复尝试'})
 await nav(page,'需求与规格')
 await analyze(page,'从已确认问题形成规格',['已确认问题 · 报名失败提示不清楚'],{...requirement,'规格标题':'提示反馈规格','功能需求':'区分失败原因'})
 await nav(page,'工程意图')
 await analyze(page,'设计工程意图',['规格 · 提示反馈规格'],{...contract,'意图标题':'反馈信息合同'})
 await nav(page,'变更与验证')
 await page.getByRole('combobox',{name:'变更工程意图'}).press('Enter')
 await page.getByRole('option',{name:'反馈信息合同',exact:true}).click()
 await page.getByRole('button',{name:'开始软件变更',exact:true}).click()
 await expect(page.getByRole('button',{name:'提交变更进行验证',exact:true})).toBeVisible()
 const objects=await (await request.get('/api/projects/'+p.id+'/artifacts')).json()
 expect(objects.filter((o:any)=>o.kind==='ChangeRecord')).toHaveLength(2)
 const evaluation=objects.find((o:any)=>o.kind==='EngineeringEvaluation')
 expect(evaluation.data.implementation_result).toBe('PASS')
 expect(evaluation.data.field_outcome).toBe('PASS')
 expect(objects.filter((o:any)=>o.kind==='Problem')).toHaveLength(2)
 await page.getByRole('button',{name:'查看追溯链',exact:true}).click()
 await expect(page.getByRole('heading',{name:'项目追溯链',exact:true})).toBeVisible()
 await page.screenshot({path:'test-results/05-traceability.png',fullPage:true,animations:'disabled'})
 expect(errors).toEqual([])
})
