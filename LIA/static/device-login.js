function bufferFromURL(text) {
  return Uint8Array.from(atob(text.replace(/-/g,'+').replace(/_/g,'/')), c => c.charCodeAt(0));
}

function bufferToURL(buffer) {
  return btoa(Array.from(new Uint8Array(buffer), b => String.fromCharCode(b)).join(''))
    .replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
}

async function useDevice(action) {
  if (!window.isSecureContext || !window.PublicKeyCredential ||
      !await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable()) {
    throw Error('O desbloqueio pelo dispositivo está indisponível aqui. Use sua senha da LIA.');
  }
  const publicKey = await api('device/'+action+'/options',{method:'POST'});
  publicKey.challenge = bufferFromURL(publicKey.challenge);
  let key;
  if (action === 'register') {
    publicKey.user.id = bufferFromURL(publicKey.user.id);
    key = await navigator.credentials.create({publicKey});
  } else {
    publicKey.allowCredentials.forEach(entry => {entry.id = bufferFromURL(entry.id);});
    key = await navigator.credentials.get({publicKey});
  }
  const response = {};
  for (const name of ['clientDataJSON','attestationObject','authenticatorData','signature','userHandle']) {
    if (key.response[name]) response[name] = bufferToURL(key.response[name]);
  }
  await api('device/'+action+'/finish',{method:'POST',body:{
    id:key.id,rawId:bufferToURL(key.rawId),type:key.type,response,
    clientExtensionResults:key.getClientExtensionResults()
  }});
}

function deviceError(e) {
  return e.name === 'NotAllowedError' ? 'O dispositivo não confirmou o acesso. Tente novamente ou use sua senha.' : e.message;
}
document.getElementById('unlock-device').onclick = async () => {
  try {await useDevice('unlock'); await openApp();}
  catch(e) {document.getElementById('autherror').textContent = deviceError(e);}
};

async function deviceSettings(panel) {
  const status = await api('session');
  const button = btn(status.device ? 'Remover chave deste cadastro' : 'Cadastrar desbloqueio do dispositivo', async () => {
    try {
      if (status.device) {
        if (!confirm('Remover a chave e usar a senha para entrar?')) return;
        await api('device/key',{method:'DELETE'});
      } else {await useDevice('register');}
      $('unlock-device').hidden = status.device;
      button.remove();
      await deviceSettings(panel);
    } catch(e) {notice(deviceError(e));}
  });
  panel.append(button);
}
