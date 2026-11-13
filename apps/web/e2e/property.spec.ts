import {test,expect} from '@playwright/test'
import {execFile} from 'node:child_process'
import {promisify} from 'node:util'
import {fileURLToPath} from 'node:url'
const execute=promisify(execFile)

test('同一物业项目完成四轮32阶段、主动填写、分轮样例、代码提交和真实运行',async({},testInfo)=>{
 test.setTimeout(420000)
 const script=fileURLToPath(new URL('./support/property-four-rounds.cjs',import.meta.url))
 const output=testInfo.outputPath('four-round-evidence')
 const result=await execute(process.execPath,[script],{timeout:400000,maxBuffer:2_000_000,env:{...process.env,INTENTFLOW_TEST_URL:String(testInfo.project.use.baseURL),INTENTFLOW_UI_EVIDENCE_DIR:output}})
 await testInfo.attach('four-round-console',{body:result.stdout,contentType:'text/plain'})
 expect(result.stdout).toContain('全部四轮32阶段')
})
