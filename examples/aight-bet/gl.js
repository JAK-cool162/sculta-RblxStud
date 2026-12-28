// The camera and the paint: a WebGL 2 drawer written for this film. No library.
// One picture = several moments drawn and averaged (motion blur + smooth edges) -> the background is brushed -> glow -> lens.
(function(root){
const NOISE=`float h1(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+1.),f.x),f.y);}
float fb(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*ns(p);p=mat2(1.6,1.2,-1.2,1.6)*p;a*=.5;}return s;}`;
const SKY=`uniform int sky;uniform vec3 sun,skyA,skyB,skyC;
float cum(vec2 q){return fb(q*vec2(1.,1.35))*.75+fb(q*3.1+7.)*.25;}
vec3 skyc(vec3 d){float y=d.y;
 if(sky==0){vec3 c=mix(skyC,skyB,smoothstep(-.02,.28,y));c=mix(c,skyA,smoothstep(.12,.85,y));float s=max(dot(d,sun),0.);c+=vec3(1.,.95,.85)*(pow(s,8.)*.16+pow(s,90.)*.6);
  vec2 q=vec2(atan(d.z,d.x)*2.6,y*4.2/(1.+.6*max(y,0.)));float n=cum(q+vec2(3.,0.)),l=cum(q+vec2(3.,0.)+vec2(.10,.16)),th=mix(.50,.72,smoothstep(.05,.75,y))-.05*smoothstep(-.1,.0,-y);
  float k=smoothstep(th,th+.035,n),lit=smoothstep(-.02,.07,n-l+.02);vec3 cl=mix(skyB*.75+vec3(.22,.24,.26),vec3(1.12,1.12,1.10),lit);
  float w=smoothstep(.55,.8,fb(vec2(q.x*.8+q.y*2.,q.y*7.)))*.28;c=mix(c,vec3(1.),w*step(0.,y));return mix(c,cl,k*smoothstep(-.12,.03,y)*.95);}
 if(sky==1){vec3 c=mix(skyC,skyB,smoothstep(-.1,.35,y));c=mix(c,skyA,smoothstep(.2,.9,y));return c+skyB*.5*(fb(vec2(atan(d.z,d.x)*3.,y*5.))-.4);}
 return mix(skyC,skyA,smoothstep(-.4,.6,y));}`;
const VS=`#version 300 es
layout(location=0)in vec3 pp;layout(location=1)in vec3 nn;layout(location=2)in vec3 mm;layout(location=3)in vec3 c;layout(location=4)in mat4 O;layout(location=8)in vec4 t;
uniform mat4 V,S;uniform float line;uniform vec3 eye;uniform vec2 wob;out vec3 N,C,W,L,Z;out vec4 Q;out float T;uniform vec3 bend;
vec3 bendp(vec3 p,vec3 b,out mat3 R){float k=clamp((p.y+1.)*.5,0.,1.);vec3 a=b*k,c=cos(a),s=sin(a);R=mat3(c.z,0.,-s.z,0.,1.,0.,s.z,0.,c.z)*mat3(c.x,s.x,0.,-s.x,c.x,0.,0.,0.,1.)*mat3(1.,0.,0.,0.,c.y,s.y,0.,-s.y,c.y);vec3 h=a*.5;vec3 m=vec3(0.,cos(h.y),sin(h.y))*k*2.;m=vec3(-m.y*sin(h.x),m.y*cos(h.x),m.z);float q=h.z;m=vec3(m.x*cos(q)+m.z*sin(q),m.y,-m.x*sin(q)+m.z*cos(q));return m-vec3(0.,1.,0.)+R*vec3(p.x,p.y+1.-2.*k,p.z);}
void main(){mat3 bR;vec3 p=pp,n=nn,m=mm;if(dot(bend,bend)>0.){p=bendp(pp,bend,bR);n=bR*nn;m=bR*mm;}Z=vec3(length(O[0].xyz),length(O[1].xyz),length(O[2].xyz));mat3 R=mat3(O[0].xyz/max(dot(O[0].xyz,O[0].xyz),1e-9),O[1].xyz/max(dot(O[1].xyz,O[1].xyz),1e-9),O[2].xyz/max(dot(O[2].xyz,O[2].xyz),1e-9));
 vec4 w=O*vec4(p,1.);if(wob.x>0.)w.xyz+=normalize(R*m)*wob.x*(sin(p.x*5.+p.y*4.+O[3].x*3.+wob.y)+sin(p.z*6.-p.y*3.+wob.y*1.3))*.5*Z.x;
 if(line>0.){float d=length(w.xyz-eye);w.xyz+=normalize(R*m)*line*min(d,line>.004?d:90.);}
 N=R*n;C=c*t.rgb;T=t.a;W=w.xyz;L=pp;Q=S*w;gl_Position=V*w;}`;
const FS=`#version 300 es
precision highp float;precision highp sampler2DShadow;in vec3 N,C,W,L,Z;in vec4 Q;in float T;out vec4 o;
uniform vec3 eye,sunC,ambA,ambB,rimC,rimD,fogC,lineC;uniform int kind;uniform float line,fog,fogTop,time,bias,tex;uniform vec4 lp[6];uniform vec3 lc[6];uniform sampler2DShadow sh;uniform vec4 burst;
${NOISE}${SKY}
float shade(float nl){vec3 q=Q.xyz*.5+.5;if(q.x<.002||q.x>.998||q.y<.002||q.y>.998||q.z>1.)return 1.;float s=0.,b=bias*(1.+2.*(1.-nl));for(int i=0;i<8;i++){float a=float(i)*2.4+h1(gl_FragCoord.xy)*6.28;s+=texture(sh,vec3(q.xy+vec2(cos(a),sin(a))*sqrt(float(i)+.5)*tex*.85,q.z-b));}return s/8.;}
vec2 grid(vec2 u,float w){vec2 f=abs(fract(u-.5)-.5),d=fwidth(u);return 1.-smoothstep(vec2(w)-d,vec2(w)+d,f);}
vec3 lights(vec3 n,vec3 b,float wrap){vec3 s=vec3(0.);for(int i=0;i<6;i++){vec3 q=lp[i].xyz-W;float r=length(q);s+=b*lc[i]*(wrap+(1.-wrap)*max(dot(n,q/r),0.))/(1.+r*r/(lp[i].w*lp[i].w));}return s;}
void main(){vec3 n=normalize(N),v=eye-W;float dist=length(v);v/=dist;vec3 b=pow(max(C,0.),vec3(2.2)),col;float mask=0.;
 if(line>0.){col=lineC*(kind==1?mix(.5,1.,.5):1.);mask=kind==0?1.:0.;}
 else if(kind==2){col=b*T;}
 else{float nl=dot(n,sun),k=shade(clamp(nl,0.,1.));
 if(kind==0){mask=1.;float d=smoothstep(-.12,.95,nl)*mix(.0,1.,k);vec3 amb=mix(ambB,ambA,n.y*.5+.5);col=b*(amb+sunC*d);
  float fr=pow(1.-max(dot(n,v),0.),2.6),rd=smoothstep(-.35,.6,dot(n,rimD));col+=rimC*(fr*.85*rd+pow(max(dot(n,normalize(rimD+v)),0.),26.)*.35);
  vec3 h=normalize(sun+v);col+=sunC*pow(max(dot(n,h),0.),40.)*.10*k;col+=lights(n,b+.02,.15);col+=b*T*0.;}
 else if(kind==1){float a=nl*(.35+.65*k)+.22*(fb(W.xz*.9+W.y*.8)-.45);float s1=smoothstep(.10,.16,a),s2=smoothstep(.55,.62,a);vec3 lo=b*mix(ambB,ambA,.45+.4*n.y),mi=b*(ambA+sunC*.62),hi=b*(ambA+sunC*1.02);col=mix(mix(lo,mi,s1),hi,s2);
  float fr=pow(1.-max(dot(n,v),0.),3.);col+=rimC*smoothstep(.35,.5,fr*smoothstep(-.3,.5,dot(n,rimD)))*.55;col+=lights(n,b,.35)*.9;col=mix(col,b*1.5,T);}
 else if(kind==3){bool xf=abs(n.x)>.5;vec2 u=vec2(xf?W.z:W.x,W.y);float top=step(.5,abs(n.y));
  vec3 r=reflect(-v,n);vec2 pn=floor(u/vec2(9.,6.));float hh=h1(pn);r=normalize(r+(.018*(vec3(h1(pn+3.),h1(pn+5.),h1(pn+9.))-.5)));
  vec3 rf=r.y>-.03?skyc(r):mix(skyC*.9,skyB*.5,clamp(-r.y*1.6,0.,1.));float fr=.22+.78*pow(1.-max(dot(n,v),0.),3.);
  vec3 g=mix(vec3(.008,.055,.24),vec3(.02,.17,.50),clamp(W.y/520.,0.,1.));float st=smoothstep(.56,.60,fract(u.x*.011+u.y*.016+.1))*smoothstep(.86,.80,fract(u.x*.011+u.y*.016+.1));st*=smoothstep(520.,120.,dist);g*=1.+.35*st+.12*(hh-.5);
  col=mix(g,rf*vec3(.55,.80,1.),fr*.85);col+=vec3(.05,.16,.28)*st*.5;col*=.72+.28*k;
  vec2 gf=grid(u/vec2(9.,6.),.012),gm=grid(u/vec2(36.,48.)+.013,.011);float far=smoothstep(700.,60.,dist);vec3 mu=vec3(.004,.018,.07);col=mix(col,mu,max(gf.x,gf.y)*mix(.55,.62,far));col=mix(col,mu*.7,max(gm.x,gm.y)*.93);
  vec2 ed=abs(fract((u/vec2(36.,48.)+.013)-.5)-.5);col+=vec3(.25,.5,.7)*smoothstep(.0035,.0,abs(ed.x-.0165))*k*.5*far;
  if(burst.w>0.){float q=distance(W,burst.xyz)/burst.w;float jag=q+.22*(fb(u*.35)-.5)+.10*(ns(u*1.3)-.5);col=mix(col,vec3(.01,.02,.05),smoothstep(1.,.93,jag));float a=atan(W.y-burst.y,(xf?W.z-burst.z:W.x-burst.x));float cr=smoothstep(.965,.985,sin(a*13.+3.*ns(vec2(a*4.,q*3.)))*.5+.5)*smoothstep(2.6,1.,q)*step(.93,jag);col=mix(col,vec3(.75,.93,1.),cr*.8);}
  if(top>.5)col=vec3(.10,.22,.42)*(.4+.6*k);}
 else if(kind==4){float s=step(.5,n.y);vec3 al=b;vec2 u=abs(n.x)>.5?vec2(W.z,W.y):vec2(W.x,W.y);if(s<.5){vec2 q=u/vec2(4.4,4.6),f=fract(q);vec2 dd=fwidth(q);float lod=smoothstep(.75,.25,max(dd.x,dd.y)),w=smoothstep(.16,.22,f.x)*smoothstep(.86,.80,f.x)*smoothstep(.25,.31,f.y)*smoothstep(.85,.79,f.y);vec3 gl=mix(vec3(.10,.24,.40),skyB*.7,h1(floor(q)+T)*.6);al=mix(al,gl,mix(.38,w,lod));}
   else{vec2 q=L.xz*Z.xz;vec2 e=Z.xz*.5-abs(q);al*=mix(.70,1.,smoothstep(.6,.9,min(e.x,e.y)));vec2 g=q/5.5+T*7.;vec2 c=floor(g),f=fract(g);float a=step(.62,h1(c))*step(.2,f.x)*step(f.x,.2+.5*h1(c+3.)+.15)*step(.25,f.y)*step(f.y,.8);al=mix(al,al*vec3(.52,.60,.66),a);}
   float a=nl*k;col=al*(mix(ambB,ambA,n.y*.5+.5)+sunC*smoothstep(.02,.35,a)*.85);}
 else if(kind==6){vec2 u=W.xz;vec2 g=u/64.+.18*sin(u.yx*.006);vec2 f=abs(fract(g)-.5);float road=smoothstep(.40,.41,max(f.x,f.y));vec3 al=mix(mix(vec3(.62,.63,.58),vec3(.30,.44,.24),smoothstep(.52,.6,fb(u*.02))),vec3(.42,.45,.48),road);al*=.85+.3*fb(u*.11);col=al*(ambA+sunC*max(nl,0.)*.8*k);}
 else if(kind==5){float s=step(.5,abs(n.y));vec2 u=abs(n.x)>.5?vec2(W.z,W.y):vec2(W.x,W.y);vec2 q=u/vec2(2.6,3.4),c=floor(q),f=fract(q);vec2 dd=fwidth(q);float lod=smoothstep(.9,.3,max(dd.x,dd.y)),r=h1(c+T*13.),w=smoothstep(.12,.18,f.x)*smoothstep(.88,.82,f.x)*smoothstep(.22,.28,f.y)*smoothstep(.80,.74,f.y);
   vec3 tint=r>.965?vec3(1.,.35,.75):r>.93?vec3(1.,.62,.25):vec3(.25,.65,1.);float on=step(.80,r)*(.35+.65*h1(c+7.));col=b*(mix(ambB,ambA,n.y*.5+.5)+sunC*max(nl,0.)*k)+lights(n,b+.012,.1);if(s<.5){col=mix(col,col*.45,w*lod);col+=tint*on*mix(.07,w,lod)*.75;col+=ambA*.25*smoothstep(.93,.96,f.y)*lod;float rib=step(.86,h1(vec2(c.y*.37,T*5.)));col+=vec3(.55,.12,.75)*rib*smoothstep(.90,.93,f.y)*.8*lod;}
   col+=rimC*pow(1.-max(dot(n,v),0.),4.)*.25*max(dot(n,rimD),0.);}
 else if(kind==7){float a=nl*k+.20*(fb(W.xz*.35+W.y*.4)-.5);col=b*(mix(ambB,ambA,n.y*.5+.5)*(.65+.7*fb(W.xy*.4+W.z*.33))+sunC*smoothstep(.05,.30,a)*.9)+lights(n,b+.01,.1);if(n.y>.5){vec3 r=reflect(-v,n);col+=lights(normalize(n+r),vec3(.05),.0);}}
 else if(kind==11){vec3 al=b;if(T>.5&&T<1.5){vec2 u=vec2(W.x,W.z/1.6);float r=floor(u.y);vec2 f=vec2(fract(u.x/9.+h1(vec2(r,3.))),fract(u.y));float gr=ns(vec2(u.x*.8+r*9.,W.z*7.));al*=.80+.26*h1(vec2(r,floor(u.x/9.+h1(vec2(r,3.)))))+.10*gr;al*=mix(.55,1.,smoothstep(.0,.03,min(f.y,1.-f.y))*smoothstep(.0,.004,min(f.x,1.-f.x)));}else if(T>1.5&&T<2.5){float q=fract((abs(n.x)>.5?W.z:W.x)/1.5);al*=mix(.93,1.,step(.5,q));}
  float ao=smoothstep(-.6,2.6,W.y)*.30+.70;col=al*(mix(ambB,ambA,n.y*.5+.5)*ao+sunC*max(nl,0.)*k)+lights(n,b,.25);vec3 h=normalize(sun+v);col+=sunC*pow(max(dot(n,h),0.),30.)*.05*k;}
 else if(kind==8){vec3 r=reflect(-v,n);float fr=.15+.85*pow(1.-abs(dot(n,v)),2.);col=mix(b*.5,skyc(vec3(r.x,abs(r.y),r.z))*1.2,fr)+sunC*pow(max(dot(r,sun),0.),24.)*1.6;}
 else if(kind==9){vec3 r=reflect(-v,n);col=b*ambA+lights(n,b+.05,.05);float a=max(abs(r.x),.0);col+=vec3(.75,.10,.55)*smoothstep(.45,.95,abs(r.x))*(.2+.8*fb(W.xz*vec2(.6,.12)))*.35+vec3(.10,.35,.9)*smoothstep(.3,.8,abs(r.x))*fb(W.xz*vec2(.3,.09)+9.)*.35;float d=abs(fract(W.z/9.)-.5);col+=vec3(.6,.7,.9)*smoothstep(.485,.492,d)*step(.45,fract(W.x/11.))*.5;}
 else if(kind==10){vec2 q=(abs(L.x)>.499?vec2(L.z*Z.z,L.y*Z.y):vec2(L.x*Z.x,L.y*Z.y));float s=max(min(abs(L.x)>.499?Z.z:Z.x,Z.y),.1);q=q/s*2.2+vec2(T*17.,T*5.);vec2 c=floor(q),f=fract(q);vec2 g=floor(f*5.);float on=step(.42,h1(c*7.+g+T*31.))*step(.5,g.x)*step(.5,g.y);col=b*(on*3.2+.22);}
 }
 if(kind!=2||T<900.){float f=1.-exp(-pow(dist*fog,1.35));if(fogTop>0.)f*=clamp(1.-(W.y-fogTop*.0)/fogTop*.55,.25,1.);if(sky==0){vec3 q=skyC;col=mix(col,q,f);}else col=mix(col,fogC,f);}
 o=vec4(min(col,vec3(24.)),mask);}`;
const QV=`#version 300 es
in vec2 p;out vec2 q;void main(){q=p;gl_Position=vec4(p,.99999,1.);}`;
const QF=`#version 300 es
precision highp float;in vec2 q;out vec4 o;uniform vec3 R,U,F;${NOISE}${SKY}void main(){o=vec4(skyc(normalize(F+R*q.x+U*q.y)),0.);}`;
const DV=`#version 300 es
layout(location=0)in vec3 pp;layout(location=4)in mat4 O;uniform mat4 S;uniform vec3 bend;
vec3 bendp(vec3 p,vec3 b,out mat3 R){float k=clamp((p.y+1.)*.5,0.,1.);vec3 a=b*k,c=cos(a),s=sin(a);R=mat3(c.z,0.,-s.z,0.,1.,0.,s.z,0.,c.z)*mat3(c.x,s.x,0.,-s.x,c.x,0.,0.,0.,1.)*mat3(1.,0.,0.,0.,c.y,s.y,0.,-s.y,c.y);vec3 h=a*.5;vec3 m=vec3(0.,cos(h.y),sin(h.y))*k*2.;m=vec3(-m.y*sin(h.x),m.y*cos(h.x),m.z);float q=h.z;m=vec3(m.x*cos(q)+m.z*sin(q),m.y,-m.x*sin(q)+m.z*cos(q));return m-vec3(0.,1.,0.)+R*vec3(p.x,p.y+1.-2.*k,p.z);}
void main(){mat3 bR;vec3 p=pp;if(dot(bend,bend)>0.)p=bendp(pp,bend,bR);gl_Position=S*O*vec4(p,1.);}`,DF=`#version 300 es
precision highp float;void main(){}`;
const H=`#version 300 es
precision highp float;in vec2 q;out vec4 o;uniform sampler2D a,b,sc,sd;uniform vec2 px;uniform float k;`;
const COPY=H+`void main(){o=texture(a,q*.5+.5)*k;}`;
// brushed look for whatever is not the hero: of four corners round a pixel keep the calmest one's colour
const BRUSH=H+`void main(){vec2 u=q*.5+.5;vec4 c0=texture(a,u);if(k<.5||c0.a>.98){o=c0;return;}vec3 best=c0.rgb;float lo=1e9;for(int s=0;s<4;s++){vec2 g=vec2(s==0||s==2?-1.:1.,s<2?-1.:1.);vec3 m=vec3(0.),e=vec3(0.);float w=0.;for(int i=0;i<4;i++)for(int j=0;j<4;j++){vec4 x=texture(a,u+g*vec2(float(i),float(j))*px*k);vec3 y=min(x.rgb,vec3(4.));float z=1.-x.a*.95;m+=y*z;e+=y*y*z;w+=z;}m/=w;e=abs(e/w-m*m);float r=dot(e/(m*m+.02),vec3(.3,.6,.1));if(r<lo){lo=r;best=m;}}o=vec4(mix(best,c0.rgb,smoothstep(.02,.5,c0.a)),c0.a);}`;
const MIXF=H+`void main(){vec2 u=q*.5+.5;vec4 s=texture(a,u),f=texture(b,vec2(u.x,1.-u.y));vec3 g=pow(f.rgb,vec3(2.2))*f.a;float m=max(g.r,max(g.g,g.b));o=vec4(s.rgb*(1.-f.a)+g*(1.+k*smoothstep(.35,1.,m)),s.a);}`;
const BRIGHT=H+`void main(){vec2 u=q*.5+.5;vec3 c=vec3(0.);for(int i=0;i<4;i++){vec3 x=texture(a,u+vec2(i%2,i/2)*px-px*.5).rgb;c+=x*smoothstep(k,k+1.,max(x.r,max(x.g,x.b)));}o=vec4(min(c*.25,vec3(8.)),1.);}`;
const DOWN=H+`void main(){vec2 u=q*.5+.5;vec4 s=texture(a,u)*.25;for(int i=0;i<4;i++)s+=texture(a,u+vec2(i%2==0?-1.:1.,i<2?-1.:1.)*px)*.1875;o=s;}`;
const UP=H+`void main(){vec2 u=q*.5+.5;vec4 s=texture(b,u);for(int i=0;i<9;i++){vec2 g=vec2(float(i%3)-1.,float(i/3)-1.);s+=texture(a,u+g*px*1.2)*(g.x==0.?2.:1.)*(g.y==0.?2.:1.)/16.*k;}o=s;}`;
const FINAL=H+`uniform float asp,expo,sat,con,vig,ab,zoom,glow,flash,grain,seed,imp,impT,bars,roll;uniform vec2 ctr;uniform vec3 flashC,impA,impB,lift;
float r1(vec2 p){p=fract(p*vec2(123.34,456.21)+seed);p+=dot(p,p+45.32);return fract(p.x*p.y);}
vec3 get(vec2 u){return texture(a,u).rgb+texture(b,u).rgb*glow;}
void main(){vec2 u=q*.5+.5;vec2 d=u-ctr;vec3 c=vec3(0.);float j=r1(gl_FragCoord.xy);int n=zoom>0.?14:1;for(int i=0;i<n;i++){float z=1.-zoom*(float(i)+j)/14.;vec2 w=ctr+d*z,e=d*ab;c+=vec3(get(w+e).r,get(w).g,get(w-e).b);}c/=float(n);
 c*=expo;c=(c*(2.51*c+.03))/(c*(2.43*c+.59)+.14);float l=dot(c,vec3(.25,.65,.1));c=mix(vec3(l),c,sat);c=pow(max(c,0.),vec3(1./2.2));c=mix(c,c*c*(3.-2.*c),con);c+=lift*(1.-l);
 if(imp>0.){float t=smoothstep(impT-.02,impT+.02,dot(c,vec3(.3,.55,.15))+.08*(r1(floor(gl_FragCoord.xy/2.))-.5));c=mix(c,mix(impA,impB,t),imp);}
 vec2 v=q*vec2(.92,1.);c*=1.-vig*smoothstep(.35,1.75,dot(v,v));c=mix(c,flashC,flash);c+=(r1(gl_FragCoord.xy+7.)-.5)*grain;if(abs(q.y)>1.-bars)c=vec3(0.);vec4 t=texture(c0_,vec2(u.x,1.-u.y));c=c*(1.-t.a)+t.rgb;o=vec4(c,1.);}`.replace("c0_","sd");
const mul=(a,b)=>{const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];return o};
const sub=(a,b)=>a.map((x,i)=>x-b[i]),dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>{const l=Math.hypot(...a)||1;return a.map(x=>x/l)};
const view=(e,t,roll=0)=>{const f=unit(sub(t,e));let up=Math.abs(f[1])>.999?[1,0,0]:[0,1,0],x=unit(cross(f,up)),y=cross(x,f);const c=Math.cos(roll),s=Math.sin(roll);const X=x.map((v,i)=>v*c+y[i]*s),Y=y.map((v,i)=>v*c-x[i]*s);return{f,x:X,y:Y,m:new Float32Array([X[0],Y[0],-f[0],0,X[1],Y[1],-f[1],0,X[2],Y[2],-f[2],0,-dot(X,e),-dot(Y,e),dot(f,e),1])}};
const unpack=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)).buffer;
const halton=(i,b)=>{let f=1,r=0;while(i>0){f/=b;r+=f*(i%b);i=Math.floor(i/b)}return r};
class Draw{
 constructor(cv,models,shadow=2048){const g=this.g=cv.getContext("webgl2",{antialias:false,alpha:false,preserveDrawingBuffer:true});this.cv=cv;if(!g.getExtension("EXT_color_buffer_float"))throw Error("no float pictures");g.getExtension("OES_texture_float_linear");this.models=models;this.parts={};this.w=cv.width;this.h=cv.height;
  const mk=(v,f)=>{const p=g.createProgram();for(const[t,s]of[[g.VERTEX_SHADER,v],[g.FRAGMENT_SHADER,f]]){const h=g.createShader(t);g.shaderSource(h,s);g.compileShader(h);if(!g.getShaderParameter(h,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(h)+s.split("\n").slice(0,3));g.attachShader(p,h)}g.bindAttribLocation(p,0,"p");g.linkProgram(p);if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(g.getProgramInfoLog(p));const u={};for(let i=0;i<g.getProgramParameter(p,g.ACTIVE_UNIFORMS);i++){const n=g.getActiveUniform(p,i).name;u[n.replace("[0]","")]=g.getUniformLocation(p,n)}return{p,u}};
  this.P={main:mk(VS,FS),dep:mk(DV,DF),sky:mk(QV,QF)};for(const[k,s]of Object.entries({copy:COPY,brush:BRUSH,mixf:MIXF,bright:BRIGHT,down:DOWN,up:UP,final:FINAL}))this.P[k]=mk(QV,s);
  this.qv=g.createVertexArray();g.bindVertexArray(this.qv);const qb=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,qb);g.bufferData(g.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),g.STATIC_DRAW);g.enableVertexAttribArray(0);g.vertexAttribPointer(0,2,g.FLOAT,false,0,0);g.bindVertexArray(null);
  const tex=(w,h,f,F,T,flt)=>{const t=g.createTexture();g.bindTexture(g.TEXTURE_2D,t);g.texImage2D(g.TEXTURE_2D,0,f,w,h,0,F,T,null);for(const[k,v]of[[g.TEXTURE_MIN_FILTER,flt],[g.TEXTURE_MAG_FILTER,flt],[g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE],[g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE]])g.texParameteri(g.TEXTURE_2D,k,v);return t};
  const tgt=(w,h,depth)=>{const t=tex(w,h,g.RGBA16F,g.RGBA,g.HALF_FLOAT,g.LINEAR),f=g.createFramebuffer();g.bindFramebuffer(g.FRAMEBUFFER,f);g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,t,0);if(depth){const r=g.createRenderbuffer();g.bindRenderbuffer(g.RENDERBUFFER,r);g.renderbufferStorage(g.RENDERBUFFER,g.DEPTH_COMPONENT32F,w,h);g.framebufferRenderbuffer(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.RENDERBUFFER,r)}return{t,f,w,h}};
  const w=this.w,h=this.h;this.T={one:tgt(w,h,true),sum:tgt(w,h),x:tgt(w,h),y:tgt(w,h),b:[1,2,3,4,5,6].map(i=>tgt(w>>i,h>>i)),u:[1,2,3,4,5].map(i=>tgt(w>>i,h>>i))};
  this.ss=shadow;this.st=tex(shadow,shadow,g.DEPTH_COMPONENT24,g.DEPTH_COMPONENT,g.UNSIGNED_INT,g.LINEAR);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_COMPARE_MODE,g.COMPARE_REF_TO_TEXTURE);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_COMPARE_FUNC,g.LEQUAL);this.sf=g.createFramebuffer();g.bindFramebuffer(g.FRAMEBUFFER,this.sf);g.framebufferTexture2D(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.TEXTURE_2D,this.st,0);g.drawBuffers([g.NONE]);
  this.ct=[tex(4,4,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,g.LINEAR),tex(4,4,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,g.LINEAR)];this.fx=document.createElement("canvas");this.top=document.createElement("canvas");for(const c of[this.fx,this.top]){c.width=w;c.height=h}this.stat=new Map()}
 part(n){if(this.parts[n])return this.parts[n];const g=this.g,m=this.models[n];if(!m)throw Error("no part "+n);const a=g.createVertexArray();g.bindVertexArray(a);const at=(l,d,s,t,nz)=>{const b=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,b);g.bufferData(g.ARRAY_BUFFER,d,g.STATIC_DRAW);g.enableVertexAttribArray(l);g.vertexAttribPointer(l,s,t,nz,0,0)};at(0,new Uint8Array(unpack(m.p)),3,g.FLOAT,false);at(1,new Uint8Array(unpack(m.n)),3,g.BYTE,true);at(2,new Uint8Array(unpack(m.m)),3,g.BYTE,true);at(3,new Uint8Array(unpack(m.c)),3,g.UNSIGNED_BYTE,true);
  const ix=new Uint8Array(unpack(m.i)),e=g.createBuffer();g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,e);g.bufferData(g.ELEMENT_ARRAY_BUFFER,ix,g.STATIC_DRAW);const ib=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,ib);for(let i=0;i<5;i++){g.enableVertexAttribArray(4+i);g.vertexAttribPointer(4+i,4,g.FLOAT,false,80,i*16);g.vertexAttribDivisor(4+i,1)}g.bindVertexArray(null);return this.parts[n]={a,ib,k:ix.length/4}}
 // scene list: {part, kind, data:Float32Array(20 per copy), n, line, shadow, still}
 up(l){const g=this.g,p=this.part(l.part);g.bindVertexArray(p.a);if(l.still){let b=this.stat.get(l.data);if(!b){b=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,b);g.bufferData(g.ARRAY_BUFFER,l.data,g.STATIC_DRAW);this.stat.set(l.data,b)}g.bindBuffer(g.ARRAY_BUFFER,b)}else{g.bindBuffer(g.ARRAY_BUFFER,p.ib);g.bufferData(g.ARRAY_BUFFER,l.data,g.DYNAMIC_DRAW)}for(let i=0;i<5;i++)g.vertexAttribPointer(4+i,4,g.FLOAT,false,80,i*16);return p}
 set(P,o){const g=this.g;for(const k in o){const l=P.u[k];if(l==null)continue;const v=o[k];if(typeof v=="number")g.uniform1f(l,v);else if(v.length==2)g.uniform2fv(l,v);else if(v.length==3)g.uniform3fv(l,v);else if(v.length==4)g.uniform4fv(l,v)}}
 camera(s,jx=0,jy=0){const c=s.cam,asp=this.w/this.h,V=view(c.eye,c.at,c.roll||0),t=1/Math.tan(c.fov/2),n=c.near||.25,f=c.far||5000;const P=new Float32Array([t/asp,0,0,0,0,t,0,0,jx,jy,(f+n)/(n-f),-1,0,0,2*f*n/(n-f),0]);return{V,M:mul(P,V.m),t,asp}}
 one(s,jx,jy,ti){const g=this.g,c=this.camera(s,jx,jy),E=s.env,sun=unit(E.sun);
  const r=E.shR||14,at=E.shAt||s.cam.at,D=E.shD||r*4,LV=view(at.map((x,i)=>x+sun[i]*D),at),LP=new Float32Array([1/r,0,0,0,0,1/r,0,0,0,0,-2/(D*2),0,0,0,-1,1]),SM=mul(LP,LV.m);
  g.bindFramebuffer(g.FRAMEBUFFER,this.sf);g.viewport(0,0,this.ss,this.ss);g.enable(g.DEPTH_TEST);g.depthMask(true);g.depthFunc(g.LEQUAL);g.clear(g.DEPTH_BUFFER_BIT);g.disable(g.BLEND);g.disable(g.CULL_FACE);g.useProgram(this.P.dep.p);g.uniformMatrix4fv(this.P.dep.u.S,false,SM);if(E.shadow!==0)for(const l of s.list)if(l.shadow!==0&&l.n){const p=this.up(l);g.uniform3fv(this.P.dep.u.bend,l.bend||[0,0,0]);g.drawElementsInstanced(g.TRIANGLES,p.k,g.UNSIGNED_INT,0,l.n)}
  g.bindFramebuffer(g.FRAMEBUFFER,this.T.one.f);g.viewport(0,0,this.w,this.h);g.clear(g.DEPTH_BUFFER_BIT);
  const sk={sun,skyA:E.skyA,skyB:E.skyB,skyC:E.skyC},Y=this.P.sky;g.useProgram(Y.p);g.uniform1i(Y.u.sky,E.sky|0);this.set(Y,{...sk,R:c.V.x.map(x=>x*c.asp/c.t),U:c.V.y.map(x=>x/c.t),F:c.V.f});g.disable(g.DEPTH_TEST);g.bindVertexArray(this.qv);g.drawArrays(g.TRIANGLES,0,3);g.enable(g.DEPTH_TEST);
  const M=this.P.main;g.useProgram(M.p);g.uniformMatrix4fv(M.u.V,false,c.M);g.uniformMatrix4fv(M.u.S,false,SM);g.uniform1i(M.u.sky,E.sky|0);g.activeTexture(g.TEXTURE0);g.bindTexture(g.TEXTURE_2D,this.st);g.uniform1i(M.u.sh,0);
  const L=(E.lights||[]).slice(0,6);while(L.length<6)L.push([0,-9999,0,1,0,0,0]);g.uniform4fv(M.u.lp,L.flatMap(l=>[l[0],l[1],l[2],l[3]]));g.uniform3fv(M.u.lc,L.flatMap(l=>l.slice(4,7)));
  this.set(M,{...sk,eye:s.cam.eye,sunC:E.sunC,ambA:E.ambA,ambB:E.ambB,rimC:E.rimC||[0,0,0],rimD:unit(E.rimD||[0,1,0]),fogC:E.fogC||E.skyC,fog:E.fog||0,fogTop:E.fogTop||0,time:ti,bias:(E.bias||.05)/D,tex:1/this.ss,burst:E.burst||[0,0,0,0]});
  g.enable(g.CULL_FACE);for(const pass of[0,1])for(const l of s.list){if(!l.n)continue;if(pass&&!l.line)continue;const p=this.up(l);g.uniform1i(M.u.kind,l.kind);this.set(M,{line:pass?l.line:0,bend:l.bend||[0,0,0],lineC:l.lineC||[.004,.006,.014],wob:[l.wob||0,ti*(l.wobs||6)]});g.cullFace(pass?g.FRONT:g.BACK);if(l.kind==8)g.disable(g.CULL_FACE);else g.enable(g.CULL_FACE);g.drawElementsInstanced(g.TRIANGLES,p.k,g.UNSIGNED_INT,0,l.n)}
  g.disable(g.CULL_FACE);g.disable(g.DEPTH_TEST)}
 pass(P,dst,t,u={}){const g=this.g;g.bindFramebuffer(g.FRAMEBUFFER,dst?dst.f:null);g.viewport(0,0,dst?dst.w:this.w,dst?dst.h:this.h);g.useProgram(P.p);["a","b","sc","sd"].forEach((n,i)=>{if(t[i]){g.activeTexture(g.TEXTURE0+i);g.bindTexture(g.TEXTURE_2D,t[i].t||t[i]);if(P.u[n]!=null)g.uniform1i(P.u[n],i)}});this.set(P,u);g.bindVertexArray(this.qv);g.drawArrays(g.TRIANGLES,0,3);g.activeTexture(g.TEXTURE0)}
 // make(time) gives the scene at that moment; N moments spread over the open shutter
 frame(make,t,{N=6,shutter=.55,fps=30}={}){const g=this.g,T=this.T;g.bindFramebuffer(g.FRAMEBUFFER,T.sum.f);g.clearColor(0,0,0,0);g.clear(g.COLOR_BUFFER_BIT);const mid=make(t);
  for(let i=0;i<N;i++){const dt=((i+.5)/N-.5)*shutter/fps,s=make(t+dt*(mid.post.shutter??1),t);this.one(s,(halton(i+1,2)-.5)*2/this.w*1.3,(halton(i+1,3)-.5)*2/this.h*1.3,t+dt);g.enable(g.BLEND);g.blendFunc(g.ONE,g.ONE);this.pass(this.P.copy,T.sum,[T.one],{k:1/N});g.disable(g.BLEND)}
  const p=mid.post,c=this.camera(mid);const pr=w=>{const m=c.M,x=m[0]*w[0]+m[4]*w[1]+m[8]*w[2]+m[12],y=m[1]*w[0]+m[5]*w[1]+m[9]*w[2]+m[13],q=m[3]*w[0]+m[7]*w[1]+m[11]*w[2]+m[15];return[(x/q*.5+.5)*this.w,(.5-y/q*.5)*this.h,q>0?c.t*this.h/2/q:0]};
  for(const[i,cv]of[this.fx,this.top].entries()){const x=cv.getContext("2d");x.setTransform(1,0,0,1,0,0);x.globalAlpha=1;x.globalCompositeOperation="source-over";x.clearRect(0,0,this.w,this.h);const f=i?mid.over:mid.draw;if(f)f(x,pr,this.w,this.h);g.activeTexture(g.TEXTURE0);g.bindTexture(g.TEXTURE_2D,this.ct[i]);g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL,i==1);g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,cv)}
  this.pass(this.P.brush,T.x,[T.sum],{px:[1/this.w,1/this.h],k:(p.brush??1.6)*this.h/1080});this.pass(this.P.mixf,T.y,[T.x,this.ct[0]],{k:p.fxGlow??1.5});
  this.pass(this.P.bright,T.b[0],[T.y],{px:[1/this.w,1/this.h],k:p.thr??1.25});for(let i=1;i<6;i++)this.pass(this.P.down,T.b[i],[T.b[i-1]],{px:[1/T.b[i-1].w,1/T.b[i-1].h]});let last=T.b[5];for(let i=4;i>=0;i--){this.pass(this.P.up,T.u[i],[last,T.b[i]],{px:[1/last.w,1/last.h],k:.85});last=T.u[i]}
  this.pass(this.P.final,null,[T.y,last,null,this.ct[1]],{asp:this.w/this.h,expo:p.expo??1,sat:p.sat??1.12,con:p.con??.25,vig:p.vig??.35,ab:p.ab??.0012,zoom:p.zoom??0,glow:p.glow??.28,flash:p.flash??0,flashC:p.flashC||[1,1,1],grain:p.grain??.022,seed:(t*7.13)%1,imp:p.imp??0,impT:p.impT??.35,impA:p.impA||[.02,.02,.03],impB:p.impB||[1,1,1],bars:p.bars??0,ctr:p.ctr||[.5,.5],lift:p.lift||[0,0,0]});
  g.finish()}
}
root.Draw=Draw;root.V3={mul,sub,dot,cross,unit,view,halton};
})(window);
