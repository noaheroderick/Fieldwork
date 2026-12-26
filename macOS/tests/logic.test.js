const assert=require("node:assert/strict");
const F=require("../web/logic.js");
const date="2026-12-25";
const workouts=[{kind:"running",source:"Manual",date,miles:5,minutes:40,title:"Run"},
{kind:"biking",source:"Garmin Connect",date,miles:12,minutes:50,title:"Ride"},
{kind:"strength",date,title:"Squats",exercises:[{name:"Squat",sets:4}]}];
assert.equal(F.pace(40,5),"8:00/mi");
assert.equal(F.speed(50,12),"14.4 mph");
assert.equal(F.weekStart(date),"2026-12-21");
assert.equal(F.weekWorkouts(workouts,date).length,3);
assert.equal(F.weeklySeries(workouts,"biking",date).at(-1).value,12);
assert(F.muscleLoad(workouts,date).Quads.value>0);
assert.equal(F.muscleLoad(workouts,"2026-12-30").Quads.value,0);
assert.equal(F.color(0),"transparent");
assert.equal(F.duplicatePairs([...workouts,{...workouts[0],source:"Garmin"}]).length,1);
assert.equal(F.streak([{kind:"rest",date:"2026-12-16"},{kind:"running",date:"2026-12-18"}],[{kind:"running",date:"2026-12-18"}],date),1);
console.log("Training logic tests passed");

// Long histories: cross-source matching remains confined to matching dates and sports.
const longHistory=Array.from({length:15000},(_,i)=>({date:new Date(Date.UTC(1980,0,1+i)).toISOString().slice(0,10),kind:"running",source:"Garmin",minutes:30,miles:3}));
longHistory.push({...longHistory[499],source:"Manual"});
const dupes=F.duplicatePairs(longHistory);
assert.equal(dupes.length,1);
assert.equal(dupes[0][0].date,longHistory[499].date);
