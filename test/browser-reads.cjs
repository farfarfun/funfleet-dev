const assert=require('node:assert/strict');
const {chromium,firefox}=require('playwright-core');
const {spawn,execFileSync}=require('node:child_process');
const {randomUUID}=require('node:crypto');
const {mkdtempSync,symlinkSync,rmSync,readFileSync}=require('node:fs');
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
  await page.getByRole('button',{name:'新会话',exact:true}).first().waitFor();
}
async function check(){
  const dir=mkdtempSync(join(tmpdir(),'fleet-read-'));
  symlinkSync(resolve('apps/funfleet-client/build/web'),join(dir,'web'),'dir');
  const hub=spawn(resolve('target/debug/funfleet'),['hub'],{cwd:dir,env:{
    FUNFLEET_MAX_UPLOAD_BYTES:String(10*1024*1024),FUNFLEET_TOKEN:user,FUNFLEET_RUNNERS:JSON.stringify({test:runner})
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
    await observer.getByText('已完成',{exact:true}).waitFor();
    const refreshed=observer.waitForResponse(res=>new URL(res.url()).searchParams.get('thread')===id);
    await observer.getByRole('button',{name:'刷新',exact:true}).click();
    await refreshed;
    await unread.waitFor();
    assert.equal(automatic,0);
    assert.equal((await current()).readState.manualUnread,true);
    for(const page of pages){
      await page.getByRole('button',{name:'会话操作'}).first().click();
      const action=page.getByLabel(/导出会话和草稿/).or(page.getByText(/导出会话和草稿/)).first();
      await action.waitFor();
      const [download,response]=await Promise.all([
        page.waitForEvent('download',{timeout:25000}),
        page.waitForResponse(res=>res.url()===origin+'/api/sessions/'+id+'/export'),
        action.click()
      ]);
      assert.equal(response.status(),200);
      const archive=JSON.parse(readFileSync(await download.path(),'utf8'));
      assert.equal(archive.session.id,id);
      assert.equal(archive.schemaVersion,2);
      assert.equal(archive.messages.at(-1).content.content.data.message,'first reply');
      console.log('Verified session download',page.context().browser().browserType().name());
    }
    // Complete two turns while Firefox cannot read snapshots, then replay the same snapshot twice.
    const refresh=observer.getByRole('button',{name:/^刷新/});
    const done=observer.getByText('已完成',{exact:true});
    const fleet=url=>url.pathname==='/api/v1/fleet' && url.searchParams.get('thread')===id;
    await observer.route(fleet,route=>route.abort('internetdisconnected'));
    const offline=observer.waitForEvent('requestfailed',req=>fleet(new URL(req.url())));
    await refresh.click();
    await offline;
    await observer.getByRole('button',{name:/^发送(?: 发送)?$/,disabled:true}).waitFor();
    const ids=[id];
    for(const prompt of ['offline one','offline two']){
      await api('poll',poll,runner);
      const turn=randomUUID();
      ids.unshift(turn);
      await api('sessions',{id:turn,thread:id,machine:'test',agent:'codex',prompt});
      const job=await api('poll',poll,runner);
      assert.equal(job.id,turn);
      await api('poll',{...poll,report:{id:turn,success:true,output:prompt,resume:job.resume}},runner);
    }
    assert.equal(await done.count(),1);
    await observer.unroute(fleet);
    for(let i=0;i<2;i++){
      const snapshot=observer.waitForResponse(res=>fleet(new URL(res.url())) && res.ok());
      await refresh.click();
      const data=await (await snapshot).json();
      assert.deepEqual(data.messages.map(m=>m.id),ids);
      await done.nth(2).waitFor();
      assert.equal(await done.count(),3);
    }
    console.log('Firefox recovered both missed turns and kept each exactly once');
    await api('poll',poll,runner);
    await reader.getByRole('button',{name:'刷新',exact:true}).click();
    await reader.getByRole('button',{name:'新会话',exact:true}).click();
    const sendState=disabled=>reader.getByRole('button',{name:/^发送(?: 发送)?$/,disabled}).waitFor();
    const rejectStaleTarget=async()=>{
      const response=await fetch(origin+'/api/v1/sessions',{method:'POST',
        headers:{authorization:'Bearer '+user,'content-type':'application/json'},
        body:JSON.stringify({id:randomUUID(),machine:'test',agent:'codex',workspace:'default',prompt:'stale'})});
      assert.equal(response.status,409);
    };
    await sendState(false);
    await reader.getByRole('button',{name:'机器',exact:true}).click();
    // Let the real heartbeat expire. A stale client must also be rejected by the Hub.
    await reader.getByText(/离线/).first().waitFor({timeout:40000});
    await sendState(true);
    await rejectStaleTarget();
    for(const changed of [{agents:['pi']},{workspaces:['docs']}]){
      assert.equal(await api('poll',{...poll,...changed},runner),null);
      const name=changed.agents ? 'test pi' : 'test codex';
      await reader.getByRole('button',{name,exact:true}).waitFor();
      await sendState(true);
      await rejectStaleTarget();
      assert.equal(await api('poll',poll,runner),null);
      await sendState(false);
    }
    console.log('Verified offline, changed agents and workspaces, and recovery before sending');
    const payload=Buffer.alloc(9*1024*1024,65);
    payload.write('last chunk',payload.length-10);
    const [chooser]=await Promise.all([reader.waitForEvent('filechooser'),
      reader.getByRole('button',{name:'添加附件'}).click()]);
    await chooser.setFiles({name:'large.txt',mimeType:'text/plain',buffer:payload});
    await reader.getByLabel(/large.txt/).or(reader.getByText('large.txt')).first().waitFor();
    await api('poll',poll,runner);
    // Fail the second chunk once. Retrying must keep the attachment without another file selection.
    await reader.route(url=>url.pathname.endsWith('/chunk') && url.searchParams.get('index')==='1',
      route=>route.fulfill({status:503}),{times:1});
    const [aborted]=await Promise.all([
      reader.waitForResponse(res=>res.url().endsWith('/abort')),
      reader.getByRole('button',{name:/^发送(?: 发送)?$/}).click()]);
    assert.equal(aborted.status(),200);
    await reader.getByText(/未确认提交/).first().waitFor();
    assert.equal(await api('poll',poll,runner),null);
    const chunks=[];
    reader.on('response',res=>{if(res.url().includes('/chunk?index='))chunks.push(res.status());});
    const [created]=await Promise.all([
      reader.waitForResponse(res=>res.request().method()==='POST' && res.url()===origin+'/api/v1/sessions',{timeout:60000}),
      reader.getByRole('button',{name:/^发送(?: 发送)?$/}).click()]);
    assert.equal(created.status(),200);
    assert.deepEqual(chunks,[200,200,200]);
    const delivery=await api('poll',poll,runner);
    assert.notEqual(delivery.id,id);
    assert.equal(delivery.files[0].name,'large.txt');
    assert.ok(Buffer.from(delivery.files[0].data,'base64').equals(payload));
    console.log('Chromium 9 MiB first-message upload verified at Runner poll');
    const native=randomUUID();
    await api('poll',{...poll,report:{id:delivery.id,success:true,output:'web answer',resume:native}},runner);
    const reply=JSON.parse(execFileSync(resolve('target/debug/funfleet'),
      ['codex','resume',native,'--prompt','continued in CLI','--json'],
      {env:{FUNFLEET_TOKEN:user,FUNFLEET_RUNNER_TOKEN:runner},timeout:15000}));
    assert.equal(reply.thread,delivery.id);
    const continued=await api('poll',poll,runner);
    assert.equal(continued.id,reply.id);
    assert.equal(continued.resume,native);
    await api('poll',{...poll,report:{id:continued.id,success:true,output:'CLI answer',resume:native}},runner);
    // The previous snapshot can still be in flight when the CLI report arrives.
    const [request]=await Promise.all([
      reader.waitForRequest(req=>{
        const url=new URL(req.url());
        return url.pathname==='/api/v1/fleet' && url.searchParams.get('thread')===delivery.id;
      }),
      reader.getByRole('button',{name:'刷新',exact:true}).click()
    ]);
    const snapshot=await request.response();
    assert.ok(snapshot?.ok());
    const turns=(await snapshot.json()).messages;
    assert.deepEqual(turns.map(m=>m.id),[continued.id,delivery.id]);
    assert.equal(turns[0].output,'CLI answer');
    assert.equal(turns[1].output,'web answer');
    await reader.getByText('已完成',{exact:true}).nth(1).waitFor();
    await reader.getByText(/large\.txt/).or(reader.getByLabel(/large\.txt/)).first().waitFor();
    console.log('Chromium saw the CLI continuation of its Web session');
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
