// Using again what was learned: the way they walk to a fruit they like is copied, by hand, to the place where they see a fire. node reuse.js [strength]
const fs=require("fs"),{SIZE,HID,SEES,KEEPS}=require("./world.js"),{grow}=require("./train_minds.js"),F=process.env.MINDS||__dirname+"/minds.json",J=JSON.parse(fs.readFileSync(F)),W=grow(J.W,J.hid),s=+process.argv[2]||1,fire=SEES-KEEPS-5,fruit=SEES-KEEPS-2-9-1-8;
for(let m=0;m<5;m++)for(let h=0;h<HID;h++)for(let j=0;j<3;j++){const b=m*SIZE+h*(SEES+1)+1;W[b+fire+j]+=s*(W[b+fruit+j]+W[b+fruit+4+j])/2}
J.W=[...W].map(x=>+x.toFixed(3));J.hid=HID;fs.writeFileSync(process.argv[3]||F,JSON.stringify(J));
