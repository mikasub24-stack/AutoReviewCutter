// Cầu nối tối thiểu cho cửa sổ ẩn dựng video «Hoạt hình 3D phẳng»: chỉ gửi khung JPEG về tiến trình chính.
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('toonBridge', { frame: (index, buffer) => ipcRenderer.invoke('toon:frame', index, buffer), events: list => ipcRenderer.invoke('toon:events', list) });
