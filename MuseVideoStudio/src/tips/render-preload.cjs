// Cầu nối tối thiểu cho cửa sổ ẩn dựng video «Mẹo vặt»: chỉ gửi khung JPEG về tiến trình chính.
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('tipsBridge', { frame: (index, buffer) => ipcRenderer.invoke('tips:frame', index, buffer) });
