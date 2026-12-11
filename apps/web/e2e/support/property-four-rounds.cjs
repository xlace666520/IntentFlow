const {chromium,expect}=require('@playwright/test');
const fs=require('node:fs'),path=require('node:path');
const ORIGIN=process.env.INTENTFLOW_TEST_URL||'http://127.0.0.1:8766',OUT=process.env.INTENTFLOW_UI_EVIDENCE_DIR||path.join(__dirname,'../../test-results/four-round-evidence');fs.mkdirSync(OUT,{recursive:true});
(async()=>{
 const executablePath=process.env.CHROME_EXECUTABLE_PATH;
 const browser=await chromium.launch({headless:true,...(executablePath?{executablePath}:{})});const page=await browser.newPage({viewport:{width:1440,height:1000}});page.setDefaultTimeout(25000);
 const errors=[],checks=[],rounds=[];page.on('pageerror',e=>errors.push(e.message));let project;
 const log=(s)=>{checks.push(s);console.log(s)};
 const idle=async()=>{await expect(page.locator('main[aria-busy]')).toHaveAttribute('aria-busy','false');await expect(page.locator('.el-loading-mask:visible')).toHaveCount(0)};
 try{
  await page.goto(ORIGIN);await page.getByRole('button',{name:'创建自己的项目',exact:true}).click();
  let dialog=page.getByRole('dialog').filter({hasText:'你想从哪里开始'});
  await dialog.getByRole('textbox',{name:'项目名称',exact:true}).fill('四轮页面完整验收 '+Date.now());
  await dialog.locator('textarea').first().fill('按四轮完成物业报修改进、证据分析、代码修改、验证和维护恢复。');
  await dialog.getByRole('button',{name:'创建并进入第 1 轮',exact:true}).click();await expect(dialog).not.toBeVisible();await idle();
  const location=await page.evaluate(()=>JSON.parse(sessionStorage.getItem('intentflow:location')));project=(await (await page.request.get(ORIGIN+'/api/projects')).json()).find(p=>p.id===location.projectId);const BASE=ORIGIN+'/api/projects/'+project.id;
  expect(project.details.teaching_mode).toBeTruthy();log('通过新建表单创建独立物业项目');
  const labels=['项目理解','问题与证据','需求与原型','工程设计','代码变更','验证与复验','运行评估','过程复盘'];
  const stages=['project-context','problem-evidence','specification','engineering-intent','software-change','verification','runtime-outcome','next-change'];
  const tasks=['提交和人工派单形成核心闭环','负责人和维修结果展示','预计联系安排与时间权限规则','取消返修和旧工单恢复保护'];
  async function stage(index){await expect(page.locator('.breadcrumb')).toContainText(labels[index]);await idle();await expect(page.locator('.teaching-learning')).toContainText('第'+round+'轮');const learningPanel=page.locator('.teaching-learning');await learningPanel.getByRole('button',{name:'查看示例',exact:true}).click();const sample=page.getByRole('dialog').filter({hasText:'内置作答样例'});await expect(sample).toContainText(`第${round}轮`);await expect(sample).toContainText(labels[index]);await sample.getByRole('button',{name:'关闭示例',exact:true}).click();await expect(sample).not.toBeVisible();await page.screenshot({path:path.join(OUT,`r${round}-s${index+1}.png`),fullPage:true});log(`第${round}轮第${index+1}阶段：${labels[index]}`)}
  async function learning(index,repeat=false){const panel=page.locator('.teaching-learning');if(!await panel.locator('.learning-answer').evaluate(el=>el.open))await panel.getByText('主观题作答与批改',{exact:true}).click();
   await panel.getByLabel('我的判断',{exact:true}).fill(`本轮围绕${tasks[round-1]}开展改进，保留上一轮有效能力，并依据本轮材料明确新增范围与需要验证的假设。`);
   await panel.getByLabel('证据与判断的对应关系',{exact:true}).fill(`第${round}轮独立任务书和验收材料支持${tasks[round-1]}，需要将材料事实与当前提交的实际行为对照。`);
   await panel.getByLabel('我的反思与下一步',{exact:true}).fill('因为教学材料只提供场景和规则，需要通过当前提交的测试及业务运行核对；真实用户效果、长期运行和生产能力仍未观察。');
   await panel.locator('.citation-details > summary').click();await panel.getByLabel('起始行',{exact:true}).fill('5');await panel.getByLabel('结束行',{exact:true}).fill('5');
   await panel.getByLabel('引用理由',{exact:true}).fill('该段材料说明本轮任务范围，支持当前判断并提示需要实际核对代码行为。');await panel.getByRole('button',{name:'添加证据引用',exact:true}).click();
   await panel.getByRole('button',{name:'保存本阶段学习记录',exact:true}).click();await expect(panel).toContainText('本阶段学习记录已保存');
   await panel.getByRole('button',{name:'提交案例批改',exact:true}).click();await expect(panel.locator('.learning-feedback')).toContainText('第1次提交');
   if(repeat){await panel.getByLabel('我的反思与下一步',{exact:true}).fill('修改后补充了证据位置与验证方法：应将本轮新增测试和前轮回归分别核对，不能根据模拟材料声称真实业务收益已经改善。');await panel.getByRole('button',{name:'提交案例批改',exact:true}).click();await expect(panel.locator('.learning-feedback')).toContainText('第2次提交');await expect(panel.locator('.learning-feedback')).toContainText('前次');}await panel.getByText('主观题作答与批改',{exact:true}).click();
  }
  async function openReview(){const opening=await page.locator('.coach-progress').getByRole('button').first().innerText();await page.locator('.coach-progress').getByRole('button').first().click();const d=page.getByRole('dialog').filter({hasText:'确认质量'});await expect(d).toBeVisible();if(!opening.includes('继续审阅')){for(const input of await d.locator('.review-fields input:not([type=checkbox]),.review-fields textarea').all())await expect(input).toHaveValue('');for(const box of await d.locator('.review-fields input[type=checkbox]').all())await expect(box).not.toBeChecked();log('新表单全部留空，未自动套入候选')}await expect(d.getByRole('button',{name:'查看本轮工程约定',exact:true})).toHaveCount(0);await expect(d.locator('.student-reference')).toHaveCount(0);await expect(d.getByText('查看写法示例',{exact:true})).toHaveCount(0);const walk=d.locator('.analysis-walkthrough');await walk.getByRole('button',{name:'形成答案',exact:true}).click();await expect(walk).toContainText('组织你的答案');await expect(walk.locator('.analysis-answer')).toHaveCount(0);await d.getByRole('button',{name:'补充空白字段',exact:true}).click();await expect(d.locator('.review-fields input').first()).not.toHaveValue('');return d}
  async function accept(d){for(const c of await d.locator('.review-check-panel .el-checkbox').all())if(!await c.getByRole('checkbox').isChecked())await c.click();await d.getByRole('button',{name:'确认并进入下一步',exact:true}).click();await expect(d).not.toBeVisible();await idle()}
  let round;
  for(round=1;round<=4;round++){
   if(round===3){
    const option=process.env.INTENTFLOW_DECISION_OPTION||'A';
    const panel=page.getByRole('dialog',{name:'选择第三轮联系安排方案',exact:true});
    const title={A:'展示预计联系时间',B:'增加改约记录',C:'增加逾期人工复核'}[option];
    await panel.getByLabel('方案'+option+' '+title,{exact:true}).check();
    await panel.getByLabel('选择理由',{exact:true}).fill('根据本轮材料比较范围与投入，选择方案'+option+'，并通过当前提交检验联系安排及后续维护。');
    await panel.getByLabel('方案依据材料',{exact:true}).selectOption({index:1});
    await panel.getByLabel('引用起始行',{exact:true}).fill('5');await panel.getByLabel('引用结束行',{exact:true}).fill('5');
    await panel.getByRole('button',{name:'预览方案后果',exact:true}).click();
    await expect(panel.locator('.decision-preview')).toBeVisible();
    await panel.getByLabel('已核对方案范围、投入及后续维护任务',{exact:true}).check();
    await panel.getByRole('button',{name:'确认并应用方案',exact:true}).click();
    await expect(panel).not.toBeVisible();await expect(page.locator('.decision-summary')).toContainText('当前方案：'+option);await idle();
    log('通过页面选择并应用方案'+option);
   }

   const evidence=await (await page.request.get(BASE+'/artifacts')).json();expect(evidence.every(a=>a.data.teaching_round===round)).toBeTruthy();
   if(round===1){await page.locator('.iteration-roadmap button').filter({hasText:'第 3 轮'}).click();await expect(page.locator('#iteration-preview')).toContainText('尚未开放');await expect(page.locator('main > .el-alert--error')).toHaveCount(0);await page.locator('.iteration-roadmap button').filter({hasText:'第 1 轮'}).click();}
   for(let index=0;index<2;index++){await stage(index);await learning(index,index===0);dialog=await openReview();await accept(dialog)}
   await stage(2);await learning(2);dialog=await openReview();await dialog.getByRole('button',{name:'保存草稿并去体验',exact:true}).click();await expect(dialog).not.toBeVisible();await idle();
   await page.getByRole('button',{name:'按当前草稿开始角色体验',exact:true}).click();await expect(page.locator('.prototype-tutor')).toBeVisible();
   const state=await (await page.request.get(BASE+'/property')).json();const session=state.drafts.filter(d=>d.kind==='PROPERTY_PROTOTYPE').at(-1);const count=session.content.steps.length;expect(count).toBeGreaterThan(0);
   for(let i=0;i<count;i++){await expect(page.locator('.prototype-tutor')).toContainText(`第 ${round} 轮体验 ${i+1} / ${count}`);await page.locator('.prototype-tutor textarea').fill('按本轮当前角色和前置状态预测，合法操作允许，越权或无效输入应拒绝。');await page.getByRole('button',{name:'按预测执行本步',exact:true}).click();await idle();}
   await expect(page.locator('.prototype-tutor')).toHaveCount(0);await page.getByPlaceholder('至少10字，说明观察、差异、修改或保留理由').fill(`本轮体验聚焦${tasks[round-1]}；正常及拒绝路径与需求相符，保留权限、状态和数据保护规则。`);await page.getByRole('button',{name:'保存本版体验发现',exact:true}).click();
   dialog=await openReview();await accept(dialog);await expect(page.locator('.breadcrumb')).toContainText('工程设计');await page.waitForTimeout(400);await expect(page.locator('.breadcrumb')).toContainText('工程设计');log(`第${round}轮增量体验${count}步完成，需求确认未回跳`);
   await stage(3);await learning(3);dialog=await openReview();await expect(dialog.getByRole('textbox',{name:'意图标题',exact:true})).not.toHaveValue('');
   if(round===1){await dialog.getByRole('button',{name:'暂存并关闭',exact:true}).click();await expect(dialog).not.toBeVisible();await page.reload();await idle();dialog=await openReview();await expect(dialog.getByRole('textbox',{name:'意图标题',exact:true})).not.toHaveValue('');log('服务器草稿保存、刷新和恢复通过');}
   await accept(dialog);
   await stage(4);await learning(4);await page.locator('.coach-progress').getByRole('button').first().click();await idle();
   await page.getByRole('button',{name:'查看本轮参考修改',exact:true}).click();await expect(page.locator('.code-preview pre')).not.toBeEmpty();await page.getByRole('button',{name:'应用并创建本地提交',exact:true}).click();await expect(page.locator('.code-change-workspace')).toContainText('已创建本地提交');await idle();const history=page.locator('.code-generation-records');await history.locator('summary').first().click();await expect(history.locator('.code-record-attempts')).toHaveCount(0);await expect(history).toContainText('参考方案');await expect(history).toContainText('已应用');
   await page.getByRole('region',{name:'物业分轮实践',exact:true}).getByRole('button',{name:'登记最终提交',exact:true}).click();await expect(page.getByRole('region',{name:'物业分轮实践',exact:true})).toContainText('已登记：');await idle();await page.getByRole('button',{name:'进入验证与复验',exact:true}).click();
   await stage(5);await learning(5);await page.locator('.coach-progress').getByRole('button',{name:'执行确定性验证',exact:true}).click();await page.getByRole('dialog').filter({hasText:'确定性验证'}).getByRole('button',{name:'执行验证',exact:true}).click();await expect(page.locator('.breadcrumb')).toContainText('运行评估',{timeout:60000});await idle();
   await stage(6);await learning(6);
   const replayResponse=page.waitForResponse(response=>response.request().method()==='POST'&&response.url()===BASE+'/property/replay');
   await page.getByRole('button',{name:'执行并保存业务运行记录',exact:true}).click();
   const executed=await replayResponse;expect(executed.ok(),await executed.text()).toBe(true);
   const runtimeRecord=await executed.json();expect(runtimeRecord.data.metrics.core_closed).toBe(1);
   await idle();await expect(page.getByRole('region',{name:'物业分轮实践',exact:true})).toContainText('核心闭环完成数');dialog=await openReview();await accept(dialog);
   await stage(7);await learning(7);await expect(page.getByRole('region',{name:'物业分轮实践',exact:true})).not.toContainText('未满足');await page.getByPlaceholder('至少20字，说明成果、证据、限制与后续计划').fill(`第${round}轮完成${tasks[round-1]}，固定提交的测试和受控业务运行有记录，前轮能力继续保留。真实用户长期效果尚待观察。`);await page.getByRole('button',{name:'确认总结并结束本轮',exact:true}).click();await expect(page.getByRole('region',{name:'物业分轮实践',exact:true})).toContainText('本轮已完成并冻结');await idle();
   const roundState=await (await page.request.get(BASE+'/property/rounds')).json();const snapshot=roundState.rounds[round-1];expect(snapshot.status).toBe('COMPLETED');expect(snapshot.snapshot.code_commit).toBeTruthy();rounds.push({round,steps:8,prototype_steps:count,commit:snapshot.snapshot.code_commit,checks:snapshot.snapshot.checks});
   await page.screenshot({path:path.join(OUT,`r${round}-closed.png`),fullPage:true});
   if(round<4){await page.getByRole('button',{name:`开启第 ${round+1} 轮并释放材料`,exact:true}).click();await expect(page.locator('.breadcrumb')).toContainText('项目理解');await idle();await page.reload();await idle();}
  }
  await page.reload();await idle();await page.locator('.iteration-roadmap button').filter({hasText:'第 1 轮'}).click();await expect(page.locator('.frozen-round-preview')).toContainText('第 1 轮已冻结成果');await expect(page.locator('.frozen-round-preview')).toContainText(rounds[0].commit);await expect(page.locator('#iteration-preview .markdown-content')).not.toHaveCount(0);log('第一轮材料、冻结成果和结束提交只读回看通过');await page.locator('.iteration-roadmap button').filter({hasText:'第 4 轮'}).click();await idle();await expect(page.getByRole('region',{name:'物业分轮实践',exact:true})).toContainText('四轮教学任务已完成');await page.locator('.unified-journey button').filter({hasText:'项目理解'}).click();await idle();await expect(page.locator('.coach-progress')).toContainText('查看已完成成果');await page.locator('.coach-progress').getByRole('button').first().click();await expect(page.locator('.completed-stage-result')).toBeVisible();await expect(page.locator('.gate-warning:visible')).toHaveCount(0);const past=page.locator('.past-learning');await past.getByText('回看各轮学习记录',{exact:true}).click();await past.getByLabel('查看轮次').selectOption('1');await past.getByRole('button',{name:'读取该轮记录',exact:true}).click();await expect(past).toContainText('第1轮 · 第2次');log('已完成成果回看和前轮学习历史恢复通过');await page.locator('.unified-journey button').filter({hasText:'过程复盘'}).click();await idle();await page.setViewportSize({width:390,height:844});await page.screenshot({path:path.join(OUT,'mobile-final.png'),fullPage:true});expect(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth+2)).toBe(false);expect(errors).toEqual([]);
  fs.writeFileSync(path.join(OUT,'result.json'),JSON.stringify({status:'PASS',project_id:project.id,checks,rounds,console_errors:errors,source_mode:'manual reference through page; not a live model test'},null,2));log('全部四轮32阶段、页面内提交、回归、运行、学习反馈和刷新恢复通过');
 }catch(e){await page.screenshot({path:path.join(OUT,'failure.png'),fullPage:true});fs.writeFileSync(path.join(OUT,'result.json'),JSON.stringify({status:'FAIL',project_id:project?.id,checks,rounds,console_errors:errors,error:String(e)},null,2));throw e}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
