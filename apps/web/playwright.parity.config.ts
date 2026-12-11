import {defineConfig} from '@playwright/test'
export default defineConfig({
 testDir:'e2e',testMatch:'v34-parity.spec.ts',timeout:120000,workers:1,
 outputDir:'../../tmp/v40-v34-parity/matrix-results',
 snapshotPathTemplate:'../../tmp/v40-v34-parity/matrix-reference/{testName}/{arg}{ext}',
 use:{headless:true,launchOptions:{args:['--disable-lcd-text']},locale:'zh-CN',timezoneId:'Asia/Shanghai',deviceScaleFactor:1,
   actionTimeout:15000,screenshot:'only-on-failure',trace:'retain-on-failure'},
 expect:{toHaveScreenshot:{threshold:0.1,maxDiffPixelRatio:0.001,animations:'disabled'}},
 reporter:[['list'],['json',{outputFile:'../../tmp/v40-v34-parity/matrix-report.json'}]],
})
