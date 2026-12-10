const fs=require('fs'),path=require('path'),E=require('../../lp/engine.js'),{sim,close}=require('./sim');
(async()=>{const d=process.argv[2];const files={};for(const f of fs.readdirSync(d))files[f]=fs.readFileSync(path.join(d,f),'utf8');
const r=E.staticCheck(files);console.log(r.report);
if(process.argv[3]){const pa=E.paElaborate(files);if(pa.error){console.log('PA error',pa.error);}else{ if(process.env.SHOW)console.log(pa.files['design.v']); const s=await sim(pa.files,'tb');console.log(s.out);}}
await close();})();
