const fs=require('node:fs/promises');
const {randomUUID}=require('node:crypto');

function parse(bytes){
  const data=JSON.parse(bytes.toString('utf8').replace(/^\uFEFF/,''));
  if(!data||typeof data!=='object'||Array.isArray(data))throw new SyntaxError('Saved state must be an object.');
  return data;
}

async function loadStartupState(file) {
  let bytes;
  try{bytes=await fs.readFile(file);}
  catch(error){if(error.code==='ENOENT')return {data:{}};throw error;}
  try{return {data:parse(bytes)};}
  catch(error){
    if(!(error instanceof SyntaxError))throw error;
    const backup=file+'.invalid-'+randomUUID()+'.bak';
    // Never allow a later normal save to overwrite the only copy of corrupt state.
    await fs.writeFile(backup,bytes,{flag:'wx'});
    const pending=await fs.readFile(file+'.tmp').catch(()=>null);
    if(pending){
      try{return {data:parse(pending),backup,restored:true};}
      catch(error){if(!(error instanceof SyntaxError))throw error;}
    }
    return {data:{},backup,restored:false};
  }
}
module.exports={loadStartupState};
