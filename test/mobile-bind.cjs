// Exercise the installed application against a disposable, loopback-only Rust Hub.
const {spawn, execFileSync} = require('node:child_process');
const {randomUUID} = require('node:crypto');
const {mkdirSync,readFileSync,writeFileSync} = require('node:fs');
const http = require('node:http');
const https = require('node:https');
const assert = require('node:assert/strict');
const [device,bundle,maestro,binary] = process.argv.slice(2);
const token = randomUUID();
const runner = randomUUID();
const android=device==='android';
let hub, transcriptions=0;
const voice=http.createServer(async(req,res)=>{
    assert.equal(req.method,'POST');
    assert.equal(req.url,'/transcribe');
    assert.equal(req.headers.authorization,'Bearer voice-fixture');
    const chunks=[];
    for await(const chunk of req) chunks.push(chunk);
    const body=Buffer.concat(chunks);
    const start=body.indexOf('RIFF');
    assert.ok(start>0);
    const wav=body.subarray(start);
    assert.equal(wav.toString('ascii',8,12),'WAVE');
    assert.equal(wav.readUInt32LE(24),16000);
    assert.ok(wav.readUInt32LE(40)>0 && wav.readUInt32LE(40)<=wav.length-44);
    transcriptions++;
    res.writeHead(200,{'Content-Type':'application/json'});
    res.end(JSON.stringify({text:'mobile-voice-draft'}));
});
const base = 'http://127.0.0.1:7310';
let connected = false;
let submitted = false;
let sessionPosts = 0;
const tls = https.createServer({key:readFileSync('server.key'),cert:readFileSync('server.crt')},(req,res)=>{
    if(req.method==='POST' && req.url.startsWith('/api/v1/sessions')) {
        submitted=true;
        sessionPosts++;
    }
    const proxy = http.request({hostname:'127.0.0.1',port:7310,path:req.url,method:req.method,headers:req.headers},reply=>{
        if (req.url.startsWith('/api/v1/fleet') && reply.statusCode===200) connected=true;
        if(req.method==='POST' && req.url.startsWith('/api/v1/sessions'))
            console.log('Mobile submission HTTP status',reply.statusCode);
        res.writeHead(reply.statusCode,reply.headers);
        reply.pipe(res);
    });
    res.on('close',()=>proxy.destroy());
    proxy.on('error',()=>res.destroy());
    req.pipe(proxy);
});
async function bind() {
    const env={FUNFLEET_TOKEN:token,FUNFLEET_RUNNERS:JSON.stringify({fixture:runner})};
    if(android){
        await new Promise(resolve=>voice.listen(0,'127.0.0.1',resolve));
        env.FUNFLEET_TRANSCRIPTION_URL='http://127.0.0.1:'+voice.address().port+'/transcribe';
        env.FUNFLEET_TRANSCRIPTION_KEY='voice-fixture';
        env.FUNFLEET_TRANSCRIPTION_MODEL='fixture';
    }
    hub=spawn(binary,['hub'],{env,stdio:'inherit'});
    await new Promise(resolve=>tls.listen(0,'127.0.0.1',resolve));
    for(let i=0;i<50;i++){
        if(hub.exitCode!==null) throw Error('Hub exited');
        if(await fetch(base+'/health').catch(()=>null)) break;
        await new Promise(resolve=>setTimeout(resolve,200));
    }
    const invitation=await fetch(base+'/api/pairing',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:'{}'});
    assert.equal(invitation.status,200);
    const {code}=await invitation.json();
    const origin='https://127.0.0.1:'+tls.address().port;
    const link='funfleet://bind?'+new URLSearchParams({hub:origin,code});

    if(android) {
        const port='tcp:'+tls.address().port;
        execFileSync('adb',['reverse',port,port]);
        execFileSync('adb',['shell',`am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d '${link}'`]);
    } else {
        execFileSync('xcrun',['simctl','openurl',device,link]);
    }
    writeFileSync('bind.yaml',`appId: ${bundle}
---
- tapOn:
    text: "Open"
    optional: true
${android?'':`# iOS 26 can report a successful accessibility tap while SpringBoard still shows the prompt.
- runFlow:
    when:
      visible: "(?s).*Open in .*Funfleet Client.*"
    commands:
      - tapOn:
          point: "68%,54%"
`}- extendedWaitUntil:
    visible: "(?s).*127[.]0[.]0[.]1:${tls.address().port}.*"
    timeout: 30000
- waitForAnimationToEnd
- tapOn:
    text: "填入配对码"
    retryTapIfNoChange: true
- extendedWaitUntil:
    notVisible: "填入配对码"
    timeout: 15000
- extendedWaitUntil:
    visible: "连接 Hub"
    timeout: 15000
- waitForAnimationToEnd
- tapOn:
    text: "连接 Hub"
    retryTapIfNoChange: true
- extendedWaitUntil:
    notVisible: "连接 Hub"
    timeout: 30000
`);
    const appPid=()=>execFileSync('adb',['shell','pidof',bundle],{encoding:'utf8',timeout:5000}).trim();
    const initialPid=android?appPid():null;
    async function runFlow(file) {
        await new Promise((resolve,reject)=>{
            const flow=spawn(maestro,[...(android?[]:['--device',device]),'test',file],{stdio:'inherit'});
            flow.on('error',reject);
            flow.on('exit',status=>status===0?resolve():reject(Error('Pairing UI failed')));
        });
        if(android) {
            // Maestro can briefly lose the ADB transport while removing its
            // driver. Restore the tunnel before issuing the next intent.
            execFileSync('adb',['wait-for-device'],{timeout:30000});
            assert.equal(appPid(),initialPid,'Android client restarted during the flow');
            const port='tcp:'+tls.address().port;
            execFileSync('adb',['reverse',port,port],{timeout:5000});
        }
    }
    await runFlow('bind.yaml');
    for(let i=0;i<60 && !connected;i++) await new Promise(resolve=>setTimeout(resolve,250));
    assert.ok(connected,'No authenticated fleet read through simulator TLS');
    const replay=await fetch(base+'/api/auth',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pairingCode:code})});
    assert.equal(replay.status,401);
    if(android) {
        execFileSync('adb',['shell','am','start','-W','-a','android.intent.action.SEND','-t','text/plain',
            '--es','android.intent.extra.TEXT','manual-share-123','-p',bundle]);
        writeFileSync('preview.yaml',`appId: ${bundle}
---
- extendedWaitUntil:
    visible: "(?s).*收到分享，确认后加入输入框.*"
    timeout: 20000
- assertVisible: "(?s).*manual-share-123.*"
- tapOn: "(?s).*收到分享，确认后加入输入框.*"
- assertNotVisible: "(?s).*收到分享，确认后加入输入框.*"
- assertVisible: "(?s).*manual-share-123.*"
`);
        await runFlow('preview.yaml');
        assert.equal(submitted,false,'Android share must remain a local draft');
        async function mediaFile(ext) {
            const filename='funfleet-'+randomUUID()+'.'+ext;
            const image='/sdcard/'+(ext==='txt'?'Download':'Pictures')+'/'+filename;
            if(ext==='txt') writeFileSync(filename,'仅本地文本附件');
            else if(ext==='jpg') writeFileSync(filename,readFileSync('sample.jpg'));
            else writeFileSync(filename,Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=','base64'));
            execFileSync('adb',['push',filename,image],{timeout:15000});
            execFileSync('adb',['shell','am','broadcast','-a','android.intent.action.MEDIA_SCANNER_SCAN_FILE','-d','file://'+image]);
            const images='content://media/external/'+(ext==='txt'?'file':'images/media');
            let id;
            for(let i=0;i<20 && !id;i++){
                const rows=execFileSync('adb',['shell','content','query','--uri',images,'--projection','_id:_display_name'],{encoding:'utf8'});
                id=rows.split('\n').find(row=>row.includes(filename))?.match(/_id=(\d+)/)?.[1];
                if(!id) await new Promise(resolve=>setTimeout(resolve,500));
            }
            assert.ok(id,ext+' missing from MediaStore');
            return images+'/'+id;
        }
        async function shareFile(ext,mime) {
            const uri=await mediaFile(ext);
            execFileSync('adb',['shell','am','start','-W','-a','android.intent.action.SEND','-t',mime,
                '--eu','android.intent.extra.STREAM',uri,'-d',uri,'--grant-read-uri-permission','-n',bundle+'/.MainActivity']);
            const label='(?s).*shared[.]'+ext+'.*';
            writeFileSync('file.yaml',`appId: ${bundle}
---
- extendedWaitUntil:
    visible: "(?s).*收到分享文件.*1 个 ${ext}.*"
    timeout: 20000
- assertNotVisible: "${label}"
- assertNotVisible: "(?s).*仅本地文本附件.*"
- tapOn: "(?s).*收到分享文件.*"
- extendedWaitUntil:
    notVisible: "(?s).*收到分享文件.*"
    timeout: 15000
- extendedWaitUntil:
    visible: "${label}"
    timeout: 15000
- assertNotVisible: "(?s).*仅本地文本附件.*"
`);
            await runFlow('file.yaml');
            assert.equal(submitted,false,ext+' share must stay local');
        }
        await shareFile('png','image/png');
        execFileSync('adb',['shell','am','start','-W','-n','com.farfarfun.sender/.ShareActivity']);
        writeFileSync('multiple.yaml',`appId: ${bundle}
---
- extendedWaitUntil:
    visible: "(?s).*收到分享文件.*2 个 png.*"
    timeout: 20000
- assertNotVisible: "(?s).*shared-2[.]png.*"
- tapOn: "(?s).*收到分享文件.*"
- extendedWaitUntil:
    visible: "(?s).*shared-2[.]png.*"
    timeout: 15000
- assertNotVisible: "(?s).*收到分享文件.*"
`);
        await runFlow('multiple.yaml');
        await shareFile('jpg','image/jpeg');
        await shareFile('txt','text/plain');
        assert.equal(submitted,false,'Android file shares must remain local attachments');
    }
    const poll=async report=>{
        const response=await fetch(base+'/api/v1/poll',{
            method:'POST',headers:{Authorization:'Bearer '+runner,'Content-Type':'application/json'},
            body:JSON.stringify({agents:['codex'],busy:false,report})
        });
        assert.equal(response.status,200);
        return response.json();
    };
    assert.equal(await poll(),null);
    writeFileSync('send.yaml',`appId: ${bundle}
---
- extendedWaitUntil:
    visible: "(?s).*codex.*"
    timeout: 30000
${android?'':`- tapOn: "(?s).*输入消息.*"
- inputText: "mobile123"
- assertVisible: "(?s).*mobile123.*"
- assertVisible: "收起键盘"
- repeat:
    times: 3
    while:
      visible: "收起键盘"
    commands:
      - tapOn:
          text: "收起键盘"
          retryTapIfNoChange: true
- extendedWaitUntil:
    notVisible: "收起键盘"
    timeout: 15000
- waitForAnimationToEnd
- assertVisible: "(?s).*mobile123.*"
`}- tapOn:
    text: "发送"
    enabled: true
    retryTapIfNoChange: true
- extendedWaitUntil:
    visible: "(?s).*mobile-response-ok.*"
    timeout: 30000
`);
    let completed=false, flowError;
    const flow=runFlow('send.yaml').catch(err=>{flowError=err;}).finally(()=>{completed=true;});
    try {
        while(!completed) {
            const task=await poll();
            if(task) {
                console.log('Loopback Runner claimed mobile task');
                assert.ok(submitted);
                assert.equal(task.prompt,android?'manual-share-123':'mobile123');
                if(android) {
                    assert.deepEqual(task.files.map(f=>f.name),['shared.png','shared-1.png','shared-2.png','shared.jpg','shared.txt']);
                    assert.deepEqual(task.files.slice(0,3).map(f=>Buffer.from(f.data,'base64').readUInt32BE(16)),[1,2,3]);
                    assert.deepEqual(Buffer.from(task.files[3].data,'base64'),readFileSync('sample.jpg'));
                    assert.equal(Buffer.from(task.files[4].data,'base64').toString(),'仅本地文本附件');
                }
                assert.equal(await poll({id:task.id,success:true,resume:randomUUID(),output:'mobile-response-ok'}),null);
                const response=await fetch(base+'/api/v1/fleet?thread='+encodeURIComponent(task.id),{headers:{Authorization:'Bearer '+token}});
                assert.equal(response.status,200);
                const snapshot=await response.json();
                assert.ok(snapshot.messages.some(m=>m.id===task.id && m.output==='mobile-response-ok'));
                console.log('Hub returned completed mobile task in the conversation');
                break;
            }
            await new Promise(resolve=>setTimeout(resolve,500));
        }
    } finally {
        await flow;
    }
    if(flowError){
        console.log('Mobile submit observed:',submitted);
        // Capture only the synthetic conversation, after pairing and replay rejection.
        if(!android) {
            const dir=process.env.RUNNER_TEMP+'/ios-link';
            mkdirSync(dir,{recursive:true});
            execFileSync('xcrun',['simctl','io',device,'screenshot',dir+'/conversation.png']);
        }
        throw flowError;
    }
    assert.ok(submitted);
    assert.equal(sessionPosts,1,'One tap must create exactly one session request');
    if(android){
        submitted=false;
        writeFileSync('voice.yaml',`appId: ${bundle}
---
- tapOn: "(?s).*录音转写.*"
- tapOn: "取消录音"
- extendedWaitUntil:
    notVisible: "取消录音"
    timeout: 15000
- tapOn: "(?s).*录音转写.*"
- extendedWaitUntil:
    visible: "停止并选择转写服务"
    timeout: 15000
- tapOn: "停止并选择转写服务"
- extendedWaitUntil:
    visible: "(?s).*上传并转写.*OpenAI Compatible.*"
    timeout: 15000
`);
        await runFlow('voice.yaml');
        assert.equal(transcriptions,0);
        writeFileSync('confirm.yaml',`appId: ${bundle}
---
- tapOn: "(?s).*上传并转写.*OpenAI Compatible.*"
- extendedWaitUntil:
    visible: "(?s).*mobile-voice-draft.*"
    timeout: 15000
`);
        await runFlow('confirm.yaml');
        assert.equal(transcriptions,1);
        assert.equal(submitted,false);
        console.log('Emulated Android microphone produced WAV and a draft after confirmation');
    }
    console.log('Mobile client exchanged a single-use pairing code and loaded the Rust Hub');
}
bind().finally(()=>{tls.close();tls.closeAllConnections();voice.close();voice.closeAllConnections();hub?.kill();});
