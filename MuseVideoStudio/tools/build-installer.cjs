// Reuse the portable app's identity, source files and icon so user data and
// licenses remain in the same profile when moving to an installed build.
const {build,Platform,Arch}=require('electron-builder');
const {build:base,version}=require('../package.json');
// Live3D (bộ vẽ 3D thay Blender) đi kèm bộ cài khi CI đã tải bản dựng vào live3d-bin (cả thư mục win-unpacked, chạy ngay không giải nén).
const fs=require('node:fs'),live3d=require('node:path').join(__dirname,'..','live3d-bin');
const withLive3D=fs.existsSync(require('node:path').join(live3d,'Live3D.exe'));
console.log(withLive3D?'Kèm Live3D từ live3d-bin':'Không có live3d-bin: bộ cài không kèm Live3D');
build({targets:Platform.WINDOWS.createTarget('nsis',Arch.x64),publish:'never',config:{
 ...base,
 extraResources:[...(base.extraResources||[]),...(withLive3D?[{from:'live3d-bin',to:'live3d',filter:['**/*']}]:[])],
 win:{...base.win,target:'nsis',artifactName:`MuseVideoStudio-${version}-Setup.exe`},
 nsis:{oneClick:false,perMachine:false,allowElevation:false,allowToChangeInstallationDirectory:true,
  createDesktopShortcut:'always',createStartMenuShortcut:true,shortcutName:'Muse Video Studio',
  include:require('node:path').join(__dirname,'installer-shortcuts.nsh'),
  deleteAppDataOnUninstall:false,runAfterFinish:true,installerLanguages:['en_US','vi_VN'],displayLanguageSelector:true}
}}).catch(error=>{console.error(error);process.exitCode=1;});
