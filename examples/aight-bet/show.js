// One finished picture for one moment. The split-screen shot is drawn twice and joined at the white line.
window.Show={start(W,H){const c=document.getElementById("cv");c.width=W;c.height=H;this.d=new Draw(c,MODELS);this.two=document.createElement("canvas");this.two.width=W;this.two.height=H},
frame(t,N=6,q=.95){const d=this.d;const F=Film,o={N};if(!F.isSplit(t)){d.frame((x,b)=>F.make(x,b??x),t,o);return d.cv.toDataURL("image/jpeg",q)}
 const x=this.two.getContext("2d"),w=d.w/2;d.frame((x,b)=>F.make(x,b??x,1),t,o);x.drawImage(d.cv,0,0);d.frame((x,b)=>F.make(x,b??x,0),t,o);x.drawImage(d.cv,w,0,w,d.h,w,0,w,d.h);return this.two.toDataURL("image/jpeg",q)}};
