const result = document.getElementById('result');
for (const id of ['inspect','restore']) {
  document.getElementById(id).addEventListener('click', async (event) => {
    const button = event.currentTarget;
    button.disabled = true;
    result.textContent = 'Waiting for the local controller…';
    try {
      const headers = {'X-TradeLab-Token': sessionStorage.getItem('tradelab-operator') ?? ''};
      const mutation = id === 'restore';
      if (mutation) headers['Content-Type'] = 'application/json';
      const response = await fetch(mutation ? '/lab/action' : '/lab/status', {
        method: mutation ? 'POST' : 'GET', headers,
        body: mutation ? JSON.stringify({action:'restore-defaults'}) : undefined,
        cache:'no-store'
      });
      result.textContent = JSON.stringify(await response.json(), null, 2);
    } catch { result.textContent = 'Controller unavailable. Relaunch the local controller to restore defaults.'; }
    finally { document.getElementById(id).disabled = false; }
  });
}
