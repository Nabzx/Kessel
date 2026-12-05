// Links select verified catalogue entries and exact saved frames. No autoplay.
const need=(value,message)=>{if(!value)throw Error(`Invalid recording link. ${message}`);};
const PACES=['0.5','1','2','4'];
const KEYS=['recording','decision','pace','forecast'];

function decision(value,entry){need(Number.isInteger(value)&&value>=0&&value<entry.frames,'Decision is outside this recording.');return value;}

export function readLink(href,catalogue){
  const url=new URL(href),query=url.searchParams;
  need(['http:','https:'].includes(url.protocol),'Use a static-server URL.');
  for(const key of KEYS)need(query.getAll(key).length<=1,`Duplicate ${key} parameter.`);
  const id=query.get('recording')??'00-on',entry=catalogue.entries.find(e=>e.id===id);
  need(entry,'Choose a recording from the catalogue.');
  const index=query.get('decision')??'0',pace=query.get('pace')??'1',forecast=query.get('forecast')??'show';
  need(/^(0|[1-9]\d{0,3})$/.test(index),'Decision must be a whole recorded index.');
  need(PACES.includes(pace),'Choose a supported playback pace.');
  need(['show','hide'].includes(forecast),'Choose show or hide for the forecast pose.');
  return {entry,decision:decision(Number(index),entry),pace:Number(pace),showForecast:forecast==='show'};
}

export function linkFor(href,{entry,decision:index,pace,showForecast}){
  need(/^\d{2}-(on|off)$/.test(entry?.id),'Choose a recorded catalogue ID.');decision(index,entry);
  need(PACES.includes(String(pace))&&typeof pace==='number','Choose a supported playback pace.');
  need(typeof showForecast==='boolean','Forecast visibility must be explicit.');
  const url=new URL(href);need(['http:','https:'].includes(url.protocol),'Use a static-server URL.');
  url.username='';url.password='';url.search='';url.hash='';
  url.searchParams.set('recording',entry.id);url.searchParams.set('decision',String(index));
  url.searchParams.set('pace',String(pace));url.searchParams.set('forecast',showForecast?'show':'hide');return url.href;
}
