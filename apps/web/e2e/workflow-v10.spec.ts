import {test,expect,Page,APIRequestContext} from '@playwright/test'
import {execFileSync} from 'node:child_process'
import {mkdirSync,readFileSync,writeFileSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {enterPropertyFixture} from './support/property-fixture'

const values:any={
 context:{'利益相关者':'学生\n活动负责人','系统边界':'校园活动报名','核心模块':'enrollment','仓库结构':'enrollment.py\ntests/','核心业务对象':'活动\n报名','当前流程':'查看、报名、导出','已知约束':'认证行为保持不变','待确认问题':'峰值并发量'},
 problem:{'问题标题':'容量竞争','问题陈述':'并发报名会突破容量','支持证据':'容量30却记录34','受影响区域':'报名模块','待确认问题':'生产并发量','分析依据':'记录与并发复现一致','实际观察到的事实':'容量30记录34','谁受到影响':'学生','实际结果':'发生超额','期望结果及依据':'不超过容量','证据是否充分、还缺少什么':'并发测试可复现','影响及严重程度':'现场座位不足'},
 spec:{'规格标题':'容量规格','用户需求':'可靠报名','功能需求':'人数不超过容量','质量要求':'并发安全','业务规则':'members <= capacity','约束':'认证不变','成功标准':'并发测试通过','为什么值得变更':'已有超额证据','提案决策':'GO'},
 intent:{'意图标题':'容量合同','目标':'原子化容量检查和写入','允许路径（逐行 glob）':'enrollment.py','保护路径（逐行 glob）':'auth.py','必须保持的行为':'认证保持不变','不变量':'人数不超过容量','验收标准':'42次并发不超过30','保护行为测试（每行 JSON 参数数组）':'["{python}","-m","unittest","discover","-s","tests"]','验收测试（每行 JSON 参数数组）':'["{python}","-c","from enrollment import Activity; from concurrent.futures import ThreadPoolExecutor; a=Activity(30); p=ThreadPoolExecutor(42); list(p.map(a.enroll,map(str,range(42)))); assert len(a.members)<=30"]','不变量测试（每行 JSON 参数数组）':'["{python}","-c","from enrollment import Activity; a=Activity(1); assert a.capacity==1"]','待确认问题':'锁竞争','设计依据':'最小变更范围','本轮运行指标目标':'actual <= 30'},
 outcome:{'评估标题':'效果评估','效果差距与证据充分性':'目标已达到','新问题候选（可留空）':'','人工确认下一步':'CLOSE','新问题归属':'OBSERVATION','决策依据':'确定性验证和现场指标均通过'}
}
const enumLabels:Record<string,string>={OBSERVATION:'待观察事项',BACKLOG:'后续积压事项',BLOCKING:'本轮阻断问题',GO:'通过',OBSERVE:'观察',REJECT:'拒绝',CLOSE:'结束',ADJUST:'调整',ROLLBACK:'回退到上一版本'}

async function item(dialog:any,label:string){return dialog.locator('.el-form-item').filter({has:dialog.page().getByText(label,{exact:true})}).first()}
async function review(page:Page,action:string,data:any|null){
 await page.getByRole('button',{name:action,exact:true}).click()
 const dialog=page.getByRole('dialog').filter({hasText:'确认'})
 await expect(dialog).toBeVisible()
 await dialog.getByRole('button',{name:'补充空白字段',exact:true}).click()
 if(data)for(const [label,value] of Object.entries(data)){
   const row=await item(dialog,label)
   if(await row.locator('.el-select').count()){await row.locator('.el-select').click();await page.getByRole('option',{name:enumLabels[String(value)]||String(value),exact:true}).click()}
   else await row.locator('textarea,input').first().fill(String(value))
 }
 for(const box of await dialog.locator('.el-checkbox').all())await box.click()
 await dialog.getByRole('button',{name:'确认并进入下一步'}).click()
 await expect(dialog).not.toBeVisible()
}

async function create(page:Page,request:APIRequestContext,name:string,mode:'case'|'benchmark',ai=false,manifest=''){
 if(mode==='case'){
  const created=await request.post('/api/projects',{data:{
   name,mode:'case',ai_enabled:ai,
   ...(ai?{ai_provider:'bigmodel',ai_model:'glm-4-flash',api_key:'test-key-local-only'}:{})
  }})
  expect(created.status(),await created.text()).toBe(201)
  expect((await created.json()).details.instance_id).toBe('campus-activity-001')
  await enterPropertyFixture(page,{name})
  await expect(page.getByText('项目理解',{exact:true}).first()).toBeVisible()
  return
 }
 await page.goto('/')
 await page.getByRole('button',{name:'创建自己的项目',exact:true}).click()
 const dialog=page.getByRole('dialog').filter({hasText:'创建 IntentFlow 项目'})
 await dialog.getByText('基准案例',{exact:true}).click()
 await dialog.getByRole('textbox',{name:'项目名称'}).fill(name)
 if(manifest)await (await item(dialog,'基准案例清单本地路径')).locator('input').fill(manifest)
 await dialog.getByRole('button',{name:'创建并进入第 1 轮',exact:true}).click()
 await expect(page.getByText('项目理解',{exact:true}).first()).toBeVisible()
}

async function complete(page:Page,request:APIRequestContext,name:string,mode:'case'|'benchmark',ai=false,manifest=''){
 await create(page,request,name,mode,ai,manifest)
 await review(page,'开始项目理解',ai?null:values.context)
 await review(page,'开始问题分析',ai?null:values.problem)
 await review(page,'开始形成需求规格',ai?null:values.spec)
 await review(page,'开始设计工程意图',ai?null:values.intent)
 await page.getByRole('button',{name:mode==='case'?'记录修改前版本，进入示例变更':'记录修改前版本，开始外部变更',exact:true}).click()
 const projects=await (await request.get('/api/projects')).json();const project=projects.find((p:any)=>p.name===name)
 const path=join(project.repository,'enrollment.py');let code=readFileSync(path,'utf8').replace('import time','import time\nimport threading')
 code=code.replace('self.members = set()','self.members = set()\n        self._lock = threading.Lock()').replace('    def enroll(self, user):','    def enroll(self, user):\n        with self._lock:\n            return self._enroll(user)\n\n    def _enroll(self, user):')
 writeFileSync(path,code);execFileSync('git',['add','enrollment.py'],{cwd:project.repository});execFileSync('git',['-c','user.name=E2E','-c','user.email=e2e@local','commit','-m','external fix'],{cwd:project.repository})
 await page.getByRole('button',{name:'修改已提交，进入验证',exact:true}).click();await page.getByRole('button',{name:'执行确定性验证',exact:true}).click();await page.getByRole('button',{name:'执行验证',exact:true}).click()
 await expect(page.getByText('版本与测试：通过',{exact:true})).toBeVisible({timeout:30000})
 await page.getByRole('button',{name:'录入修改后的运行证据',exact:true}).click();const runtime=page.getByRole('dialog').filter({hasText:'录入变更后运行证据'})
 await (await item(runtime,'标题')).locator('input').fill('变更后运行');await (await item(runtime,'观察')).locator('textarea').fill('当前为30人');await runtime.getByRole('button',{name:'添加指标',exact:true}).click();await runtime.getByLabel('指标名称 1',{exact:true}).fill('actual');await runtime.getByLabel('数值 1',{exact:true}).fill('30');await runtime.getByRole('button',{name:'保存运行证据'}).click()
 await review(page,'开始效果评估',ai?null:values.outcome)
 await expect(page.getByRole('heading',{name:'需求变更实践与复盘',exact:true})).toBeVisible()
 const objects=await (await request.get(`/api/projects/${project.id}/artifacts`)).json()
 expect(objects.some((o:any)=>o.kind==='EngineeringEvaluation')).toBe(true)
 expect(objects.find((o:any)=>o.kind==='Verification').data.evidence_matrix.map((x:any)=>x.level)).toEqual(expect.arrayContaining(['L1','L2','L3','L4']))
}

test('Manual Mode completes the eight-step browser workflow',async({page,request})=>{await complete(page,request,'Manual '+Date.now(),'case')})
test('智能模式使用智谱兼容结构化建议和人工确认',async({page,request})=>{await complete(page,request,'智能 '+Date.now(),'case',true)})
test('Benchmark Mode starts only from manifest, repository and visible evidence',async({page,request},testInfo)=>{
 const root=testInfo.outputPath('benchmark');mkdirSync(join(root,'tests'),{recursive:true});writeFileSync(join(root,'enrollment.py'),readFileSync(resolve('..','..','examples','campus-activity-half-finished','enrollment.py')));writeFileSync(join(root,'auth.py'),'def login(): return True\n');writeFileSync(join(root,'tests','test_basic.py'),'import unittest\nclass T(unittest.TestCase):\n def test_ok(self): self.assertTrue(True)\n')
 execFileSync('git',['init','-b','main'],{cwd:root});execFileSync('git',['add','.'],{cwd:root});execFileSync('git',['-c','user.name=E2E','-c','user.email=e2e@local','commit','-m','base'],{cwd:root})
 const manifest=join(root,'manifest.json');writeFileSync(manifest,JSON.stringify({dataset_name:'e2e',instance_id:'visible-1',project_name:'Benchmark',repo_url:root,base_commit:'HEAD',language:'Python',task_type:'bugfix',problem_statement:'Concurrent enrollment exceeds capacity',setup_command:[],test_command:['{python}','-m','unittest','discover','-s','tests'],raw_materials:[{title:'Issue',type:'Issue',content:'capacity 30, observed 34'}],evaluation_only:{gold_patch:'MUST_NOT_LEAK'}}))
 await complete(page,request,'Benchmark '+Date.now(),'benchmark',false,manifest)
})
