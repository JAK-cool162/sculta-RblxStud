// The minds on the real legs: the mind only says how fast and which way, the muscles have to do it. Used by the page and by test_live.js
(function(root){const node=typeof module!="undefined"&&module.exports,{Body,Legs,human}=node?require("./body.js"):root.BODY,{World,Mind,SIZE,height}=node?require("./world.js"):root.WORLD,def=human();
class Live{constructor(lw,mw,r=Math.random){this.lw=lw;this.mw=mw;this.r=r;this.falls=0;this.world=new World(r);this.world.mute=false;this.born()}
 born(){for(const p of this.world.people){p.b=new Body(def);p.L=new Legs(def,this.lw);p.L.phase=this.r()*6;p.M=new Mind(this.mw,p.i*SIZE);p.down=0;p.b.stand(0,height(p.x,p.z)+.01);p.tick=p.i*2;p.eat=0}}
 walk(p,dt){const b=p.b,c=Math.cos(p.dir),s=Math.sin(p.dir),g=x=>height(p.x+c*x,p.z+s*x);if(p.down>0){p.down=Math.max(0,p.down-dt);b.target.fill(-.15);if(!p.down){b.stand(0,g(0)+.02);p.L.phase=0}}else{p.dir+=p.turn*dt;p.L.think(b,p.want<.15?0:p.want,g)}for(let i=0;i<6;i++)b.step(g,.9);const d=b.x[0];for(let i=0;i<b.n;i++)b.x[i]-=d;p.x+=c*d;p.z+=s*d;p.v+=(d/dt-p.v)*.15;if(!p.down&&(b.on[0]||b.on[1]||b.on[2]||Math.abs(b.a[0])>1.1||b.y[0]-g(0)<.8||!isFinite(b.y[0]))){p.down=1.6;this.falls++;if(!isFinite(b.y[0]))b.stand(0,g(0)+.02)}}
 // 1/40 second; tells who died
 tick(){for(const p of this.world.people)if(p.tick++%4==0)p.M.think(this.world,p);return this.world.step(1/40,(p,dt)=>this.walk(p,dt))}}
if(node)module.exports={Live,def};else root.LIVE={Live,def}})(typeof window=="undefined"?globalThis:window);
