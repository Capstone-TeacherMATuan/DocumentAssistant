const {app,BrowserWindow,session} = require('electron');
const endpoint = new URL(process.env.C04_ENDPOINT || 'http://localhost:18084');
const origin = endpoint.origin;
if (process.env.C04_FAKE_MEDIA === '1') {
  app.commandLine.appendSwitch('use-fake-device-for-media-stream');
  app.commandLine.appendSwitch('use-fake-ui-for-media-stream');
  app.commandLine.appendSwitch('autoplay-policy','no-user-gesture-required');
}
if (endpoint.protocol !== 'https:' && !['localhost','127.0.0.1'].includes(endpoint.hostname))
  throw Error('Use HTTPS for a remote backend');

app.whenReady().then(()=>{
  const permitted=(permission,requestedOrigin)=>permission==='media' && requestedOrigin===origin;
  session.defaultSession.setPermissionCheckHandler((_contents,p,requestingOrigin)=>permitted(p,requestingOrigin));
  session.defaultSession.setPermissionRequestHandler((contents,p,reply,details)=>
    reply(permitted(p,new URL(details.requestingUrl || contents.getURL()).origin)));
  const window=new BrowserWindow({width:960,height:800,title:'DocumentAssistant C04',
    webPreferences:{sandbox:true,nodeIntegration:false,contextIsolation:true}});
  window.webContents.on('will-navigate',(event,url)=>{if(new URL(url).origin!==origin)event.preventDefault();});
  window.webContents.setWindowOpenHandler(()=>({action:'deny'}));
  window.loadURL(endpoint.href);
});
app.on('window-all-closed',()=>app.quit());
