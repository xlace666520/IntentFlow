import {defineConfig} from '@playwright/test'
export default defineConfig({
 testDir:'e2e',timeout:180000,workers:1,
 use:{baseURL:process.env.INTENTFLOW_TEST_URL||'http://127.0.0.1:8766',headless:true,launchOptions:{executablePath:process.env.CHROME_EXECUTABLE_PATH},actionTimeout:15000,viewport:{width:1440,height:1000},screenshot:'only-on-failure',trace:'retain-on-failure'},
 reporter:[['list'],['html',{open:'never'}]]
 ,webServer:process.env.INTENTFLOW_TEST_URL?undefined:{command:'..\\..\\.venv\\Scripts\\python.exe -m uvicorn tests.v10.mock_ai_server:app --app-dir ../.. --host 127.0.0.1 --port 8766',url:'http://127.0.0.1:8766/api/health',reuseExistingServer:false,timeout:30000}
})
