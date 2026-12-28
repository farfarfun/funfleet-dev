const assert = require('node:assert/strict');
const {chromium} = require('playwright-core');
const {spawn} = require('node:child_process');
const {randomUUID} = require('node:crypto');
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
    browser=await chromium.launch({executablePath:process.env.CHROME_BIN});
    const page=await browser.newPage();
    await page.route('**/*',route=>route.fulfill({contentType:'text/html',body:'<!doctype html><title>Test</title>'}));
    await page.goto(origin);
    const cdp=await page.context().newCDPSession(page);
    await cdp.send('WebAuthn.enable');
    await cdp.send('WebAuthn.addVirtualAuthenticator',{options:{
      protocol:'ctap2',transport:'internal',hasResidentKey:true,hasUserVerification:true,
      isUserVerified:true,automaticPresenceSimulation:true
    }});
    async function api(path,method,auth,body,code=200,source=origin){
      const res=await fetch('http://127.0.0.1:7310/api/'+path,{method,headers:{
        'content-type':'application/json',origin:source,...(auth?{authorization:'Bearer '+auth}:{})
      },body:body&&JSON.stringify(body)});
      assert.equal(res.status,code,path);
      return code===200?res.json():null;
    }
    const local='passkey/local/';
    const user=(await api('auth','POST',null,{accessToken:member})).token;
    await api(local+'register/start','POST',user,{},403,'https://other.example');
    const register=await api(local+'register/start','POST',user,{name:'Laptop'});
    const proof=await page.evaluate(async options=>{
      const publicKey=PublicKeyCredential.parseCreationOptionsFromJSON(options.publicKey);
      return (await navigator.credentials.create({publicKey})).toJSON();
    },register.options);
    const reg={response:proof,transaction:register.transaction};
    const saved=await api(local+'register/finish','POST',user,reg);
    await api(local+'register/finish','POST',user,reg,401);
    assert.equal((await api('passkeys','GET',token)).passkeys.length,0);
    const key=(await api('passkeys','GET',user)).passkeys[0];
    assert.equal(key.name,'Laptop');
    assert.equal(key.id,saved.id);
    async function sign(){
      const {options,transaction}=await api(local+'login/start','POST');
      const response=await page.evaluate(async options=>{
        const publicKey=PublicKeyCredential.parseRequestOptionsFromJSON(options.publicKey);
        return (await navigator.credentials.get({publicKey})).toJSON();
      },options);
      return {transaction,response};
    }
    const assertion=await sign();
    const result=await api(local+'login/finish','POST',null,assertion);
    assert.equal((await api('v1/fleet','GET',result.token)).owner,false);
    await api(local+'login/finish','POST',null,assertion,401);
    const pending=await sign();
    await api('passkeys/'+key.id,'DELETE',token,null,404);
    await api('passkeys/'+key.id,'DELETE',user);
    await api(local+'login/finish','POST',null,pending,401);
    await api(local+'login/start','POST',null,null,401);
  }finally{
    if(browser)await browser.close();
    hub.kill();
    rmSync(dir,{recursive:true,force:true});
  }
})().catch(err=>{console.error(err);process.exitCode=1;});
