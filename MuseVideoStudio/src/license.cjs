const fs=require('node:fs/promises'),crypto=require('node:crypto'),os=require('node:os');
const{execFileSync}=require('node:child_process');
const DAY=86400000;
// Gói dài hạn (Năm / Vĩnh viễn) = key có thời hạn từ 360 ngày trở lên (tính từ ngày cấp, cả hai mốc đều nằm trong chữ ký của key). Gói 30 ngày, 90 ngày và bản dùng thử thì không.
const LONG_TERM_DAYS=360,LIFETIME_DAYS=3000;
function planOf(license){const days=(license.expiresAt-license.issuedAt)/DAY;return days>=LIFETIME_DAYS?'lifetime':days>=LONG_TERM_DAYS?'year':'short';}
const LONG_TERM_MESSAGE='Tab «Dọn nhà · Sinh tồn» chỉ dùng được với gói Năm hoặc Vĩnh viễn. Bản dùng thử và gói 30 ngày không dùng được tab này. Liên hệ chủ phần mềm để nâng cấp gói rồi nhập key mới.';
// Thể loại «Hoạt hình hài vui» (tab Động vật hoang dã): chỉ gói Vĩnh viễn (key có thời hạn từ 3000 ngày).
const LIFETIME_MESSAGE='Thể loại «Hoạt hình hài vui» chỉ dùng được với gói Vĩnh viễn. Gói Năm, gói 30 ngày và bản dùng thử không dùng được thể loại này (phim tài liệu động vật vẫn dùng bình thường với gói Năm). Liên hệ chủ phần mềm để nâng cấp lên gói Vĩnh viễn rồi nhập key mới.';
// Chế độ «Khí tài đối đầu» (tab So sánh song song): cần key đã mua (gói 30 ngày trở lên); bản dùng thử 24 giờ thì không.
// Tab «Truyện đời thường» (kể chuyện Blender, có nhóm Chiến tranh): chỉ gói Vĩnh viễn.
const LIFE_MESSAGE='Tab «Truyện đời thường» chỉ dùng được với gói Vĩnh viễn. Gói Năm, gói 30 ngày và bản dùng thử không dùng được tab này. Liên hệ chủ phần mềm để nâng cấp lên gói Vĩnh viễn rồi nhập key mới.';
const PAID_MESSAGE='Chế độ «Khí tài đối đầu» chỉ dùng được khi đã mua key (gói 30 ngày trở lên). Bản dùng thử 24 giờ không dùng được chế độ này. Liên hệ chủ phần mềm để mua gói rồi nhập key.';
function deviceCode(){let raw;try{if(process.platform==='win32')raw=execFileSync('reg.exe',['query','HKLM\\SOFTWARE\\Microsoft\\Cryptography','/v','MachineGuid'],{encoding:'utf8',windowsHide:true,timeout:5000}).match(/MachineGuid\s+REG_SZ\s+(\S+)/)?.[1];}catch{}if(!raw&&process.platform==='darwin'){try{raw=execFileSync('/usr/sbin/ioreg',['-rd1','-c','IOPlatformExpertDevice'],{encoding:'utf8',timeout:5000}).match(/"IOPlatformUUID"\s*=\s*"([^"]+)"/)?.[1];}catch{}}return crypto.createHash('sha256').update('MuseVideoStudio|'+(raw||`${os.platform()}|${os.hostname()}|${os.arch()}`)).digest('hex').slice(0,24).toUpperCase();}
function verifyToken(token,{publicKey,device,now=Date.now()}){
 try{if(typeof token!=='string'||token.length>4096)throw Error();const parts=token.trim().split('.');if(parts.length!==2)throw Error();const bytes=Buffer.from(parts[0],'base64url');if(!crypto.verify(null,bytes,publicKey,Buffer.from(parts[1],'base64url')))throw Error();const data=JSON.parse(bytes.toString());if(data.product!=='MuseVideoStudio'||data.device!==device||!Number.isFinite(data.expiresAt)||data.expiresAt<=now||!Number.isFinite(data.issuedAt)||data.issuedAt>now+120000)throw Error();return data;}catch{throw Error('Key không hợp lệ, hết hạn hoặc không dành cho máy này.');}
}
async function createLicense({file,safeStorage,device,publicKey,now=()=>Date.now()}){
 let data,invalid=false;
 const available=()=>safeStorage.isEncryptionAvailable()&&!(process.platform==='linux'&&safeStorage.getSelectedStorageBackend?.()==='basic_text');
 async function save(){if(!available())throw Error('Chưa có mã hóa hệ điều hành để lưu dùng thử/key.');await fs.writeFile(file+'.tmp',safeStorage.encryptString(JSON.stringify(data)),{mode:0o600});await fs.rename(file+'.tmp',file);}
 try{const bytes=await fs.readFile(file);if(!available())invalid=true;else{data=JSON.parse(safeStorage.decryptString(bytes));if(data.version!==1||data.device!==device||!Number.isFinite(data.trialStartedAt)||!Number.isFinite(data.lastSeen)||data.lastSeen<data.trialStartedAt)invalid=true;}}
 catch(e){if(e.code==='ENOENT'){data={version:1,device,trialStartedAt:now(),lastSeen:now(),token:''};if(available())await save();}else invalid=true;}
 function status(){
  if(!available())return{status:'unavailable',device,expiresAt:null,message:'Máy chưa hỗ trợ lưu mã hóa dùng thử/key.'};
  if(invalid||!data)return{status:'locked',device,expiresAt:null,message:'Dữ liệu dùng thử không hợp lệ. Cần chủ phần mềm hỗ trợ.'};
  if(now()<data.lastSeen-120000)return{status:'locked',device,expiresAt:null,message:'Giờ hệ thống lùi so với lần dùng trước. Kiểm tra lại ngày giờ.'};
  if(data.token){try{const license=verifyToken(data.token,{publicKey,device,now:now()});const plan=planOf(license);return{status:'active',device,expiresAt:license.expiresAt,plan,longTerm:plan!=='short',paid:true,message:'Đã kích hoạt key'+(plan==='lifetime'?' (gói Vĩnh viễn).':plan==='year'?' (gói Năm).':'.')};}catch{}}
  const expiresAt=data.trialStartedAt+DAY;
  return{status:now()<expiresAt?'trial':'expired',device,expiresAt,plan:now()<expiresAt?'trial':'',longTerm:false,paid:false,message:now()<expiresAt?'Đang dùng thử 24 giờ.':'Hết 24 giờ dùng thử. Nhập key để tiếp tục tạo video.'};
 }
 return{
  status,
  // Tab «Dọn nhà · Sinh tồn»: giấy phép còn hạn VÀ là gói Năm / Vĩnh viễn.
  async requireLongTerm(){const s=await this.ensureAllowed();if(!s.longTerm)throw Error(LONG_TERM_MESSAGE);return s;},
  // Chế độ «Khí tài đối đầu»: giấy phép còn hạn VÀ là key đã mua (30 ngày, Năm hoặc Vĩnh viễn), không phải bản dùng thử.
  // Thể loại «Hoạt hình hài vui»: giấy phép còn hạn VÀ là gói Vĩnh viễn.
  async requireLifetime(message=LIFETIME_MESSAGE){const s=await this.ensureAllowed();if(s.plan!=='lifetime')throw Error(typeof message==='string'?message:LIFETIME_MESSAGE);return s;},
  async requirePaid(){const s=await this.ensureAllowed();if(!s.paid)throw Error(PAID_MESSAGE);return s;},
  async ensureAllowed(){const s=status();if(!['active','trial'].includes(s.status))throw Error(s.message);data.lastSeen=Math.max(data.lastSeen,now());await save();return s;},
  async activate(token){verifyToken(token,{publicKey,device,now:now()});if(!available())throw Error('Chưa có mã hóa hệ điều hành.');data={version:1,device,trialStartedAt:data?.trialStartedAt||now(),lastSeen:now(),token:token.trim()};invalid=false;await save();return status();}
 };
}
module.exports={createLicense,verifyToken,deviceCode,DAY,planOf,LONG_TERM_DAYS,LONG_TERM_MESSAGE,LIFETIME_MESSAGE,LIFE_MESSAGE,PAID_MESSAGE};
