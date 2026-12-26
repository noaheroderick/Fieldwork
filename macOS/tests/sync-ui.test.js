const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const FW = require("../web/logic");
const initial={version:1,workouts:[],plans:[],routines:[],health:{},goals:{},profile:{},ignored:[],sync:{last:null,message:"Not connected"}};
const elements=new Map(), callbacks={};
function element(id){
 if(!elements.has(id))elements.set(id,{textContent:"",innerHTML:"",disabled:false,open:false,addEventListener(type,fn){callbacks[id+":"+type]=fn}});
 return elements.get(id);
}
let finishFetch, applied=0, saved=0;
let fetchPromise=new Promise(resolve=>finishFetch=resolve);
const ctx=vm.createContext({
 FW, console, crypto:{}, window:{pywebview:{api:{
   load:async()=>initial, connection:async()=>({connected:true}),
   fetch_sync:()=>fetchPromise, apply_sync:async()=>{applied++;return {data:initial}},
   save:async state=>{saved++;return state}
 }},addEventListener(type,fn){callbacks[type]=fn}},
 document:{getElementById:element,addEventListener(type,fn){callbacks[type]=fn}},
});
vm.runInContext(fs.readFileSync(require.resolve("../web/app.js"),"utf8"),ctx);
(async()=>{
 const ready=callbacks.pywebviewready();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(element("sync").disabled,true);
 await callbacks.click({target:{closest:()=>({dataset:{page:"biking"}})},preventDefault(){}});
 assert.equal(element("heading").textContent,"Biking","Navigation remains active while Garmin fetches");
 element("modal").open=true;
 await vm.runInContext("save()",ctx);
 assert.equal(saved,1);
 finishFetch({ready:true});
 await ready;
 assert.equal(applied,0,"Do not replace data while an editor is open");
 element("modal").open=false;
 callbacks["modal:close"]();
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(applied,1);
 assert.equal(element("sync").disabled,false);
 console.log("Background sync UI regression passed");
})().catch(error=>{console.error(error);process.exitCode=1});
