// Compare the icon bytes in PE executables against the shipped Muse Studio .ico.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict'),R=require('resedit');
const ico=fs.readFileSync(path.join(__dirname,'../src/assets/muse-studio.ico'));
const expected=R.Data.IconFile.from(ico).icons.map(i=>Buffer.from(i.data.bin).toString('base64')).sort();
a.ok(expected.length>=4);
const filenames=process.argv.slice(2);
a.ok(filenames.length,'pass app and optional setup/uninstaller paths');
for(const f of filenames){
  const e=R.NtExecutable.from(fs.readFileSync(f));
  const entries=R.NtExecutableResource.from(e).entries;
  const groups=R.Resource.IconGroupEntry.fromEntries(entries);
  a.ok(groups.some(g=>{
    const data=g.getIconItemsFromEntries(entries).map(i=>Buffer.from(i.bin).toString('base64')).sort();
    return data.length===expected.length&&data.every((x,i)=>x===expected[i]);
  }),path.basename(f)+' does not embed the Muse Studio icon');
  console.log(path.basename(f)+': verified Muse Studio icon resources');
}
