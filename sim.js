/* Modelo simple de una planta de panificación con cinco procesos en línea.
   Lo usan la pantalla (simulación local) y el panel del PLC simulado. */
class PlantSim{
  constructor(){Object.assign(this,{run:true,hz:30,spH:200,spT:5,
    mixFault:false,humLow:false,burner:false,fanFault:false,door:false,jam:false,defrost:false,
    t:0,prog:.35,lote:42,tm:26,ft:36,fh:80,h:[180,200,190],z:[11,8,5.2],tin:92,tout:17,hot:false,
    cajas:1280,rech:14,film:72,packAcc:0,aire:6.2,silo:68})}
  step(dt){
    this.t+=dt;const n=(k=.08)=>(Math.random()-.5)*k,lag=(v,tg,tau)=>v+(tg-v)*(1-Math.exp(-dt/tau));
    const move=this.run&&!this.jam;                      // la línea avanza
    // 1 mezclado (por lotes)
    const mixOn=this.run&&!this.mixFault;
    if(mixOn){this.prog+=dt/240;if(this.prog>=1){this.prog=0;this.lote++}}
    if(mixOn){this.silo-=dt*.012;if(this.silo<15)this.silo=95}
    this.tm=lag(this.tm,mixOn?26.5:24,60)+n(.05);
    // 2 fermentación
    this.ft=lag(this.ft,this.run?36:28,80)+n(.05);this.fh=lag(this.fh,this.humLow?57:this.run?80:65,50)+n(.2);
    // 3 horno, tres zonas
    const off=[-20,0,-10];
    for(let i=0;i<3;i++){let tg=this.run?this.spH+off[i]:60;if(i===1&&this.burner)tg=this.run?118:60;this.h[i]=lag(this.h[i],tg,55)+n(.4)}
    // 4 túnel de enfriamiento
    const comp=this.run&&!this.defrost,zo=[6,3,0];
    for(let i=0;i<3;i++){let tg=comp?this.spT+zo[i]:20;if(this.defrost)tg=14;if(i===1&&this.fanFault)tg=comp?this.spT+12:20;if(this.door)tg+=i===1?3:6;this.z[i]=lag(this.z[i],tg,45)+n()}
    const mmin=move?this.hz*.04:0,res=mmin>0?12/mmin:0,avg=(this.z[0]+this.z[1]+this.z[2])/3;
    this.tin=lag(this.tin,Math.max(40,this.h[2]*.48),40);
    if(move)this.tout=lag(this.tout,avg+(this.tin-avg)*Math.exp(-.22*res),30)+n();
    if(this.tout>25)this.hot=true;else if(this.tout<24)this.hot=false;
    // 5 envasado
    const ppm=move?this.hz*2:0;this.packAcc+=ppm*dt/60;
    while(this.packAcc>=12){this.packAcc-=12;this.cajas++;if(Math.random()<.04)this.rech++}
    if(move){this.film-=dt*.02;if(this.film<=3)this.film=100}
    this.aire=lag(this.aire,6.2,20)+n(.03);
    this._d={move,mixOn,comp,mmin,res,ppm};
  }
  snapshot(){
    const d=this._d||{move:true,mixOn:true,comp:true,mmin:1.2,res:10,ppm:60},r=(x,k=1)=>+x.toFixed(k),al=[];
    if(this.mixFault)al.push(101);if(this.humLow)al.push(201);if(this.burner)al.push(301);
    if(this.run&&this.h[1]<this.spH-30)al.push(302);if(this.fanFault)al.push(401);if(this.door)al.push(402);
    if(this.hot&&d.move)al.push(403);if(this.jam)al.push(501);if(this.defrost)al.push(601);
    const st=(fault,on)=>fault?'alarm':on?'run':'wait',has=(...c)=>c.some(x=>al.includes(x));
    const fans=this.run?(this.fanFault?2:3):0;
    return{ts:Date.now(),v:2,run:this.run,mueve:d.move,alarma:al.some(c=>c<600),hz:d.move?r(this.hz):0,
      proc:{
        mez:{st:st(this.mixFault,d.mixOn),rpm:d.mixOn?85:0,tm:r(this.tm),lote:this.lote,prog:r(this.prog,2),kg:120,amp:d.mixOn?r(13.5+this.prog*4):0,silo:Math.round(this.silo)},
        fer:{st:st(this.humLow,this.run),t:r(this.ft),hr:r(this.fh,0),spt:36,sphr:80,min:45},
        hor:{st:st(has(301,302),this.run),z:this.h.map(x=>r(x,0)),sp:this.spH,q:[this.run,this.run&&!this.burner,this.run],gas:r(this.run?(this.burner?11.5:17.8):0)},
        tun:{st:st(has(401,402,403),d.move),z:this.z.map(x=>r(x)),sp:this.spT,tin:r(this.tin),tout:r(this.tout),lim:25,comp:d.comp,fan:[this.run,this.run&&!this.fanFault,this.run],puerta:this.door,desh:this.defrost,mmin:r(d.mmin,2),res:r(d.res),ps:r(d.comp?1.9+this.z[2]*.04:4.6,2)},
        env:{st:st(this.jam,d.move),ppm:Math.round(d.ppm),cajas:this.cajas,rech:this.rech,film:Math.round(this.film)}
      },
      serv:{kw:r((d.mixOn?7.5:0)+(this.run?6:0)+(d.comp?11:0)+fans*.75+(d.move?3+1.5*this.hz/60:0)),aire:r(this.aire,2),pzh:Math.round(d.ppm*60)},
      alarmas:al};
  }
}
window.PlantSim=PlantSim;
window.DEMO_BROKER='wss://broker.hivemq.com:8884/mqtt';
window.demoSala=function(){let s=new URLSearchParams(location.search).get('sala');try{s=s||localStorage.getItem('tunel_sala')}catch(e){}return(s||'tunel-demo-4821').replace(/[^a-zA-Z0-9_-]/g,'').slice(0,40)||'tunel-demo-4821'};
window.demoTopic=s=>`demo-planta/${s}/estado`;
