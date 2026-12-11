/* Modelo simple de una planta de bebidas: materias primas, mezcla por lotes, pasteurización,
   tanque pulmón y llenado. Lo usan la pantalla (simulación local) y el panel del PLC simulado.
   Todo sale como diccionario de tags, igual que en un SCADA real. */
class PlantSim{
  constructor(){Object.assign(this,{run:true,bpm:120,spP:85,spC:8,
    fPump:false,fSyr:false,fAgit:false,fSteam:false,fChill:false,fJam:false,
    L1:72,L2:64,Lm:22,L4:55,in1:false,in2:false,fase:'fill',tmix:0,T3:85,T3o:8,T4:9.5,brix:11.5,tm:22,
    bot:18240,rej:37,acc:0,starve:false,lote:128,tv:46})}
  step(dt){
    const n=(k=.08)=>(Math.random()-.5)*k,lag=(v,tg,tau)=>v+(tg-v)*(1-Math.exp(-dt/tau)),cl=v=>Math.max(0,Math.min(100,v));
    // 100 materias primas: reposición automática con histéresis 35-85 %
    if(this.L1<35)this.in1=true;else if(this.L1>85)this.in1=false;
    if(this.L2<35)this.in2=true;else if(this.L2>85)this.in2=false;
    const v1=this.in1,v2=this.in2&&!this.fSyr;
    if(v1)this.L1+=.45*dt;if(v2)this.L2+=.3*dt;
    // 200 mezcla por lotes: llenado -> mezcla -> transferencia
    let p101=false,p102=false,agit=false,p201=false,div=false;
    const hot=this.T3>=this.spP-4;
    if(this.run){
      if(this.fase==='fill'){
        p101=!this.fPump&&this.L1>4&&this.L2>4;p102=p101;
        if(p101){this.Lm+=.5*dt;this.L1-=.22*dt;this.L2-=.16*dt}
        if(this.Lm>=90){this.fase='mix';this.tmix=60}
      }else if(this.fase==='mix'){
        agit=!this.fAgit;if(agit){this.tmix-=dt;if(this.tmix<=0)this.fase='xfer'}
      }else{
        agit=!this.fAgit;p201=this.L4<92;
        if(p201){if(hot){this.Lm-=.5*dt;this.L4+=.42*dt}else div=true}   // sin temperatura: desvío, recircula
        if(this.Lm<=3){this.fase='fill';this.lote++}
      }
    }
    this.brix=lag(this.brix,this.fase==='fill'?11.1:11.5,40)+n(.03);this.tm=lag(this.tm,agit?23.5:22,90)+n(.04);
    // 300 pasteurizador
    this.T3=lag(this.T3,this.run?(this.fSteam?58:this.spP):30,35)+n(.15);
    this.T3o=lag(this.T3o,this.run?(this.fChill?24:this.spC):20,35)+n(.1);
    this.tv=lag(this.tv,!this.run?0:this.fSteam?100:p201?48+(this.spP-85)*1.5:12,8);
    // 400 tanque pulmón
    this.T4=lag(this.T4,this.T3o+1.5,120);
    // 500 llenadora: se queda sin producto si el pulmón baja de 8 %
    if(this.L4<8)this.starve=true;else if(this.L4>20)this.starve=false;
    const fill=this.run&&!this.fJam&&!this.starve,bpm=fill?this.bpm:0;
    this.L4-=bpm*.0013*dt;this.acc+=bpm*dt/60;
    const k=Math.floor(this.acc);this.acc-=k;this.bot+=k;for(let i=0;i<k;i++)if(Math.random()<.004)this.rej++;
    this.L1=cl(this.L1);this.L2=cl(this.L2);this.Lm=cl(this.Lm);this.L4=cl(this.L4);
    this._d={v1,v2,p101,p102,agit,p201,div,bpm,fill};
  }
  snapshot(){
    const d=this._d||{v1:false,v2:false,p101:true,p102:true,agit:false,p201:false,div:false,bpm:this.bpm,fill:true},r=(x,k=1)=>+x.toFixed(k),al=[];
    if(this.fPump)al.push(101);if(this.fSyr)al.push(102);if(this.L2<15)al.push(103);if(this.fAgit)al.push(201);
    if(this.run&&this.T3<this.spP-4)al.push(301);if(this.run&&this.T3o>this.spC+5)al.push(302);
    if(this.starve)al.push(401);if(this.fJam)al.push(501);
    const has=(...c)=>c.some(x=>al.includes(x)),st=(f,on)=>f?'alarm':on?'run':'wait',e=(on,f)=>f?'fault':on?'run':'stop';
    const kw=3+(d.p101?2.2:0)+(d.p102?1.5:0)+(d.agit?4:0)+(d.p201?3:0)+(d.fill?7.5+this.bpm*.02:0);
    return{ts:Date.now(),v:3,run:this.run,alarma:al.length>0,fase:this.run?this.fase:'stop',lote:this.lote,
      cmd:{run:this.run,bpm:this.bpm,spP:this.spP,spC:this.spC},
      st:[st(has(101,102,103),d.v1||d.v2||d.p101),st(has(201),this.run),st(has(301,302),d.p201),st(has(401),d.p201||d.fill),st(has(501),d.fill)],
      tags:{'LT-101':r(this.L1),'LT-102':r(this.L2),'FT-201':d.p101?80:0,'FT-202':d.p102?20:0,'LT-201':r(this.Lm),'AT-201':r(this.brix),'TT-201':r(this.tm),
        'KT-201':this.fase==='mix'&&this.run?Math.max(0,Math.round(this.tmix)):0,'FT-301':d.p201?60:0,'TT-301':r(this.T3),'TV-301':Math.round(this.tv),'TT-302':r(this.T3o),
        'LT-401':r(this.L4),'TT-401':r(this.T4),'ST-501':d.bpm,'QT-501':this.bot,'QT-502':this.rej,'JT-901':r(kw),'FT-901':Math.round(this.tv*2.4)},
      eq:{'XV-101':e(d.v1),'XV-102':e(d.v2,this.fSyr),'P-101':e(d.p101,this.fPump),'P-102':e(d.p102),'M-201':e(d.agit,this.fAgit),'P-201':e(d.p201),
        'TV-301':e(this.run&&this.tv>3,this.fSteam),'CV-302':e(this.run,this.fChill),'FDV-301':d.div?'div':'run','P-401':e(d.fill),'M-501':e(d.fill,this.fJam)},
      alarmas:al};
  }
}
window.PlantSim=PlantSim;
window.DEMO_BROKER='wss://broker.hivemq.com:8884/mqtt';
window.demoSala=function(){let s=new URLSearchParams(location.search).get('sala');try{s=s||localStorage.getItem('tunel_sala')}catch(e){}return(s||'tunel-demo-4821').replace(/[^a-zA-Z0-9_-]/g,'').slice(0,40)||'tunel-demo-4821'};
window.demoTopic=s=>`demo-planta3/${s}/estado`;
