const assert = require('node:assert/strict');
const {DatabaseSync}=require('node:sqlite');
const {chromium} = require('playwright-core');
const {spawn} = require('node:child_process');
const {randomUUID,randomBytes,createHash} = require('node:crypto');
const {mkdtempSync,rmSync} = require('node:fs');
const {tmpdir} = require('node:os');
const {join,resolve} = require('node:path');

(async()=>{
  const dir=mkdtempSync(join(tmpdir(),'fleet-auth-'));
  const token=randomUUID(), member=randomUUID();
  const origin='https://fleet.example';
  const hub=spawn(resolve('target/debug/funfleet'),['hub'],{cwd:dir,env:{
    FUNFLEET_TOKEN:token,FUNFLEET_RUNNERS:JSON.stringify({test:randomUUID()}),
    FUNFLEET_NAMESPACES:JSON.stringify({team:{token:member,runners:{test:randomUUID()}}}),
    FUNFLEET_PASSKEY_ORIGIN:origin
  },stdio:'inherit'});
  let browser;
  try{
    for(let attempt=0;attempt<100;attempt++){
      assert.equal(hub.exitCode,null,'Hub exited before readiness');
      const health=await fetch('http://127.0.0.1:7310/health').catch(()=>null);
      if(health?.ok && (await health.json()).status==='ok')break;
      assert.ok(attempt<99,'Hub readiness timeout');
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    browser=await chromium.launch({executablePath:process.env.CHROME_BIN});
    const page=await browser.newPage();
    await page.route('**/*',route=>route.fulfill({contentType:'text/html',body:'<!doctype html><title>Test</title>'}));
    await page.goto(origin);
    await page.addScriptTag({path:'apps/funfleet-client/web/passkey.js'});
    assert.equal(await page.evaluate(()=>window.funfleetPasskeys),true);
    const cdp=await page.context().newCDPSession(page);
    await cdp.send('WebAuthn.enable');
    const options={
      protocol:'ctap2',transport:'internal',hasResidentKey:true,hasUserVerification:true,
      isUserVerified:true,automaticPresenceSimulation:true
    };
    await cdp.send('WebAuthn.addVirtualAuthenticator',{options});
    async function api(path,method,auth,body,code=200,source=origin){
      const res=await fetch('http://127.0.0.1:7310/api/'+path,{method,headers:{
        'content-type':'application/json',origin:source,...(auth?{authorization:'Bearer '+auth}:{})
      },body:body&&JSON.stringify(body)});
      assert.equal(res.status,code,path);
      if(path.startsWith('passkey') || path==='auth'){
        assert.equal(res.headers.get('cache-control'),'no-store');
        assert.equal(res.headers.get('referrer-policy'),'no-referrer');
        assert.equal(res.headers.get('x-content-type-options'),'nosniff');
      }
      return code===200?res.json():null;
    }
    const local='passkey/local/';
    const user=(await api('auth','POST',null,{accessToken:member})).token;
    await api(local+'register/start','POST',user,{},403,'https://other.example');
    await api(local+'register/start','POST',user,{name:'x'.repeat(131072)},413);
    const oversized=await fetch('http://127.0.0.1:7310/api/'+local+'login/start',{
      method:'POST',headers:{origin},duplex:'half',
      body:(async function*(){yield 'x'.repeat(65536);yield 'x'.repeat(65537);})()
    });
    assert.equal(oversized.status,413);
    assert.equal(oversized.headers.get('cache-control'),'no-store');
    const register=await api(local+'register/start','POST',user,{name:'Laptop'});
    const proof=JSON.parse(await page.evaluate(options=>
      window.funfleetCredential(true,JSON.stringify(options)),register.options));
    const reg={response:proof,transaction:register.transaction};
    const saved=await api(local+'register/finish','POST',user,reg);
    await api(local+'register/finish','POST',user,reg,401);
    assert.equal((await api('passkeys','GET',token)).passkeys.length,0);
    const key=(await api('passkeys','GET',user)).passkeys[0];
    assert.equal(key.name,'Laptop');
    assert.equal(key.id,saved.id);
    async function sign(){
      const {options,transaction}=await api(local+'login/start','POST');
      const response=JSON.parse(await page.evaluate(options=>
        window.funfleetCredential(false,JSON.stringify(options)),options));
      return {transaction,response};
    }
    const assertion=await sign();
    const result=await api(local+'login/finish','POST',null,assertion);
    assert.equal((await api('v1/fleet','GET',result.token)).owner,false);
    await api(local+'login/finish','POST',null,assertion,401);
    const session={passkeySession:result.passkeySession};
    assert.equal(session.passkeySession.length,43);
    await api('v1/fleet','GET',session.passkeySession,null,401);
    await api('auth','POST',null,session,403,'https://different.example');
    await api('auth','POST',null,{...session,accessToken:token},400);
    const renewed=await api('auth','POST',null,session);
    assert.equal((await api('v1/fleet','GET',renewed.token)).owner,false);
    await api(local+'logout','POST',null,session);
    await api('auth','POST',null,session,401);
    const expired=await api(local+'login/finish','POST',null,await sign());
    const db=new DatabaseSync(join(dir,'funfleet.sqlite'));
    try{
      const row=db.prepare('SELECT length(digest) n,expires-unixepoch() ttl FROM passkey_sessions').get();
      assert.equal(row.n,32);
      assert.ok(row.ttl>2591970 && row.ttl<=2592000);
      const {expires}=db.prepare('UPDATE passkey_sessions SET expires=unixepoch()+120 RETURNING expires').get();
      const short=await api('auth','POST',null,{passkeySession:expired.passkeySession});
      assert.equal(JSON.parse(Buffer.from(short.token.split('.')[1],'base64url')).exp,expires);
      assert.equal((await api('v1/fleet','GET',short.token)).owner,false);
      db.exec('UPDATE passkey_sessions SET expires=unixepoch()');
    }finally{db.close();}
    await api('auth','POST',null,{passkeySession:expired.passkeySession},401);
    const active=await api(local+'login/finish','POST',null,await sign());
    const pending=await sign();
    await api('passkeys/'+key.id,'DELETE',token,null,404);
    await api('passkeys/'+key.id,'DELETE',user);
    await api('auth','POST',null,{passkeySession:active.passkeySession},401);
    await api(local+'login/finish','POST',null,pending,401);
    await api(local+'login/start','POST',null,null,401);
    const bridge='passkey/browser/';
    const random=()=>randomBytes(32).toString('base64url');
    const verifier=random();
    const binding={callbackOrigin:origin,state:random(),codeChallenge:createHash('sha256').update(verifier).digest('base64url')};
    await api(bridge+'register/start','POST',user,{...binding,callbackOrigin:'https://other.example'},400);
    await api(bridge+'register/start','POST',user,{...binding,state:'bad'},400);
    async function authorize(operation){
      const register=operation==='register';
      const {url}=await api(bridge+operation+'/start','POST',register?user:null,binding);
      const target=new URL(url);
      assert.equal(target.origin+target.pathname,origin+'/passkey/prompt');
      const {options}=JSON.parse(decodeURIComponent(target.hash.slice(1)));
      const response=await page.evaluate(({register,options})=>
        window.funfleetCredential(register,JSON.stringify({publicKey:options})),{register,options});
      const complete=()=>fetch('http://127.0.0.1:7310/api/'+bridge+'complete',{
        method:'POST',headers:{origin},redirect:'manual',body:new URLSearchParams({challenge:options.challenge,response})
      });
      const callback=await complete();
      assert.equal(callback.status,303);
      assert.equal((await complete()).status,401);
      const location=new URL(callback.headers.get('location'));
      assert.equal(location.origin+location.pathname,origin+'/passkey/callback');
      const fragment=new URLSearchParams(location.hash.slice(1));
      assert.equal(fragment.get('state'),binding.state);
      const code=fragment.get('code');
      assert.ok(code);
      await api(bridge+'exchange','POST',null,{code,verifier:random()},401);
      await api(bridge+'exchange','POST',null,{code,verifier},403,'https://other.example');
      return {code,verifier};
    }
    const registration=await authorize('register');
    assert.equal((await api('passkeys','GET',user)).passkeys.length,0);
    await api(local+'login/start','POST',null,null,401);
    assert.deepEqual(await api(bridge+'exchange','POST',null,registration),{operation:'register'});
    await api(bridge+'exchange','POST',null,registration,401);
    assert.equal((await api('passkeys','GET',user)).passkeys.length,1);
    const login=await authorize('login');
    const accepted=await api(bridge+'exchange','POST',null,login);
    assert.equal(accepted.operation,'login');
    assert.equal((await api('v1/fleet','GET',accepted.token)).owner,false);
    await api(bridge+'exchange','POST',null,login,401);
    const revoked=await authorize('login');
    const latest=(await api('passkeys','GET',user)).passkeys[0];
    await api('passkeys/'+latest.id,'DELETE',user);
    await api(bridge+'exchange','POST',null,revoked,401);
    const context=await browser.newContext();
    const opener=await context.newPage();
    let credential;
    await context.route(origin+'/**',async route=>{
      const request=route.request();
      const path=new URL(request.url()).pathname;
      if(path==='/')return route.fulfill({contentType:'text/html',body:'<!doctype html><script src="/passkey.js"></script>'});
      if(path==='/passkey-popup.js' || path==='/passkey.js'){
        if(path==='/passkey-popup.js' && new URL(request.frame().url()).pathname==='/passkey/prompt'){
          const session=await context.newCDPSession(request.frame().page());
          await session.send('WebAuthn.enable');
          const {authenticatorId}=await session.send('WebAuthn.addVirtualAuthenticator',{options});
          if(credential)await session.send('WebAuthn.addCredential',{authenticatorId,credential});
          session.on('WebAuthn.credentialAdded',event=>{credential=event.credential;});
        }
        return route.fulfill({path:'apps/funfleet-client/web'+path,contentType:'application/javascript'});
      }
      if(!path.startsWith('/api/passkey/browser/') && !path.startsWith('/passkey/'))return route.abort();
      const response=await route.fetch({url:'http://127.0.0.1:7310'+path,maxRedirects:0});
      if(!response.ok() && response.status()!==303)console.error(path,response.status());
      return route.fulfill({response});
    });
    await opener.goto(origin);
    async function popup(auth){
      return JSON.parse(await opener.evaluate(auth=>Promise.race([
        window.funfleetBrowserPasskey(auth,'Popup'),
        new Promise((_,reject)=>setTimeout(()=>reject(Error('Popup timed out')),20000))
      ]),auth));
    }
    assert.deepEqual(await popup('Bearer '+user),{operation:'register'});
    assert.ok(credential);
    assert.equal((await api('passkeys','GET',user)).passkeys[0].name,'Popup');
    const signedIn=await popup(null);
    assert.equal(signedIn.operation,'login');
    assert.equal((await api('v1/fleet','GET',signedIn.token)).owner,false);
  }finally{
    if(browser)await browser.close();
    hub.kill();
    rmSync(dir,{recursive:true,force:true});
  }
})().catch(err=>{console.error(err);process.exitCode=1;});
