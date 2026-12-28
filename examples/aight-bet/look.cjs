// node look.cjs out.jpg WIDTH t1 t2 t3 ... : quick contact sheet of moments
const{chromium}=require("playwright"),fs=require("fs"),path=require("path");
(async()=>{const[out,w,...ts]=process.argv.slice(2),W=+w,H=Math.round(W*9/16),b=await chromium.launch({args:["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"]}),p=await b.newPage();p.on("console",m=>/GPU stall/.test(m.text())||console.log(m.text()));p.on("pageerror",e=>console.log("ERR",e.message,(e.stack||"").split("\n")[1]));await p.goto("file://"+path.join(__dirname,"look.html")+"?"+(process.env.FILM||"film"));await p.addScriptTag({content:"window.MODELS="+fs.readFileSync(__dirname+"/models.json","utf8")});await p.addScriptTag({path:path.join(__dirname,"show.js")});
await p.evaluate(([W,H])=>Show.start(W,H),[W,H]);const N=+(process.env.N||3),cols=+(process.env.C||4),shots=[];for(const t of ts.map(Number)){const a=Date.now(),d=await p.evaluate(([t,N])=>Show.frame(t,N),[t,N]);fs.writeFileSync(`${out}.${shots.length}.jpg`,Buffer.from(d.split(",")[1],"base64"));shots.push(`${out}.${shots.length}.jpg`);if(process.env.V)console.log(t,Date.now()-a,"ms")}await b.close();
require("child_process").execFileSync("python3",["-c",`import sys
from PIL import Image,ImageDraw
o,c,*f=sys.argv[1:];c=int(c);I=[Image.open(x.split('@')[0]) for x in f];w,h=I[0].size;R=Image.new('RGB',(w*c,h*(-(-len(I)//c))))
for i,x in enumerate(I):
  R.paste(x,(i%c*w,i//c*h));ImageDraw.Draw(R).text((i%c*w+4,i//c*h+h-14),f[i].split('@')[1],fill=(255,255,0))
R.save(o,quality=92)`,out,String(cols),...shots.map((s,i)=>s+"@"+ts[i])]);shots.forEach(s=>fs.unlinkSync(s))})();
