/* Modelo simple del túnel de enfriamiento. Lo usan la pantalla (modo simulación local) y el panel del PLC simulado. */
class TunnelSim{
  constructor(){Object.assign(this,{run:true,hz:30,sp:5,fanFault:false,door:false,defrost:false,z:[11,8,5.2],tin:85,tout:15.8,total:1840,ps:2.1,pd:13.5,t:0,hot:false})}
  step(dt){
    this.t+=dt;const comp=this.run&&!this.defrost,off=[6,3,0],n=()=>(Math.random()-.5)*.08;
    for(let i=0;i<3;i++){let tg=comp?this.sp+off[i]:20;if(this.defrost)tg=14;if(i===1&&this.fanFault)tg=comp?this.sp+12:20;if(this.door)tg+=i===1?3:6;
      this.z[i]+=(tg-this.z[i])*(1-Math.exp(-dt/45))+n()}
    const mmin=this.run?this.hz*.04:0,res=mmin>0?12/mmin:0,avg=(this.z[0]+this.z[1]+this.z[2])/3;
    this.tin=85+Math.sin(this.t/70)*1.5;
    if(this.run){const tg=avg+(this.tin-avg)*Math.exp(-.22*res);this.tout+=(tg-this.tout)*(1-Math.exp(-dt/30))+n()}
    this.ps+=((comp?2.1:4.2)-this.ps)*(1-Math.exp(-dt/20))+n()*.2;this.pd+=((comp?13.5:8)-this.pd)*(1-Math.exp(-dt/20))+n()*.5;
    const pzh=this.run?mmin/.4*4*60:0;this.total+=pzh*dt/3600;
    if(this.tout>25)this.hot=true;else if(this.tout<24)this.hot=false;
    this._d={mmin,res,pzh,comp};
  }
  snapshot(){
    const d=this._d||{mmin:this.hz*.04,res:10,pzh:720,comp:true},r=(x,k=1)=>+x.toFixed(k),al=[];
    if(this.fanFault)al.push(101);if(this.door)al.push(201);if(this.hot&&this.run)al.push(301);if(this.defrost)al.push(501);
    const fans=this.run?(this.fanFault?2:3):0;
    return{ts:Date.now(),v:1,run:this.run,alarma:al.some(c=>c<500),
      conv:{run:this.run,hz:this.run?r(this.hz):0,mmin:r(d.mmin,2),res:r(d.res)},
      zonas:this.z.map((t,i)=>({t:r(t),sp:r(this.sp+[6,3,0][i]),fan:this.run&&!(i===1&&this.fanFault),falla:i===1&&this.fanFault})),
      prod:{tin:r(this.tin),tout:r(this.tout),lim:25,pzh:Math.round(d.pzh),total:Math.floor(this.total)},
      refri:{comp:d.comp,ps:r(this.ps,2),pd:r(this.pd),desh:this.defrost},puerta:this.door,
      kw:r((d.comp?11:0)+fans*.75+(this.run?1.5*this.hz/60:0)),alarmas:al};
  }
}
window.TunnelSim=TunnelSim;
window.DEMO_BROKER='wss://broker.hivemq.com:8884/mqtt';
window.demoSala=function(){let s=new URLSearchParams(location.search).get('sala');try{s=s||localStorage.getItem('tunel_sala')}catch(e){}return(s||'tunel-demo-4821').replace(/[^a-zA-Z0-9_-]/g,'').slice(0,40)||'tunel-demo-4821'};
window.demoTopic=s=>`demo-tunel/${s}/estado`;
