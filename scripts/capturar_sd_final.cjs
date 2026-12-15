// Capturas dos serviços reais; credenciais permanecem em arquivos ignorados.
const fs = require('node:fs');
const {spawn} = require('node:child_process');
const WebSocket = require('ws');
const dir='docs/entregas/sd-final/validacao-2026-12-15';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
const browser=spawn('/opt/google/chrome/chrome',['--headless=new','--no-sandbox','--disable-dev-shm-usage','--no-first-run','--ignore-certificate-errors','--remote-debugging-port=9236','--user-data-dir=/tmp/acmetech-sd-captura-'+process.pid,'about:blank'],{stdio:'ignore'});
(async()=>{
 let pages;
 for(let i=0;i<60;i++){try{pages=await(await fetch('http://127.0.0.1:9236/json')).json();break}catch{await sleep(200)}}
 const ws=new WebSocket(pages.find(p=>p.type==='page').webSocketDebuggerUrl);
 await new Promise(r=>ws.on('open',r));let id=0;const pending=new Map();
 ws.on('message',raw=>{const m=JSON.parse(raw);if(m.id){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(m.error):p.resolve(m.result)}});
 const cmd=(method,params={})=>new Promise((resolve,reject)=>{pending.set(++id,{resolve,reject});ws.send(JSON.stringify({id,method,params}))});
 await cmd('Page.enable');await cmd('Network.enable');await cmd('Security.setIgnoreCertificateErrors',{ignore:true});
 await cmd('Emulation.setDeviceMetricsOverride',{width:1600,height:1300,deviceScaleFactor:1,mobile:false});
 const senha=fs.readFileSync('artefatos/kubernetes/segredos/grafana-admin','utf8').trim();
 await cmd('Network.setExtraHTTPHeaders',{headers:{Authorization:'Basic '+Buffer.from('acmetech:'+senha).toString('base64')}});
 async function captura(url,nome){await cmd('Page.navigate',{url});await sleep(6500);const r=await cmd('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});fs.writeFileSync(dir+'/imagens/'+nome+'.png',Buffer.from(r.data,'base64'));}
 await captura('http://localhost:13000/d/acmetech-sd?orgId=1&from=now-15m&to=now&refresh=5s&kiosk','grafana');
 const trace=JSON.parse(fs.readFileSync(dir+'/integracao.json')).trace_id;
 await captura('https://localhost:18443/jaeger/trace/'+trace,'jaeger');
 // Also render repo-native diagrams for visual inspection.
 await captura('file://'+process.cwd()+'/docs/diagramas/sd-final.svg','diagrama');
 ws.close();browser.kill();console.log('Grafana, Jaeger e diagrama capturados em '+dir+'/imagens');
})().catch(e=>{browser.kill();console.error(e);process.exitCode=1});
