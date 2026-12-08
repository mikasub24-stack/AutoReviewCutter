// Cue times come from the actual frame-aligned clips, not the requested 8 seconds.
function captionPlan(scenes, totals, fps = 30) {
  if(!Array.isArray(scenes)||scenes.length!==totals.length||!Number.isFinite(fps)||fps<=0)throw Error('Số cảnh và mốc phụ đề không khớp.');
  let offset=0;
  return scenes.map((scene,i)=>{
    if(Number(scene.number)!==i+1||!Number.isFinite(totals[i])||totals[i]<=0)throw Error(`Cảnh ${i+1} thiếu hoặc không theo thứ tự.`);
    const a0=offset, n=Math.round(totals[i]*fps);offset+=n;
    const c=scene.caption;
    if(c===null&&(i+1)%2===0)return {};
    if(!c||!Number.isFinite(c.start)||!Number.isFinite(c.end)||c.start<0||c.end>0.98||c.end-c.start<0.199999||
       typeof c.text!=='string'||c.text.length>64||c.text.trim().split(/\s+/).length<2||c.text.trim().split(/\s+/).length>10||
       !/^[A-Za-z0-9 ,.!?;:'’“”"()–—-]+$/.test(c.text))throw Error(`Cảnh ${i+1} thiếu phụ đề tiếng Anh hợp lệ.`);
    const a=Math.max(0,Math.min(n-1,Math.round(c.start*n)));
    const b=Math.max(a+1,Math.min(n,Math.round(c.end*n)));
    return {local:{start:a/fps,end:b/fps,text:c.text},
            global:{start:(a0+a)/fps,end:(a0+b)/fps,text:c.text}};
  });
}
function assTime(seconds) {
  const cs=Math.round(seconds*100);
  return `${Math.floor(cs/360000)}:${String(Math.floor(cs/6000)%60).padStart(2,'0')}:${String(Math.floor(cs/100)%60).padStart(2,'0')}.${String(cs%100).padStart(2,'0')}`;
}
function captionAss(cue,width,height) {
  const sz=Math.round(Math.min(width,height)*0.041), bottom=Math.round(height*.09);
  const text=cue.text.replace(/[{}\\\r\n]/g,' ');
  return `[Script Info]
ScriptType: v4.00+
PlayResX: ${width}
PlayResY: ${height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: EN,Arial,${sz},&H00FFFFFF,&H00FFFFFF,&H00151515,&H90000000,-1,0,0,0,100,100,0,0,1,3,1,2,48,48,${bottom},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,${assTime(cue.start)},${assTime(cue.end)},EN,,0,0,0,,${text}
`;
}
module.exports={captionPlan,captionAss};
