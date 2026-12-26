(function(root){
const groups = ["Chest","Shoulders","Biceps","Triceps","Forearms","Core","Upper back","Lower back","Glutes","Quads","Hamstrings","Calves"];
const exerciseLibrary = {
"Bench press":["Chest","Triceps","Shoulders"],"Push-up":["Chest","Triceps","Core"],"Overhead press":["Shoulders","Triceps","Core"],
"Pull-up":["Upper back","Biceps","Forearms"],"Dumbbell row":["Upper back","Biceps","Forearms"],"Biceps curl":["Biceps","Forearms"],
"Triceps extension":["Triceps"],"Squat":["Quads","Glutes","Core"],"Lunge":["Quads","Glutes","Hamstrings"],"Deadlift":["Hamstrings","Glutes","Lower back"],"Romanian deadlift":["Hamstrings","Glutes","Lower back"],"Calf raise":["Calves"],"Plank":["Core","Shoulders"],"Band row":["Upper back","Biceps"],"Dumbbell press":["Chest","Triceps","Shoulders"]};
const formatDate=d=>[d.getFullYear(),String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-");
const localDate=s=>new Date(s+"T12:00:00");
const today=()=>formatDate(new Date());
function offset(date,n){const d=localDate(date);d.setDate(d.getDate()+n);return formatDate(d)}
function weekStart(date){let d=localDate(date);return offset(date,-((d.getDay()+6)%7))}
function weekWorkouts(items,date=today()){let start=weekStart(date), end=offset(start,7);return items.filter(w=>w.date>=start&&w.date<end)}
function weeklySeries(items,kind,date=today()){let start=weekStart(date);const result=Array.from({length:8},(_,i)=>({date:offset(start,(i-7)*7),value:0}));const first=result[0].date,end=offset(start,7);for(const w of items){if(w.kind!==kind||w.date<first||w.date>=end)continue;const i=Math.floor((Date.parse(w.date)-Date.parse(first))/604800000);if(result[i])result[i].value+=Number(w.miles)||0}return result}
function streak(plans,items,date=today()){
 // Completed prior planned weeks only. Rest days are respected, with no daily exercise requirement.
 let count=0; for(let i=1;i<=52;i++){let week=offset(weekStart(date),-7*i);
 let p=weekWorkouts(plans,week); if(!p.length)break;
 let active=p.filter(x=>x.kind!=="rest");
 if(!active.length)break;
 let completed=weekWorkouts(items,week);
 if(!active.every(x=>completed.some(w=>w.kind===x.kind&&w.date===x.date)))break;count++}return count
}
function pace(minutes,miles){if(!(minutes>0&&miles>0))return "—";let s=Math.round(minutes*60/miles);return Math.floor(s/60)+":"+String(s%60).padStart(2,"0")+"/mi"}
function speed(minutes,miles){return minutes>0&&miles>0?(miles*60/minutes).toFixed(1)+" mph":"—"}
function muscleLoad(items,date=today()){
 let scores=Object.fromEntries(groups.map(g=>[g,{value:0,activities:[]}]));
 for(const w of items){const age=(Date.parse(date+"T00:00:00Z")-Date.parse(w.date+"T00:00:00Z"))/86400000;
 if(age<0||age>3||!Number.isFinite(age))continue;
 const decay=[1,.65,.32,.12][age]||0;
 const add=(g,n)=>{if(scores[g]){scores[g].value+=n*decay;if(!scores[g].activities.includes(w.title))scores[g].activities.push(w.title)}};
 if(w.kind==="strength")for(const e of w.exercises||[]){const gs=e.groups||exerciseLibrary[e.name]||[];gs.forEach((g,i)=>add(g,Math.min(8,Number(e.sets)||1)*(i?0.55:1)))}
 if(w.kind==="running"||w.kind==="biking"){const amount=Math.min(5,(Number(w.minutes)||0)/20);
 (w.kind==="running"?["Quads","Calves","Hamstrings","Glutes"]:["Quads","Glutes","Hamstrings","Calves"]).forEach((g,i)=>add(g,amount*(i?0.55:1)))}
 }return scores
}
function color(n){return n>=5?"#d76865":n>=2.5?"#e3b85d":n>0?"#7dbb89":"transparent"}
function duplicatePairs(items){
 let pairs=[], buckets=new Map();
 for(const a of items){
   if(!(a.minutes>0))continue;
   const key=JSON.stringify([a.date,a.kind]);let bucket=buckets.get(key);
   if(!bucket){bucket=new Map();buckets.set(key,bucket)}
   for(const [source,rows] of bucket){
     if(source===a.source)continue;
     for(const b of rows){
       if(Math.abs(a.minutes-b.minutes)>Math.max(3,b.minutes*.1))continue;
       if(a.miles>0&&b.miles>0&&Math.abs(a.miles-b.miles)>Math.max(.2,b.miles*.1))continue;
       pairs.push([b,a]);
     }
   }
   if(!bucket.has(a.source))bucket.set(a.source,[]);
   bucket.get(a.source).push(a)
 }return pairs
}
const result={groups,exerciseLibrary,formatDate,localDate,today,offset,weekStart,weekWorkouts,weeklySeries,streak,pace,speed,muscleLoad,color,duplicatePairs};
if(typeof module!=="undefined")module.exports=result;else root.FW=result;
})(typeof window!=="undefined"?window:globalThis);
