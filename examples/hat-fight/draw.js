// A small WebGL 2 drawer: one sun with a soft shadow map, clear blue sky, checkerboard floor. Every colour is given twice, in the sun and out of it
(function(root){
const VS=`#version 300 es
layout(location=0)in vec3 p;layout(location=1)in vec3 n;layout(location=2)in vec3 c;uniform mat4 V,M,S;out vec3 P,N,O,ON,C;out vec4 Q;void main(){vec4 w=M*vec4(p,1.);P=w.xyz;O=p;ON=n;N=mat3(M)*n;C=c;Q=S*w;gl_Position=V*w;}`;
const NOISE=`float h1(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+1.),f.x),f.y);}
vec3 sky(vec3 d){float e=max(d.y,0.)/length(d.xz);vec3 c=mix(vec3(186.,210.,220.),vec3(160.,203.,216.),smoothstep(0.,.09,e));c=mix(c,vec3(131.,193.,214.),smoothstep(.06,.19,e));c=mix(c,vec3(98.,174.,211.),smoothstep(.17,.33,e));return mix(c,vec3(60.,140.,195.),smoothstep(.33,1.4,e))/255.;}`;
const FS=`#version 300 es
precision highp float;precision highp sampler2DShadow;in vec3 P,N,O,ON,C;in vec4 Q;out vec4 o;uniform vec3 eye,sun,tint,dark;uniform int mode;uniform float flat_,shine;uniform sampler2D T;uniform sampler2DShadow sh;${NOISE}
float shade(float nl){vec3 q=Q.xyz*.5+.5;if(q.x<.01||q.x>.99||q.y<.01||q.y>.99||q.z>1.)return 1.;float s=0.,b=.0010*(1.+2.*(1.-nl)),j=h1(gl_FragCoord.xy)*6.28;for(int i=0;i<12;i++){float a=float(i)*2.4+j;s+=texture(sh,vec3(q.xy+vec2(cos(a),sin(a))*sqrt((float(i)+.5)/12.)*SOFT,q.z-b));}return s/12.;}
float ln(float v,float w){float d=fwidth(v),f=abs(fract(v-.5)-.5);return (1.-smoothstep(w,w+d*1.2,f))*min(1.,w*2.2/d);}
void main(){vec3 n=normalize(N),v=normalize(eye-P);float nl=dot(n,sun),k=nl>0.?shade(nl):0.;
 if(mode==4){vec2 u=O.xz/4.;float d=length(P.xz-eye.xz),far=smoothstep(95.,18.,d),near=smoothstep(34.,12.,d);vec2 c=floor(u),w=fwidth(u);float ck=mod(c.x+c.y,2.);vec3 b=mix(vec3(107.,118.,137.),vec3(118.,130.,149.),smoothstep(12.,120.,d));b=mix(b,vec3(122.,137.,157.),smoothstep(300.,1500.,d));
  b+=(ck*2.-1.)*4.2*far+(h1(c)-.5)*3.*far;b-=(ln(u.x,.006)+ln(u.y,.006))*9.*far;if(ck>.5)b-=(ln(u.x*4.,.012)+ln(u.y*(h1(c+3.)>.5?4.:1.),.012))*4.*near;b+=(ns(O.xz*9.)-.5)*5.*near;
  o=vec4(mix(vec3(33.,51.,86.)+(b-vec3(110.,121.,140.))*.4,b,k)/255.,1.);return;}
 vec3 A=tint,B=dark;if(tint.x<0.){A=C*1.30+.012;B=C*vec3(.62,.66,.80)+.006;}
 if(mode==3){vec4 t=texture(T,vec2(-O.x,O.y)/1.24+.5);float f=t.a*smoothstep(.05,.3,-ON.z)*step(O.z,0.);A=mix(A,t.rgb/max(t.a,.01),f);B=mix(B,t.rgb/max(t.a,.01)*.8,f);}
 else if(mode==5){vec3 t=texture(T,vec2(ON.z>0.?O.x+.5:.5-O.x,O.y+.5)).rgb;A=B=t;}
 else if(mode==6){vec3 t=texture(T,vec2(.5+O.x/.40,.5+O.y/.84)).rgb;A=t;B=t*vec3(.72,.75,.86);}
 else if(mode==7){float g=.93+.10*ns(vec2(atan(O.x,O.z)*5.,O.y*.9));A*=g;B*=g;}
 if(flat_>0.){o=vec4(A,1.);return;}
 float up=.5+.5*n.y,q=clamp(nl*1.35,0.,1.)*k;vec3 c=mix(B*(.90+.20*up),A,q);vec3 h=normalize(sun+v);float r=pow(1.-max(dot(n,v),0.),4.);c+=shine*(pow(max(dot(n,h),0.),40.)*k*.55+r*.10*vec3(.75,.88,1.));o=vec4(min(c,vec3(1.)),1.);}`.replace("SOFT",".0032");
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
  this.make=mk;this.main=mk(VS,FS);this.dep=mk(DV,DF);this.sk=mk(QV,QS);this.cp=mk(QV,QC);this.tex={};this.parts={};{const b=document.createElement("canvas");b.width=b.height=4;this.paint("none",b)}this.models=models;
  this.qv=g.createVertexArray();g.bindVertexArray(this.qv);g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),g.STATIC_DRAW);g.enableVertexAttribArray(0);g.vertexAttribPointer(0,2,g.FLOAT,false,0,0);
  const t=(f,F,Y,W,H,l)=>{const x=g.createTexture();g.bindTexture(g.TEXTURE_2D,x);g.texImage2D(g.TEXTURE_2D,0,f,W,H,0,F,Y,null);for(const[k,v]of[[g.TEXTURE_MIN_FILTER,l],[g.TEXTURE_MAG_FILTER,l],[g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE],[g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE]])g.texParameteri(g.TEXTURE_2D,k,v);return x},fb=(x,d)=>{const f=g.createFramebuffer();g.bindFramebuffer(g.FRAMEBUFFER,f);g.framebufferTexture2D(g.FRAMEBUFFER,d?g.DEPTH_ATTACHMENT:g.COLOR_ATTACHMENT0,g.TEXTURE_2D,x,0);return f};
  this.a=t(g.RGBA8,g.RGBA,g.UNSIGNED_BYTE,w,h,g.NEAREST);this.af=fb(this.a);const r=g.createRenderbuffer();g.bindRenderbuffer(g.RENDERBUFFER,r);g.renderbufferStorage(g.RENDERBUFFER,g.DEPTH_COMPONENT24,w,h);g.framebufferRenderbuffer(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.RENDERBUFFER,r);this.s=t(g.RGBA16F,g.RGBA,g.HALF_FLOAT,w,h,g.NEAREST);this.sf=fb(this.s);
  this.Z=2048;this.z=t(g.DEPTH_COMPONENT24,g.DEPTH_COMPONENT,g.UNSIGNED_INT,this.Z,this.Z,g.LINEAR);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_COMPARE_MODE,g.COMPARE_REF_TO_TEXTURE);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_COMPARE_FUNC,g.LEQUAL);this.zf=fb(this.z,1);g.drawBuffers([g.NONE])}
 paint(name,c){const g=this.g,x=g.createTexture();g.bindTexture(g.TEXTURE_2D,x);g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL,true);g.texImage2D(g.TEXTURE_2D,0,g.RGBA,g.RGBA,g.UNSIGNED_BYTE,c);g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL,false);g.generateMipmap(g.TEXTURE_2D);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR_MIPMAP_LINEAR);for(const k of[g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,k,g.CLAMP_TO_EDGE);const e=g.getExtension("EXT_texture_filter_anisotropic");if(e)g.texParameterf(g.TEXTURE_2D,e.TEXTURE_MAX_ANISOTROPY_EXT,4);this.tex[name]=x}
 part(n){if(this.parts[n])return this.parts[n];const g=this.g,m=this.models[n];if(!m)throw Error("no part "+n);const a=g.createVertexArray();g.bindVertexArray(a);const at=(l,d,t,z)=>{g.bindBuffer(g.ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ARRAY_BUFFER,d,g.STATIC_DRAW);g.enableVertexAttribArray(l);g.vertexAttribPointer(l,3,t,z,0,0)};at(0,raw(m.p),g.FLOAT,false);at(1,raw(m.n),g.BYTE,true);at(2,raw(m.c),g.UNSIGNED_BYTE,true);const i=raw(m.i);g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,g.createBuffer());g.bufferData(g.ELEMENT_ARRAY_BUFFER,i,g.STATIC_DRAW);return this.parts[n]={a,k:i.length/4}}
 quad(P,f,u){const g=this.g;g.bindFramebuffer(g.FRAMEBUFFER,f);g.viewport(0,0,this.w,this.h);g.useProgram(P.p);u();g.bindVertexArray(this.qv);g.drawArrays(g.TRIANGLES,0,3)}
 // S = {cam:{R (3x3, rows), p,F,cx,cy (picture lens in pixels of a 1024x576 picture)}, list:[{part,M,mode,tex,tint,half,flat,noShadow}], sun, at, r}
 one(S,jx,jy){const g=this.g,c=S.cam,X=[c.R[0],c.R[3],c.R[6]],Y=[c.R[1],c.R[4],c.R[7]],Z=[c.R[2],c.R[5],c.R[8]],W=1024,H=576,n=.1,f=6000,V=mul(new Float32Array([2*c.F/W,0,0,0,0,2*c.F/H,0,0,1-2*c.cx/W+jx/W,2*c.cy/H-1+jy/H,(f+n)/(n-f),-1,0,0,2*f*n/(n-f),0]),look(X,Y,Z,c.p));
  const s=unit(S.sun),r=S.r||9,lx=unit(cross([0,1,0],s)),ly=cross(s,lx),D=90,e=S.at.map((v,i)=>v+s[i]*D/2),SM=mul(new Float32Array([1/r,0,0,0,0,1/r,0,0,0,0,-2/D,0,0,0,-1,1]),look(lx,ly,s,e));
  g.disable(g.BLEND);g.enable(g.DEPTH_TEST);g.depthMask(true);g.bindFramebuffer(g.FRAMEBUFFER,this.zf);g.viewport(0,0,this.Z,this.Z);g.clear(g.DEPTH_BUFFER_BIT);g.useProgram(this.dep.p);g.uniformMatrix4fv(this.dep.u.S,false,SM);for(const l of S.list)if(!l.noShadow){const p=this.part(l.part);g.uniformMatrix4fv(this.dep.u.M,false,l.M);g.bindVertexArray(p.a);g.drawElements(g.TRIANGLES,p.k,g.UNSIGNED_INT,0)}
  g.disable(g.DEPTH_TEST);this.quad(this.sk,this.af,()=>{const u=this.sk.u,ax=W/2/c.F,ay=H/2/c.F,ox=(W/2-c.cx+jx/2)/c.F*1,oy=-(H/2-c.cy-jy/2)/c.F;g.uniform3fv(u.R,X.map(v=>v*ax));g.uniform3fv(u.U,Y.map(v=>v*ay));g.uniform3fv(u.F,Z.map((v,i)=>-v+X[i]*ox+Y[i]*oy))});
  g.enable(g.DEPTH_TEST);g.clear(g.DEPTH_BUFFER_BIT);const u=this.main.u;g.useProgram(this.main.p);g.uniformMatrix4fv(u.V,false,V);g.uniformMatrix4fv(u.S,false,SM);g.uniform3fv(u.eye,c.p);g.uniform3fv(u.sun,s);g.uniform1i(u.sh,1);g.uniform1i(u.T,0);g.activeTexture(g.TEXTURE1);g.bindTexture(g.TEXTURE_2D,this.z);g.activeTexture(g.TEXTURE0);
  for(const l of S.list){const p=this.part(l.part);g.bindTexture(g.TEXTURE_2D,this.tex[l.tex||"none"]);g.uniformMatrix4fv(u.M,false,l.M);g.uniform1i(u.mode,l.mode||0);g.uniform3fv(u.tint,l.tint||[-1,0,0]);g.uniform3fv(u.dark,l.dark||l.tint||[0,0,0]);g.uniform1f(u.shine,l.shine||0);g.uniform1f(u.flat_,l.flat?1:0);g.bindVertexArray(p.a);g.drawElements(g.TRIANGLES,p.k,g.UNSIGNED_INT,0)}}
 // n slightly shifted pictures averaged = smooth edges. The recording has no motion blur, so neither has this
 frame(S,n=6){const g=this.g;g.bindFramebuffer(g.FRAMEBUFFER,this.sf);g.clearColor(0,0,0,1);g.clear(g.COLOR_BUFFER_BIT);for(let i=0;i<n;i++){this.one(S,(halton(i+1,2)-.5)*2*1024/this.w,(halton(i+1,3)-.5)*2*576/this.h);g.disable(g.DEPTH_TEST);g.enable(g.BLEND);g.blendFunc(g.ONE,g.ONE);this.quad(this.cp,this.sf,()=>{g.bindTexture(g.TEXTURE_2D,this.a);g.uniform1f(this.cp.u.k,1/n)})}g.disable(g.BLEND);this.quad(this.cp,null,()=>{g.bindTexture(g.TEXTURE_2D,this.s);g.uniform1f(this.cp.u.k,1)});g.finish();return this.cv}
}
root.Draw=Draw;root.M4={mul,unit,cross,dot};
})(window);
