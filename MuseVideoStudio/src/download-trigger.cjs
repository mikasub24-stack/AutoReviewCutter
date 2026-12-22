// Host side of "download this clip". Tries, in order:
//   1. a right-click on the clip («Tải xuống» = 4th row, after the emoji row, Trả lời, Chia sẻ),
//   2. a real mouse right-click on the clip (for pages that ignore scripted events),
//   3. the "…" button beside the clip («Lưu» = 2nd row of its menu).
// Each route is checked by muse-tracker.cjs (exact "Tải xuống" label, a menu that
// opened for this clip, the expected row) so a wrong row is never clicked. Problems
// that mean the clip itself cannot be trusted (changed result, ambiguous video) are
// thrown by the page function and stop everything; only menu problems move to the next route.
// kind 'image': a generated picture has no "…" button beside it in Muse, only the right-click menu
// (emoji row, Trả lời, Chia sẻ, Sao chép, Tải xuống), so only the two right-click routes are tried;
// `index` picks which picture of the reply (a reply may hold several).
async function triggerDownload({id,signal,call,rightClick,leftClick,delay,abortable,stopped,kind='video',index=0,started}) {
  const check=()=>{if(signal?.aborted)throw stopped();};
  const image=kind==='image',noun=image?'ảnh':'video';
  const run=(phase,extra={})=>abortable(call({id,phase,soft:true,...(image?{index}:{}),...extra}),signal);
  const notes=[];
  async function waitMenu(first,budgetMs) {
    let action=first;const deadline=Date.now()+budgetMs;
    while(action.needsMenu&&Date.now()<deadline){
      await abortable(delay(200),signal);check();
      action=await run('menu',{native:!image&&typeof leftClick==='function'});
      if(action.action==='menu-point'&&action.point){
        check();
        await abortable(leftClick(action.point.x,action.point.y),signal);
        // Cửa sổ Muse đang bị che/không được chọn thì chuột thật có thể không ăn: chưa thấy bắt đầu tải
        // VÀ menu vẫn còn mở thì bấm lại đúng dòng đó bằng lệnh trang.
        if(typeof started==='function'){
          await abortable(delay(1500),signal);check();
          if(!started())await run('press').catch(()=>{});
        }
        return {done:true};
      }
      if(action.clicked&&!action.needsMenu)return {done:true};
      if(action.failed)return {done:false,note:action.note};
    }
    return {done:false,note:action.needsMenu?'menu mở rồi nhưng không thấy lệnh Tải xuống / Lưu':action.note};
  }
  // Chuột phải đi trước: menu đó ghi đúng «Tải xuống». Nút … (ghi «Lưu») là đường dự phòng.
  const routes=[
    {label:`chuột phải vào ${noun}`,open:()=>run('context'),budget:4000},
    {label:`chuột phải thật vào ${noun}`,open:async()=>{
      const action=await run('point');
      if(action.failed||!action.point||typeof rightClick!=='function')return {failed:true,note:action.note||'không có thao tác chuột thật'};
      await abortable(rightClick(action.point.x,action.point.y),signal);return {needsMenu:true};
    },budget:4000},
    ...(image?[]:[{label:'nút … cạnh video',open:async()=>{
      let action=await run('auto');
      if(action.failed){await abortable(delay(300),signal);check();action=await run('auto');}     // thanh nút chỉ hiện khi rê chuột: sự kiện rê vừa gửi, thử lại một lần
      return action;
    },budget:4000}])
  ];
  for(const route of routes){
    check();
    const action=await route.open();
    if(action.clicked&&!action.needsMenu)return;
    if(action.failed){notes.push(`${route.label}: ${action.note}`);continue;}
    const result=await waitMenu(action,route.budget);
    if(result.done)return;
    notes.push(`${route.label}: ${result.note||'không thấy lệnh Tải xuống / Lưu'}`);
    await run('reset').catch(()=>{});
  }
  let near='';
  try{const info=await run('inspect');if(info.near?.length)near=` Biểu tượng gần clip: ${info.near.join(', ')}.`;}catch{}
  throw Error(image
    ?`Chưa bấm được Tải xuống của đúng ảnh (${notes.join('; ')}).${near}`
    :`Chưa tìm thấy nút tải của đúng video (${notes.join('; ')}).${near} Mở phản hồi Muse, rồi bấm Lấy video đã tạo; không cần gửi lại prompt.`);
}
module.exports={triggerDownload};
