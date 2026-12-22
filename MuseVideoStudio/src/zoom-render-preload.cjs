// Cầu nối tối thiểu cho cửa sổ ẩn dựng video «Zoom khoa học»: chỉ gửi khung JPEG về tiến trình chính.
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('zoomBridge', { frame: (index, buffer) => ipcRenderer.invoke('zoom:frame', index, buffer) });
