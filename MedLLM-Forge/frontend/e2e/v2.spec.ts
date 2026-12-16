import {test,expect} from '@playwright/test';

test('V2 menus preserve disconnected states and do not invent GPU metrics',async({page})=>{
  await page.goto('/');
  await page.getByRole('button',{name:'Serving Inspector',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Serving Inspector',exact:true}).first()).toBeVisible();
  await expect(page.getByRole('button',{name:'실행 / 조회',exact:true})).toBeDisabled();
  await page.getByRole('button',{name:'KV Cache Simulator',exact:true}).click();
  await expect(page.getByText('이론값 · 교육용 시뮬레이션',{exact:true})).toBeVisible();
});

test('V2 live API calculates cache blocks and exposes owned traces',async({page})=>{
  const requests:string[]=[];page.on('request',request=>requests.push(request.url()));
  test.skip(!process.env.FORGE_E2E_API_KEY,'Explicit running local backend required');
  await page.goto('/');
  await page.getByLabel('API Key',{exact:true}).fill(process.env.FORGE_E2E_API_KEY!);
  await page.getByRole('button',{name:'KV Cache Simulator',exact:true}).click();
  await page.getByRole('button',{name:'실행 / 조회',exact:true}).click();
  await expect(page.getByRole('heading',{name:'KV Cache Block Allocation'})).toBeVisible();
  await expect(page.locator('.cache-grid > div')).toHaveCount(57);
  await page.getByRole('button',{name:'Observability',exact:true}).click();
  await page.getByRole('button',{name:'실행 / 조회',exact:true}).click();
  await expect(page.getByRole('heading',{name:/Request Waterfall/})).toBeVisible();
  expect(requests.some(url=>url.endsWith('v2undefined'))).toBe(false);
});
