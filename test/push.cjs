const assert = require('node:assert/strict');
const {createServer}=require('node:http');
const {spawn}=require('node:child_process');
const {randomBytes,randomUUID,createDecipheriv}=require('node:crypto');
const {mkdtempSync,rmSync}=require('node:fs');
const {tmpdir}=require('node:os');
const {join,resolve}=require('node:path');
const {setTimeout:delay}=require('node:timers/promises');

(async()=>{
  const dir=mkdtempSync(join(tmpdir(),'fleet-push-'));
  const owner=randomUUID(), team=randomUUID(), runner=randomUUID(), key=randomBytes(32);
  const requests=[];
  const relay=createServer(async(req,res)=>{
    assert.equal(req.url,'/relay/v1/push');
    let data='';
    for await(const chunk of req)data+=chunk;
    const packet=JSON.parse(data);
    requests.push(packet);
    if(packet.token==='expired'){
      res.writeHead(410).end(JSON.stringify({ok:false,code:'unregistered'}));
    }else if(packet.token==='retry'){
      res.writeHead(429).end('{}');
    }else res.end('{"ok":true}');
  });
  await new Promise(resolve=>relay.listen(0,'127.0.0.1',resolve));
  const hub=spawn(resolve('target/debug/funfleet'),['hub'],{cwd:dir,env:{
    FUNFLEET_TOKEN:owner,FUNFLEET_RUNNERS:JSON.stringify({test:runner}),
    FUNFLEET_NAMESPACES:JSON.stringify({team:{token:team,runners:{test:randomUUID()}}}),
    FUNFLEET_PUSH_RELAY_URL:'http://127.0.0.1:'+relay.address().port+'/relay/'
  },stdio:'inherit'});
  const base='http://127.0.0.1:7310';
  async function post(path,body,token=owner,method='POST'){
    const res=await fetch(base+'/api/'+path,{method,headers:{
      authorization:'Bearer '+token,'content-type':'application/json'
    },body:JSON.stringify(body)});
    assert.equal(res.status,200,path);
    return res.json();
  }
  try{
    for(let i=0;i<100;i++){
      assert.equal(hub.exitCode,null);
      if((await fetch(base+'/health').catch(()=>null))?.ok)break;
      await delay(100);
    }
    const devices='devices/register';
    let hubId;
    for(const token of ['ios','expired','retry','muted','team','deleted','no-key']){
      const registration=await post(devices,{token,deviceId:token,platform:token==='ios'?'ios':'phone',
        pushKey:token==='no-key'?undefined:key.toString('base64'),preferences:{ready:token!=='muted',permissionRequest:token==='ios',inputRequest:token==='muted'}
      },token==='team'?team:owner);
      hubId=registration.hubId;
    }
    await post(devices,{token:'deleted'},owner,'DELETE');
    const poll=report=>post('v1/poll',{agents:['codex'],busy:false,report},runner);
    await poll();
    const nonces=new Set();
    for(const expected of [['expired','ios','retry'],['ios','retry']]){
      const id=randomUUID();
      await post('v1/sessions',{id,machine:'test',agent:'codex',prompt:'private prompt'});
      assert.equal((await poll()).id,id);
      const report={id,success:true,output:'private output',resume:randomUUID()};
      await poll(report);
      await poll(report);
      await check(expected,id,'ready');
    }
    const id=randomUUID();
    await post('v1/sessions',{id,machine:'test',agent:'codex',prompt:'private prompt'});
    assert.equal((await poll()).id,id);
    for(const question of [false,true]){
      const key=randomUUID();
      const progress={id,output:'',ask:{key,question,details:'private details'}};
      for(let i=0;i<2;i++){
        const reply=await post('v1/poll',{agents:['codex'],busy:true,progress},runner);
        assert.equal(reply.allow,null);
      }
      await check([question?'muted':'ios'],id,question?'input-request':'permission-request',key);
    }
    async function check(expected,id,type,requestId){
      for(let i=0;i<60 && requests.length<expected.length;i++)await delay(50);
      await delay(200);
      assert.deepEqual(requests.map(r=>r.token).sort(),expected);
      for(const packet of requests.splice(0)){
        assert.deepEqual(Object.keys(packet).sort(),['envelope','platform','priority','token']);
        assert.equal(packet.platform,packet.token==='ios'?'ios':'android');
        const raw=Buffer.from(packet.envelope,'base64');
        const nonce=raw.subarray(0,12);
        assert.ok(!nonces.has(nonce.toString('hex')));
        nonces.add(nonce.toString('hex'));
        const cipher=createDecipheriv('aes-256-gcm',key,nonce);
        cipher.setAAD(Buffer.from('hapi-push-v1'));
        cipher.setAuthTag(raw.subarray(-16));
        const message=Buffer.concat([cipher.update(raw.subarray(12,-16)),cipher.final()]).toString();
        assert.ok(!message.includes('private'));
        const notification=JSON.parse(message);
        assert.equal(notification.sessionId,id);
        assert.equal(notification.hubId,hubId);
        assert.equal(notification.type,type);
        assert.equal(notification.requestId,requestId);
      }
    }
  }finally{
    hub.kill();
    relay.close();
    relay.closeAllConnections();
    rmSync(dir,{recursive:true,force:true});
  }
})().catch(err=>{console.error(err);process.exitCode=1;});
