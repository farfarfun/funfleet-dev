const assert=require('node:assert/strict');
const {chromium,firefox}=require('playwright-core');
const {spawn}=require('node:child_process');
const {randomUUID}=require('node:crypto');
const {mkdtempSync,symlinkSync,rmSync}=require('node:fs');
const {tmpdir}=require('node:os');
const {join,resolve}=require('node:path');
const origin='http://127.0.0.1:7310';
const user=randomUUID(),runner=randomUUID(),id=randomUUID();

async function api(path,body,token=user){
  const res=await fetch(origin+'/api/v1/'+path,{method:body?'POST':'GET',
    headers:{authorization:'Bearer '+token,'content-type':'application/json'},body:body&&JSON.stringify(body)});
  assert.ok(res.ok,path+' '+res.status);
  return res.json();
}
async function login(page){
  await page.goto(origin+'/?hub='+encodeURIComponent(origin)+'&token='+user);
  await page.locator('flt-semantics-placeholder').evaluate(el=>el.click());
  await page.getByRole('button',{name:'连接 Hub'}).click();
  await page.getByText('会话控制台').first().waitFor();
}
async function check(){
  const dir=mkdtempSync(join(tmpdir(),'fleet-read-'));
  symlinkSync(resolve('apps/funfleet-client/build/web'),join(dir,'web'),'dir');
  const hub=spawn(resolve('target/debug/funfleet'),['hub'],{cwd:dir,env:{
    FUNFLEET_TOKEN:user,FUNFLEET_RUNNERS:JSON.stringify({test:runner})
  },stdio:'inherit'});
  const browsers=[],pages=[];
  try{
    for(let i=0;i<100;i++){
      if((await fetch(origin+'/health').catch(()=>null))?.ok)break;
      await new Promise(r=>setTimeout(r,100));
    }
    const poll={agents:['codex'],busy:false};
    await api('poll',poll,runner);
    await api('sessions',{id,machine:'test',agent:'codex',title:'receipt-fixture',prompt:'receipt-fixture'});
    assert.equal((await api('poll',poll,runner)).id,id);
    await api('poll',{...poll,report:{id,success:true,output:'first reply',resume:randomUUID()}},runner);
    const current=async()=>(await api('fleet?exact='+id)).sessions[0];
    const row=await current();
    assert.equal(row.unread,1);

    for(const engine of [chromium,firefox]){
      const browser=await engine.launch();
      browsers.push(browser);
      const page=await browser.newPage({viewport:{width:1440,height:960}});
      page.setDefaultTimeout(15000);
      pages.push(page);
      await login(page);
      await page.getByRole('button',{name:/● receipt-fixture/}).waitFor();
    }
    const [reader,observer]=pages;
    const url=origin+'/api/sessions/'+id+'/read-state';
    await reader.route(url,route=>route.fulfill({status:503}));
    const failed=reader.waitForResponse(res=>res.url()===url && res.status()===503);
    await reader.keyboard.press('Control+g');
    await failed;
    assert.equal((await current()).unread,1);
    const cached=()=>Object.keys(localStorage).some(key=>key.includes('read:')&&key.includes(location.origin));
    await reader.waitForFunction(cached);
    assert.equal(await observer.evaluate(cached),false);
    await reader.unroute(url);
    const replay=reader.waitForResponse(res=>res.url()===url && res.status()===200);
    await login(reader);
    await replay;
    const unread=observer.getByRole('button',{name:/● receipt-fixture/});
    await unread.waitFor({state:'hidden'});
    assert.equal((await current()).unread,0);
    assert.equal((await current()).readState.readRevision,row.contentRevision);
    await api('sessions/'+id,{unread:true});
    await unread.waitFor();
    let automatic=0;
    observer.on('request',req=>{if(req.url()===url && req.method()==='PUT')automatic++});
    await observer.keyboard.press('Control+g');
    await observer.getByRole('group',{name:'done',exact:true}).waitFor();
    const refreshed=observer.waitForResponse(res=>new URL(res.url()).searchParams.get('thread')===id);
    await observer.getByRole('button',{name:'刷新',exact:true}).click();
    await refreshed;
    await unread.waitFor();
    assert.equal(automatic,0);
    assert.equal((await current()).readState.manualUnread,true);
    console.log('Hub, Chromium and Firefox synchronized receipts; private context replay preserved manual unread');
  }catch(error){
    for(const page of pages)console.error((await page.locator('body').ariaSnapshot()).replaceAll(user,'[redacted]').slice(0,1500));
    throw error;
  }finally{
    for(const b of browsers)await b.close();
    hub.kill();
    rmSync(dir,{recursive:true,force:true});
  }
}
check().catch(error=>{console.error(error);process.exitCode=1;});
