import {test,expect} from '@playwright/test';

test('V4 real engine token visualization and resource cleanup',async({page})=>{
 test.skip(!process.env.FORGE_E2E_API_KEY,'Explicit loopback V4 backend required');
 await page.goto('/');
 await page.getByLabel('API Key',{exact:true}).fill(process.env.FORGE_E2E_API_KEY!);
 await page.getByRole('button',{name:'Token Visualizer',exact:true}).click();
 await page.getByRole('button',{name:'교육용 Tiny 로드',exact:true}).click();
 await expect(page.getByRole('status').filter({hasText:'모델 로드됨'})).toBeVisible();
 await page.getByLabel('Engine max tokens').fill('4');
 await page.getByRole('button',{name:'실제 스트리밍 생성',exact:true}).click();
 await expect(page.getByText(/상태 COMPLETED/)).toBeVisible();
 await expect(page.getByText(/완료 시 KV Cache: 0 bytes/)).toBeVisible();
 await expect(page.locator('.token-strip button')).toHaveCount(4);
 await expect(page.getByRole('button',{name:'결과 JSON 저장',exact:true})).toBeEnabled();
 await page.screenshot({path:'../docs/screenshots/v4-token-visualizer.png',fullPage:true});
 await page.getByRole('button',{name:'모델 언로드',exact:true}).click();
 await expect(page.getByRole('status').filter({hasText:'모델 언로드됨'})).toBeVisible();
});
