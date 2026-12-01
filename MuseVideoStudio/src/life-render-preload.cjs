// Cầu nối tối thiểu cho cửa sổ ẩn dựng video «Truyện đời thường»: chỉ gửi khung JPEG về tiến trình chính.
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('lifeBridge', { frame: (index, buffer) => ipcRenderer.invoke('life:frame', index, buffer) });
