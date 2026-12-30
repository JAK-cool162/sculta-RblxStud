// A small WebGL 2 drawer with the plain Studio look: a sun behind clouds, soft shadows, printed faces, a dark wet floor
(function(root){
const VS=`#version 300 es
layout(location=0)in vec3 p;layout(location=1)in vec3 n;layout(location=2)in vec3 c;uniform mat4 V,M,S;out vec3 P,N,O,ON,C;out vec4 Q;void main(){vec4 w=M*vec4(p,1.);P=w.xyz;O=p;ON=n;N=mat3(M)*n;C=c;Q=S*w;gl_Position=V*w;}`;
const NOISE=`float h1(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+1.),f.x),f.y);}
float fb(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*ns(p);p=mat2(1.6,1.2,-1.2,1.6)*p;a*=.5;}return s;}
// a grey-white cloud roof with the sun behind it: seen from below on a flat sheet, so clouds shrink towards the sky line; blue holes on one side
uniform vec3 sunD;uniform float drift;
vec3 sky(vec3 d){float y=max(d.y,0.);vec2 u=d.xz/(y+.24)*.95+vec2(drift,0.);float s=max(dot(normalize(d),sunD),0.),away=smoothstep(.35,-.9,dot(normalize(d.xz),normalize(sunD.xz)));
 vec2 q=vec2(fb(u*1.3+3.1),fb(u*1.3+vec2(7.7,1.9)));float n=fb(u*1.15+q*1.1),m=fb(u*2.6+q*1.6+11.),f=fb(u*vec2(6.,7.)+q*2.+5.);
 float thick=smoothstep(.30,.72,n*.62+m*.38),t=thick*.8+f*.2;
 vec3 c=mix(vec3(.86,.875,.89),vec3(.63,.655,.68),smoothstep(.30,.95,t));c+=(.5-m)*.20+(.5-f)*.07;
 float hole=smoothstep(.565,.70,fb(u*.85+q*.8+vec2(21.,4.))+.19*away*smoothstep(.12,.55,y)-.045);vec3 bl=mix(vec3(.24,.47,.62),vec3(.06,.24,.45),smoothstep(.1,.75,y));c=mix(c,bl,hole*.93);
 c+=vec3(.30,.29,.28)*pow(s,5.)+vec3(.35)*pow(s,40.);c*=mix(1.,.90,away);
 vec3 hz=mix(vec3(.80,.86,.88),vec3(.55,.68,.72),away*.6);c=mix(c,hz,smoothstep(.16,.0,y)*.72);c=mix(c,vec3(.45,.60,.63),smoothstep(.022,.0,y)*.55);return min(c,vec3(1.));}`;
const FS=`#version 300 es
precision highp float;precision highp sampler2DShadow;in vec3 P,N,O,ON,C;in vec4 Q;out vec4 o;uniform vec3 eye,sun,tint,sunC,ambC,half_;uniform int mode;uniform float flat_,noFog;uniform sampler2D T;uniform sampler2DShadow sh;${NOISE}
float shade(float nl){vec3 q=Q.xyz*.5+.5;if(q.x<.01||q.x>.99||q.y<.01||q.y>.99||q.z>1.)return 1.;float s=0.,b=.0012*(1.+2.*(1.-nl)),j=h1(gl_FragCoord.xy)*6.28;for(int i=0;i<12;i++){float a=float(i)*2.4+j;s+=texture(sh,vec3(q.xy+vec2(cos(a),sin(a))*sqrt((float(i)+.5)/12.)*SOFT,q.z-b));}return s/12.;}
vec3 lin(vec3 c){return pow(max(c,0.),vec3(2.2));}
float gl(vec2 u,float w){vec2 f=abs(fract(u-.5)-.5),d=fwidth(u);vec2 a=(1.-smoothstep(vec2(w),vec2(w)+d*1.1,f))*min(vec2(1.),vec2(w)*2.2/d+.12);return max(a.x,a.y);}
void main(){vec3 n=normalize(N),v=normalize(eye-P),b=lin(C*tint);float al=1.;
 if(mode==1){vec3 a=abs(ON);vec3 q=O/half_;vec2 u;float k;if(a.x>=a.y&&a.x>=a.z){k=ON.x>0.?0.:1.;u=vec2(ON.x>0.?-q.z:q.z,q.y);u.x=-u.x*-1.;}else if(a.y>=a.z){k=ON.y>0.?2.:3.;u=vec2(ON.y>0.?-q.x:q.x,q.z);}else{k=ON.z<0.?4.:5.;u=vec2(ON.z<0.?-q.x:q.x,q.y);}
  u=clamp(u*.5+.5,.018,.982);b=lin(texture(T,vec2((k+u.x)/6.,u.y)).rgb)*lin(tint);}
 else if(mode==2){vec2 u=vec2(abs(O.x)/1.7,(O.y+2.7)/2.8);b=lin(texture(T,u).rgb)*lin(tint);}
 else if(mode==3){vec4 t=texture(T,vec2(-O.x,O.y)/1.24+.5);float f=smoothstep(.02,.2,-ON.z)*step(O.z,0.);b=mix(b,lin(t.rgb/max(t.a,.01)),t.a*f);}
 else if(mode==5){vec2 u=vec2(O.x/.54+.5,O.y/1.35);b=lin(texture(T,u).rgb);}
 if(flat_>0.){o=vec4(pow(b,vec3(1./2.2)),1.);return;}
 float nl=dot(n,sun),k=nl>0.?shade(nl):0.;
 if(mode==4){// dark wet-looking floor: a wide soft sun streak, thin printed lines close by, a greenish haze far away
  vec3 r=reflect(-v,vec3(0,1,0));float d=length(P.xz-eye.xz);vec2 e=normalize(r.xz),su=normalize(sun.xz);float q=dot(e,su),el=r.y;
  float st=pow(max(q,0.),15.)*smoothstep(-.02,.26,el)*(1.-.75*smoothstep(.42,.85,el)),wide=pow(max(q*.5+.5,0.),2.2);float rough=.86+.28*fb(P.xz*.35);
  vec3 g=mix(vec3(.036,.066,.086),vec3(.190,.210,.216),wide);g+=vec3(.44,.46,.46)*st*rough*mix(.10,1.,k);g*=mix(.42,1.,mix(1.,k,.55+.45*wide));
  float far=smoothstep(4.,110.,d);g=mix(g,mix(vec3(.115,.195,.215),vec3(.225,.285,.295),wide),far*.80);
  vec2 t=(O.xz+vec2(6.,3.))/24.;float ln=texture(T,t).r;ln*=smoothstep(75.,10.,d);g+=ln*(.050+.08*st+.03*wide);g+=(ns(P.xz*5.)-.5)*.012;
  o=vec4(min(g,vec3(1.)),1.);return;}
 if(mode==6){o=vec4(b.r>.0?C*tint:tint,1.);return;}vec3 amb=ambC*(.80+.20*n.y);vec3 c=b*amb+b*sunC*max(nl,0.)*k;vec3 h=normalize(sun+v);c+=sunC*.02*pow(max(dot(n,h),0.),18.)*k+vec3(.012,.014,.016)*pow(1.-max(dot(n,v),0.),3.);
 o=vec4(pow(min(c,vec3(1.)),vec3(1./2.2)),al);}`.replace("SOFT",".010");
const QV=`#version 300 es
in vec2 p;out vec2 q;void main(){q=p;gl_Position=vec4(p,.99999,1.);}`,QS=`#version 300 es
precision highp float;in vec2 q;out vec4 o;uniform vec3 R,U,F;${NOISE}void main(){o=vec4(sky(normalize(F+R*q.x+U*q.y)),1.);}`,QC=`#version 300 es
precision highp float;in vec2 q;out vec4 o;uniform sampler2D T;uniform float k;void main(){vec4 c=texture(T,q*.5+.5);o=vec4(c.rgb*k,1.);}`;
const DV=`#version 300 es
layout(location=0)in vec3 p;uniform mat4 M,S;void main(){gl_Position=S*M*vec4(p,1.);}`,DF=`#version 300 es
precision highp float;void main(){}`;
const mul=(a,b)=>{const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];return o},dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>{const l=Math.hypot(...a)||1;return a.map(x=>x/l)};
const look=(x,y,z,e)=>new Float32Array([x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,e),-dot(y,e),-dot(z,e),1]);
const raw=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
const halton=(i,b)=>{let f=1,r=0;while(i>0){f/=b;r+=f*(i%b);i=Math.floor(i/b)}return r};
class Draw{
 constructor(w,h,models){const cv=this.cv=document.createElement("canvas");cv.width=w;cv.height=h;this.w=w;this.h=h;const g=this.g=cv.getContext("webgl2",{antialias:false,alpha:false,preserveDrawingBuffer:true});g.getExtension("EXT_color_buffer_float");const mk=(v,f)=>{const p=g.createProgram();for(const[t,s]of[[g.VERTEX_SHADER,v],[g.FRAGMENT_SHADER,f]]){const x=g.createShader(t);g.shaderSource(x,s);g.compileShader(x);if(!g.getShaderParameter(x,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(x));g.attachShader(p,x)}g.linkProgram(p);if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(g.getProgramInfoLog(p));const u={};for(let i=0;i<g.getProgramParameter(p,g.ACTIVE_UNIFORMS);i++){const n=g.getActiveUniform(p,i).name;u[n]=g.getUniformLocation(p,n)}return{p,u}};
  this.main=mk(VS,FS);this.dep=mk(DV,DF);this.sk=mk(QV,QS);this.cp=mk(QV,QC);this.tex={};this.parts={};{const b=document.createElement("canvas");b.width=b.height=4;this.paint("none",b)}this.models=models;
  this.qv=g.createVertexArray();g.bindVertexArray(this.qv);g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),g.STATIC_DRAW);g.enableVertexAttribArray(0);g.vertexAttribPointer(0,2,g.FLOAT,false,0,0);
  const t=(f,F,Y,W,H,l)=>{const x=g.createTexture();g.bindTexture(g.TEXTURE_2D,x);g.texImage2D(g.TEXTURE_2D,0,f,W,H,0,F,Y,null);for(const[k,v]of[[g.TEXTURE_MIN_FILTER,l],[g.TEXTURE_MAG_FILTER,l],[g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE],[g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE]])g.texParameteri(g.TEXTURE_2D,k,v);return x},fb=(x,d)=>{const f=g.createFramebuffer();g.bindFramebuffer(g.FRAMEBUFFER,f);g.framebufferTexture2D(g.FRAMEBUFFER,d?g.DEPTH_ATTACHMENT:g.COLOR_ATTACHMENT0,g.TEXTURE_2D,x,0);return f};
  this.a=t(g.RGBA8,g.RGBA,g.UNSIGNED_BYTE,w,h,g.NEAREST);this.af=fb(this.a);const r=g.createRenderbuffer();g.bindRenderbuffer(g.RENDERBUFFER,r);g.renderbufferStorage(g.RENDERBUFFER,g.DEPTH_COMPONENT24,w,h);g.framebufferRenderbuffer(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.RENDERBUFFER,r);this.s=t(g.RGBA16F,g.RGBA,g.HALF_FLOAT,w,h,g.NEAREST);this.sf=fb(this.s);
  this.Z=2048;this.z=t(g.DEPTH_COMPONENT24,g.DEPTH_COMPONENT,g.UNSIGNED_INT,this.Z,this.Z,g.LINEAR);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_COMPARE_MODE,g.COMPARE_REF_TO_TEXTURE);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_COMPARE_FUNC,g.LEQUAL);this.zf=fb(this.z,1);g.drawBuffers([g.NONE])}
 paint(name,c,rep){const g=this.g,x=g.createTexture();g.bindTexture(g.TEXTURE_2D,x);g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL,true);g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,c);g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL,false);g.generateMipmap(g.TEXTURE_2D);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR_MIPMAP_LINEAR);for(const k of[g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,k,rep?g.REPEAT:g.CLAMP_TO_EDGE);const e=g.getExtension("EXT_texture_filter_anisotropic");if(e)g.texParameterf(g.TEXTURE_2D,e.TEXTURE_MAX_ANISOTROPY_EXT,8);this.tex[name]=x}
 part(n){if(this.parts[n])return this.parts[n];const g=this.g,m=this.models[n];if(!m)throw Error("no part "+n);const a=g.createVertexArray();g.bindVertexArray(a);const at=(l,d,t,z)=>{g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,d,g.STATIC_DRAW);g.enableVertexAttribArray(l);g.vertexAttribPointer(l,3,t,z,0,0)};at(0,raw(m.p),g.FLOAT,false);at(1,raw(m.n),g.BYTE,true);at(2,raw(m.c),g.UNSIGNED_BYTE,true);const i=raw(m.i);g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ELEMENT_ARRAY_BUFFER,i,g.STATIC_DRAW);return this.parts[n]={a,k:i.length/4}}
 quad(P,f,u){const g=this.g;g.bindFramebuffer(g.FRAMEBUFFER,f);g.viewport(0,0,this.w,this.h);g.useProgram(P.p);u();g.bindVertexArray(this.qv);g.drawArrays(g.TRIANGLES,0,3)}
 // S = {cam:{yaw,pitch,p,F,cx,cy (picture lens in pixels of a 1024x576 picture)}, list:[{part,M,mode,tex,tint,half,flat,noShadow}], sun, sunC, ambC, at, r}
 one(S,jx,jy){const g=this.g,c=S.cam,cy=Math.cos(c.yaw),sy=Math.sin(c.yaw),cp=Math.cos(c.pitch),sp=Math.sin(c.pitch),X=[cy,0,-sy],Y=[sy*sp,cp,cy*sp],Z=[sy*cp,-sp,cy*cp],W=1024,H=576,n=.1,f=6000,V=mul(new Float32Array([2*c.F/W,0,0,0,0,2*c.F/H,0,0,1-2*c.cx/W+jx/W,2*c.cy/H-1+jy/H,(f+n)/(n-f),-1,0,0,2*f*n/(n-f),0]),look(X,Y,Z,c.p));
  const s=unit(S.sun),r=S.r||9,lx=unit(cross([0,1,0],s)),ly=cross(s,lx),D=60,e=S.at.map((v,i)=>v+s[i]*D/2),SM=mul(new Float32Array([1/r,0,0,0,0,1/r,0,0,0,0,-2/D,0,0,0,-1,1]),look(lx,ly,s,e));
  g.disable(g.BLEND);g.enable(g.DEPTH_TEST);g.depthMask(true);g.bindFramebuffer(g.FRAMEBUFFER,this.zf);g.viewport(0,0,this.Z,this.Z);g.clear(g.DEPTH_BUFFER_BIT);g.useProgram(this.dep.p);g.uniformMatrix4fv(this.dep.u.S,false,SM);for(const l of S.list)if(!l.noShadow){const p=this.part(l.part);g.uniformMatrix4fv(this.dep.u.M,false,l.M);g.bindVertexArray(p.a);g.drawElements(g.TRIANGLES,p.k,g.UNSIGNED_INT,0)}
  g.disable(g.DEPTH_TEST);this.quad(this.sk,this.af,()=>{const u=this.sk.u,ax=W/2/c.F,ay=H/2/c.F,ox=(W/2-c.cx+jx/2)/c.F*1,oy=-(H/2-c.cy-jy/2)/c.F;g.uniform3fv(u.R,X.map(v=>v*ax));g.uniform3fv(u.U,Y.map(v=>v*ay));g.uniform3fv(u.F,Z.map((v,i)=>-v+X[i]*ox+Y[i]*oy));g.uniform3fv(u.sunD,s);g.uniform1f(u.drift,S.drift||0)});
  g.enable(g.DEPTH_TEST);g.clear(g.DEPTH_BUFFER_BIT);const u=this.main.u;g.useProgram(this.main.p);g.uniformMatrix4fv(u.V,false,V);g.uniformMatrix4fv(u.S,false,SM);g.uniform3fv(u.eye,c.p);g.uniform3fv(u.sun,s);if(u.sunD)g.uniform3fv(u.sunD,s);g.uniform3fv(u.sunC,S.sunC);g.uniform3fv(u.ambC,S.ambC);g.uniform1i(u.sh,1);g.uniform1i(u.T,0);g.activeTexture(g.TEXTURE1);g.bindTexture(g.TEXTURE_2D,this.z);g.activeTexture(g.TEXTURE0);
  for(const l of S.list){const p=this.part(l.part);g.bindTexture(g.TEXTURE_2D,this.tex[l.tex||"none"]);g.uniformMatrix4fv(u.M,false,l.M);g.uniform1i(u.mode,l.mode||0);g.uniform3fv(u.tint,l.tint||[1,1,1]);g.uniform3fv(u.half_,l.half||[1,1,1]);g.uniform1f(u.flat_,l.flat?1:0);g.bindVertexArray(p.a);g.drawElements(g.TRIANGLES,p.k,g.UNSIGNED_INT,0)}}
 // n slightly shifted pictures averaged = smooth edges. The recording has no motion blur, so neither has this
 frame(S,n=6){const g=this.g;g.bindFramebuffer(g.FRAMEBUFFER,this.sf);g.clearColor(0,0,0,1);g.clear(g.COLOR_BUFFER_BIT);for(let i=0;i<n;i++){this.one(S,(halton(i+1,2)-.5)*2*1024/this.w,(halton(i+1,3)-.5)*2*576/this.h);g.disable(g.DEPTH_TEST);g.enable(g.BLEND);g.blendFunc(g.ONE,g.ONE);this.quad(this.cp,this.sf,()=>{g.bindTexture(g.TEXTURE_2D,this.a);g.uniform1f(this.cp.u.k,1/n)})}g.disable(g.BLEND);this.quad(this.cp,null,()=>{g.bindTexture(g.TEXTURE_2D,this.s);g.uniform1f(this.cp.u.k,1)});g.finish();return this.cv}
}
root.Draw=Draw;root.M4={mul,unit,cross,dot};
})(window);
