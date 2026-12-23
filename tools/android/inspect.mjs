import { execFileSync } from 'node:child_process';
const serial = process.env.TBS_ANDROID_SERIAL;
if (!serial) throw new Error('Defina TBS_ANDROID_SERIAL com o aparelho autorizado.');
const adb = (...args) => execFileSync((process.env.ANDROID_HOME ?? '/tmp/tbs-android-tools/sdk') + '/platform-tools/adb', ['-P', process.env.TBS_ADB_PORT ?? '5038', '-s', serial, ...args], {encoding:'utf8'}).trim();
const pid = adb('shell', 'pidof', process.env.TBS_ANDROID_PACKAGE ?? 'org.thebiblesystem.app.preview');
if (!/^\d+$/.test(pid)) throw new Error('O aplicativo completo não está aberto.');
const port = adb('forward', 'tcp:0', 'localabstract:webview_devtools_remote_' + pid);
try {
 const pages = await (await fetch('http://127.0.0.1:'+port+'/json/list')).json();
 const page = pages.find(p => p.type === 'page' && /tauri\.localhost/.test(p.url));
 if (!page) throw new Error('WebView do aplicativo não encontrada.');
 const ws = new WebSocket(page.webSocketDebuggerUrl);
 await new Promise((ok,no) => {ws.addEventListener('open',ok,{once:true});ws.addEventListener('error',no,{once:true});});
 const result = await new Promise((ok,no) => {
  const timer = setTimeout(()=>no(new Error('WebView não respondeu.')),15000);
  ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.id===1){clearTimeout(timer);ok(m.result);}});
  ws.send(JSON.stringify({id:1,method:'Runtime.evaluate',params:{expression:process.env.TBS_ANDROID_EXPRESSION ?? '({text:document.body.innerText.slice(0,1600),alerts:[...document.querySelectorAll("[role=alert]")].map(n=>n.textContent)})',returnByValue:true,awaitPromise:true}}));
 });
 console.log(JSON.stringify(result));ws.close();
} finally {adb('forward','--remove','tcp:'+port);}
