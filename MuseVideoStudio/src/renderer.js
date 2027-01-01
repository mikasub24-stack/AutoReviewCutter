const $=id=>document.getElementById(id);
// Three tabs share one queue, one login and one set of accounts. Each job carries its
// own kind; a tab only shows and runs jobs of its kind.
let mode='video';try{const saved=localStorage.getItem('museStudio.mode');if(saved==='image'||saved==='story'||saved==='restore'||saved==='wild'||saved==='pair'||saved==='maphist'||saved==='life'||saved==='broadcast'||saved==='zoom'||saved==='tips'||saved==='tasks')mode=saved;else if(saved==='vmeo')mode='tips';}catch{}
const isImage=()=>mode==='image';
const isStory=()=>mode==='story';
const isRestore=()=>mode==='restore';
const isWild=()=>mode==='wild';
const isPair=()=>mode==='pair';
const isMap=()=>mode==='maphist';
const isLife=()=>mode==='life';
// Tab «Hoạt hình» dùng chung bảng Truyện đời thường (kịch bản, giọng, phụ đề) nhưng vẽ bằng toon3d; truyện của mỗi tab chỉ hiện ở tab đó.
let lifeLook='';try{lifeLook=localStorage.getItem('museStudio.lifeLook')==='toon'?'toon':'';}catch{}
window.museLifeLook=()=>lifeLook;
const isTasks=()=>mode==='tasks';
const isBroadcast=()=>mode==='broadcast';
const isZoom=()=>mode==='zoom';
const isTips=()=>mode==='tips';
const kindOfJob=j=>j.kind==='image'?'image':j.kind==='story'?'story':j.kind==='restore'?'restore':j.kind==='wild'?'wild':j.kind==='pair'?'pair':j.kind==='crew'?'crew':'video';
// Việc «ảnh» của chế độ Mẹo vặt nằm trong danh sách kể chuyện nhưng hiện như tác vụ ảnh.
const isPhotoJob=j=>j.kind==='image'||j.phase==='image';
const jobsOf=(list,kind=mode)=>(list||[]).filter(j=>kindOfJob(j)===kind);
function imagePrefix(){return isImage()?String($('imagePrefix').value||'').replace(/^\s+/,''):'';}
function withPrefix(prompt){const prefix=imagePrefix();return prefix&&!String(prompt).trimStart().startsWith(prefix.trim())?prefix+prompt:prompt;}
let state,drafts=[],referenceFiles=[],filter='all',restoredQueue=false,firstSnapshot=true,manualScrollUntil=0,lastActiveIds=new Set(),dirty=true,committed=false,toastTimer;
// Tạo ảnh và Tạo video dùng chung giao diện nhưng không được dùng chung bản nháp hoặc ảnh vừa chọn.
const editorMemory=new Map();
const genericEditor=kind=>kind==='video'||kind==='image';
let editorEpoch=0;
function saveEditor(kind){
  if(!genericEditor(kind))return;
  editorMemory.set(kind,{drafts,referenceFiles,dirty,committed,prompts:$('prompts').value,importMode:$('importMode').value,
    referenceMode:$('referenceMode').value,importInfo:$('importInfo').textContent,open:$('editorPanel').open});
}
function loadEditor(kind){
  const saved=editorMemory.get(kind);
  drafts=saved?.drafts||[];referenceFiles=saved?.referenceFiles||[];dirty=saved?.dirty??true;committed=saved?.committed??false;
  $('prompts').value=saved?.prompts||'';$('importMode').value=saved?.importMode||'auto';$('referenceMode').value=saved?.referenceMode||'shared';
  $('rawOptions').hidden=$('importMode').value!=='script';
  $('importInfo').textContent=saved?.importInfo||'';$('editorPanel').open=saved?.open??!restoredQueue;
  mappingInfo(mapped(drafts));renderDrafts();
}
const labels={pending:'Đang chờ',running:'Đang xử lý',completed:'Đã xong',failed:'Cần kiểm tra',interrupted:'Đã dừng'};
function toast(text){$('toast').textContent=text;$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,10000);}
async function call(name,data){try{return await window.studio.invoke(name,data);}catch(e){toast(e.message.replace(/^Error invoking remote method '[^']+': Error: /,''));return null;}}
// Hộp xác nhận xóa DÙNG CHUNG cho mọi tab (thẻ tác vụ, «Xóa toàn bộ danh sách», video Dọn nhà): có ô «xóa luôn file đã tự lưu» (chuyển vào Thùng rác, khôi phục được).
// opts: title, text, label (chữ của ô tick), hint, checked (mặc định tick hay không). Trả về {files:boolean} hoặc null nếu bấm Hủy / Esc. Chữ tiếng Việt được tự dịch theo ngôn ngữ giao diện.
function askDelete({title='Xóa?',text='',label='Xóa luôn file đã tự lưu về máy',hint='File được chuyển vào Thùng rác nên khôi phục được. Bản bạn đã lưu ra nơi khác không bị đụng tới.',checked=false}={}){
  return new Promise(resolve=>{
    const dlg=el('dialog','restoreDeleteDialog deleteDialog');
    const row=el('div','dialogActions'),line=el('label','checkLine'),check=document.createElement('input');check.type='checkbox';check.id='deleteFiles';check.checked=Boolean(checked);
    line.append(check,el('span','',label));
    const cancel=el('button','secondary','Hủy'),ok=el('button','primary','Xóa');cancel.type=ok.type='button';ok.id='deleteOk';cancel.id='deleteCancel';
    row.append(cancel,ok);
    dlg.append(el('h3','',title));if(text)dlg.append(el('p','',text));dlg.append(line,el('p','hint',hint),row);
    let result=null;
    ok.onclick=()=>{result={files:check.checked};dlg.close();};cancel.onclick=()=>dlg.close();
    dlg.addEventListener('close',()=>{dlg.remove();resolve(result);});
    document.body.append(dlg);dlg.showModal();ok.focus();
  });
}
const trashedToast=r=>{if(r?.removed?.trashed>0)toast('Đã chuyển file đã lưu vào Thùng rác (khôi phục được).');};
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;}
const refMode=()=>$('referenceMode').value;
function mapped(items){return window.referenceMap.mapReferences(items,referenceFiles,{mode:refMode()});}
function mappingInfo(result){
  let text=refMode()==='none'?'Không tự gắn ảnh chung; ảnh riêng vẫn giữ.':refMode()==='shared'?`${referenceFiles.length} ảnh chung cho toàn bộ prompt.`:`${referenceFiles.length} ảnh theo số thứ tự.`;
  if(result?.missing.length)text+=` Chưa có ảnh cho prompt: ${result.missing.slice(0,20).join(', ')}${result.missing.length>20?'…':''}.`;
  if(result?.unmatched.length)text+=` ${result.unmatched.length} ảnh không khớp STT, không tự gán sang cảnh khác.`;
  $('referenceInfo').textContent=text;$('imageFolder').disabled=refMode()!=='numbered';
}
function remapDrafts(){const result=mapped(drafts);drafts=result.items;mappingInfo(result);renderDrafts();}
function prepare(){
  try{
    const text=$('prompts').value,mode=$('importMode').value;
    let items=mode==='script'?window.scriptPlanner.planScript(text,{seconds:Number($('scriptSeconds').value),aspect:$('scriptAspect').value,style:$('scriptStyle').value}):window.promptImport.importPrompts(text,{mode});
    const result=mapped(items);drafts=result.items;dirty=false;committed=false;mappingInfo(result);renderDrafts();
    const duration=drafts.every(j=>j.durationSeconds)?drafts.reduce((a,j)=>a+j.durationSeconds,0):null;
    $('importInfo').textContent=`Đã nhận ${drafts.length} prompt hoàn chỉnh${duration?` · mục tiêu ${Math.floor(duration/60)}:${String(duration%60).padStart(2,'0')}`:''}. Xem/sửa hoặc bấm ${isImage()?'Tạo ảnh':'Tạo video'}.`;
    return true;
  }catch(e){toast(e.message);return false;}
}
async function create(startNow,fromInput=false){
  if(fromInput&&(dirty||!drafts.length)){
    if(committed&&!dirty)return toast('Nội dung này đã thêm vào hàng đợi. Bấm Đọc / cập nhật danh sách nếu muốn tạo lại.');
    if(!prepare())return;
  }
  if(!drafts.length||drafts.some(d=>!d.prompt.trim()))return toast('Nhập prompt cho từng dòng hoặc xóa dòng trống.');
  if(startNow){
    if(state.active||state.starting||state.stopping||state.merging||state.packaging)return toast('Dừng hàng đợi hiện tại trước khi tạo lượt mới.');
    if(!state.settings.output)return toast('Chọn thư mục lưu video trước.');
    if(!confirm(isImage()?`Thêm ${drafts.length} prompt ảnh và chạy toàn bộ tác vụ ảnh đang chờ? Tạo ảnh có thể dùng credit Muse. Tool gửi nguyên prompt đã xem, cùng ảnh tham chiếu của từng cảnh.`:`Thêm ${drafts.length} prompt và chạy toàn bộ tác vụ đang chờ? Tạo video có thể dùng credit Muse. Tool gửi nguyên prompt đã xem, cùng ảnh tham chiếu của từng cảnh.`))return;
  }
  const submittedKind=mode,submittedDrafts=drafts;
  const result=await call('add',drafts.map(d=>({...d,kind:submittedKind,prompt:withPrefix(d.prompt),image:d.references?.[0]||'',references:d.references||[]})));
  if(result){
    if(mode===submittedKind&&drafts===submittedDrafts){$('editorPanel').open=false;drafts=[];committed=true;dirty=false;renderDrafts();}
    else{const saved=editorMemory.get(submittedKind);if(saved?.drafts===submittedDrafts)Object.assign(saved,{drafts:[],committed:true,dirty:false,open:false});}
    render(result);if(startNow)render(await call('start',{kind:submittedKind}));
    if(mode===submittedKind)$('queueWorkspace').scrollIntoView({block:'start',behavior:'smooth'});
  }
}
async function pasteImages(event,target){
  const files=[...(event.clipboardData?.files||event.dataTransfer?.files||[])].filter(f=>f.type.startsWith('image/'));
  if(!files.length)return;event.preventDefault();
  const epoch=editorEpoch;const paths=[];for(const file of files){const saved=await call('pasteReference',{bytes:new Uint8Array(await file.arrayBuffer()),name:file.name});if(saved)paths.push(saved);}
  if(!paths.length||epoch!==editorEpoch)return;
  if(target){target.referenceOverride=true;target.references=paths;target.image=paths[0];renderDrafts();}
  else{$('referenceMode').value='shared';referenceFiles=[paths[0]];remapDrafts();}
}
function renderDrafts(){
  $('draftRows').replaceChildren();
  drafts.forEach((draft,index)=>{
    const row=el('div','draftRow'),body=el('div','draftContent');
    body.append(el('strong','',`${draft.title||'Prompt '+(index+1)}${draft.durationSeconds?' · '+draft.durationSeconds+' giây':''}`));
    const input=el('textarea');input.value=draft.prompt;input.placeholder='Prompt hoàn chỉnh của cảnh này';input.oninput=()=>draft.prompt=input.value;
    const refs=el('div','referenceList');for(const file of draft.references||[])refs.append(el('span','referenceName',file.split(/[\\/]/).pop()));
    const actions=el('div','draftTools'),attach=el('button','secondary','Ảnh riêng'),clear=el('button','secondary','Bỏ ảnh dòng này'),remove=el('button','secondary','Xóa dòng');
    attach.onclick=async()=>{const files=await call('images',{multiple:true});if(files?.length){draft.referenceOverride=true;draft.references=files;draft.image=files[0];renderDrafts();}};
    clear.onclick=()=>{draft.referenceOverride=true;draft.references=[];draft.image='';renderDrafts();};remove.onclick=()=>{drafts.splice(index,1);renderDrafts();};actions.append(attach,clear,remove);
    if(draft.referenceOverride){
      const reset=el('button','secondary','Theo cách gắn chung');
      reset.onclick=()=>{delete draft.referenceOverride;remapDrafts();};actions.insertBefore(reset,remove);
    }
    const paste=el('div','pasteZone',`Dán ảnh tại đây cho ${draft.title||'prompt '+(index+1)}`);paste.tabIndex=0;paste.onpaste=e=>pasteImages(e,draft);row.onpaste=e=>{if(e.target!==paste)pasteImages(e,draft);};
    body.append(input,refs,actions,paste);row.append(body);$('draftRows').append(row);
  });
  $('commitDrafts').disabled=$('createDrafts').disabled=!drafts.length;
}

const jobCards=new Map();
const imageStageLabels={waiting:'Đã gửi · chờ Muse tạo ảnh',downloading:'Đang lưu ảnh về máy'};
const stageLabels={entering:'Đang nhập prompt',recovering:'Kiểm tra cảnh dở',preparing:'Chuẩn bị tác vụ',uploading:'Đang tải ảnh tham chiếu',submitting:'Đang gửi prompt',confirming:'Chưa xác nhận Muse nhận prompt',waiting:'Đã gửi · chờ Muse tạo video',downloading:'Đang tải video về máy',cooldown:'Nghỉ trước lượt tiếp theo'};
function localFileUrl(file){
  if(typeof file!=='string'||!file)return '';
  const normalized=file.replace(/\\/g,'/');
  const encode=segment=>encodeURIComponent(segment);
  if(/^[A-Za-z]:\//.test(normalized))return 'file:///'+normalized.slice(0,2)+'/'+normalized.slice(3).split('/').map(encode).join('/');
  if(normalized.startsWith('//')){const [host,...parts]=normalized.slice(2).split('/');if(!host||!/^[\w.-]+$/.test(host))return '';return 'file://'+host+'/'+parts.map(encode).join('/');}
  if(normalized.startsWith('/'))return 'file://'+normalized.split('/').map(encode).join('/');
  return '';
}
function text(node,value){const next=value==null?'':String(value);if(node.textContent!==next)node.textContent=next;}
function timeValue(value){if(typeof value==='number'&&Number.isFinite(value))return value;const parsed=typeof value==='string'?Date.parse(value):NaN;return Number.isFinite(parsed)?parsed:null;}
function elapsedText(job){
  const started=timeValue(job.startedAt);if(started===null)return '';
  const finished=timeValue(job.finishedAt??job.completedAt);
  if(job.status!=='running'&&finished===null)return '';
  const seconds=Math.max(0,Math.floor(((finished??Date.now())-started)/1000));
  return `Đã xử lý ${Math.floor(seconds/60)}:${String(seconds%60).padStart(2,'0')}`;
}
function bytesText(bytes){if(!Number.isFinite(bytes)||bytes<0)return '';if(bytes<1024)return `${Math.round(bytes)} B`;if(bytes<1048576)return `${(bytes/1024).toFixed(1)} KB`;return `${(bytes/1048576).toFixed(1)} MB`;}
function updateElapsed(row){text(row.elapsed,elapsedText(row.job));row.elapsed.hidden=!row.elapsed.textContent;}
function makeCard(id){
  const card=el('article','card');card.dataset.jobId=id;
  const preview=el('div','preview'),media=el('div','previewMedia'),number=el('span','number'),mediaLabel=el('span','mediaLabel');preview.append(media,number,mediaLabel);
  const body=el('div','cardBody'),badge=el('span','badge'),title=el('h3','jobTitle'),prompt=el('p','prompt'),meta=el('p','meta');
  const stage=el('div','jobStage'),stageName=el('strong','stageName'),stageMessage=el('p','stageMessage'),observed=el('div','observedProgress'),progress=el('progress','jobProgress'),progressText=el('span','progressText'),elapsed=el('span','elapsed');
  progress.max=100;observed.append(progress,progressText);stage.append(stageName,stageMessage,observed,elapsed);
  const source=el('details','jobSource'),sourceTitle=el('summary','','Nội dung gốc'),sourceBody=el('p');source.append(sourceTitle,sourceBody);
  const disclosure=el('details','promptDisclosure');disclosure.append(el('summary','','Nội dung prompt'),prompt);
  const steps=el('div','phaseSteps');for(const title of ['Ảnh','Gửi','Tạo','Tải'])steps.append(el('span','',title));
  const activity=el('progress','activityBar');activity.removeAttribute('value');activity.setAttribute('aria-label','Đang xử lý, chưa có phần trăm từ Muse');stage.append(activity);
  const fileLine=el('p','fileLine');
  const error=el('p','error'),actions=el('div','cardActions');
  const head=el('div','cardHead'),editBtn=el('button','miniBtn','✎ Sửa prompt');editBtn.type='button';editBtn.setAttribute('aria-expanded','false');
  editBtn.title='Sửa prompt của cảnh này, rồi chỉ lưu hoặc lưu và gửi lại.';head.append(badge,editBtn);
  const row={card,preview,media,number,mediaLabel,body,badge,title,prompt,meta,stage,stageName,stageMessage,observed,progress,progressText,elapsed,source,sourceBody,error,actions,job:null,mediaKey:null,steps,activity,fileLine};
  Object.assign(row,{head,editBtn,editor:null});
  row.editBtn.onclick=()=>{
    if(!row.editor)buildEditor(row);
    else if(!row.editor.hidden){closeEditor(row);return;}
    row.editArea.value=row.job?.lockedInput?.prompt||row.job?.prompt||'';row.editor.hidden=false;row.editBtn.setAttribute('aria-expanded','true');
    updateEditor(row,row.job);row.editArea.focus();
  };
  function action(label,fn){const button=el('button','secondary',label);button.onclick=fn;actions.append(button);return button;}
  row.reveal=action('Mở vị trí video',()=>call('reveal',row.job.id));
  row.recover=action('Tìm / tải video đã tạo',async()=>render(await call('retryDownload',row.job.id)));
  row.recover.title='Tìm kết quả từ prompt đã gửi, không gửi lại prompt mới.';
  row.retry=action('Gửi lại prompt',async()=>{if(confirm('Kiểm tra Muse trước. Gửi lại prompt có thể tạo video trùng nếu tác vụ trước đã gửi.'))render(await call('retry',row.job.id));});
  row.upload=el('button','secondary','Tải video lên');row.upload.onclick=async()=>{if(row.job.status==='running'&&!confirm('Cảnh này đang chờ Muse. Chọn video sẽ dừng cảnh ở Muse và dùng video bạn chọn thay thế. Tiếp tục?'))return;render(await call('attachVideo',{id:row.job.id}));};
  row.upload.title='Tự thêm video cho cảnh này (đã tạo ở nơi khác): chọn file MP4 / WebM, tool đặt tên theo số cảnh và coi cảnh là đã xong.';
  row.remove=action('Xóa',async()=>{
    const j=row.job;
    if(j.kind==='story'){   // thẻ cảnh của Kể chuyện: như trước (clip đã tải vào Thùng rác). Xóa CẢ truyện kèm tùy chọn giữ file: nút «Xóa» ở danh sách «Truyện đã tạo».
      const last=!(state?.jobs||[]).some(x=>x.kind==='story'&&x.storyId===j.storyId&&x.id!==j.id);
      if(last&&!confirm('Đây là cảnh cuối của truyện '+j.storyId+'. Xóa sẽ chuyển cả thư mục KeChuyen/'+j.storyId+' (clip, ảnh, video ghép) vào Thùng rác. Tiếp tục?'))return;
      if(!last&&j.output&&!confirm('Xóa cảnh này? Clip đã tải của cảnh cũng được chuyển vào Thùng rác.'))return;
    }
    // Tab Video / Ảnh: mỗi thẻ là một tác vụ, nên có ô «xóa luôn file đã tự lưu» (Thùng rác). Cảnh của Dọn nhà / Động vật chỉ là một phần của video: xóa video ở danh sách của tab đó.
    if((j.kind==='video'||j.kind==='image')&&j.output){
      const pick=await askDelete({title:'Xóa tác vụ này?',text:'Tác vụ sẽ bị bỏ khỏi danh sách.',label:'Xóa luôn file đã tự lưu về máy của tác vụ này'});
      if(!pick)return;
      const result=await call('remove',pick.files?{id:j.id,deleteFiles:true}:j.id);render(result);trashedToast(result);return;
    }
    render(await call('remove',j.id));
  });
  row.regenerate=action('Tạo lại',async()=>{
    const j=row.job;   // cảnh lỗi đã gửi tới Muse thì có thể ra video trùng: hỏi như «Gửi lại prompt»
    if(['failed','interrupted'].includes(j.status)&&(j.mayHaveSubmitted||j.submittedAt||j.resultReadyAt)&&!confirm('Kiểm tra Muse trước. Gửi lại prompt có thể tạo video trùng nếu tác vụ trước đã gửi.'))return;
    const acc=Number(row.acctSel.value)||0;   // 0 = giữ tài khoản cũ của cảnh
    render(await call('regenerate',acc&&acc!==(Number(j.account)||1)?{id:j.id,account:acc}:j.id));
  });
  row.regenerate.title='Tạo lại cảnh này; giữ video cũ. Chọn TK ở ô bên cạnh nếu muốn chạy bằng tài khoản khác.';
  row.exclude=action('Bỏ khỏi video',async()=>{const j=row.job,meta=state.restore?.stories?.[j.storyId],out=(meta?.excluded||[]).map(Number).includes(Number(j.number));render(await call('restoreExclude',{storyId:j.storyId,number:j.number,exclude:!out}));});
  row.exclude.title='Cảnh sai đồ vật hoặc hành động? Loại cảnh này khỏi video (không xóa clip), rồi bấm «Dựng lại video» ở phần Dọn nhà. Bấm lần nữa để đưa lại.';
  row.cancelBtn=action('Dừng cảnh này',async()=>{if(row.job.status==='pending'){if(confirm('Dừng cảnh này (chưa chạy)? Cảnh thành «Đã dừng» để bạn sửa prompt rồi bấm «Gửi lại prompt» tạo lại sau. Các cảnh khác vẫn chạy tiếp.'))render(await call('holdJob',row.job.id));return;}if(confirm('Dừng chờ cảnh này? Các cảnh khác vẫn chạy tiếp. Cảnh này thành «Bị gián đoạn»: sau đó có thể «Tìm / tải video đã tạo» hoặc «Gửi lại prompt».'))render(await call('cancelJob',{id:row.job.id,mode:'skip'}));});
  row.cancelBtn.title='Không chờ cảnh này nữa; tab khác vẫn chạy tiếp.';row.cancelBtn.classList.add('danger');
  row.restartBtn=action('Tạo lại ngay',async()=>{if(confirm('Bấm dừng cảnh này trong Muse rồi gửi lại prompt ngay? Nếu Muse đang tạo dở thì phần đó bị bỏ.'))render(await call('cancelJob',{id:row.job.id,mode:'again'}));});
  row.restartBtn.title='Dừng chờ và gửi lại prompt của cảnh này ngay.';
  // Ô chọn tài khoản dùng chung cho «Thử TK khác» (thẻ đang chạy, nằm cạnh nút đó) và «Tạo lại» (các thẻ còn lại); updateCard đặt nó đúng chỗ.
  row.acctSel=el('select','acctSel');row.acctSel.hidden=true;row.acctSel.setAttribute('aria-label','Tài khoản sẽ chạy cảnh này');
  row.acctSel.title='Chọn tài khoản sẽ chạy cảnh này. Để mặc định thì tool tự chọn / giữ tài khoản cũ.';
  row.otherBtn=action('Thử TK khác',async()=>{
    const acc=Number(row.acctSel.value)||0;
    const ok=acc?confirm(`Bấm dừng cảnh này ở TK ${row.job.account||'hiện tại'} rồi gửi lại prompt sang TK ${acc}? Nếu Muse đang tạo dở thì phần đó bị bỏ.`):confirm('Bấm dừng cảnh này ở tài khoản hiện tại rồi gửi lại prompt sang một tài khoản khác? Dùng khi tài khoản này đã hết lượt tạo video. Nếu Muse đang tạo dở thì phần đó bị bỏ.');
    if(ok)render(await call('cancelJob',acc?{id:row.job.id,mode:'other',account:acc}:{id:row.job.id,mode:'other'}));
  });
  row.otherBtn.title='Dừng chờ ở tài khoản này và gửi cảnh sang tài khoản khác (khi tài khoản hết lượt tạo video). Chọn TK ở ô bên cạnh, hoặc để «tự chọn».';
  const previewActions=el('div','previewActions');previewActions.append(row.cancelBtn,row.restartBtn,row.otherBtn,row.upload);preview.append(previewActions);row.previewActions=previewActions;
  row.edit=action('Đưa về sửa',async()=>{const result=await call('remove',row.job.id);if(result){drafts.push({...row.job});$('editorPanel').open=true;renderDrafts();render(result);$('editorPanel').scrollIntoView({block:'nearest'});}});
  body.append(head,title,meta,steps,stage,fileLine,disclosure,source,error,actions);card.append(preview,body);return row;
}
// Ô «Sửa prompt»: chỉ dựng khi bấm lần đầu (hàng trăm thẻ không phải mang thêm hàng trăm ô nhập).
function closeEditor(row){if(row.editor)row.editor.hidden=true;row.editBtn.setAttribute('aria-expanded','false');}
function buildEditor(row){
  const editor=el('div','promptEditor'),editArea=el('textarea'),editHint=el('p','editHint'),editBar=el('div','editBar');
  editArea.rows=9;editArea.spellcheck=false;editArea.setAttribute('aria-label','Prompt gửi Muse');
  const editSave=el('button','secondary','Lưu'),editSend=el('button','secondary','Lưu và gửi lại ngay'),editCancel=el('button','secondary','Hủy');
  for(const b of [editSave,editSend,editCancel])b.type='button';
  editBar.append(editSave,editSend,editCancel);editor.append(editArea,editHint,editBar);editor.hidden=true;
  Object.assign(row,{editor,editArea,editHint,editSave,editSend,editCancel});
  row.head.after(editor);
  editCancel.onclick=()=>closeEditor(row);
  const submit=async resend=>{
    const prompt=editArea.value.trim();
    if(!prompt){toast('Prompt không được để trống.');return;}
    const running=row.job.status==='running';
    if(resend&&running&&!confirm('Bấm dừng cảnh này trong Muse rồi gửi lại với prompt mới ngay? Nếu Muse đang tạo dở thì phần đó bị bỏ.'))return;
    if(resend&&!running&&!confirm('Gửi lại prompt mới? Nếu prompt cũ đã tạo xong trong Muse thì có thể ra video trùng.'))return;
    const result=await call('editPrompt',{id:row.job.id,prompt,resend});
    if(result){closeEditor(row);render(result);toast(resend?(running?'Đã sửa prompt, cảnh sẽ được gửi lại ngay.':'Đã sửa prompt. Cảnh đã về hàng chờ: bấm Tiếp tục để chạy.'):'Đã lưu prompt mới. Cảnh sẽ gửi bản này khi chạy.');}
  };
  editSave.onclick=()=>submit(false);editSend.onclick=()=>submit(true);
}
// Đang chạy chỉ có «Lưu và gửi lại ngay»; chờ chạy chỉ cần «Lưu»; lỗi / bị gián đoạn có cả hai; cảnh đã xong thì không sửa.
function updateEditor(row,job){
  const done=job.status==='completed',running=job.status==='running',busy=Boolean(state.stopping||state.merging||state.packaging);
  row.editBtn.hidden=done;row.editBtn.disabled=busy;
  if(!row.editor)return;
  if(done)closeEditor(row);
  row.editSave.hidden=running;row.editSend.hidden=job.status==='pending';row.editSend.disabled=row.editSave.disabled=busy;
  text(row.editHint,running?'Cảnh đang chạy với prompt cũ. Lưu prompt mới sẽ dừng cảnh trong Muse rồi gửi lại ngay.':job.status==='pending'?'Cảnh chưa chạy: lưu thì lần chạy tới gửi prompt mới.':'Sửa xong lưu để giữ, hoặc lưu và gửi lại (cảnh về hàng chờ, bấm Tiếp tục để chạy).');
}
function updateMedia(row,job){
  const photo=isPhotoJob(job),output=localFileUrl(job.output||job.previousOutput),image=localFileUrl(job.lockedInput?.references?.[0]?.path||job.image||job.references?.[0]);
  const key=output?(photo?'photo:':'video:')+output:image?'image:'+image:'empty';
  text(row.mediaLabel,output?(!job.output&&job.previousOutput?(photo?'Ảnh trước':'Video trước'):(photo?'Ảnh đã lưu':'Video đã tải')):image?'Ảnh tham chiếu':(photo?'Chưa có ảnh':'Chưa có video'));
  if(row.mediaKey===key)return;
  const previousVideo=row.media.querySelector('video');if(previousVideo){previousVideo.pause();lazyVideoObserver?.unobserve(previousVideo);}
  row.media.replaceChildren();row.mediaKey=key;row.preview.classList.toggle('hasVideo',Boolean(output)&&!photo);
  if(output&&photo){
    const img=el('img','resultImage');img.src=output;img.alt=`Ảnh ${job.title||'kết quả'}`;img.loading='lazy';
    const note=el('span','mediaError','Không mở được ảnh này. Dùng “Mở vị trí ảnh” để kiểm tra file.');note.hidden=true;
    img.onerror=()=>{note.hidden=false;};row.media.append(img,note);
  }else if(output){
    const video=el('video','resultVideo');video.controls=true;video.preload='none';video.playsInline=true;video.dataset.src=output;lazyVideo(video);video.setAttribute('aria-label',`Video ${job.title||'kết quả'}`);
    const note=el('span','mediaError','Không mở được video này. Dùng “Mở vị trí video” để kiểm tra file.');note.hidden=true;
    video.onerror=()=>{note.hidden=false;};row.media.append(video,note);
  }else if(image){
    const img=el('img');img.src=image;img.alt='Ảnh tham chiếu';img.onerror=()=>img.replaceWith(el('span','glyph','▧'));row.media.append(img);
  }else row.media.append(el('span','glyph','▷'));
}
// Ô chọn tài khoản của thẻ: chỉ dựng lại khi đổi trạng thái / TK của cảnh / số TK / TK đang nghỉ, để không làm mất lựa chọn đang chọn dở mỗi lần Muse báo tiến độ.
function updateAccountSelect(row,job){
  const total=Math.max(1,Number(state.settings.accountCount)||1),running=job.status==='running',cur=Number(job.account)||(running?0:1);
  const resting=Array.isArray(state.resting)?state.resting:[];
  const show=total>1&&(running?!row.otherBtn.hidden:!row.regenerate.hidden);
  row.acctSel.hidden=!show;if(!show)return;
  const host=running?row.previewActions:row.actions;
  if(row.acctSel.parentNode!==host){if(running)row.otherBtn.after(row.acctSel);else row.regenerate.before(row.acctSel);}
  row.acctSel.disabled=running?row.cancelBtn.disabled:row.regenerate.disabled;
  const key=[running?'r':'n',cur,total,resting.join(',')].join('|');if(row.acctKey===key)return;
  const before=row.acctSel.value;row.acctKey=key;
  const first=el('option','',running?'Sang TK: tự chọn':`Chạy ở TK ${cur} (cũ)`);first.value='';
  const options=[first];
  for(let i=1;i<=total;i++){if(i===cur)continue;const o=el('option','',(running?'Sang TK ':'Chạy ở TK ')+i+(resting.includes(i)?' (đang nghỉ)':''));o.value=String(i);options.push(o);}
  row.acctSel.replaceChildren(...options);row.acctSel.value=options.some(o=>o.value===before)?before:'';
}
// Hàng trăm thẻ cảnh đã xong, mỗi thẻ một trình phát video: nạp hết cùng lúc làm Electron đứng. Chỉ nạp video đang gần vùng nhìn thấy; kéo đi xa thì nhả (trừ video đang phát / đã tua dở).
const lazyVideoObserver=typeof IntersectionObserver==='function'?new IntersectionObserver(entries=>{
  for(const e of entries){
    const v=e.target;
    if(e.isIntersecting){if(!v.getAttribute('src')&&v.dataset.src){v.preload='metadata';v.src=v.dataset.src;}}
    else if(v.getAttribute('src')&&v.paused&&!v.seeking&&!(v.currentTime>0)){v.removeAttribute('src');v.load();}
  }
},{rootMargin:'500px 0px'}):null;
function lazyVideo(video){if(lazyVideoObserver)lazyVideoObserver.observe(video);else{video.preload='metadata';video.src=video.dataset.src;}}
function updateCard(row,job,index){
  row.job=job;row.card.dataset.status=job.status;updateMedia(row,job);updateEditor(row,job);
  const displayNumber=Number.isInteger(job.number)&&job.number>0?job.number:job.order||index+1;
  text(row.number,'#'+displayNumber);text(row.title,job.title||`Prompt ${displayNumber}`);row.card.setAttribute('aria-label',`${job.title||'Prompt '+displayNumber} · ${labels[job.status]||job.status}`);
  row.badge.className='badge '+job.status;text(row.badge,labels[job.status]||job.status);text(row.prompt,job.lockedInput?.prompt||job.prompt);
  text(row.meta,`${job.lockedInput?'🔒 Đã khóa · ':''}${job.references?.length||0} ảnh tham chiếu${job.account?' · TK '+job.account:''}${job.status==='pending'&&job.wantAccount?' · sẽ chạy ở TK '+job.wantAccount:''}${job.durationSeconds?' · '+job.durationSeconds+'s':''}`);
  const active=job.status==='running';
  const photo=isPhotoJob(job);
  const stageName=job.status==='completed'?(photo?'✓ Đã lưu xong ảnh':'✓ Đã tải xong video'):(photo&&imageStageLabels[job.stage])||stageLabels[job.stage]||labels[job.status]||'Đang chờ';
  text(row.reveal,photo?'Mở vị trí ảnh':'Mở vị trí video');text(row.recover,photo?'Tìm / lưu ảnh đã tạo':'Tìm / tải video đã tạo');text(row.regenerate,'Tạo lại');
  [...row.steps.children].forEach((step,i)=>text(step,(photo?['Đính kèm','Gửi','Tạo','Lưu']:['Ảnh','Gửi','Tạo','Tải'])[i]));
  text(row.stageName,stageName);row.stage.classList.toggle('active',active);
  text(row.stageMessage,job.stageMessage||'');row.stageMessage.title=job.stageMessage||'';row.stageMessage.hidden=!row.stageMessage.textContent;
  let observed=null,label='';
  const bytes=job.downloadProgress;
  if(job.stage==='downloading'&&bytes&&Number.isFinite(bytes.receivedBytes)&&bytes.receivedBytes>=0){
    label=`Đã tải ${bytesText(bytes.receivedBytes)}`;
    if(Number.isFinite(bytes.totalBytes)&&bytes.totalBytes>0){observed=Math.min(100,100*bytes.receivedBytes/bytes.totalBytes);label+=` / ${bytesText(bytes.totalBytes)} · ${observed.toFixed(0)}%`;}
  }else if(job.status==='running'&&['waiting','confirming'].includes(job.stage)&&typeof job.progress==='number'&&Number.isFinite(job.progress)&&job.progress>=0&&job.progress<=100){observed=job.progress;label=`Muse: ${job.progress.toFixed(0)}%`;}
  row.observed.hidden=!label;row.progress.hidden=observed===null;if(observed!==null)row.progress.value=observed;text(row.progressText,label);
  row.activity.hidden=!active||observed!==null;
  const phase=job.status==='completed'?4:({entering:0,recovering:-1,preparing:0,uploading:0,submitting:1,confirming:1,waiting:2,downloading:3,cooldown:0})[job.stage]??-1;
  [...row.steps.children].forEach((step,index)=>{step.className=index<phase?'done':active&&index===phase?'current':'';});
  text(row.fileLine,job.output?'✓ '+job.output.split(/[\\/]/).pop()+(job.outputs?.length>1?` (+${job.outputs.length-1} ảnh)`:''):job.previousOutput?'Bản trước: '+job.previousOutput.split(/[\\/]/).pop():'');row.fileLine.hidden=!(job.output||job.previousOutput);
  updateElapsed(row);
  const source=typeof job.source==='string'?job.source.trim():'';row.source.hidden=!source||source===job.prompt?.trim();text(row.sourceBody,source);
  text(row.error,job.error||'');row.error.hidden=!job.error;
  row.reveal.hidden=!(job.output||job.previousOutput);
  row.cancelBtn.hidden=!['running','pending'].includes(job.status)||(job.status==='pending'&&Boolean(job.mayHaveSubmitted||job.submittedAt));row.restartBtn.hidden=job.status!=='running';row.cancelBtn.disabled=row.restartBtn.disabled=Boolean(state.stopping||state.merging||state.packaging);
  row.otherBtn.hidden=job.status!=='running'||!(Number(state.settings.accountCount)>1)||Boolean(Number(state.settings.createAccount));row.otherBtn.disabled=row.cancelBtn.disabled;
  row.upload.hidden=photo||job.kind==='image'||job.status==='completed';row.upload.disabled=Boolean(state.stopping||state.merging||state.packaging);
  const rmeta=job.kind==='restore'&&job.phase==='clip'?state.restore?.stories?.[job.storyId]:null,left=Boolean(rmeta&&(rmeta.excluded||[]).map(Number).includes(Number(job.number)));
  // Chỉ thẻ cảnh dọn nhà mới đụng tới nút này; nhãn chỉ đặt lại khi đổi trạng thái (đặt lại mỗi lần cập nhật sẽ bắt bộ dịch dịch lại hàng trăm thẻ liên tục).
  const showExclude=Boolean(rmeta&&job.status==='completed');
  if(row.exclude.hidden===showExclude)row.exclude.hidden=!showExclude;
  if(showExclude){
    if(row.excludeLeft!==left){row.excludeLeft=left;row.exclude.textContent=left?'Đưa lại vào video':'Bỏ khỏi video';}
    row.exclude.disabled=Boolean(state.active||state.starting||state.stopping||state.merging||state.packaging||state.restore?.busy);
  }
  if(left){row.fileLine.hidden=false;text(row.fileLine,(job.output?'✓ '+job.output.split(/[\\/]/).pop():'')+' · đang bỏ khỏi video');}
  row.regenerate.hidden=!['completed','failed','interrupted'].includes(job.status);row.regenerate.disabled=Boolean(state.starting||state.stopping||state.testing||state.merging||state.packaging);   // lô đang chạy vẫn bấm được: cảnh được xếp chạy lại
  const recoverable=['failed','interrupted'].includes(job.status)&&Boolean(job.mayHaveSubmitted||job.submittedAt||job.resultReadyAt);
  row.recover.hidden=!recoverable;row.recover.disabled=Boolean(state.active||state.starting||state.stopping||state.merging||state.packaging);
  row.retry.hidden=!['failed','interrupted'].includes(job.status);row.remove.hidden=job.status==='running';row.edit.hidden=job.kind==='story'||job.kind==='restore'||job.kind==='wild'||job.kind==='pair'||job.status!=='pending'||Boolean(job.lockedInput);row.retry.disabled=Boolean(state.active||state.starting||state.stopping);
  updateAccountSelect(row,job);
  row.card.hidden=!(filter==='all'||(filter==='failed'?['failed','interrupted'].includes(job.status):job.status===filter));
}
function renderJobs(jobs){
  requestAnimationFrame(fitQueueViewport);
  const ids=new Set(jobs.map(job=>job.id));
  for(const [id,row]of jobCards)if(!ids.has(id)){const gone=row.media.querySelector('video');if(gone){gone.pause();lazyVideoObserver?.unobserve(gone);}row.card.remove();jobCards.delete(id);}
  let cursor=$('jobs').firstElementChild;
  jobs.forEach((job,index)=>{
    let row=jobCards.get(job.id);if(!row){row=makeCard(job.id);jobCards.set(job.id,row);}
    updateCard(row,job,index);
    // Leave existing cards in place on progress updates: moving a video node
    // through a detached fragment can reset its playback in Chromium.
    if(row.card===cursor)cursor=cursor.nextElementSibling;else $('jobs').insertBefore(row.card,cursor);
  });
  $('empty').hidden=jobs.length>0;
  const activeIds=new Set(jobs.filter(j=>j.status==='running').map(j=>j.id));
  const next=jobs.find(j=>activeIds.has(j.id)&&!lastActiveIds.has(j.id));lastActiveIds=activeIds;
  if(next&&$('followRunning').checked&&Date.now()>manualScrollUntil){
    requestAnimationFrame(()=>{const card=jobCards.get(next.id)?.card,grid=$('jobs');if(!card)return;const c=card.getBoundingClientRect(),g=grid.getBoundingClientRect();if(c.top<g.top||c.bottom>g.bottom)grid.scrollTo({top:grid.scrollTop+c.top-g.top,behavior:'smooth'});});
  }
}

setInterval(()=>{for(const row of jobCards.values())if(row.job?.status==='running')updateElapsed(row);if(state)renderRunning(jobsOf(state.jobs));},1000);

// Dải «Đang làm»: mỗi cảnh đang chạy một nút (số cảnh · TK · thời gian · bước) giữa hàng trăm thẻ; bấm để nhảy tới đúng thẻ. Quá ngưỡng báo chậm thì có ⚠.
const runChips=new Map();
function jumpToJob(id){
  const row=jobCards.get(id);if(!row)return;
  manualScrollUntil=Date.now()+10000;   // «Theo cảnh đang chạy» không giật lại ngay
  const grid=$('jobs');grid.scrollIntoView({block:'nearest'});   // đảm bảo danh sách đang hiện trên màn hình
  const c=row.card.getBoundingClientRect(),g=grid.getBoundingClientRect();grid.scrollTo({top:grid.scrollTop+c.top-g.top,behavior:'smooth'});   // đầu thẻ lên đầu danh sách (thẻ cao hơn khung nên không căn giữa)
  row.card.classList.remove('flash');void row.card.offsetWidth;row.card.classList.add('flash');
  setTimeout(()=>row.card.classList.remove('flash'),2800);
}
function renderRunning(jobs){
  const box=$('runningNow');if(!box)return;
  const running=jobs.filter(j=>j.status==='running'),ids=new Set(running.map(j=>j.id));
  for(const [id,chip] of runChips)if(!ids.has(id)){chip.remove();runChips.delete(id);}
  const limit=Math.max(1,Number(state?.settings?.timeoutMinutes)||15)*60000;
  running.forEach(j=>{
    let chip=runChips.get(j.id);
    if(!chip){chip=el('button','runChip');chip.type='button';chip.onclick=()=>jumpToJob(j.id);runChips.set(j.id,chip);box.append(chip);}
    const started=timeValue(j.startedAt),ms=started===null?0:Math.max(0,Date.now()-started),sec=Math.floor(ms/1000),slow=started!==null&&ms>limit;
    const n=Number.isInteger(j.number)&&j.number>0?j.number:j.order||jobs.indexOf(j)+1;
    text(chip,`${slow?'⚠ ':''}#${n}${j.account?' · TK '+j.account:''} · ${Math.floor(sec/60)}:${String(sec%60).padStart(2,'0')}`);
    chip.classList.toggle('slow',slow);
    chip.title=slow?`Cảnh này chạy quá ${Math.round(limit/60000)} phút (ngưỡng báo chậm). Bấm để mở thẻ, rồi chọn «Dừng cảnh này», «Tạo lại ngay» hoặc «Thử TK khác».`:'Bấm để nhảy tới thẻ cảnh này.';
  });
  box.hidden=!running.length;
}

function applyMode(){
  const image=isImage(),restore=isRestore(),story=isStory(),wild=isWild(),pair=isPair(),map=isMap(),life=isLife(),tasks=isTasks(),broadcast=isBroadcast(),zoom=isZoom(),tips=isTips(),folderTab=story||restore||wild||pair||map||life||tasks||broadcast||zoom||tips;
  text($('headingText'),tasks?'Tác vụ đã tạo':tips?'Video mẹo mộc 3D':zoom?'Video zoom khoa học':broadcast?'Kíp lái & bảng điểm':life?(lifeLook==='toon'?'Video chiến tranh 2D':'Video truyện đời thường'):map?'Video bản đồ lịch sử':pair?'Danh sách clip video so sánh song song':wild?'Danh sách cảnh phim động vật hoang dã':restore?'Danh sách cảnh dọn nhà · sinh tồn':story?'Danh sách clip kể chuyện':image?'Danh sách tạo ảnh':'Danh sách tạo video');
  for(const [id,on] of [['navTasks',tasks],['navQueue',!image&&!story&&!restore&&!wild&&!pair&&!map&&!life&&!tasks&&!broadcast&&!zoom&&!tips],['navImage',image],['navStory',story],['navRestore',restore],['navWild',wild],['navPair',pair],['navMap',map],['navLife',life&&lifeLook!=='toon'],['navToon',life&&lifeLook==='toon'],['navBroadcast',broadcast],['navZoom',zoom],['navTips',tips]]){$(id).classList.toggle('selected',on);$(id).setAttribute('aria-pressed',String(on));}
  $('outputTools').hidden=image||folderTab;$('imagePrefixControl').hidden=!image;
  $('editorPanel').hidden=folderTab;$('toggleEditor').hidden=folderTab;$('storyPanel').hidden=!story;$('storyOutput').hidden=!story;$('restorePanel').hidden=!restore;$('wildPanel').hidden=!wild;$('pairPanel').hidden=!pair;$('mapPanel').hidden=!map;$('lifePanel').hidden=!life;$('tasksPanel').hidden=!tasks;$('broadcastPanel').hidden=!broadcast;$('zoomPanel').hidden=!zoom;$('tipsPanel').hidden=!tips;$('queueWorkspace').hidden=map||life||tasks||broadcast||zoom||tips;
  text($('footNote'),tasks?'Danh sách này chỉ đọc từ dữ liệu đã lưu: mở lại app vẫn thấy mọi video đã tạo, dù xong hay còn dở.':tips?'Mộc lưu trong thư mục «VideoMeo», Lát gạch trong «MeoVat»: video dài, Shorts, chữ đăng YouTube và ảnh bìa.':zoom?'Video lưu trong thư mục «ZoomKhoaHoc», mỗi lần dựng một file MP4 mới.':broadcast?'Muse tạo clip và app tự ghép với bảng điểm anh nhập.':life?'Video lưu trong thư mục «TruyenDoiThuong» theo từng truyện: truyện, lời đọc và file MP4 hoàn chỉnh.':map?'Video lưu trong thư mục «BanDo» theo từng video: kịch bản, lời đọc và file MP4 hoàn chỉnh.':pair?'Ảnh nền và clip lưu trong thư mục «SoSanh» theo từng video; video hoàn chỉnh được lồng tiếng, thêm chữ và âm thanh rồi dựng tự động ở cuối.':wild?'Ảnh và clip lưu trong thư mục «DongVat» (phim tài liệu) hoặc «HoatHinh» (hoạt hình) theo từng phim; phim hoàn chỉnh được dựng tự động ở cuối.':restore?'Cảnh lưu trong thư mục «DonNha» theo từng video; video hoàn chỉnh được dựng tự động ở cuối.':story?'Clip kể chuyện lưu trong thư mục «KeChuyen» theo từng truyện, đánh số cảnh 001, 002, 003…':image?'Ảnh lưu vào thư mục «Anh» theo số prompt: 001, 002, 003…':'Video lưu theo số prompt: 001, 002, 003…');
  text($('emptyTitle'),pair?'Sẵn sàng cho video so sánh song song mới':wild?'Sẵn sàng cho phim động vật hoang dã mới':restore?'Sẵn sàng cho video dọn nhà / sinh tồn mới':story?'Sẵn sàng cho câu chuyện mới':image?'Sẵn sàng cho ảnh mới':'Sẵn sàng cho video mới');
  text($('quickCreate'),image?'▶ Tạo ảnh':'▶ Tạo video');text($('createDrafts'),image?'▶ Tạo ảnh':'▶ Tạo video');
  const script=$('importMode').querySelector('option[value="script"]');script.disabled=image;
  if(image&&$('importMode').value==='script'){$('importMode').value='auto';$('rawOptions').hidden=true;}
}
function setMode(next){
  if(next===mode)return;
  saveEditor(mode);editorEpoch++;mode=next;if(genericEditor(mode))loadEditor(mode);try{localStorage.setItem('museStudio.mode',mode);}catch{}
  filter='all';document.querySelectorAll('[data-filter]').forEach(x=>x.classList.toggle('active',x.dataset.filter==='all'));
  if(state)render(state);else applyMode();
}
try{$('imagePrefix').value=localStorage.getItem('museStudio.imagePrefix')||'';}catch{}
$('imagePrefix').oninput=()=>{try{localStorage.setItem('museStudio.imagePrefix',$('imagePrefix').value);}catch{}};
function render(next){
  if(!next)return;
  $('appVersion').textContent='Phiên bản V1 · '+(next.version||'dev');
  state=next;if(state.settings.language&&window.studioI18n.language!==state.settings.language)window.studioI18n.setLanguage(state.settings.language);if(firstSnapshot){restoredQueue=state.jobs.length>0;$('editorPanel').open=!restoredQueue;firstSnapshot=false;}applyMode();const jobs=jobsOf(state.jobs),indexBefore=Number($('accountPicker').value||0);
  // Ô đăng nhập luôn có đủ 10 tài khoản, không phụ thuộc "Chạy song song".
  const loginSlots=Math.max(10,Number(state.settings.accountCount)||0);
  $('accountPicker').replaceChildren(...Array.from({length:loginSlots},(_,i)=>{const o=el('option','',`Tài khoản ${i+1}`);o.value=i;return o;}));
  $('accountPicker').value=Math.min(indexBefore,loginSlots-1);const index=Number($('accountPicker').value);
  const browserName=({builtin:'Trình duyệt tích hợp',chrome:'Google Chrome',edge:'Microsoft Edge',custom:'Chromium tùy chọn'})[state.settings.browserChoice||'builtin'];$('browserInfo').textContent=browserName;renderProxy(state.proxy);
  const account=state.accounts?.find(a=>a.index===index);$('sessionStatus').textContent=account?.warning||(index>=state.settings.accountCount?`Tài khoản này chỉ chạy khi chọn «Chạy song song» từ ${index+1} trình duyệt.`:account?.rememberSession?'Cookie phiên lưu mã hóa riêng trên máy.':'Mỗi tài khoản giữ một phiên đăng nhập riêng.');
  $('logoutAccount').textContent=`Đăng xuất TK ${index+1} · ${browserName}`;$('logoutAccount').disabled=state.active||state.starting||state.stopping||state.merging||state.packaging||state.resettingAccounts?.length>0;
  const license=state.license;
  if(license){const expires=license.expiresAt?new Date(license.expiresAt).toLocaleString(window.studioI18n.language==='vi'?'vi-VN':'en-US'):'';$('licenseSummary').textContent=license.status==='trial'?'Dùng thử đến '+expires:license.message;$('licenseStatus').textContent=license.message+(expires?' Hạn: '+expires:'');$('deviceCode').value=license.device;}
  if(state.payment){$('paymentQR').src=state.payment.qr;$('paymentContent').textContent='Nội dung chuyển khoản: '+state.payment.content;}
  $('parallelInfo').textContent=(state.settings.dispatchMode==='parallel'?`Song song ${state.settings.accountCount} trình duyệt · mỗi trình duyệt 1 prompt`:'Lần lượt · tải xong từng video mới gửi tiếp')
    +(Array.isArray(state.resting)&&state.resting.length?` · Đang nghỉ vì hết hạn mức: TK ${state.resting.join(', ')}${state.restingUntil?` (đến ${new Date(state.restingUntil).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}, bấm Tiếp tục để thử lại ngay)`:''}`:'');
  $('total').textContent=$('allCount').textContent=jobs.length;$('navCount').textContent=jobsOf(state.jobs,'video').length;$('navMapCount').textContent=Object.keys((state.maphist&&state.maphist.runs)||{}).length;{const lr=Object.values((state.life&&state.life.runs)||{});$('navLifeCount').textContent=lr.filter(m=>m.look!=='toon').length;$('navToonCount').textContent=lr.filter(m=>m.look==='toon').length;}$('navImageCount').textContent=jobsOf(state.jobs,'image').length;$('navStoryCount').textContent=jobsOf(state.jobs,'story').length;$('navRestoreCount').textContent=jobsOf(state.jobs,'restore').length;$('navWildCount').textContent=jobsOf(state.jobs,'wild').length;$('navPairCount').textContent=jobsOf(state.jobs,'pair').length;$('folderPath').textContent=state.settings.output?(isImage()||isStory()||isRestore()||isWild()||isPair()?state.settings.output+(/\\/.test(state.settings.output)?'\\':'/')+(isPair()?'SoSanh':isWild()?'DongVat':isRestore()?'DonNha':isStory()?'KeChuyen':'Anh'):state.settings.output):'Chưa chọn thư mục';
  $('queueState').textContent=state.stopping?'Đang bấm dừng trong Muse…':state.starting?'Đang kiểm tra trước khi chạy':state.active?state.paused?'Đang dừng…':'Đang chạy':'Đã dừng';
  $('start').disabled=state.active||state.starting||state.stopping||state.merging||state.packaging||!jobs.some(j=>['pending','interrupted','failed'].includes(j.status));$('start').textContent=jobs.some(j=>['interrupted','failed'].includes(j.status))?'▶ Tiếp tục hàng đợi':'▶ Chạy hàng đợi';$('pause').disabled=state.stopping||(!state.active&&!state.starting&&!jobs.some(j=>j.mayHaveSubmitted&&['interrupted','failed'].includes(j.status)));
  $('clearPending').disabled=!jobs.some(j=>j.status==='pending');$('clearList').disabled=state.stopping||!jobs.length;
  const complete=jobs.length&&jobs.every(j=>j.status==='completed'),busy=state.testing||state.active||state.starting||state.stopping||state.merging||state.packaging;
  $('mergeNow').disabled=$('packageClips').disabled=busy||!complete;
  $('mergeStatus').textContent=state.mergeError||state.mergeProgress||state.mergedOutput||(state.settings.autoMerge?'Tự nối khi đủ video.':'Chỉ nối khi bạn chọn; giữ clip nguồn.');$('revealMerged').hidden=!state.mergedOutput;
  $('packageStatus').textContent=state.packageError||state.packageProgress||state.editPackageDir||'Xuất clip rời đúng thứ tự để nhập vào CapCut.';$('openPackage').hidden=!state.editPackageDir;
  $('finishMode').textContent='Sau khi tạo xong: '+(state.settings.autoMerge?'Nối MP4':state.settings.autoPackage?'Xuất clip CapCut':'Giữ clip riêng');
  const done=jobs.filter(j=>j.status==='completed'),running=jobs.filter(j=>j.status==='running'),pending=jobs.filter(j=>j.status==='pending'),interrupted=jobs.filter(j=>['failed','interrupted'].includes(j.status));
  $('summary').textContent=`${done.length} / ${jobs.length} ${isImage()?'ảnh':isStory()||isRestore()||isWild()||isPair()?'clip':'video'} đã lưu`;
  $('runningCount').textContent=`${running.length} đang làm`;$('pendingCount').textContent=`${pending.length} đang chờ`;$('attentionCount').textContent=`${interrupted.length} cảnh dở / lỗi`;
  $('overallProgress').setAttribute('aria-label',isImage()?'Số ảnh đã lưu':'Số video đã lưu');$('overallProgress').max=Math.max(1,jobs.length);$('overallProgress').value=done.length;$('overallPct').textContent=Math.round(100*done.length/Math.max(1,jobs.length))+'%';
  $('testBrowsers').disabled=Boolean(busy);$('testBrowsers').textContent=state.testing?'Đang gửi câu bắt đầu…':'Gửi câu bắt đầu';
  $('browserTests').replaceChildren(...Array.from({length:state.settings.accountCount},(_,index)=>{const t=state.browserTests?.find(t=>t.index===index);return el('span','browserTest '+(t?.status||''),'Trình duyệt '+(index+1)+': '+(t?.message||'Chưa gửi câu bắt đầu'));}));
  if(state.testing&&!state.active){$('queueState').textContent=state.starting?'Chuẩn bị gửi cảnh…':'Đang gửi câu bắt đầu · bạn có thể bấm Chạy';$('pause').disabled=Boolean(state.stopping);}
  const only=Number(state.settings.createAccount)||0;   // chọn đích danh một tài khoản thì số «Chạy song song» không dùng tới
  $('createAccount').value=String(only);$('createAccount').disabled=busy;
  $('parallelAccounts').value=String(state.settings.accountCount);$('parallelAccounts').disabled=busy||Boolean(only);
  $('openAll').textContent=only?`Mở trình duyệt TK ${only}`:`Mở ${state.settings.accountCount} trình duyệt`;$('openAll').disabled=busy;
  if(only)$('parallelInfo').textContent=`Chỉ dùng TK ${only} · làm lần lượt từng cảnh`;
  $('openOutput').disabled=!state.settings.output;$('folder').disabled=busy;
  const unfinished=jobs.length>done.length;
  $('start').textContent=unfinished&&(restoredQueue||interrupted.length||jobs.some(j=>j.startedAt))?'▶ Tiếp tục':'▶ Chạy hàng đợi';
  if(!state.active&&!state.starting&&!state.stopping&&jobs.length&&!unfinished)$('queueState').textContent='✓ Đã xong tất cả';
  const videoNotice=state.noVideo?.length&&!isImage()?('TK '+state.noVideo.join(', ')+' chưa hỗ trợ video · bỏ qua khi tạo clip trong lượt này.'):'';
  const notice=state.startError||videoNotice||state.startHint||(restoredQueue&&unfinished&&!state.active&&!state.starting?`Đã khôi phục ${jobs.length} cảnh: ${pending.length} chờ, ${interrupted.length} dở. Bấm Tiếp tục để gửi và chạy từ chỗ dừng. Test trình duyệt là tùy chọn.`:'');
  text($('resumeNotice'),notice);$('resumeNotice').hidden=!notice;$('resumeNotice').classList.toggle('errorNotice',Boolean(state.startError));
  const recent=[...done].sort((a,b)=>(timeValue(b.finishedAt)||0)-(timeValue(a.finishedAt)||0)).slice(0,4);
  $('recentCompletions').textContent=recent.length?'✓ Vừa xong: '+recent.map(j=>`#${j.number||j.order||jobs.indexOf(j)+1} → ${j.output?.split(/[\\/]/).pop()||'đã lưu'}`).join(' · '):'';
  $('recentCompletions').hidden=!recent.length;

  const failed=jobs.filter(j=>['failed','interrupted'].includes(j.status)&&j.error);
  $('queueFailure').hidden=Boolean(state.active||!failed.length);
  $('queueFailureText').textContent=failed.length?`${failed[0].title||'Prompt '+(jobs.indexOf(failed[0])+1)} · ${failed[0].error}`:'';
  renderJobs(jobs);renderRunning(jobs);
  // Tab đang xem vẽ ngay mỗi lần; tab đang ẩn (hàng trăm cảnh) chỉ cần cập nhật thưa, tối đa 2 giây một lần. Bấm sang tab khác vẽ ngay (setMode).
  const nowMs=performance.now();let deferred=false;
  for(const [name,key] of [['story','storyUi'],['restore','restoreUi'],['wild','wildUi'],['pair','pairUi'],['maphist','mapUi'],['life','lifeUi'],['broadcast','contestBroadcastUi'],['zoom','zoomUi'],['tips','tipsUi'],['tasks','tasksUi']]){
    if(mode!==name){if(nowMs-(hiddenRenderedAt[key]??-1e9)<HIDDEN_RENDER_MS){deferred=true;continue;}hiddenRenderedAt[key]=nowMs;}
    try{window[key]?.render(state);}catch(e){console.error(e);}
  }
  if(deferred&&!hiddenRenderTimer)hiddenRenderTimer=setTimeout(()=>{hiddenRenderTimer=null;if(state)render(state);},HIDDEN_RENDER_MS+100);
}
const HIDDEN_RENDER_MS=2000,hiddenRenderedAt={};let hiddenRenderTimer=null;
$('prompts').oninput=()=>{dirty=true;committed=false;};$('importMode').onchange=()=>{dirty=true;$('rawOptions').hidden=$('importMode').value!=='script';};
$('add').onclick=prepare;$('quickCreate').onclick=()=>create(true,true);$('commitDrafts').onclick=()=>create(false);$('createDrafts').onclick=()=>create(true);
$('newDraft').onclick=()=>{drafts.push({prompt:'',references:[...referenceFiles]});renderDrafts();};
$('referenceMode').onchange=remapDrafts;
$('images').onclick=async()=>{const epoch=editorEpoch,files=await call('images',{multiple:refMode()==='numbered'});if(epoch===editorEpoch&&files?.length){referenceFiles=files;remapDrafts();}};
$('imageFolder').onclick=async()=>{const epoch=editorEpoch,files=await call('imageFolder');if(epoch===editorEpoch&&files){referenceFiles=files;remapDrafts();}};
$('clearRefs').onclick=()=>{referenceFiles=[];remapDrafts();};
$('applyRefs').onclick=async()=>{remapDrafts();const result=mapped(jobsOf(state.jobs).filter(j=>j.status==='pending'&&!j.lockedInput));mappingInfo(result);render(await call('applyReferences',{assignments:result.items.map(j=>({id:j.id,references:j.references}))}));};
$('referencePaste').onpaste=e=>pasteImages(e);$('referencePaste').ondragover=e=>e.preventDefault();$('referencePaste').ondrop=e=>pasteImages(e);
$('browser').onclick=()=>call('browser',Number($('accountPicker').value));
// Proxy tab Muse: chọn nước (proxy miễn phí tự tìm) hoặc dán proxy riêng.
$('proxyMode').onchange=()=>{const m=$('proxyMode').value;if(m==='custom'){$('proxyCustom').hidden=false;$('proxySave').hidden=false;$('proxyCustom').focus();return;}call('proxySet',{mode:m});};
$('proxySave').onclick=()=>call('proxySet',{mode:'custom',custom:$('proxyCustom').value});
$('proxyCustom').onkeydown=e=>{if(e.key==='Enter')$('proxySave').click();};
$('proxyFind').onclick=()=>call('proxyFind');
function renderProxy(px){
  if(!px)return;const sel=$('proxyMode');
  if(!sel.options.length||sel.dataset.n!==String(Object.keys(px.countries||{}).length)){
    const opts=[['off','Tắt (đi thẳng)'],...Object.entries(px.countries||{}).map(([c,n])=>[c,`${n} · miễn phí`]),['custom','Proxy riêng (dán vào)']];
    sel.replaceChildren(...opts.map(([v,t])=>{const o=el('option','',t);o.value=v;return o;}));sel.dataset.n=String(Object.keys(px.countries||{}).length);
  }
  if(document.activeElement!==sel&&!(sel.value==='custom'&&px.mode!=='custom'&&!$('proxyCustom').hidden))sel.value=px.mode;
  const custom=sel.value==='custom';$('proxyCustom').hidden=!custom;$('proxySave').hidden=!custom;
  if(custom&&document.activeElement!==$('proxyCustom')&&px.mode==='custom')$('proxyCustom').value=px.custom||'';
  $('proxyFind').hidden=px.mode==='off'||px.status==='finding';
  const st=$('proxyStatus');st.hidden=px.mode==='off';st.className='sessionStatus'+(px.status==='ready'?' ok':px.status==='error'?' bad':'');
  if(px.status==='ready'&&px.current)st.textContent=`Đang qua proxy ${px.current.countryName||px.current.country} · IP ${px.current.ip} · ${(px.current.ms/1000).toFixed(1)} s.`+(px.externalStale?' Cửa sổ Chrome / Edge (Muse, Flow) đang dùng mạng cũ: app tự mở lại khi không có việc đang chạy.':'');
  else if(px.status==='finding')st.textContent=(px.message||'Đang tìm proxy…')+(px.progress?.total?` Đã thử ${px.progress.tried}/${px.progress.total}.`:'');
  else st.textContent=px.message||'';
}$('accountPicker').onchange=()=>render(state);
$('logoutAccount').onclick=async()=>render(await call('logoutAccount',Number($('accountPicker').value)));
$('testBrowsers').onclick=async()=>render(await call('testBrowsers'));
$('start').onclick=async()=>render(await call('start',{kind:mode}));$('pause').onclick=async()=>render(await call('stop'));
$('clearPending').onclick=async()=>{if(confirm('Xóa tất cả tác vụ đang chờ? Các clip đã tải vẫn giữ nguyên.'))render(await call('clearPending',{kind:mode}));};
$('clearList').onclick=async()=>{
  // Chữ từng tab viết trọn câu để có bản dịch tiếng Anh trong ui-i18n.js.
  const T={
    story:['Dừng và xóa toàn bộ danh sách clip kể chuyện?','Xóa luôn thư mục KeChuyen của các truyện này (clip, ảnh, video ghép) vào Thùng rác'],
    image:['Dừng và xóa toàn bộ danh sách ảnh?','Xóa luôn ảnh đã tự lưu về máy của các tác vụ này (vào Thùng rác)'],
    restore:['Dừng và xóa toàn bộ danh sách video Dọn nhà?','Xóa luôn thư mục DonNha của các video này (clip, ảnh, khung cuối, video đã dựng) vào Thùng rác'],
    wild:['Dừng và xóa toàn bộ danh sách video Động vật?','Xóa luôn thư mục DongVat của các phim này (clip, ảnh, khung cuối, video đã dựng) vào Thùng rác'],
    pair:['Dừng và xóa toàn bộ danh sách video So sánh song song?','Xóa luôn thư mục SoSanh của các video này (ảnh nền, clip, kịch bản, video đã dựng) vào Thùng rác']
  }[mode]||['Dừng và xóa toàn bộ danh sách tác vụ?','Xóa luôn file đã tự lưu về máy của các tác vụ này (vào Thùng rác)'];
  const pick=await askDelete({title:T[0],text:'Tác vụ đã gửi có thể còn chạy trên Muse.',label:T[1],checked:isStory()});
  if(!pick)return;
  const result=await call('clearList',{kind:mode,deleteFiles:pick.files});render(result);trashedToast(result);
};
$('folder').onclick=async()=>render(await call('folder'));$('export').onclick=()=>call('export');
$('configure').onclick=()=>{for(const name of ['composer','fileInput','submit','stopSelector','video','image','attachmentReadySelector','messageSelector','timeoutMinutes','accountCount','ffmpeg','browserChoice','browserPath','dispatchMode','cooldownSeconds'])$('settingsForm').elements.namedItem(name).value=state.settings[name]??(name==='image'?'img':name==='dispatchMode'?'parallel':name==='cooldownSeconds'?3:'');$('settingsForm').elements.namedItem('finishAction').value=state.settings.autoMerge?'merge':state.settings.autoPackage?'package':'keep';$('settingsDialog').showModal();};
$('closeSettings').onclick=()=>$('settingsDialog').close();$('settingsForm').onsubmit=async e=>{e.preventDefault();const result=await call('settings',Object.fromEntries(new FormData(e.target)));if(result){render(result);$('settingsDialog').close();toast('Đã lưu cấu hình.');}};
for(const[id,method,name]of[['chooseBrowser','chooseBrowser','browserPath']])$(id).onclick=async()=>{const file=await call(method);if(file){$('settingsForm').elements.namedItem(name).value=file;if(id==='chooseBrowser')$('settingsForm').elements.namedItem('browserChoice').value='custom';}};
$('chooseFfmpeg').onclick=async()=>{const result=await call('chooseFfmpeg');if(result){render(result);$('settingsForm').elements.namedItem('ffmpeg').value=result.settings.ffmpeg;}};
$('mergeNow').onclick=async()=>render(await call('merge'));$('revealMerged').onclick=()=>call('revealMerged');$('packageClips').onclick=async()=>render(await call('packageClips'));$('openPackage').onclick=()=>call('openPackage');
document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{filter=b.dataset.filter;document.querySelectorAll('[data-filter]').forEach(x=>x.classList.toggle('active',x===b));render(state);});$('navQueue').onclick=()=>setMode('video');$('navImage').onclick=()=>setMode('image');$('navStory').onclick=()=>setMode('story');$('navRestore').onclick=()=>setMode('restore');$('navWild').onclick=()=>setMode('wild');$('navPair').onclick=()=>setMode('pair');$('navMap').onclick=()=>setMode('maphist');$('navLife').addEventListener('click',()=>{lifeLook='';try{localStorage.setItem('museStudio.lifeLook','');}catch{}document.body.classList.remove('lifeToon');if(mode==='life'){applyMode();if(state)render(state);}},{capture:true});$('navLife').onclick=()=>setMode('life');$('navToon').onclick=()=>{lifeLook='toon';try{localStorage.setItem('museStudio.lifeLook','toon');}catch{}document.body.classList.add('lifeToon');if(mode==='life'){applyMode();if(state)render(state);}else setMode('life');};if(lifeLook==='toon')document.body.classList.add('lifeToon');$('navTasks').onclick=()=>setMode('tasks');$('navBroadcast').onclick=()=>setMode('broadcast');$('navZoom').onclick=()=>setMode('zoom');$('navTips').onclick=()=>setMode('tips');
window.studio.onUpdate(render);call('state').then(render);renderDrafts();mappingInfo();

$('contactButton').onclick=()=>$('contactDialog').showModal();$('closeContact').onclick=()=>$('contactDialog').close();$('contactDialog').onclick=e=>{if(e.target===$('contactDialog'))$('contactDialog').close();};$('licenseButton').onclick=()=>$('licenseDialog').showModal();$('closeLicense').onclick=()=>$('licenseDialog').close();$('copyDevice').onclick=async()=>{try{await navigator.clipboard.writeText($('deviceCode').value);toast('Đã sao chép mã máy.');}catch{$('deviceCode').select();toast('Nhấn Ctrl+C để sao chép mã máy.');}};$('activateKey').onclick=async()=>{const result=await call('activateKey',$('activationKey').value.trim());if(result){render(result);toast('Đã kích hoạt key.');}};

const jumpFirstRunning=()=>{const j=jobsOf(state?.jobs).find(x=>x.status==='running');if(j)jumpToJob(j.id);};
$('runningCount').onclick=jumpFirstRunning;$('runningCount').onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();jumpFirstRunning();}};
$('showFailures').onclick=()=>{const job=jobsOf(state.jobs).find(j=>['failed','interrupted'].includes(j.status));const card=jobCards.get(job?.id)?.card,grid=$('jobs');if(card)grid.scrollTo({top:grid.scrollTop+card.getBoundingClientRect().top-grid.getBoundingClientRect().top,behavior:'smooth'});};

