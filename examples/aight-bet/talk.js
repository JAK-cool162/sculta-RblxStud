// Who says what and when. Cuts the words into syllables; the film moves mouths and shoulders with them, sound2.py gives them a voice.
(function(root){
const LINES=[
 ["R",1.00,"BRO you will NOT believe this"],["B",3.75,"...what?",.30],
 ["R",4.85,"so i'm getting jumped, by like TEN guys"],["R",7.60,"then i land on a flying TAXI"],
 ["R",9.70,"then a giant WORM comes out of a BUILDING"],["R",14.30,"and i punched it SO hard!"],
 ["B",16.65,"bro. you went to get milk.",.17],["R",21.05,"i forgot the milk...",.21],
 ["R",26.55,"oh. thanks man",.17],["B",29.75,"...what?",.30]];
const lines=LINES.map(([who,t0,text,pace=.135])=>{let t=t0;const words=[],syl=[];for(const s of text.split(" ")){const up=/[A-Z]{2}/.test(s);words.push({s,t});if(s.startsWith("..."))t+=.12;const v=s.toLowerCase().match(/[aeiouy]+/g)||["i"],n=/[^l]e[^a-z]*$/.test(s.toLowerCase())&&v.length>1?v.length-1:v.length;for(let i=0;i<n;i++){const d=pace*(up?1.55:i==n-1?1.08:.92);syl.push({t,d,up:up?1:0,v:/[ou]/.test(v[i])?"O":/a|y/.test(v[i])?"A":"B"});t+=d}t+=/[,.!?]$/.test(s)?.20:.018}return{who,t0,t1:t,words,syl}});
root.Talk={lines,END:31.6};if(typeof module!="undefined")module.exports=root.Talk;
})(typeof window=="undefined"?globalThis:window);
