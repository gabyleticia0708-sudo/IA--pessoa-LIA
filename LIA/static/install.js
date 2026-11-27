let installEvent;
const installButton=document.getElementById('install');
window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installEvent=e;installButton.hidden=false});
installButton.addEventListener('click',async()=>{if(!installEvent)return;await installEvent.prompt();await installEvent.userChoice;installEvent=null;installButton.hidden=true});
window.addEventListener('appinstalled',()=>{installButton.hidden=true;installEvent=null});
if('serviceWorker' in navigator && window.isSecureContext) navigator.serviceWorker.register('/sw.js').catch(console.warn);
