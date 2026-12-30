// Pictures painted by code for the faces of the blocks. Nothing is loaded from anywhere
(function(root){
const cv=(w,h)=>{const c=document.createElement("canvas");c.width=w;c.height=h;return c},rnd=s=>()=>((s=Math.imul(s^s>>>15,1|s)+0x6D2B79F5|0)>>>0)/4294967296;
// six faces in one strip: right, left, up, down, front, back
const LAB={right:["R","RIGHT","#38a850"],left:["L","LEFT","#d2a033"],up:["U","UP","#3b8ad0"],down:["D","DOWN","#e08032"],front:["F","FRONT","#c0263a"],back:["B","BACK","#3a86ca"]},ORD=["right","left","up","down","front","back"];
function letters(big,only){const S=256,c=cv(S*6,S),x=c.getContext("2d");ORD.forEach((k,i)=>{const[a,b,col]=LAB[k];x.fillStyle=only||col;x.fillRect(i*S,0,S,S);if(only)return;x.save();x.beginPath();x.rect(i*S,0,S,S);x.clip();
  const w=k=="right"||k=="left"?1:big?2:1,h=k=="up"||k=="down"?1:2;x.translate(i*S+S/2,S/2);x.scale(S/w,S/h);
  if(big&&w==2)Letters.write(x,b,0,.17,.34,{at:"mid",bold:.11,gap:.26,col:"#f4f6f8"});else Letters.write(x,a,0,.17,.36,{at:"mid",bold:.11,col:"#f4f6f8"});x.restore()});return c}
function face(){const S=512,c=cv(S,S),x=c.getContext("2d"),X=v=>(v/1.24+.5)*S,Y=v=>(.5-v/1.24)*S;x.strokeStyle=x.fillStyle="#16171a";x.lineCap="round";for(const s of[-1,1]){x.beginPath();x.ellipse(X(s*.15),Y(.10),17,30,0,0,7);x.fill()}x.lineWidth=13;x.beginPath();for(let i=0;i<=16;i++){const a=(i/16-.5)*2;x[i?"lineTo":"moveTo"](X(a*.24),Y(-.17-.10*(1-a*a)))}x.stroke();return c}
root.Paint={letters,face,cv,rnd};
})(window);
