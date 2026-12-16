import {test,expect} from '@playwright/test';

test('V3 grouped navigation searches and preserves legacy content',async({page})=>{
 await page.goto('/');
 await page.getByRole('button',{name:'Model Engineering',exact:true}).click();
 await expect(page.getByRole('button',{name:'Mini Transformer',exact:true})).toBeHidden();
 await page.getByLabel('메뉴 검색').fill('Mini Transformer');
 await page.getByRole('button',{name:'Mini Transformer',exact:true}).click();
 await expect(page.getByRole('heading',{name:'Mini Transformer',exact:true}).first()).toBeVisible();
 await expect(page.getByRole('button',{name:'실제 API 실행',exact:true})).toBeDisabled();
 await page.getByLabel('메뉴 검색').fill('Model Registry');
 await page.getByRole('button',{name:'Model Registry',exact:true}).click();
 await expect(page.getByRole('heading',{name:'공개 모델 등록'})).toBeVisible();
});

test('V3 actual architecture and microphone consent states',async({page})=>{
 test.skip(!process.env.FORGE_E2E_API_KEY,'Explicit local V3 backend required');
 await page.goto('/');
 await page.getByLabel('API Key',{exact:true}).fill(process.env.FORGE_E2E_API_KEY!);
 await page.getByRole('button',{name:'Mini Transformer',exact:true}).click();
 await page.getByRole('button',{name:'실제 API 실행',exact:true}).click();
 await expect(page.locator('.v3-result')).toContainText('109056');
 await page.screenshot({path:'../docs/screenshots/v3-transformer.png',fullPage:true});
 await page.getByRole('button',{name:'Voice AI',exact:true}).click();
 await expect(page.getByRole('button',{name:'마이크 연결',exact:true})).toBeDisabled();
 // No microphone permission or audio capture is requested by this test.
});
