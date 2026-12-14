const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('live3d', { spec: () => ipcRenderer.invoke('spec'), frame: (n, b64) => ipcRenderer.invoke('frame', n, b64), log: s => ipcRenderer.send('log', String(s)) });
