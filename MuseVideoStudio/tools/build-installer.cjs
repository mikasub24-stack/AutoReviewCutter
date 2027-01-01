// Reuse the portable app's identity, source files and icon so user data and
// licenses remain in the same profile when moving to an installed build.
const {build,Platform,Arch}=require('electron-builder');
const {build:base,version}=require('../package.json');
// Live3D (bộ vẽ 3D thay Blender) đi kèm bộ cài khi CI đã tải bản dựng vào live3d-bin (cả thư mục win-unpacked, chạy ngay không giải nén).
const fs=require('node:fs'),live3d=require('node:path').join(__dirname,'..','live3d-bin');
// Tab «Video mẹo»: bộ mẹo (tips/) luôn đi kèm; Python nhúng + numpy/pillow (build/tips-runtime) khi CI đã chuẩn bị, và bộ vẽ render.dll trong tips/<bộ>/engine.
const withTips=fs.existsSync(require('node:path').join(__dirname,'..','build','tips-runtime','python','python.exe'));
const withLive3D=fs.existsSync(require('node:path').join(live3d,'Live3D.exe'));
// Apply the 1.26.58 renderer sources to a staged upstream Live3D artifact.
if (withLive3D) {
  const path = require('node:path');
  const overlay = path.join(__dirname, '..', 'live3d-overlay', 'web');
  const web = path.join(live3d, 'resources', 'app', 'web');
  if (!fs.existsSync(path.join(web, 'storymain.js'))) throw Error('Live3D artifact lacks resources/app/web/storymain.js');
  for (const f of fs.readdirSync(overlay).filter(n => n.endsWith('.js'))) {
    fs.copyFileSync(path.join(overlay, f), path.join(web, f));
  }
  // Người 3D của «Truyện đời thường» (kèm giấy phép MIT của Microsoft Rocketbox).
  fs.cpSync(path.join(overlay, 'assets', 'people'), path.join(web, 'assets', 'people'), { recursive: true });
}
console.log(withLive3D?'Kèm Live3D từ live3d-bin':'Không có live3d-bin: bộ cài không kèm Live3D');
console.log(withTips?'Kèm bộ vẽ Video mẹo (Python nhúng)':'Không có build/tips-runtime: tab Video mẹo cần Python của máy');
const options={targets:Platform.WINDOWS.createTarget('nsis',Arch.x64),publish:'never',config:{
 ...base,
 extraResources:[...(base.extraResources||[]),...(withLive3D?[{from:'live3d-bin',to:'live3d',filter:['**/*']}]:[]),{from:'tips',to:'tips',filter:['**/*','!**/*.so','!**/__pycache__/**']},...(withTips?[{from:'build/tips-runtime',to:'tips-runtime',filter:['**/*']}]:[])],
 win:{...base.win,target:'nsis',artifactName:`MuseVideoStudio-${version}-Setup.exe`},
 nsis:{oneClick:false,perMachine:false,allowElevation:false,allowToChangeInstallationDirectory:true,
  createDesktopShortcut:'always',createStartMenuShortcut:true,shortcutName:'Muse Video Studio',
  include:require('node:path').join(__dirname,'installer-shortcuts.nsh'),
  deleteAppDataOnUninstall:false,runAfterFinish:true,installerLanguages:['en_US','vi_VN'],displayLanguageSelector:true}
}};
// Windows đôi khi khoá tạm một file vừa chép (virus scan / indexer) → electron-builder báo EBUSY ngẫu nhiên ở file bất kỳ.
// Lỗi này không phải do mã nguồn: dọn thư mục đóng gói dở rồi dựng lại, tối đa 4 lần; lỗi khác thì dừng ngay.
const transient=e=>/EBUSY|EPERM|EMFILE|resource busy or locked/i.test(String(e&&(e.code||'')+' '+(e&&e.message||e)));
(async()=>{
 const path=require('node:path'),dist=path.join(__dirname,'..','dist');
 for(let attempt=1;;attempt++){
  try{await build(options);break;}
  catch(error){
   if(attempt>=4||!transient(error)){console.error(error);process.exitCode=1;return;}
   console.error(`Lần ${attempt}: Windows khoá file tạm thời (${error.code||error.message}), dọn và dựng lại…`);
   fs.rmSync(path.join(dist,'win-unpacked'),{recursive:true,force:true,maxRetries:5,retryDelay:500});
   await new Promise(r=>setTimeout(r,5000*attempt));
  }
 }
 // Không có file Setup thì coi như lỗi (trước đây bước này có thể báo xanh dù chưa dựng được).
 if(!fs.existsSync(path.join(dist,`MuseVideoStudio-${version}-Setup.exe`))){console.error('Thiếu file Setup sau khi dựng');process.exitCode=1;}
})();
