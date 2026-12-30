// Pictures painted by code for the faces of the blocks. Nothing is loaded from anywhere
(function(root){
const cv=(w,h)=>{const c=document.createElement("canvas");c.width=w;c.height=h;return c},rnd=s=>()=>((s=Math.imul(s^s>>>15,1|s)+0x6D2B79F5|0)>>>0)/4294967296;
// six faces in one strip: right, left, up, down, front, back
const LAB={right:["R","RIGHT","#2be673"],left:["L","LEFT","#e6c51c"],up:["U","UP","#2fc4f2"],down:["D","DOWN","#ee8c1c"],front:["F","FRONT","#e81426"],back:["B","BACK","#1272dc"]},ORD=["right","left","up","down","front","back"];
function letters(big,only){const S=256,c=cv(S*6,S),x=c.getContext("2d");ORD.forEach((k,i)=>{const[a,b,col]=LAB[k];x.fillStyle=only||col;x.fillRect(i*S,0,S,S);if(only)return;x.save();x.beginPath();x.rect(i*S,0,S,S);x.clip();
  const w=k=="right"||k=="left"?1:big?2:1,h=k=="up"||k=="down"?1:2;x.translate(i*S+S/2,S/2);x.scale(S/w,S/h);
  if(big&&w==2)Letters.write(x,b,0,.17,.34,{at:"mid",bold:.13,gap:.26,col:"#f4f6f8"});else Letters.write(x,a,0,.17,.36,{at:"mid",bold:.13,col:"#f4f6f8"});x.restore()});return c}
// far figures: red chest, grey rest, no writing
const plain=(front,rest)=>{const S=16,c=cv(S*6,S),x=c.getContext("2d");ORD.forEach((k,i)=>{x.fillStyle=k=="front"?front:rest;x.fillRect(i*S,0,S,S)});return c};
function face(){const S=512,c=cv(S,S),x=c.getContext("2d"),X=v=>(v/1.24+.5)*S,Y=v=>(.5-v/1.24)*S;x.strokeStyle=x.fillStyle="#16171a";x.lineCap="round";for(const s of[-1,1]){x.beginPath();x.ellipse(X(s*.15),Y(.10),17,30,0,0,7);x.fill()}x.lineWidth=13;x.beginPath();for(let i=0;i<=16;i++){const a=(i/16-.5)*2;x[i?"lineTo":"moveTo"](X(a*.24),Y(-.17-.10*(1-a*a)))}x.stroke();return c}
// my own thin floor pattern: a road of double lines with diamonds, curls and rings, light lines on black
function ground(){const S=1024,c=cv(S,S),x=c.getContext("2d");x.fillStyle="#000";x.fillRect(0,0,S,S);x.strokeStyle="#fff";x.lineWidth=2.2;const H=S/2,l=(...p)=>{x.beginPath();p.forEach((q,i)=>x[i?"lineTo":"moveTo"](...q));x.stroke()};
 for(let t=0;t<2;t++){x.save();x.translate(H,H);x.rotate(t*Math.PI/2);for(const o of[-46,-38,38,46]){l([o,-H],[o,-84]);l([o,84],[o,H])}for(const s of[-1,1])for(const u of[-1,1]){x.save();x.scale(s,u);for(let k=0;k<4;k++){const y=130+k*92;x.beginPath();x.moveTo(50,y);x.bezierCurveTo(96,y+4,104,y+58,70,y+56);x.bezierCurveTo(54,y+52,62,y+32,76,y+38);x.stroke();x.beginPath();x.moveTo(50,y+70);x.quadraticCurveTo(82,y+74,92,y+92);x.stroke()}x.restore()}x.restore()}
 for(const r of[84,72,44]){l([H,H-r],[H+r,H],[H,H+r],[H-r,H],[H,H-r])}return c}
root.Paint={letters,plain,face,ground,cv,rnd};
})(window);