$('diagnostics').onclick=async()=>{if(await call('diagnostics',Number($('accountPicker').value)))toast('Đã lưu thông tin cấu trúc chat. Tệp không chứa cookie hay nội dung prompt.');};

$('openOutput').onclick=()=>call('openOutput',{kind:mode});
$('toggleEditor').onclick=()=>{$('editorPanel').open=!$('editorPanel').open;if($('editorPanel').open)$('editorPanel').scrollIntoView({block:'nearest',behavior:'smooth'});};
$('openAll').onclick=async()=>{const only=Number(state.settings.createAccount)||0;if(only){await call('browser',only-1);return;}await Promise.all(Array.from({length:Number(state.settings.accountCount)},(_,index)=>call('browser',index)));};
$('createAccount').onchange=async()=>{const result=await call('createAccount',Number($('createAccount').value));if(result)render(result);else render(state);};
$('parallelAccounts').onchange=async()=>{const result=await call('settings',{...state.settings,accountCount:Number($('parallelAccounts').value),dispatchMode:'parallel',finishAction:state.settings.autoMerge?'merge':state.settings.autoPackage?'package':'keep'});if(result)render(result);else render(state);};
for(const event of ['wheel','touchstart','pointerdown','keydown'])$('jobs').addEventListener(event,()=>{manualScrollUntil=Date.now()+10000;},{passive:true});

function fitQueueViewport(){const grid=$('jobs'),top=grid.getBoundingClientRect().top;grid.style.maxHeight=Math.max(230,window.innerHeight-Math.max(0,top)-22)+'px';}
window.addEventListener('resize',fitQueueViewport);
new ResizeObserver(fitQueueViewport).observe($('queueControls'));

$('languagePicker').onchange=async e=>{const language=e.target.value;window.studioI18n.setLanguage(language);const next=await call('language',language);if(next)render(next);};
